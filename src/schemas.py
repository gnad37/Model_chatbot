"""Pydantic v2 data schemas shared across ingestion, retrieval, verification, and API."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


class NumericMention(BaseModel):
    """Normalized numeric token extracted from technical text or tables."""

    raw_text: str
    value: float
    unit: str = ""
    canonical_unit: str = ""
    canonical_value: float
    is_percentage: bool = False
    context_tokens: list[str] = Field(default_factory=list)


class DocumentMeta(BaseModel):
    """Metadata header of a reference technical document."""

    doc_id: str
    title: str
    category: str = "Technical Report"
    version: str = "1.0"
    date: str = ""
    source_path: str = ""
    chunk_count: int = 0


class RawDocument(BaseModel):
    """Loaded document before chunking."""

    doc_id: str
    title: str
    category: str = "Technical Report"
    version: str = "1.0"
    date: str = ""
    source_path: str = ""
    content: str


class ChunkRecord(BaseModel):
    """Section- and table-aware document chunk with deterministic ID."""

    chunk_id: str
    doc_id: str
    doc_title: str
    category: str = "Technical Report"
    section_title: str = ""
    chunk_index: int
    text: str
    has_table: bool = False
    char_count: int = 0
    extracted_numbers: list[NumericMention] = Field(default_factory=list)


class RetrievedChunk(BaseModel):
    """Chunk returned by a retriever with relevance scores."""

    chunk: ChunkRecord
    score: float
    bm25_score: float = 0.0
    dense_score: float = 0.0
    rank: int = 1


class NumericIssue(BaseModel):
    """Detected numeric or unit discrepancy between a claim and its cited source."""

    issue_type: Literal["VALUE_MISMATCH", "UNIT_MISMATCH", "UNSUPPORTED_NUMBER"]
    claim_number: str
    expected_number: str = ""
    detail: str


class EvidenceSnippet(BaseModel):
    """Excerpt of a referenced chunk shown to reviewers."""

    chunk_id: str
    doc_id: str
    doc_title: str
    section_title: str
    text: str
    has_table: bool = False


class ClaimVerification(BaseModel):
    """Verification outcome for a single atomic claim or report bullet."""

    claim_id: str
    text: str
    section: str = ""
    cited_ids: list[str] = Field(default_factory=list)
    status: Literal["VERIFIED", "WARNING", "ERROR"] = "WARNING"
    citation_valid: bool = False
    numeric_status: Literal["MATCH", "NO_NUMBERS", "UNSUPPORTED", "MISMATCH", "UNIT_MISMATCH"] = "NO_NUMBERS"
    numeric_issues: list[NumericIssue] = Field(default_factory=list)
    similarity_score: float = 0.0
    nli_label: Literal["entailment", "neutral", "contradiction"] = "neutral"
    nli_scores: dict[str, float] = Field(default_factory=dict)
    error_codes: list[str] = Field(default_factory=list)
    reason: str = ""
    suggested_chunk_id: str | None = None
    evidence_snippets: list[EvidenceSnippet] = Field(default_factory=list)


class VerificationSummary(BaseModel):
    """Aggregate verification counts and rates for a generated report."""

    total_claims: int = 0
    verified_count: int = 0
    warning_count: int = 0
    error_count: int = 0
    faithfulness_rate: float = 0.0
    citation_coverage: float = 0.0
    numeric_accuracy: float = 1.0
    flagged_error_codes: dict[str, int] = Field(default_factory=dict)


class InputValidationReport(BaseModel):
    """Pre-generation quality & retrieval sufficiency validation."""

    status: Literal["OK", "WARNING"] = "OK"
    warnings: list[str] = Field(default_factory=list)
    avg_retrieval_score: float = 0.0
    chunk_count: int = 0
    error_codes: list[str] = Field(default_factory=list)


class ReportSection(BaseModel):
    """Logical section parsed from report markdown."""

    title: str
    content: str


class ReportMetrics(BaseModel):
    """Three-pillar quantitative metrics (Quality, Accuracy, Traceability)."""

    # Pillar 1: Quality
    structure_score: float = 0.0
    completeness_score: float = 0.0
    clarity_score: float = 0.0
    quality_score: float = 0.0

    # Pillar 2: Accuracy
    faithfulness: float = 0.0
    numeric_accuracy: float = 0.0
    context_recall: float = 0.0
    context_precision: float = 0.0
    accuracy_score: float = 0.0

    # Pillar 3: Traceability
    citation_coverage: float = 0.0
    citation_precision: float = 0.0
    citation_recall: float = 0.0
    broken_citation_rate: float = 0.0
    traceability_score: float = 0.0

    # Overall
    overall_score: float = 0.0


class ReportResult(BaseModel):
    """Complete output of either Baseline or Proposed pipeline."""

    pipeline_name: Literal["baseline", "proposed"]
    llm_mode: str
    embedding_backend: str = "tfidf_svd"
    nli_backend: str = "heuristic"
    query: str
    report_markdown: str
    sections: list[ReportSection] = Field(default_factory=list)
    retrieved_chunks: list[RetrievedChunk] = Field(default_factory=list)
    claims: list[ClaimVerification] = Field(default_factory=list)
    verification_summary: VerificationSummary = Field(default_factory=VerificationSummary)
    input_validation: InputValidationReport = Field(default_factory=InputValidationReport)
    metrics: ReportMetrics = Field(default_factory=ReportMetrics)
    latency_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class UserSourceDocument(BaseModel):
    """User-supplied source document processed strictly in an isolated in-memory session."""

    title: str = Field(default="Tài liệu người dùng", max_length=200)
    content: str = Field(..., min_length=10, max_length=80000)


class CompareRequest(BaseModel):
    """API request to run both Baseline and Proposed pipelines side-by-side."""

    query: str = Field(..., min_length=5, max_length=1500)
    task_id: str | None = None
    source_text: str | None = Field(default=None, max_length=80000)
    source_title: str | None = Field(default=None, max_length=200)
    source_documents: list[UserSourceDocument] | None = Field(default=None, max_length=10)
    top_k_baseline: int | None = Field(default=None, ge=1, le=12)
    top_k_proposed: int | None = Field(default=None, ge=1, le=12)


class CompareResponse(BaseModel):
    """Side-by-side comparison payload returned to UI."""

    query: str
    baseline: ReportResult
    proposed: ReportResult
    evidence_map: dict[str, EvidenceSnippet] = Field(default_factory=dict)


class VerifyRequest(BaseModel):
    """Standalone verification request for live reviewer sandbox."""

    report_text: str = Field(..., min_length=5, max_length=100_000)
    candidate_chunk_ids: list[str] = Field(default_factory=list, max_length=50)
    source_text: str | None = Field(default=None, max_length=80000)
    source_title: str | None = Field(default=None, max_length=200)
    source_documents: list[UserSourceDocument] | None = Field(default=None, max_length=10)


class VerifyResponse(BaseModel):
    """Verification response for standalone text."""

    claims: list[ClaimVerification]
    verification_summary: VerificationSummary
    evidence_map: dict[str, EvidenceSnippet] = Field(default_factory=dict)


class EvalKeyFact(BaseModel):
    """Ground-truth key fact expected in an evaluation task."""

    fact: str
    expected_numbers: list[str] = Field(default_factory=list)
    source_chunk_id: str


class EvalTask(BaseModel):
    """Benchmark reporting task with ground-truth provenance."""

    task_id: str
    query: str
    report_type: str
    expected_doc_ids: list[str]
    expected_chunk_ids: list[str]
    key_facts: list[EvalKeyFact]


class SurveyClaimRating(BaseModel):
    """Participant classification of a marked claim in A/B survey."""

    claim_id: str
    user_label: Literal["accurate", "inaccurate", "unsupported_or_misattributed"]


class SurveyRubricScores(BaseModel):
    """5-point Likert scores for the 3 core pillars (RQ1 & RQ2)."""

    quality: int = Field(..., ge=1, le=5)
    accuracy: int = Field(..., ge=1, le=5)
    traceability: int = Field(..., ge=1, le=5)


class SurveySubmission(BaseModel):
    """Submission from the Human-in-the-Loop A/B Blind Peer-Review Survey."""

    participant_id: str = Field(..., min_length=2, max_length=80)
    role_group: Literal["student_it_ai", "expert_reviewer"] = "student_it_ai"
    scenario_id: str
    # Opaque server-issued session token from GET /api/survey/scenarios. The
    # A/B assignment is derived from it server-side and is never trusted from
    # the client, preserving blinding (pentest H-03).
    session_id: str = Field(..., min_length=3, max_length=128)
    mttv_a_seconds: float = Field(..., ge=0.5, le=1800.0)
    mttv_b_seconds: float = Field(..., ge=0.5, le=1800.0)
    claims_a: list[SurveyClaimRating]
    claims_b: list[SurveyClaimRating]
    rubric_a: SurveyRubricScores
    rubric_b: SurveyRubricScores
    verification_workflow_helpfulness: int = Field(..., ge=1, le=5)
    cognitive_load_reduction: int = Field(..., ge=1, le=5)
    trust_in_system: int = Field(..., ge=1, le=5)
    preferred_version: Literal["A", "B", "Equal"] = "B"
    open_feedback: str = ""
    extra: dict[str, Any] = Field(default_factory=dict)


class SurveyBatchRequest(BaseModel):
    """Batch of exported participant survey JSON records to merge and analyze."""

    records: list[dict[str, Any]] = Field(..., min_length=1, max_length=500)
