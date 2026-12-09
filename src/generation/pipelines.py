"""End-to-end Baseline RAG and Proposed Traceable LLM-RAG pipelines."""

from __future__ import annotations

import re
import time

from src.config import Settings, get_settings
from src.generation.llm_client import UnifiedLLMClient
from src.retrieval.index_store import CorpusIndex
from src.retrieval.retriever import BaselineRetriever, ProposedHybridRetriever
from src.schemas import (
    EvidenceSnippet,
    InputValidationReport,
    ReportResult,
    ReportSection,
    RetrievedChunk,
)
from src.verification.verifier import VerificationWorkflow


SECTION_SPLIT_RE = re.compile(r"(?m)^##\s+(.+)$")


def parse_sections(report_markdown: str) -> list[ReportSection]:
    """Parse ## sections from generated Markdown report."""
    matches = list(SECTION_SPLIT_RE.finditer(report_markdown))
    if not matches:
        return [ReportSection(title="Báo cáo kỹ thuật", content=report_markdown.strip())]

    sections: list[ReportSection] = []
    for i, m in enumerate(matches):
        title = m.group(1).strip()
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(report_markdown)
        content = report_markdown[start:end].strip()
        sections.append(ReportSection(title=title, content=content))
    return sections


def validate_inputs(query: str, retrieved: list[RetrievedChunk]) -> InputValidationReport:
    """Inspect query quality and retrieved chunk health for Input Noise (I1, I2)."""
    warnings: list[str] = []
    error_codes: list[str] = []

    if len(query.strip()) < 10:
        warnings.append("Truy vấn ngắn có thể làm giảm độ phủ của bộ truy xuất.")

    if not retrieved:
        return InputValidationReport(
            status="WARNING",
            warnings=["Không truy xuất được đoạn tài liệu nào khớp yêu cầu."],
            avg_retrieval_score=0.0,
            chunk_count=0,
            error_codes=["R1_Missing_Evidence_Chunk"],
        )

    avg_dense = sum(rc.dense_score for rc in retrieved[:3]) / min(len(retrieved), 3)
    if avg_dense < 0.14:
        warnings.append(
            f"Điểm tương đồng truy xuất trung bình thấp ({avg_dense:.2f}), nguồn tham chiếu có thể bị nhiễu hoặc thiếu dữ liệu miền."
        )
        error_codes.append("I1_Ambiguous_Or_Conflicting_Source")

    # Check if any retrieved table chunk looks corrupted (inconsistent column counts)
    for rc in retrieved:
        if rc.chunk.has_table:
            tbl_lines = [ln.strip() for ln in rc.chunk.text.splitlines() if ln.strip().startswith("|")]
            col_counts = {ln.count("|") for ln in tbl_lines if ln.count("|") >= 2}
            if len(col_counts) > 1:
                warnings.append(f"Bảng trong đoạn [{rc.chunk.chunk_id}] có số cột không đồng nhất.")
                if "I2_Table_Parse_Degradation" not in error_codes:
                    error_codes.append("I2_Table_Parse_Degradation")

    return InputValidationReport(
        status="WARNING" if warnings else "OK",
        warnings=warnings,
        avg_retrieval_score=round(avg_dense, 4),
        chunk_count=len(retrieved),
        error_codes=error_codes,
    )


def build_evidence_map(
    index: CorpusIndex,
    retrieved_lists: list[list[RetrievedChunk]],
    claim_lists: list[list],
) -> dict[str, EvidenceSnippet]:
    """Assemble lookup dictionary chunk_id -> EvidenceSnippet for UI split-view."""
    ev_map: dict[str, EvidenceSnippet] = {}
    for rlist in retrieved_lists:
        for rc in rlist:
            c = rc.chunk
            ev_map[c.chunk_id] = EvidenceSnippet(
                chunk_id=c.chunk_id,
                doc_id=c.doc_id,
                doc_title=c.doc_title,
                section_title=c.section_title,
                text=c.text,
                has_table=c.has_table,
            )
    for clist in claim_lists:
        for cl in clist:
            for cid in list(cl.cited_ids) + ([cl.suggested_chunk_id] if cl.suggested_chunk_id else []):
                if cid and cid not in ev_map:
                    c = index.get_chunk(cid)
                    if c is not None:
                        ev_map[c.chunk_id] = EvidenceSnippet(
                            chunk_id=c.chunk_id,
                            doc_id=c.doc_id,
                            doc_title=c.doc_title,
                            section_title=c.section_title,
                            text=c.text,
                            has_table=c.has_table,
                        )
    return ev_map


class BaselineRAGPipeline:
    """Standard RAG baseline: dense Top-4 retrieval, plain synthesis, no user-facing provenance."""

    def __init__(
        self,
        index: CorpusIndex,
        llm_client: UnifiedLLMClient,
        verifier: VerificationWorkflow,
        settings: Settings | None = None,
    ) -> None:
        self.index = index
        self.llm_client = llm_client
        self.verifier = verifier
        self.settings = settings or get_settings()
        self.retriever = BaselineRetriever(index=index, top_k=self.settings.baseline_top_k)

    def run(self, query: str, top_k: int | None = None) -> ReportResult:
        t0 = time.perf_counter()
        retrieved = self.retriever.retrieve(query, top_k=top_k)
        input_val = validate_inputs(query, retrieved)
        report_md, llm_mode = self.llm_client.generate_report("baseline", query, retrieved)
        sections = parse_sections(report_md)

        # Internal shadow audit to objectively compute Faithfulness & Error Taxonomy on Baseline
        claims, summary = self.verifier.verify_report(
            report_md, retrieved_chunks=retrieved, allow_uncited_shadow_check=True
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return ReportResult(
            pipeline_name="baseline",
            llm_mode=llm_mode,
            embedding_backend=self.index.embedding_engine.active_backend,
            nli_backend=self.verifier.nli_checker.active_backend,
            query=query,
            report_markdown=report_md,
            sections=sections,
            retrieved_chunks=retrieved,
            claims=claims,
            verification_summary=summary,
            input_validation=input_val,
            latency_ms=latency_ms,
        )


class ProposedTraceableRAGPipeline:
    """Proposed LLM-RAG: Hybrid RRF retrieval, [DOCxx_Cyy] provenance, and 4-layer Verification."""

    def __init__(
        self,
        index: CorpusIndex,
        llm_client: UnifiedLLMClient,
        verifier: VerificationWorkflow,
        settings: Settings | None = None,
    ) -> None:
        self.index = index
        self.llm_client = llm_client
        self.verifier = verifier
        self.settings = settings or get_settings()
        self.retriever = ProposedHybridRetriever(
            index=index, top_k=self.settings.proposed_top_k, rrf_k=self.settings.rrf_k
        )

    def run(self, query: str, top_k: int | None = None) -> ReportResult:
        t0 = time.perf_counter()
        retrieved = self.retriever.retrieve(query, top_k=top_k)
        input_val = validate_inputs(query, retrieved)
        report_md, llm_mode = self.llm_client.generate_report("proposed", query, retrieved)
        sections = parse_sections(report_md)

        claims, summary = self.verifier.verify_report(
            report_md, retrieved_chunks=retrieved, allow_uncited_shadow_check=True
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        return ReportResult(
            pipeline_name="proposed",
            llm_mode=llm_mode,
            embedding_backend=self.index.embedding_engine.active_backend,
            nli_backend=self.verifier.nli_checker.active_backend,
            query=query,
            report_markdown=report_md,
            sections=sections,
            retrieved_chunks=retrieved,
            claims=claims,
            verification_summary=summary,
            input_validation=input_val,
            latency_ms=latency_ms,
        )
