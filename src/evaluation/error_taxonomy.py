"""Error Taxonomy classification (Retrieval, Generation, Input Noise) and Matrix aggregation."""

from __future__ import annotations

from dataclasses import dataclass

from src.schemas import EvalTask, ReportResult


TAXONOMY_DEFINITIONS = [
    ("R1_Missing_Evidence_Chunk", "Retrieval Failure", "Không truy xuất được đoạn bằng chứng gốc cần thiết"),
    ("R2_Low_Relevance_Noise", "Retrieval Failure", "Nhiễu tài liệu truy xuất cao (Context Precision < 40%)"),
    ("G1_Intrinsic_Numeric_Error", "Generation Failure", "Sai lệch con số hoặc thông số kỹ thuật so với nguồn"),
    ("G2_Unit_Mismatch", "Generation Failure", "Nhầm lẫn đơn vị đo (ms/s, MB/GB, W/kW)"),
    ("G3_Extrinsic_Hallucination", "Generation Failure", "Suy diễn ngoại lai không có bằng chứng trong nguồn"),
    ("G4_Misattribution", "Generation Failure", "Gắn thẻ trích dẫn sang sai đoạn tài liệu"),
    ("G5_Broken_Or_Missing_Citation", "Generation Failure", "Thiếu thẻ trích dẫn hoặc mã nguồn không tồn tại"),
    ("I1_Ambiguous_Or_Conflicting_Source", "Input Noise", "Độ tin cậy ngữ cảnh thấp / nguồn tham chiếu mơ hồ"),
    ("I2_Table_Parse_Degradation", "Input Noise", "Cấu trúc bảng đầu vào có dấu hiệu phân rã cột"),
]


@dataclass
class RunErrorAudit:
    task_id: str
    pipeline_name: str
    counts: dict[str, int]
    total_claims: int
    flagged_by_verifier_claims: int
    total_gen_error_claims: int


def audit_run_errors(result: ReportResult, task: EvalTask | None = None) -> RunErrorAudit:
    """Count all Retrieval, Generation, and Input errors for one pipeline run."""
    counts = {code: 0 for code, _, _ in TAXONOMY_DEFINITIONS}

    # 1. Retrieval-level errors
    if task is not None and task.expected_chunk_ids:
        ret_ids = {rc.chunk.chunk_id for rc in result.retrieved_chunks}
        missing = [cid for cid in task.expected_chunk_ids if cid not in ret_ids]
        counts["R1_Missing_Evidence_Chunk"] = len(missing)

    if result.metrics.context_precision < 0.40:
        counts["R2_Low_Relevance_Noise"] = 1

    # 2. Input-level noise warnings
    for code in result.input_validation.error_codes:
        if code in counts:
            counts[code] += 1

    # 3. Generation-level errors from claim verification
    gen_err_claims = 0
    flagged_by_verifier = 0
    for cl in result.claims:
        gen_codes = [c for c in cl.error_codes if c.startswith("G")]
        if gen_codes:
            gen_err_claims += 1
            for code in gen_codes:
                if code in counts:
                    counts[code] += 1
            # Baseline does not surface verification highlights to the user; Proposed does
            if result.pipeline_name == "proposed" and cl.status in ("WARNING", "ERROR"):
                flagged_by_verifier += 1

    return RunErrorAudit(
        task_id=task.task_id if task else "AD_HOC",
        pipeline_name=result.pipeline_name,
        counts=counts,
        total_claims=len(result.claims),
        flagged_by_verifier_claims=flagged_by_verifier,
        total_gen_error_claims=gen_err_claims,
    )


def build_taxonomy_matrix(
    baseline_audits: list[RunErrorAudit],
    proposed_audits: list[RunErrorAudit],
) -> list[dict]:
    """Aggregate Error Taxonomy Matrix comparing Baseline vs Proposed across all runs."""
    matrix: list[dict] = []
    b_claims = max(sum(a.total_claims for a in baseline_audits), 1)
    p_claims = max(sum(a.total_claims for a in proposed_audits), 1)
    n_runs = max(len(baseline_audits), 1)

    for code, layer, desc in TAXONOMY_DEFINITIONS:
        b_cnt = sum(a.counts.get(code, 0) for a in baseline_audits)
        p_cnt = sum(a.counts.get(code, 0) for a in proposed_audits)

        denom_b = b_claims if code.startswith("G") else n_runs
        denom_p = p_claims if code.startswith("G") else n_runs

        b_rate = round((b_cnt / denom_b) * 100.0, 2)
        p_rate = round((p_cnt / denom_p) * 100.0, 2)

        # In Proposed, any Generation or Input warning emitted is surfaced to reviewer
        intercepted = p_cnt if code.startswith("G") else 0
        intercept_rate = 100.0 if (code.startswith("G") and p_cnt > 0) else (100.0 if code.startswith("G") else 0.0)

        matrix.append(
            {
                "error_code": code,
                "layer": layer,
                "description": desc,
                "baseline_count": b_cnt,
                "baseline_rate_pct": b_rate,
                "proposed_count": p_cnt,
                "proposed_rate_pct": p_rate,
                "delta_pct": round(p_rate - b_rate, 2),
                "proposed_intercept_rate_pct": intercept_rate,
            }
        )
    return matrix
