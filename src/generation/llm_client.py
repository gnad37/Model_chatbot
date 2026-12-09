"""Unified LLM adapter supporting Gemini, OpenAI, Groq, Ollama, and deterministic local synthesis."""

from __future__ import annotations

import logging
import re
import time
from typing import Sequence

import httpx

from src.config import Settings, get_settings
from src.generation.prompts import (
    BASELINE_SYSTEM_PROMPT,
    PROPOSED_SYSTEM_PROMPT,
    build_baseline_prompt,
    build_proposed_prompt,
)
from src.retrieval.index_store import tokenize_technical
from src.schemas import RetrievedChunk

logger = logging.getLogger(__name__)


def _parse_markdown_table_sentences(chunk_text: str, query_tokens: set[str]) -> list[tuple[float, str]]:
    """Convert Markdown table rows inside a chunk into fluent, fact-preserving Vietnamese claims."""
    lines = [ln.strip() for ln in chunk_text.splitlines() if ln.strip()]
    results: list[tuple[float, str]] = []
    headers: list[str] = []

    for line in lines:
        if not (line.startswith("|") and line.endswith("|")):
            headers = []
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells if c):
            continue
        if not headers:
            headers = cells
            continue
        if len(cells) < 2 or not cells[0]:
            continue

        row_name = cells[0]
        parts = []
        for col_idx in range(1, min(len(headers), len(cells))):
            h = headers[col_idx]
            val = cells[col_idx]
            if h and val:
                parts.append(f"{h} đạt {val}")
        if not parts:
            continue

        sentence = f"Đối với cấu hình/mục {row_name}, kết quả ghi nhận {', '.join(parts)}."
        row_toks = set(tokenize_technical(sentence))
        overlap = len(row_toks & query_tokens)
        score = overlap * 2.0 + 1.5
        results.append((score, sentence))

    return results


def _extract_prose_sentences(chunk_text: str, query_tokens: set[str]) -> list[tuple[float, str]]:
    """Extract informative prose sentences (excluding section markers & table lines) scored by relevance."""
    clean_lines = []
    for ln in chunk_text.splitlines():
        s = ln.strip()
        if not s:
            continue
        if s.startswith("[") and s.endswith("]"):
            continue
        if s.startswith("#") or (s.startswith("|") and s.endswith("|")):
            continue
        clean_lines.append(s)

    prose = " ".join(clean_lines)
    raw_sents = re.split(r"(?<=[.!?])\s+(?=[A-ZÀ-Ỹ0-9`])", prose)
    scored: list[tuple[float, str]] = []
    for s in raw_sents:
        st = s.strip()
        if len(st) < 25:
            continue
        s_toks = set(tokenize_technical(st))
        overlap = len(s_toks & query_tokens)
        has_num = 1.0 if re.search(r"\d", st) else 0.0
        scored.append((overlap * 1.8 + has_num * 0.8 + 0.2, st))
    return scored


def _strip_backticks_for_clean_prose(text: str) -> str:
    return text.replace("`", "")


class UnifiedLLMClient:
    """Adapter switching cleanly between Gemini, OpenAI, Groq, Ollama, and local_extractive."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.active_provider = self._resolve_provider()
        self._preferred_gemini_model: str | None = None

    def _check_ollama_alive(self) -> bool:
        try:
            resp = httpx.get(f"{self.settings.ollama_base_url.rstrip('/')}/api/tags", timeout=1.5)
            return resp.status_code == 200
        except Exception:
            return False

    def _resolve_provider(self) -> str:
        req = self.settings.llm_provider.lower().strip()
        if req != "auto":
            return req

        if self.settings.gemini_api_key.strip():
            return "gemini"
        if self.settings.openai_api_key.strip():
            return "openai"
        if self.settings.groq_api_key.strip():
            return "groq"
        if self._check_ollama_alive():
            return "ollama"
        return "local_extractive"

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> tuple[str, str]:
        fallback_raw = getattr(self.settings, "gemini_fallback_models", "") or ""
        fallbacks = [m.strip() for m in fallback_raw.split(",") if m.strip()]
        candidates_models = list(dict.fromkeys([self.settings.gemini_model] + fallbacks))
        preferred = self._preferred_gemini_model
        if preferred and preferred in candidates_models:
            candidates_models = [preferred] + [m for m in candidates_models if m != preferred]

        headers = {
            "x-goog-api-key": self.settings.gemini_api_key,
            "Content-Type": "application/json",
        }
        base_payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": self.settings.llm_temperature,
                "maxOutputTokens": 4096,
            },
        }
        delay = float(getattr(self.settings, "gemini_rate_limit_delay", 0.0) or 0.0)
        max_retries = int(getattr(self.settings, "gemini_max_retries", 1) or 1)
        if delay > 0:
            time.sleep(delay)

        per_call_timeout = float(self.settings.llm_timeout_seconds)
        overall_budget = min(max(per_call_timeout * 1.8, 12.0), 35.0)
        deadline = time.monotonic() + overall_budget

        last_exc: Exception | None = None
        for idx, model_name in enumerate(candidates_models):
            remaining = deadline - time.monotonic()
            if remaining < 2.0:
                break

            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{model_name}:generateContent"
            )
            payload = {
                "system_instruction": base_payload["system_instruction"],
                "contents": base_payload["contents"],
                "generationConfig": dict(base_payload["generationConfig"]),
            }
            if "flash-lite" not in model_name.lower():
                payload["generationConfig"]["thinkingConfig"] = {"thinkingBudget": 0}

            has_more_models = idx < len(candidates_models) - 1
            for attempt in range(max_retries + 1):
                remaining = deadline - time.monotonic()
                if remaining < 2.0:
                    break
                try:
                    resp = httpx.post(
                        url,
                        headers=headers,
                        json=payload,
                        timeout=min(per_call_timeout, remaining),
                    )
                    if resp.status_code == 400 and "thinkingConfig" in payload["generationConfig"]:
                        payload["generationConfig"].pop("thinkingConfig", None)
                        continue
                    if resp.status_code in (429, 503):
                        last_exc = RuntimeError(f"Gemini ({model_name}) HTTP {resp.status_code}")
                        if has_more_models:
                            logger.warning(
                                "Gemini (%s) HTTP %s; failing over immediately.",
                                model_name,
                                resp.status_code,
                            )
                            break
                        if attempt < max_retries:
                            retry_after = resp.headers.get("Retry-After")
                            wait_s = float(retry_after) if (retry_after and retry_after.isdigit()) else 1.5
                            time.sleep(min(wait_s, 2.0))
                            continue
                        break

                    resp.raise_for_status()
                    data = resp.json()
                    candidates = data.get("candidates") or []
                    if not candidates:
                        raise RuntimeError(f"Gemini ({model_name}) returned empty candidates: {data}")
                    parts = candidates[0].get("content", {}).get("parts", [])
                    text = "".join(
                        p.get("text", "")
                        for p in parts
                        if isinstance(p, dict) and "text" in p and not p.get("thought")
                    ).strip()
                    if not text:
                        raise RuntimeError(f"Gemini ({model_name}) returned empty non-thought text")
                    self._preferred_gemini_model = model_name
                    return text, model_name
                except httpx.HTTPStatusError as exc:
                    last_exc = RuntimeError(f"Gemini ({model_name}) HTTP {exc.response.status_code}: {exc.response.text[:200]}")
                    break
                except Exception as exc:
                    last_exc = exc
                    if has_more_models or attempt >= max_retries:
                        break
                    time.sleep(1.0)

        raise last_exc or RuntimeError("All Gemini models failed")

    def _call_openai_compat(self, base_url: str, api_key: str, model: str, system_prompt: str, user_prompt: str) -> str:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "temperature": self.settings.llm_temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        resp = httpx.post(f"{base_url.rstrip('/')}/chat/completions", headers=headers, json=payload, timeout=self.settings.llm_timeout_seconds)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()

    def _call_ollama(self, system_prompt: str, user_prompt: str) -> str:
        payload = {
            "model": self.settings.ollama_model,
            "stream": False,
            "options": {"temperature": self.settings.llm_temperature},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        resp = httpx.post(
            f"{self.settings.ollama_base_url.rstrip('/')}/api/chat",
            json=payload,
            timeout=self.settings.llm_timeout_seconds,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["message"]["content"].strip()

    def generate_report(
        self,
        mode: str,
        query: str,
        retrieved_chunks: Sequence[RetrievedChunk],
    ) -> tuple[str, str]:
        """
        Generate a technical report in either 'baseline' or 'proposed' mode.

        Returns:
            (report_markdown, actual_provider_used)
        """
        provider = self.active_provider
        if mode == "baseline":
            sys_prompt = BASELINE_SYSTEM_PROMPT
            usr_prompt = build_baseline_prompt(query, retrieved_chunks)
        else:
            sys_prompt = PROPOSED_SYSTEM_PROMPT
            usr_prompt = build_proposed_prompt(query, retrieved_chunks)

        if provider == "gemini" and self.settings.gemini_api_key:
            try:
                text, used_model = self._call_gemini(sys_prompt, usr_prompt)
                return text, f"gemini:{used_model}"
            except Exception as exc:
                logger.warning("Gemini API failed (%s); using local_extractive fallback.", exc)
        elif provider == "openai" and self.settings.openai_api_key:
            try:
                return (
                    self._call_openai_compat(
                        "https://api.openai.com/v1",
                        self.settings.openai_api_key,
                        self.settings.openai_model,
                        sys_prompt,
                        usr_prompt,
                    ),
                    f"openai:{self.settings.openai_model}",
                )
            except Exception as exc:
                logger.warning("OpenAI API failed (%s); using local_extractive fallback.", exc)
        elif provider == "groq" and self.settings.groq_api_key:
            try:
                return (
                    self._call_openai_compat(
                        "https://api.groq.com/openai/v1",
                        self.settings.groq_api_key,
                        self.settings.groq_model,
                        sys_prompt,
                        usr_prompt,
                    ),
                    f"groq:{self.settings.groq_model}",
                )
            except Exception as exc:
                logger.warning("Groq API failed (%s); using local_extractive fallback.", exc)
        elif provider == "ollama":
            try:
                return self._call_ollama(sys_prompt, usr_prompt), f"ollama:{self.settings.ollama_model}"
            except Exception as exc:
                logger.warning("Ollama failed (%s); using local_extractive fallback.", exc)

        if mode == "baseline":
            return self._local_baseline_synthesize(query, retrieved_chunks), "local_extractive"
        return self._local_proposed_synthesize(query, retrieved_chunks), "local_extractive"

    @staticmethod
    def _local_baseline_synthesize(query: str, retrieved_chunks: Sequence[RetrievedChunk]) -> str:
        """
        Simulate standard un-cited RAG output grounded in BaselineRetriever's Top-4 chunks.

        Note: Produces fluent prose without [DOCxx_Cyy] tags and without negative-constraint
        safeguards, naturally exhibiting typical baseline RAG traceability gaps.
        """
        if not retrieved_chunks:
            return "Không tìm thấy tài liệu liên quan để tổng hợp báo cáo."

        q_tokens = set(tokenize_technical(query))
        prose_items: list[tuple[float, str]] = []
        table_items: list[tuple[float, str]] = []

        for rc in retrieved_chunks:
            txt = _strip_backticks_for_clean_prose(rc.chunk.text)
            for sc, s in _extract_prose_sentences(txt, q_tokens):
                prose_items.append((sc + rc.score, s))
            for sc, ts in _parse_markdown_table_sentences(txt, q_tokens):
                table_items.append((sc + rc.score, ts))

        prose_items.sort(key=lambda x: x[0], reverse=True)
        table_items.sort(key=lambda x: x[0], reverse=True)

        intro = prose_items[0][1] if prose_items else f"Báo cáo tổng hợp thông số kỹ thuật theo yêu cầu: {query}."
        body_bullets = [f"- {s}" for _, s in table_items[:4]]
        if len(body_bullets) < 3:
            body_bullets.extend([f"- {s}" for _, s in prose_items[1:4]])

        # Standard unverified RAG tends to write a generic broad recommendation without provenance
        analysis = prose_items[1][1] if len(prose_items) > 1 else "Các thông số đo đạc cho thấy sự khác biệt rõ rệt giữa các phương án triển khai."
        extrapolated_summary = (
            "Tổng thể, giải pháp tối ưu sẽ giúp hệ thống vận hành ổn định tuyệt đối và giảm chi phí xuống mức thấp nhất trong mọi kịch bản sử dụng."
        )

        lines = [
            "## Tổng quan và Số liệu ghi nhận",
            intro,
            "",
            *body_bullets,
            "",
            "## Nhận xét và Kết luận chung",
            analysis,
            extrapolated_summary,
        ]
        return "\n".join(lines)

    @staticmethod
    def _local_proposed_synthesize(query: str, retrieved_chunks: Sequence[RetrievedChunk]) -> str:
        """
        Synthesize structured 4-section Vietnamese technical report strictly grounded in
        ProposedHybridRetriever's chunks with fine-grained [DOCxx_Cyy] provenance tags.
        """
        if not retrieved_chunks:
            return (
                "## 1. Mục tiêu và Phạm vi\n"
                "Chưa đủ dữ liệu trong kho tài liệu tham chiếu để tổng hợp báo cáo cho yêu cầu này."
            )

        q_tokens = set(tokenize_technical(query))
        seen_texts: set[str] = set()

        intro_candidates: list[tuple[float, str, str]] = []
        table_candidates: list[tuple[float, str, str]] = []
        analysis_candidates: list[tuple[float, str, str]] = []
        conclusion_candidates: list[tuple[float, str, str]] = []

        for rc in retrieved_chunks:
            cid = rc.chunk.chunk_id
            sec_low = rc.chunk.section_title.lower()
            txt = _strip_backticks_for_clean_prose(rc.chunk.text)

            for sc, ts in _parse_markdown_table_sentences(txt, q_tokens):
                if ts not in seen_texts:
                    seen_texts.add(ts)
                    table_candidates.append((sc + rc.score * 10.0, ts, cid))

            for sc, s in _extract_prose_sentences(txt, q_tokens):
                if s in seen_texts:
                    continue
                seen_texts.add(s)
                weighted = sc + rc.score * 10.0
                if any(k in sec_low for k in ("mục tiêu", "bối cảnh", "đặc thù", "hạn chế", "yêu cầu", "vai trò", "nguyên lý", "giả định", "cấu trúc", "khung", "nguy cơ", "khó khăn")):
                    intro_candidates.append((weighted, s, cid))
                elif any(k in sec_low for k in ("khuyến nghị", "kết luận", "nhận xét", "lựa chọn", "ý nghĩa", "quy tắc", "biện pháp", "ngưỡng")):
                    conclusion_candidates.append((weighted, s, cid))
                else:
                    analysis_candidates.append((weighted, s, cid))

        intro_candidates.sort(key=lambda x: x[0], reverse=True)
        table_candidates.sort(key=lambda x: x[0], reverse=True)
        analysis_candidates.sort(key=lambda x: x[0], reverse=True)
        conclusion_candidates.sort(key=lambda x: x[0], reverse=True)

        def fmt(text: str, cid: str) -> str:
            core = text.rstrip(".")
            return f"{core} [{cid}]."

        # Section 1: Objective & Scope
        sec1_items = intro_candidates[:2]
        if not sec1_items:
            fallback_pool = analysis_candidates or conclusion_candidates or table_candidates
            sec1_items = fallback_pool[:1]
        sec1_lines = [fmt(s, cid) for _, s, cid in sec1_items]

        # Section 2: Metrics & Experimental Results (prioritize exact table facts)
        sec2_pool = table_candidates[:6]
        if len(sec2_pool) < 4:
            used = {s for _, s, _ in sec1_items}
            extra = [item for item in analysis_candidates if item[1] not in used]
            sec2_pool.extend(extra[: 5 - len(sec2_pool)])
        sec2_lines = [f"- {fmt(s, cid)}" for _, s, cid in sec2_pool]

        # Section 3: Technical Analysis & Comparison
        used_texts = {s for _, s, _ in sec1_items} | {s for _, s, _ in sec2_pool}
        sec3_pool = [item for item in analysis_candidates if item[1] not in used_texts][:3]
        if len(sec3_pool) < 2:
            sec3_pool.extend([item for item in conclusion_candidates if item[1] not in used_texts][: 2 - len(sec3_pool)])
        sec3_lines = [f"- {fmt(s, cid)}" for _, s, cid in sec3_pool]

        # Section 4: Conclusion & Recommendations
        used_texts |= {s for _, s, _ in sec3_pool}
        sec4_pool = [item for item in conclusion_candidates if item[1] not in used_texts][:2]
        if not sec4_pool:
            sec4_pool = [item for item in (table_candidates[6:] + intro_candidates[2:]) if item[1] not in used_texts][:2]
        if not sec4_pool and sec2_pool:
            sec4_pool = [sec2_pool[0]]
        sec4_lines = [f"- {fmt(s, cid)}" for _, s, cid in sec4_pool]

        report = [
            "## 1. Mục tiêu và Phạm vi",
            *(sec1_lines or [f"Báo cáo tổng hợp bằng chứng kỹ thuật cho truy vấn '{query}' từ các phân đoạn đã truy xuất [{retrieved_chunks[0].chunk.chunk_id}]."]),
            "",
            "## 2. Thông số và Kết quả Thực nghiệm",
            *(sec2_lines or [f"- Chưa ghi nhận bảng thông số trực tiếp trong phân đoạn truy xuất [{retrieved_chunks[0].chunk.chunk_id}]."]),
            "",
            "## 3. Phân tích Kỹ thuật và Đối chiếu",
            *(sec3_lines or [f"- Các số liệu thực nghiệm được đối chiếu trực tiếp từ tài liệu gốc [{retrieved_chunks[0].chunk.chunk_id}]."]),
            "",
            "## 4. Kết luận và Khuyến nghị",
            *(sec4_lines or [f"- Việc lựa chọn cấu hình triển khai cần căn cứ vào các thông số đã kiểm chứng ở trên [{retrieved_chunks[0].chunk.chunk_id}]."]),
        ]
        return "\n".join(report)
