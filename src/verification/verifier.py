"""4-Layer Verification Workflow: Citation Integrity, Numeric/Unit, Similarity, and NLI."""

from __future__ import annotations

import re
from typing import Sequence

import numpy as np

from src.config import Settings, get_settings
from src.retrieval.index_store import CorpusIndex, tokenize_technical
from src.schemas import (
    ChunkRecord,
    ClaimVerification,
    EvidenceSnippet,
    NumericIssue,
    RetrievedChunk,
    VerificationSummary,
)
from src.verification.nli_checker import NLIChecker
from src.verification.numeric_checker import check_claim_numbers


VALID_CITATION_RE = re.compile(r"\[\s*([A-Za-z]{2,8}\d+_C\d+(?:\s*,\s*[A-Za-z]{2,8}\d+_C\d+)*)\s*\]")
SINGLE_CID_RE = re.compile(r"([A-Za-z]{2,8}\d+_C\d+)")
ANY_BRACKET_CITATION_RE = re.compile(r"\[([A-Za-z0-9_\-,\s]{3,64})\]")
HEADING_LINE_RE = re.compile(r"^\s*#{1,6}\s+(.+)$")
TABLE_DIVIDER_RE = re.compile(r"^\s*\|[\s:\-\|]+\|\s*$")


def extract_citation_ids(text: str) -> list[str]:
    """Extract deduplicated [DOCxx_Cyy] IDs, including comma-separated groups [DOC01_C01, DOC01_C02]."""
    ids: list[str] = []
    for block in VALID_CITATION_RE.findall(text):
        for cid in SINGLE_CID_RE.findall(block):
            up = cid.upper()
            if up not in ids:
                ids.append(up)
    return ids


def strip_citations(text: str) -> str:
    """Remove [DOCxx_Cyy] tags for semantic/NLI scoring."""
    cleaned = VALID_CITATION_RE.sub("", text)
    cleaned = re.sub(r"\s+([.,;:])", r"\1", cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def parse_report_claims(report_markdown: str) -> list[tuple[str, str]]:
    """
    Split a generated Markdown report into atomic checkable claims: (section_title, claim_text).

    Skips headings, table separators, and short boilerplate labels.
    """
    claims: list[tuple[str, str]] = []
    current_section = "Tổng quan"

    for raw_line in report_markdown.splitlines():
        line = raw_line.strip()
        if not line:
            continue

        hm = HEADING_LINE_RE.match(line)
        if hm:
            current_section = hm.group(1).strip()
            continue

        if TABLE_DIVIDER_RE.match(line):
            continue

        # Clean markdown bullet / table pipe formatting into readable sentences
        if line.startswith("|") and line.endswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|") if c.strip()]
            if not cells or all(h in cells[0].lower() for h in ("mô hình", "chỉ số", "cấu hình", "mã lỗi", "trụ cột", "hệ quản trị", "framework")):
                continue
            line_clean = " | ".join(cells)
            if len(line_clean) >= 20:
                claims.append((current_section, line_clean))
            continue

        line_clean = re.sub(r"^[-*•]\s+", "", line)
        line_clean = re.sub(r"^\d+\.\s+", "", line_clean)

        # Split paragraph into sentences safely without detaching post-period [DOCxx_Cyy] tags
        parts = re.split(
            r"(?<=[.!?])\s+(?!\[\s*[A-Za-z]{2,8}\d+_C\d+)(?=[A-ZÀ-Ỹ\[0-9\-*])|(?<=\])\s+(?=[A-ZÀ-Ỹ0-9\-*])",
            line_clean,
        )
        for part in parts:
            s = part.strip()
            if len(s) >= 18:
                claims.append((current_section, s))

    return claims


def _to_snippet(ch: ChunkRecord) -> EvidenceSnippet:
    return EvidenceSnippet(
        chunk_id=ch.chunk_id,
        doc_id=ch.doc_id,
        doc_title=ch.doc_title,
        section_title=ch.section_title,
        text=ch.text,
        has_table=ch.has_table,
    )


class VerificationWorkflow:
    """Multi-layer automated verifier highlighting numeric, unit, citation, and NLI risks."""

    def __init__(
        self,
        index: CorpusIndex,
        settings: Settings | None = None,
        nli_checker: NLIChecker | None = None,
    ) -> None:
        self.index = index
        self.settings = settings or get_settings()
        self.nli_checker = nli_checker or NLIChecker(
            backend=self.settings.nli_backend,
            model_name=self.settings.nli_model,
            allow_download=self.settings.allow_model_download,
        )

    def _compute_similarity(self, claim_clean: str, chunk: ChunkRecord) -> float:
        """Blend embedding cosine similarity with lexical token coverage for robustness."""
        c_toks = set(tokenize_technical(claim_clean))
        s_toks = set(tokenize_technical(chunk.text))
        lex_cov = len(c_toks & s_toks) / max(len(c_toks), 1)

        emb_sim = lex_cov
        chunk_vec = self.index.get_chunk_embedding(chunk.chunk_id)
        if chunk_vec is not None and len(self.index.chunks) > 0:
            try:
                q_vec = self.index.embedding_engine.encode_queries([claim_clean])[0]
                emb_sim = max(0.0, min(1.0, float(np.dot(q_vec, chunk_vec))))
            except Exception:
                emb_sim = lex_cov
        else:
            try:
                emb_sim = self.index.embedding_engine.cosine_similarity_texts(claim_clean, chunk.text)
            except Exception:
                emb_sim = lex_cov

        return round(0.55 * emb_sim + 0.45 * lex_cov, 4)

    def _find_best_supporting_chunk(
        self,
        claim_clean: str,
        candidate_chunks: Sequence[ChunkRecord],
        exclude_ids: set[str] | None = None,
    ) -> tuple[ChunkRecord | None, float, str, str, dict[str, float]]:
        """Search candidate chunks (or full corpus) for the best factual evidence match."""
        exclude_ids = exclude_ids or set()
        pool = [c for c in candidate_chunks if c.chunk_id not in exclude_ids]
        if not pool:
            pool = [c for c in self.index.chunks if c.chunk_id not in exclude_ids]
        if not pool:
            return None, 0.0, "NO_NUMBERS", "neutral", {"entailment": 0.0, "neutral": 1.0, "contradiction": 0.0}

        # Fast vectorized pre-ranking if pool is large (> 8 chunks)
        if len(pool) > 8 and len(self.index.chunks) > 0:
            try:
                q_vec = self.index.embedding_engine.encode_queries([claim_clean])[0]
                c_toks = set(tokenize_technical(claim_clean))
                scored_pool = []
                for ch in pool:
                    ch_vec = self.index.get_chunk_embedding(ch.chunk_id)
                    emb = float(np.dot(q_vec, ch_vec)) if ch_vec is not None else 0.0
                    lex = len(c_toks & set(tokenize_technical(ch.text))) / max(len(c_toks), 1)
                    scored_pool.append((0.55 * emb + 0.45 * lex, ch))
                scored_pool.sort(key=lambda x: x[0], reverse=True)
                pool = [ch for _, ch in scored_pool[:8]]
            except Exception:
                pool = pool[:8]

        best_chunk: ChunkRecord | None = None
        best_rank_score = -1.0
        best_sim = 0.0
        best_num_status = "NO_NUMBERS"
        best_nli_label = "neutral"
        best_nli_scores = {"entailment": 0.0, "neutral": 1.0, "contradiction": 0.0}

        for ch in pool:
            sim = self._compute_similarity(claim_clean, ch)
            num_status, _ = check_claim_numbers(
                claim_clean, [ch.text], tolerance=self.settings.numeric_tolerance
            )
            nli_lbl, nli_sc = self.nli_checker.predict(ch.text, claim_clean)

            bonus = 0.35 if num_status == "MATCH" else (0.15 if num_status == "NO_NUMBERS" else -0.25)
            rank_score = 0.50 * nli_sc.get("entailment", 0.0) + 0.50 * sim + bonus - 0.50 * nli_sc.get("contradiction", 0.0)

            if rank_score > best_rank_score:
                best_rank_score = rank_score
                best_chunk = ch
                best_sim = sim
                best_num_status = num_status
                best_nli_label = nli_lbl
                best_nli_scores = nli_sc

        return best_chunk, best_sim, best_num_status, best_nli_label, best_nli_scores

    def verify_report(
        self,
        report_markdown: str,
        retrieved_chunks: Sequence[RetrievedChunk] | None = None,
        allow_uncited_shadow_check: bool = True,
    ) -> tuple[list[ClaimVerification], VerificationSummary]:
        """Verify every atomic claim in a report against its cited (or retrieved) chunks."""
        parsed = parse_report_claims(report_markdown)
        candidate_chunks = [rc.chunk for rc in (retrieved_chunks or [])]
        if not candidate_chunks:
            candidate_chunks = list(self.index.chunks[:12])

        # Pre-warm query vector cache for all claims in a single batch API call
        if parsed and len(self.index.chunks) > 0:
            unique_claims = list(dict.fromkeys(strip_citations(ct) for _, ct in parsed if strip_citations(ct)))
            if unique_claims:
                try:
                    self.index.embedding_engine.encode_queries(unique_claims)
                except Exception:
                    pass

        verified_claims: list[ClaimVerification] = []

        for idx, (section, claim_text) in enumerate(parsed, start=1):
            claim_id = f"CLM_{idx:02d}"
            cited_ids = extract_citation_ids(claim_text)
            claim_clean = strip_citations(claim_text)

            # Check for malformed bracket citations (e.g. [DOC99_99] or [Nguồn 1])
            other_brackets = [
                b.strip() for b in ANY_BRACKET_CITATION_RE.findall(claim_clean)
                if b.strip() and not b.strip().isdigit()
            ]

            valid_chunks: list[ChunkRecord] = []
            missing_ids: list[str] = []
            for cid in cited_ids:
                ch = self.index.get_chunk(cid)
                if ch is not None:
                    valid_chunks.append(ch)
                else:
                    missing_ids.append(cid)

            # Case A: Missing or broken citations
            if not cited_ids or missing_ids:
                error_codes = ["G5_Broken_Or_Missing_Citation"]
                if not allow_uncited_shadow_check:
                    verified_claims.append(
                        ClaimVerification(
                            claim_id=claim_id,
                            text=claim_text,
                            section=section,
                            cited_ids=cited_ids,
                            status="ERROR",
                            citation_valid=False,
                            numeric_status="NO_NUMBERS",
                            similarity_score=0.0,
                            nli_label="neutral",
                            nli_scores={"entailment": 0.0, "neutral": 1.0, "contradiction": 0.0},
                            error_codes=error_codes,
                            reason="Thiếu mã trích dẫn [DOCxx_Cyy] hoặc mã nguồn không tồn tại.",
                        )
                    )
                    continue

                # Shadow grounding check against retrieved/corpus pool
                best_ch, best_sim, best_num, best_nli_lbl, best_nli_sc = self._find_best_supporting_chunk(
                    claim_clean, candidate_chunks
                )
                num_issues: list[NumericIssue] = []
                if best_ch is not None:
                    best_num, num_issues = check_claim_numbers(
                        claim_clean, [best_ch.text], tolerance=self.settings.numeric_tolerance
                    )

                if best_num == "UNIT_MISMATCH":
                    error_codes.append("G2_Unit_Mismatch")
                elif best_num == "MISMATCH":
                    error_codes.append("G1_Intrinsic_Numeric_Error")
                elif best_num == "UNSUPPORTED" or best_nli_lbl == "neutral" and best_sim < self.settings.similarity_warn:
                    error_codes.append("G3_Extrinsic_Hallucination")
                elif best_nli_lbl == "contradiction":
                    error_codes.append("G3_Extrinsic_Hallucination")

                reason_parts = []
                if missing_ids:
                    reason_parts.append(f"Mã trích dẫn không tồn tại: {', '.join(missing_ids)}.")
                elif other_brackets:
                    reason_parts.append(f"Định dạng trích dẫn không hợp lệ: {', '.join(other_brackets)}.")
                else:
                    reason_parts.append("Nhận định chưa gắn mã trích dẫn [DOCxx_Cyy].")

                if num_issues:
                    reason_parts.append(num_issues[0].detail)
                elif best_ch is not None and best_nli_lbl == "entailment":
                    reason_parts.append(f"Gợi ý nguồn khớp nhất: [{best_ch.chunk_id}].")

                verified_claims.append(
                    ClaimVerification(
                        claim_id=claim_id,
                        text=claim_text,
                        section=section,
                        cited_ids=cited_ids,
                        status="ERROR",
                        citation_valid=False,
                        numeric_status=best_num,
                        numeric_issues=num_issues,
                        similarity_score=best_sim,
                        nli_label=best_nli_lbl,
                        nli_scores=best_nli_sc,
                        error_codes=list(dict.fromkeys(error_codes)),
                        reason=" ".join(reason_parts),
                        suggested_chunk_id=best_ch.chunk_id if best_ch is not None else None,
                        evidence_snippets=[_to_snippet(best_ch)] if best_ch is not None else [],
                    )
                )
                continue

            # Case B: Valid citation ID(s) present -> full 4-layer check
            evidence_texts = [c.text for c in valid_chunks]
            combined_evidence = "\n\n".join(evidence_texts)
            num_status, num_issues = check_claim_numbers(
                claim_clean, evidence_texts, tolerance=self.settings.numeric_tolerance
            )
            sim_score = max(self._compute_similarity(claim_clean, c) for c in valid_chunks)
            nli_label, nli_scores = self.nli_checker.predict(combined_evidence, claim_clean)

            error_codes: list[str] = []
            suggested_id: str | None = None
            reasons: list[str] = []

            if num_status == "UNIT_MISMATCH":
                error_codes.append("G2_Unit_Mismatch")
                reasons.extend([iss.detail for iss in num_issues])
            elif num_status == "MISMATCH":
                error_codes.append("G1_Intrinsic_Numeric_Error")
                reasons.extend([iss.detail for iss in num_issues])

            if nli_label == "contradiction" or nli_scores.get("contradiction", 0.0) >= self.settings.nli_contra_err:
                if "G1_Intrinsic_Numeric_Error" not in error_codes and "G2_Unit_Mismatch" not in error_codes:
                    error_codes.append("G3_Extrinsic_Hallucination")
                    reasons.append("NLI phát hiện nhận định mâu thuẫn ngữ nghĩa với đoạn nguồn trích dẫn.")

            # Check for Misattribution (G4) vs Extrinsic Hallucination (G3) when claim isn't supported by cited chunk
            needs_alt_search = (
                num_status in ("UNSUPPORTED", "MISMATCH")
                or (nli_label != "entailment" and sim_score < self.settings.similarity_pass)
            )
            if needs_alt_search:
                alt_pool = list(candidate_chunks) if candidate_chunks else list(self.index.chunks)
                # Ensure full corpus is checked if candidate pool doesn't yield strong support
                alt_ch, alt_sim, alt_num, alt_nli_lbl, alt_nli_sc = self._find_best_supporting_chunk(
                    claim_clean, alt_pool, exclude_ids=set(cited_ids)
                )
                if (
                    alt_ch is None
                    or (alt_nli_lbl != "entailment" and alt_num != "MATCH")
                ):
                    alt_ch, alt_sim, alt_num, alt_nli_lbl, alt_nli_sc = self._find_best_supporting_chunk(
                        claim_clean, self.index.chunks, exclude_ids=set(cited_ids)
                    )

                alt_supports = (
                    alt_ch is not None
                    and alt_nli_lbl == "entailment"
                    and alt_num in ("MATCH", "NO_NUMBERS")
                    and alt_sim >= max(self.settings.similarity_warn, sim_score + 0.05)
                )
                if alt_supports and alt_ch is not None:
                    error_codes = [c for c in error_codes if c != "G1_Intrinsic_Numeric_Error"]
                    error_codes.append("G4_Misattribution")
                    suggested_id = alt_ch.chunk_id
                    reasons = [
                        f"Quy kết nguồn sai: nội dung không khớp với [{', '.join(cited_ids)}], "
                        f"nhưng khớp chính xác với đoạn nguồn [{alt_ch.chunk_id}]."
                    ]
                elif num_status == "UNSUPPORTED":
                    error_codes.append("G3_Extrinsic_Hallucination")
                    reasons.extend([iss.detail for iss in num_issues])

            # Decide final severity status
            if any(c in error_codes for c in ("G1_Intrinsic_Numeric_Error", "G2_Unit_Mismatch", "G4_Misattribution")):
                status = "ERROR"
            elif "G3_Extrinsic_Hallucination" in error_codes:
                status = "ERROR"
            elif (
                nli_scores.get("entailment", 0.0) >= self.settings.nli_entail_pass
                or (num_status == "MATCH" and sim_score >= self.settings.similarity_warn)
                or (num_status == "NO_NUMBERS" and sim_score >= self.settings.similarity_pass and nli_label == "entailment")
            ):
                status = "VERIFIED"
                if not reasons:
                    reasons.append(
                        f"Đã xác minh khớp nguồn [{', '.join(cited_ids)}] "
                        f"(NLI Entail={nli_scores.get('entailment', 0.0):.2f}, Sim={sim_score:.2f})."
                    )
            else:
                status = "WARNING"
                if not reasons:
                    reasons.append(
                        f"Độ tương đồng/NLI mức trung bình (Entail={nli_scores.get('entailment', 0.0):.2f}, "
                        f"Sim={sim_score:.2f}), khuyến nghị rà soát thủ công."
                    )

            verified_claims.append(
                ClaimVerification(
                    claim_id=claim_id,
                    text=claim_text,
                    section=section,
                    cited_ids=cited_ids,
                    status=status,
                    citation_valid=True,
                    numeric_status=num_status,
                    numeric_issues=num_issues,
                    similarity_score=sim_score,
                    nli_label=nli_label,
                    nli_scores=nli_scores,
                    error_codes=list(dict.fromkeys(error_codes)),
                    reason=" ".join(reasons),
                    suggested_chunk_id=suggested_id,
                    evidence_snippets=[_to_snippet(c) for c in valid_chunks],
                )
            )

        summary = self._summarize(verified_claims)
        return verified_claims, summary

    @staticmethod
    def _summarize(claims: list[ClaimVerification]) -> VerificationSummary:
        total = len(claims)
        if total == 0:
            return VerificationSummary()

        verified = sum(1 for c in claims if c.status == "VERIFIED")
        warning = sum(1 for c in claims if c.status == "WARNING")
        error = sum(1 for c in claims if c.status == "ERROR")
        cited = sum(1 for c in claims if c.citation_valid)

        numeric_claims = [c for c in claims if c.numeric_status != "NO_NUMBERS"]
        numeric_ok = sum(1 for c in numeric_claims if c.numeric_status == "MATCH")
        numeric_acc = numeric_ok / len(numeric_claims) if numeric_claims else 1.0

        err_counts: dict[str, int] = {}
        for c in claims:
            for code in c.error_codes:
                err_counts[code] = err_counts.get(code, 0) + 1

        # Faithfulness rate: verified = 1.0, warning = 0.5, error = 0.0 (unless only G5 citation missing while content matches)
        faith_sum = 0.0
        for c in claims:
            if c.status == "VERIFIED":
                faith_sum += 1.0
            elif c.status == "WARNING":
                faith_sum += 0.5
            elif c.error_codes == ["G5_Broken_Or_Missing_Citation"] and c.nli_label == "entailment" and c.numeric_status in ("MATCH", "NO_NUMBERS"):
                faith_sum += 0.7
        faithfulness = faith_sum / total

        return VerificationSummary(
            total_claims=total,
            verified_count=verified,
            warning_count=warning,
            error_count=error,
            faithfulness_rate=round(faithfulness, 4),
            citation_coverage=round(cited / total, 4),
            numeric_accuracy=round(numeric_acc, 4),
            flagged_error_codes=err_counts,
        )
