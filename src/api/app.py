"""FastAPI backend serving Workbench, Live Verification, A/B Survey, Corpus Manager, and Dashboard."""

from __future__ import annotations

import csv
import json
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from scripts.analyze_survey import analyze_responses
from scripts.run_experiments import run_benchmark_experiment
from src.config import Settings, get_settings
from src.evaluation.metrics import evaluate_report
from src.generation.llm_client import UnifiedLLMClient
from src.generation.pipelines import (
    BaselineRAGPipeline,
    ProposedTraceableRAGPipeline,
    build_evidence_map,
)
from src.ingestion.loader import extract_text_from_upload
from src.retrieval.embeddings import EmbeddingEngine
from src.retrieval.index_store import CorpusIndex
from src.schemas import (
    CompareRequest,
    CompareResponse,
    EvalTask,
    EvidenceSnippet,
    RawDocument,
    RetrievedChunk,
    SurveySubmission,
    VerifyRequest,
    VerifyResponse,
)
from src.api.security import (
    RateLimiter,
    derive_swap,
    deterministic_token,
    get_client_ip,
    hash_ip,
    neutralize_injection,
    new_session_token,
)
from src.verification.nli_checker import NLIChecker
from src.verification.verifier import VerificationWorkflow


# Magic-byte signatures for server-side upload validation (pentest M-04).
_UPLOAD_MAGIC = {
    b"%PDF": ".pdf",
    b"PK\x03\x04": ".docx",  # OOXML / zip container
}
_TEXT_SUFFIXES = {".md", ".txt"}

# Security response headers applied to every response (pentest M-02).
_SECURITY_HEADERS = {
    "Content-Security-Policy": (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'self'"
    ),
    "X-Frame-Options": "SAMEORIGIN",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
    "Strict-Transport-Security": "max-age=63072000; includeSubDomains; preload",
}


def _rate_bucket(method: str, path: str) -> str:
    if method == "POST":
        if path.endswith("/api/generate/compare"):
            return "compare"
        if path.endswith("/api/verify"):
            return "verify"
        if path.endswith("/api/experiments/run"):
            return "experiment"
        if path.endswith("/api/corpus/upload"):
            return "upload"
        if path.endswith("/api/survey/submit"):
            return "survey"
    return "default"


class AppState:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.emb_engine = EmbeddingEngine(
            backend=settings.embedding_backend,
            model_name=settings.embedding_model,
            allow_download=settings.allow_model_download,
            gemini_api_key=settings.gemini_api_key,
            gemini_embedding_model=settings.gemini_embedding_model,
            gemini_embedding_dim=settings.gemini_embedding_dim,
        )
        self.index = CorpusIndex(settings=settings, embedding_engine=self.emb_engine)
        self.index.load_or_build()

        self.nli_checker = NLIChecker(
            backend=settings.nli_backend,
            model_name=settings.nli_model,
            allow_download=settings.allow_model_download,
        )
        self.verifier = VerificationWorkflow(
            index=self.index, settings=settings, nli_checker=self.nli_checker
        )
        self.llm_client = UnifiedLLMClient(settings=settings)
        self.baseline_pipe = BaselineRAGPipeline(
            index=self.index, llm_client=self.llm_client, verifier=self.verifier, settings=settings
        )
        self.proposed_pipe = ProposedTraceableRAGPipeline(
            index=self.index, llm_client=self.llm_client, verifier=self.verifier, settings=settings
        )

    def reload_index(self) -> None:
        self.index.build_from_corpus(save=True)


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    cfg.ensure_directories()

    state_holder: dict[str, AppState] = {}

    def get_state() -> AppState:
        if "app" not in state_holder:
            state_holder["app"] = AppState(cfg)
        return state_holder["app"]

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        get_state()
        yield

    # Disable interactive API docs & schema on production (pentest M-07).
    docs_enabled = cfg.expose_api_docs and not cfg.is_prod
    app = FastAPI(
        title="AI-Assisted Technical Reporting: Quality, Accuracy & Traceability",
        version="1.0.0",
        lifespan=lifespan,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    # CORS allow-list (pentest L-07). "*" stays the dev default; set explicit
    # origins via CORS_ALLOW_ORIGINS in production.
    cors_origins = [o.strip() for o in str(cfg.cors_allow_origins).split(",") if o.strip()]
    if cors_origins == ["*"]:
        app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    else:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_methods=["GET", "POST", "OPTIONS"],
            allow_headers=["*"],
        )

    rate_limiter = RateLimiter()
    rate_limits = cfg.parse_rate_limits()

    @app.middleware("http")
    async def security_and_rate_limit(request: Request, call_next):
        path = request.url.path
        # Per-IP rate limiting on costed API endpoints (pentest H-01).
        if not cfg.disable_rate_limit and path.startswith("/api/"):
            bucket = _rate_bucket(request.method, path)
            if bucket != "default" or request.method == "POST":
                max_req, window = rate_limits.get(bucket, rate_limits["default"])
                ip = get_client_ip(request)
                allowed, retry_after = rate_limiter.check(f"{bucket}:{ip}", max_req, window)
                if not allowed:
                    resp = JSONResponse(
                        {"detail": "Quá nhiều yêu cầu. Vui lòng thử lại sau."},
                        status_code=429,
                    )
                    resp.headers["Retry-After"] = str(retry_after)
                    _finalize(resp, path)
                    return resp
        response = await call_next(request)
        _finalize(response, path)
        return response

    def _finalize(response, path: str) -> None:
        for key, value in _SECURITY_HEADERS.items():
            response.headers.setdefault(key, value)
        # Never cache dynamic JSON API responses (pentest M-08).
        if path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"

    if cfg.frontend_dir.exists():
        app.mount("/static", StaticFiles(directory=str(cfg.frontend_dir)), name="static")
    # Charts: prefer freshly generated images in the writable runtime dir
    # (/tmp on Vercel, written by /api/experiments/run and /api/survey/stats),
    # falling back to the bundled outputs/charts. Locally both are the same dir.
    chart_dirs = list(dict.fromkeys([cfg.runtime_charts_dir, cfg.charts_dir]))

    @app.get("/charts/{name}")
    def serve_chart(name: str):
        if not re.fullmatch(r"[A-Za-z0-9_\-]{1,100}\.png", name):
            raise HTTPException(status_code=404, detail="Chart not found")
        for chart_dir in chart_dirs:
            path = chart_dir / name
            if path.is_file():
                return FileResponse(str(path), media_type="image/png", headers={"Cache-Control": "no-cache"})
        raise HTTPException(status_code=404, detail="Chart not found")

    @app.get("/")
    def serve_index():
        idx_file = cfg.frontend_dir / "index.html"
        if not idx_file.exists():
            raise HTTPException(status_code=404, detail="Frontend index.html not found")
        return FileResponse(str(idx_file))

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        st = get_state()
        survey_file = cfg.survey_output_dir / "survey_responses.json"
        survey_count = len(json.loads(survey_file.read_text(encoding="utf-8"))) if survey_file.exists() else 0
        return {
            "status": "ok",
            "llm_provider": st.llm_client.active_provider,
            "embedding_backend": st.index.embedding_engine.active_backend,
            "nli_backend": st.verifier.nli_checker.active_backend,
            "doc_count": len(st.index.documents),
            "chunk_count": len(st.index.chunks),
            "survey_count": survey_count,
        }

    def _safe_doc_dump(doc) -> dict[str, Any]:
        """Serialize a document, stripping absolute server paths (pentest M-06)."""
        data = doc.model_dump()
        sp = data.get("source_path")
        data["source_path"] = Path(sp).name if sp else ""
        return data

    @app.get("/api/corpus")
    def list_corpus() -> dict[str, Any]:
        st = get_state()
        return {
            "documents": [_safe_doc_dump(d) for d in st.index.documents],
            "total_chunks": len(st.index.chunks),
        }

    @app.get("/api/corpus/{doc_id}")
    def get_document(doc_id: str) -> dict[str, Any]:
        st = get_state()
        did = doc_id.upper()
        doc_meta = next((d for d in st.index.documents if d.doc_id == did), None)
        if doc_meta is None:
            raise HTTPException(status_code=404, detail=f"Document {did} not found")
        chunks = [c.model_dump() for c in st.index.chunks if c.doc_id == did]
        return {"document": _safe_doc_dump(doc_meta), "chunks": chunks}

    @app.get("/api/chunks/{chunk_id}")
    def get_chunk(chunk_id: str) -> dict[str, Any]:
        st = get_state()
        ch = st.index.get_chunk(chunk_id.upper())
        if ch is None:
            raise HTTPException(status_code=404, detail=f"Chunk {chunk_id} not found")
        return ch.model_dump()

    @app.post("/api/corpus/upload")
    async def upload_corpus_file(file: UploadFile = File(...)) -> dict[str, Any]:
        # Disable mutable corpus ingestion in production so the benchmark corpus
        # used by Tabs 2/3/4 stays fixed and reproducible (pentest M-05).
        if cfg.is_prod or not cfg.allow_corpus_upload:
            raise HTTPException(
                status_code=403,
                detail="Chức năng nạp tài liệu vào kho đã tắt trên môi trường này.",
            )
        st = get_state()
        raw_name = Path(file.filename or "uploaded_doc.md").name
        suffix = Path(raw_name).suffix.lower()
        if suffix not in {".md", ".txt", ".pdf"}:
            raise HTTPException(status_code=400, detail="Chỉ hỗ trợ tệp .md, .txt hoặc .pdf")

        content = await file.read()
        # Size limit (pentest M-04).
        if len(content) > cfg.max_upload_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Tệp vượt quá giới hạn {cfg.max_upload_bytes // (1024 * 1024)} MB.",
            )
        if not content:
            raise HTTPException(status_code=400, detail="Tệp tải lên rỗng.")
        # Server-side content validation via magic bytes, not the client suffix.
        if suffix == ".pdf" and not content.startswith(b"%PDF"):
            raise HTTPException(status_code=415, detail="Nội dung tệp không phải PDF hợp lệ.")
        if suffix in _TEXT_SUFFIXES:
            try:
                content.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise HTTPException(status_code=415, detail="Tệp văn bản phải mã hóa UTF-8.")

        safe_stem = re.sub(r"[^A-Za-z0-9_\-]", "_", Path(raw_name).stem).strip("_") or "uploaded"
        existing_nums = []
        for d in st.index.documents:
            m = re.match(r"DOC(\d+)", d.doc_id)
            if m:
                existing_nums.append(int(m.group(1)))
        next_num = (max(existing_nums) + 1) if existing_nums else 1
        if not re.match(r"^DOC\d+", safe_stem, re.IGNORECASE):
            final_name = f"DOC{next_num:02d}_{safe_stem}{suffix}"
        else:
            final_name = f"{safe_stem}{suffix}"

        upload_dir = getattr(cfg, "upload_corpus_dir", cfg.corpus_dir)
        upload_dir.mkdir(parents=True, exist_ok=True)
        dest = upload_dir / final_name
        dest.write_bytes(content)
        st.reload_index()
        return {
            "status": "uploaded_and_indexed",
            "filename": final_name,
            "doc_count": len(st.index.documents),
            "chunk_count": len(st.index.chunks),
        }

    def _build_custom_context(
        source_documents: list | None,
        source_text: str | None,
        source_title: str | None,
        state_obj: AppState,
    ) -> tuple[CorpusIndex, VerificationWorkflow]:
        raw_docs: list[RawDocument] = []
        injection_flags: list[str] = []
        if source_documents:
            for idx, doc in enumerate(source_documents, start=1):
                cleaned = doc.content.strip()
                if len(cleaned) >= 10:
                    cleaned, flags = neutralize_injection(cleaned)
                    injection_flags.extend(flags)
                    raw_docs.append(
                        RawDocument(
                            doc_id=f"USER{idx:02d}",
                            title=doc.title.strip() or f"Tài liệu người dùng {idx}",
                            category="Tài liệu người dùng",
                            content=cleaned,
                        )
                    )
        elif source_text and source_text.strip():
            cleaned, flags = neutralize_injection(source_text.strip())
            injection_flags.extend(flags)
            raw_docs.append(
                RawDocument(
                    doc_id="USER01",
                    title=(source_title or "").strip() or "Tài liệu người dùng nhập",
                    category="Tài liệu người dùng",
                    content=cleaned,
                )
            )
        if injection_flags:
            # Logged for audit; surfaced to the UI is optional. Keeping this
            # visible helps reviewers know the document attempted an override.
            try:
                log_path = cfg.logs_dir / "injection_flags.jsonl"
                with log_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(
                        {"timestamp": datetime.now(timezone.utc).isoformat(), "flags": injection_flags[:20]},
                        ensure_ascii=False,
                    ) + "\n")
            except OSError:
                pass

        total_chars = sum(len(d.content) for d in raw_docs)
        if not raw_docs or total_chars < 20:
            raise HTTPException(
                status_code=400,
                detail="Vui lòng tải lên hoặc dán nội dung tài liệu tối thiểu 20 ký tự để tách đoạn và kiểm chứng.",
            )

        custom_index = CorpusIndex.from_raw_documents(raw_docs, settings=cfg)
        custom_verifier = VerificationWorkflow(
            index=custom_index,
            settings=cfg,
            nli_checker=state_obj.nli_checker,
        )
        return custom_index, custom_verifier

    @app.post("/api/extract-text")
    async def extract_uploaded_text(file: UploadFile = File(...)) -> dict[str, Any]:
        raw_name = Path(file.filename or "uploaded_doc.txt").name
        content = await file.read()
        if len(content) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Dung lượng tệp vượt quá giới hạn 5 MB.")
        try:
            title, text = extract_text_from_upload(raw_name, content)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        return {
            "filename": raw_name,
            "title": title,
            "text": text,
            "char_count": len(text),
        }

    @app.get("/api/tasks")
    def list_eval_tasks() -> list[dict]:
        tasks_file = cfg.benchmark_dir / "eval_tasks.json"
        if not tasks_file.exists():
            return []
        return json.loads(tasks_file.read_text(encoding="utf-8"))

    @app.post("/api/generate/compare", response_model=CompareResponse)
    def generate_compare(req: CompareRequest) -> CompareResponse:
        st = get_state()
        use_custom = bool(
            (req.source_documents and len(req.source_documents) > 0)
            or (req.source_text and req.source_text.strip())
        )

        if use_custom:
            custom_index, custom_verifier = _build_custom_context(
                req.source_documents, req.source_text, req.source_title, st
            )
            matched_task = None
            target_index = custom_index
            top_k_b = req.top_k_baseline or min(len(custom_index.chunks), max(cfg.baseline_top_k, 5))
            top_k_p = req.top_k_proposed or min(len(custom_index.chunks), max(cfg.proposed_top_k, 10))
            b_pipe = BaselineRAGPipeline(
                index=custom_index, llm_client=st.llm_client, verifier=custom_verifier, settings=cfg
            )
            p_pipe = ProposedTraceableRAGPipeline(
                index=custom_index, llm_client=st.llm_client, verifier=custom_verifier, settings=cfg
            )
        else:
            matched_task = None
            tasks_file = cfg.benchmark_dir / "eval_tasks.json"
            if tasks_file.exists():
                raw_tasks = json.loads(tasks_file.read_text(encoding="utf-8"))
                for rt in raw_tasks:
                    if (req.task_id and rt["task_id"] == req.task_id) or rt["query"].strip() == req.query.strip():
                        matched_task = EvalTask(**rt)
                        break
            target_index = st.index
            top_k_b = req.top_k_baseline
            top_k_p = req.top_k_proposed
            b_pipe = st.baseline_pipe
            p_pipe = st.proposed_pipe

        with ThreadPoolExecutor(max_workers=2) as pool:
            b_fut = pool.submit(b_pipe.run, req.query, top_k_b)
            p_fut = pool.submit(p_pipe.run, req.query, top_k_p)
            b_res = b_fut.result()
            p_res = p_fut.result()

        b_res.metrics = evaluate_report(b_res, matched_task)
        p_res.metrics = evaluate_report(p_res, matched_task)

        ev_map = build_evidence_map(
            target_index,
            [b_res.retrieved_chunks, p_res.retrieved_chunks],
            [b_res.claims, p_res.claims],
        )
        if use_custom:
            for ch in target_index.chunks[:20]:
                if ch.chunk_id not in ev_map:
                    ev_map[ch.chunk_id] = EvidenceSnippet(
                        chunk_id=ch.chunk_id,
                        doc_id=ch.doc_id,
                        doc_title=ch.doc_title,
                        section_title=ch.section_title,
                        text=ch.text,
                        has_table=ch.has_table,
                    )

        # Log interactive run
        log_line = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "query": req.query,
            "source_mode": "custom" if use_custom else "corpus",
            "baseline_overall": b_res.metrics.overall_score,
            "proposed_overall": p_res.metrics.overall_score,
            "proposed_faithfulness": p_res.verification_summary.faithfulness_rate,
            "llm_mode": p_res.llm_mode,
        }
        log_path = cfg.logs_dir / "ui_compare_log.jsonl"
        try:
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(log_line, ensure_ascii=False) + "\n")
        except OSError:
            pass

        return CompareResponse(query=req.query, baseline=b_res, proposed=p_res, evidence_map=ev_map)

    @app.post("/api/verify", response_model=VerifyResponse)
    def verify_custom_text(req: VerifyRequest) -> VerifyResponse:
        st = get_state()
        use_custom = bool(
            (req.source_documents and len(req.source_documents) > 0)
            or (req.source_text and req.source_text.strip())
        )
        if use_custom:
            target_index, target_verifier = _build_custom_context(
                req.source_documents, req.source_text, req.source_title, st
            )
        else:
            target_index, target_verifier = st.index, st.verifier

        cand_rc: list[RetrievedChunk] = []
        if req.candidate_chunk_ids:
            for rank, cid in enumerate(req.candidate_chunk_ids, start=1):
                ch = target_index.get_chunk(cid.upper())
                if ch is not None:
                    cand_rc.append(RetrievedChunk(chunk=ch, score=1.0, rank=rank))

        if not cand_rc:
            if use_custom:
                cand_rc = [
                    RetrievedChunk(chunk=ch, score=1.0, rank=idx + 1)
                    for idx, ch in enumerate(target_index.chunks[:12])
                ]
            else:
                cand_rc = st.proposed_pipe.retriever.retrieve(req.report_text, top_k=6)

        claims, summary = target_verifier.verify_report(
            req.report_text, retrieved_chunks=cand_rc, allow_uncited_shadow_check=True
        )
        ev_map = build_evidence_map(target_index, [cand_rc], [claims])
        return VerifyResponse(claims=claims, verification_summary=summary, evidence_map=ev_map)

    @app.get("/api/survey/scenarios")
    def get_survey_scenarios(randomize: bool = True) -> list[dict]:
        st = get_state()
        scn_file = cfg.survey_dir / "ab_scenarios.json"
        if not scn_file.exists():
            return []
        scenarios = json.loads(scn_file.read_text(encoding="utf-8"))
        out = []

        for scn in scenarios:
            sid = scn["scenario_id"]
            # Server decides the A/B order and keeps it secret. The client only
            # ever receives an opaque `session_id`; the mapping is recomputed
            # server-side on submit via the blind secret (pentest H-03).
            if randomize:
                session_id = new_session_token()
                swap = derive_swap(session_id, sid, cfg.effective_blind_secret)
            else:
                # Deterministic order for tests/debug: A = baseline.
                session_id = deterministic_token(sid, swap=False)
                swap = False
            shown_as_a = "proposed" if swap else "baseline"
            shown_as_b = "baseline" if swap else "proposed"

            def _prep_claims(raw_list: list[dict], system_kind: str) -> list[dict]:
                items = []
                for c in raw_list:
                    entry: dict[str, Any] = {
                        "claim_id": c["claim_id"],
                        "text": c["text"],
                        "cited_chunk_id": c.get("cited_chunk_id"),
                    }
                    # The proposed system's automated alerts are the measured
                    # treatment. They are shown only for the proposed arm by
                    # design; set survey_reveal_verification_hints=False for a
                    # stricter blind (pentest H-03, discussed in README).
                    if system_kind == "proposed" and cfg.survey_reveal_verification_hints:
                        verified, _ = st.verifier.verify_report(c["text"], allow_uncited_shadow_check=True)
                        if verified:
                            v0 = verified[0]
                            entry["verification"] = {
                                "status": v0.status,
                                "reason": v0.reason,
                                "nli_label": v0.nli_label,
                                "similarity_score": v0.similarity_score,
                                "error_codes": v0.error_codes,
                                "suggested_chunk_id": v0.suggested_chunk_id,
                            }
                    items.append(entry)
                return items

            a_raw = scn["proposed_claims"] if shown_as_a == "proposed" else scn["baseline_claims"]
            b_raw = scn["proposed_claims"] if shown_as_b == "proposed" else scn["baseline_claims"]

            out.append(
                {
                    "scenario_id": sid,
                    "title": scn["title"],
                    "query": scn["query"],
                    "doc_ids": scn["doc_ids"],
                    "reference_chunks": scn["reference_chunks"],
                    "session_id": session_id,
                    "version_a_claims": _prep_claims(a_raw, shown_as_a),
                    "version_b_claims": _prep_claims(b_raw, shown_as_b),
                }
            )
        return out

    @app.post("/api/survey/submit")
    def submit_survey(sub: SurveySubmission, request: Request) -> dict[str, Any]:
        scn_file = cfg.survey_dir / "ab_scenarios.json"
        if not scn_file.exists():
            raise HTTPException(status_code=500, detail="Survey scenarios file missing")
        scenarios = {s["scenario_id"]: s for s in json.loads(scn_file.read_text(encoding="utf-8"))}
        scn = scenarios.get(sub.scenario_id)
        if scn is None:
            raise HTTPException(status_code=404, detail=f"Scenario {sub.scenario_id} not found")

        # Recover the hidden A/B assignment from the server-issued session token.
        # The client's claim about the order (if any) is ignored (pentest H-03).
        swap = derive_swap(sub.session_id, sub.scenario_id, cfg.effective_blind_secret)
        shown_as_a = "proposed" if swap else "baseline"
        shown_as_b = "baseline" if swap else "proposed"

        resp_json = cfg.survey_output_dir / "survey_responses.json"
        existing = json.loads(resp_json.read_text(encoding="utf-8")) if resp_json.exists() else []

        # Deduplicate one response per (participant, scenario) (pentest H-02).
        for r in existing:
            if r.get("participant_id") == sub.participant_id and r.get("scenario_id") == sub.scenario_id:
                raise HTTPException(
                    status_code=409,
                    detail="Người tham gia này đã gửi phản hồi cho kịch bản này.",
                )

        # Flag implausibly fast reviews as low quality (pentest H-02).
        min_mttv = cfg.survey_min_mttv_seconds
        low_quality = bool(min_mttv > 0 and (sub.mttv_a_seconds < min_mttv or sub.mttv_b_seconds < min_mttv))

        def _grade(user_ratings, true_claims: list[dict]) -> tuple[float, list[dict]]:
            key_map = {c["claim_id"]: c for c in true_claims}
            correct = 0
            details = []
            for ur in user_ratings:
                tc = key_map.get(ur.claim_id)
                if not tc:
                    continue
                is_ok = ur.user_label == tc["answer_key"]
                if is_ok:
                    correct += 1
                details.append(
                    {
                        "claim_id": ur.claim_id,
                        "user_label": ur.user_label,
                        "answer_key": tc["answer_key"],
                        "is_correct": is_ok,
                        "explanation": tc["explanation"],
                    }
                )
            acc = correct / max(len(true_claims), 1)
            return round(acc, 4), details

        a_truth = scn["proposed_claims"] if shown_as_a == "proposed" else scn["baseline_claims"]
        b_truth = scn["proposed_claims"] if shown_as_b == "proposed" else scn["baseline_claims"]
        acc_a, details_a = _grade(sub.claims_a, a_truth)
        acc_b, details_b = _grade(sub.claims_b, b_truth)

        if shown_as_a == "baseline":
            b_mttv, p_mttv = sub.mttv_a_seconds, sub.mttv_b_seconds
            b_acc, p_acc = acc_a, acc_b
            b_rub, p_rub = sub.rubric_a.model_dump(), sub.rubric_b.model_dump()
        else:
            b_mttv, p_mttv = sub.mttv_b_seconds, sub.mttv_a_seconds
            b_acc, p_acc = acc_b, acc_a
            b_rub, p_rub = sub.rubric_b.model_dump(), sub.rubric_a.model_dump()

        if sub.preferred_version == "Equal":
            pref_sys = "equal"
        elif sub.preferred_version == "A":
            pref_sys = shown_as_a
        else:
            pref_sys = shown_as_b

        record = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "participant_id": sub.participant_id,
            "role_group": sub.role_group,
            "scenario_id": sub.scenario_id,
            "shown_as_a": shown_as_a,
            "shown_as_b": shown_as_b,
            "baseline_mttv_seconds": b_mttv,
            "proposed_mttv_seconds": p_mttv,
            "baseline_claim_accuracy": b_acc,
            "proposed_claim_accuracy": p_acc,
            "baseline_rubric": b_rub,
            "proposed_rubric": p_rub,
            "verification_workflow_helpfulness": sub.verification_workflow_helpfulness,
            "cognitive_load_reduction": sub.cognitive_load_reduction,
            "trust_in_system": sub.trust_in_system,
            "preferred_system": pref_sys,
            "open_feedback": sub.open_feedback,
            # Audit / quality-control fields (pentest H-02, M-05).
            "low_quality": low_quality,
            "ip_hash": hash_ip(get_client_ip(request), cfg.ip_hash_salt),
            "user_agent": (request.headers.get("user-agent") or "")[:300],
        }

        existing.append(record)
        resp_json.write_text(json.dumps(existing, ensure_ascii=False, indent=2), encoding="utf-8")

        flat = []
        for r in existing:
            flat.append(
                {
                    "timestamp": r["timestamp"],
                    "participant_id": r["participant_id"],
                    "role_group": r["role_group"],
                    "scenario_id": r["scenario_id"],
                    "baseline_mttv_seconds": r["baseline_mttv_seconds"],
                    "proposed_mttv_seconds": r["proposed_mttv_seconds"],
                    "baseline_claim_accuracy": r["baseline_claim_accuracy"],
                    "proposed_claim_accuracy": r["proposed_claim_accuracy"],
                    "baseline_quality": r["baseline_rubric"]["quality"],
                    "baseline_accuracy": r["baseline_rubric"]["accuracy"],
                    "baseline_traceability": r["baseline_rubric"]["traceability"],
                    "proposed_quality": r["proposed_rubric"]["quality"],
                    "proposed_accuracy": r["proposed_rubric"]["accuracy"],
                    "proposed_traceability": r["proposed_rubric"]["traceability"],
                    "verification_workflow_helpfulness": r["verification_workflow_helpfulness"],
                    "cognitive_load_reduction": r["cognitive_load_reduction"],
                    "trust_in_system": r["trust_in_system"],
                    "preferred_system": r["preferred_system"],
                    "low_quality": r.get("low_quality", False),
                    "open_feedback": r["open_feedback"],
                }
            )
        csv_path = cfg.survey_output_dir / "survey_responses.csv"
        if flat:
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.DictWriter(fh, fieldnames=list(flat[0].keys()))
                writer.writeheader()
                writer.writerows(flat)

        return {
            "status": "saved",
            "total_submissions": len(existing),
            "unblinded": {
                "version_a_was": shown_as_a,
                "version_b_was": shown_as_b,
                "accuracy_a": acc_a,
                "accuracy_b": acc_b,
                "details_a": details_a,
                "details_b": details_b,
            },
            "record": record,
        }

    @app.get("/api/survey/stats")
    def get_survey_stats() -> dict[str, Any]:
        resp_json = cfg.survey_output_dir / "survey_responses.json"
        if not resp_json.exists():
            return {"n_respondents": 0}
        rows = json.loads(resp_json.read_text(encoding="utf-8"))
        # Exclude low-quality (implausibly fast) submissions from analysis
        # while keeping them in the raw log for auditing (pentest H-02).
        clean_rows = [r for r in rows if not r.get("low_quality", False)]
        out_charts_dir = getattr(cfg, "runtime_charts_dir", cfg.charts_dir)
        result = analyze_responses(clean_rows, out_charts_dir, is_synthetic_demo=False)
        if isinstance(result, dict):
            result["n_excluded_low_quality"] = len(rows) - len(clean_rows)
        return result

    @app.get("/api/experiments/summary")
    def get_experiment_summary() -> dict[str, Any]:
        runtime_summary = getattr(cfg, "runtime_reports_dir", cfg.reports_dir) / "summary_comparison.json"
        summary_file = runtime_summary if runtime_summary.exists() else (cfg.reports_dir / "summary_comparison.json")
        if not summary_file.exists():
            return {"available": False, "message": "Chưa chạy thực nghiệm benchmark."}
        data = json.loads(summary_file.read_text(encoding="utf-8"))
        data["available"] = True
        # Surface provenance so the dashboard can show which run the figures
        # come from and flag partial runs (pentest L-02).
        try:
            data["created_at"] = datetime.fromtimestamp(
                summary_file.stat().st_mtime, tz=timezone.utc
            ).isoformat()
        except OSError:
            pass
        return data

    @app.post("/api/experiments/run")
    def trigger_experiment_run(limit: int | None = None) -> dict[str, Any]:
        # Guard against accidental quota burn: cap the number of tasks a single
        # public call may launch (pentest H-01 / L-02). The full run is meant to
        # be executed from the CLI (scripts/run_experiments.py).
        if limit is not None and limit > 0:
            limit = min(limit, 10)
        # Serverless functions are killed at vercel.json maxDuration (60 s).
        # Run pipelines concurrently and stop waiting after 40 s, keeping
        # finished tasks, so the request returns well before that limit.
        try:
            res = run_benchmark_experiment(limit=limit, max_workers=6, time_budget_s=40.0)
        except TimeoutError as exc:
            raise HTTPException(status_code=504, detail=str(exc)) from exc
        res["available"] = True
        return res

    @app.get("/robots.txt", response_class=PlainTextResponse)
    def robots() -> str:
        # Discourage indexing of the demo app (pentest L-06).
        return "User-agent: *\nDisallow: /\n"

    return app


app = create_app()
