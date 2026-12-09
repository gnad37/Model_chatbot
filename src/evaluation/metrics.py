"""Quantitative 3-Pillar Evaluation Metrics: Quality, Accuracy (RAGAS-style), and Traceability."""

from __future__ import annotations

import re

from src.retrieval.index_store import tokenize_technical
from src.schemas import EvalTask, ReportMetrics, ReportResult
from src.verification.numeric_checker import extract_numbers
from src.verification.verifier import extract_citation_ids


REQUIRED_SECTION_HINTS = (
    ("mục tiêu", "phạm vi", "tổng quan"),
    ("thông số", "kết quả", "số liệu", "thực nghiệm"),
    ("phân tích", "đối chiếu", "nhận xét", "đánh giá"),
    ("kết luận", "khuyến nghị", "đề xuất"),
)


def _compute_structure_score(result: ReportResult) -> float:
    section_titles = [s.title.lower() for s in result.sections]
    used_indices: set[int] = set()
    matched = 0
    for hint_group in REQUIRED_SECTION_HINTS:
        for idx, title in enumerate(section_titles):
            if idx not in used_indices and any(h in title for h in hint_group):
                used_indices.add(idx)
                matched += 1
                break
    return matched / len(REQUIRED_SECTION_HINTS)


def _compute_completeness_score(result: ReportResult, task: EvalTask | None) -> float:
    if task is None or not task.key_facts:
        # Unsupervised completeness proxy based on verified/substantive claims count
        n_claims = len(result.claims)
        return min(1.0, n_claims / 6.0) if n_claims else 0.0

    report_low = result.report_markdown.lower()
    report_nums = {round(m.canonical_value, 4) for m in extract_numbers(result.report_markdown)}
    report_toks = set(tokenize_technical(result.report_markdown))

    hits = 0.0
    for kf in task.key_facts:
        # Check expected numbers first
        exp_nums = []
        for num_str in kf.expected_numbers:
            exp_nums.extend(extract_numbers(num_str))

        if exp_nums:
            matched_nums = 0
            for em in exp_nums:
                if any(
                    abs(rn - round(em.canonical_value, 4)) / max(abs(em.canonical_value), 1.0) <= 0.02
                    for rn in report_nums
                ) or em.raw_text.lower() in report_low:
                    matched_nums += 1
            num_ratio = matched_nums / len(exp_nums)
        else:
            num_ratio = 1.0

        fact_toks = set(tokenize_technical(kf.fact))
        tok_cov = len(fact_toks & report_toks) / max(len(fact_toks), 1)
        fact_score = 0.65 * num_ratio + 0.35 * min(1.0, tok_cov / 0.55)
        hits += min(1.0, fact_score)

    return hits / len(task.key_facts)


def _compute_clarity_score(result: ReportResult) -> float:
    claims = result.claims
    if not claims:
        return 0.0
    good_len = sum(1 for c in claims if 35 <= len(c.text) <= 280)
    has_bullets_or_sections = 1.0 if (len(result.sections) >= 2 and ("- " in result.report_markdown or "* " in result.report_markdown)) else 0.5
    return 0.7 * (good_len / len(claims)) + 0.3 * has_bullets_or_sections


def evaluate_report(result: ReportResult, task: EvalTask | None = None) -> ReportMetrics:
    """Compute all Quality, Accuracy, and Traceability metrics for a ReportResult."""
    # 1. Quality Pillar
    structure_score = _compute_structure_score(result)
    completeness_score = _compute_completeness_score(result, task)
    clarity_score = _compute_clarity_score(result)
    quality_score = 0.35 * structure_score + 0.45 * completeness_score + 0.20 * clarity_score

    # 2. Accuracy Pillar
    faithfulness = result.verification_summary.faithfulness_rate
    numeric_accuracy = result.verification_summary.numeric_accuracy

    retrieved_chunk_ids = {rc.chunk.chunk_id for rc in result.retrieved_chunks}
    retrieved_doc_ids = {rc.chunk.doc_id for rc in result.retrieved_chunks}

    if task is not None and task.expected_chunk_ids:
        exp_chunks = set(task.expected_chunk_ids)
        context_recall = len(retrieved_chunk_ids & exp_chunks) / len(exp_chunks)
    elif task is not None and task.expected_doc_ids:
        exp_docs = set(task.expected_doc_ids)
        context_recall = len(retrieved_doc_ids & exp_docs) / len(exp_docs)
    else:
        context_recall = min(1.0, result.input_validation.avg_retrieval_score / 0.45)

    if task is not None and task.expected_doc_ids and result.retrieved_chunks:
        exp_docs = set(task.expected_doc_ids)
        relevant_count = sum(1 for rc in result.retrieved_chunks if rc.chunk.doc_id in exp_docs)
        context_precision = relevant_count / len(result.retrieved_chunks)
    else:
        context_precision = min(1.0, result.input_validation.avg_retrieval_score / 0.45)

    accuracy_score = (
        0.45 * faithfulness
        + 0.25 * numeric_accuracy
        + 0.20 * context_recall
        + 0.10 * context_precision
    )

    # 3. Traceability Pillar
    claims = result.claims
    total_claims = len(claims)
    if total_claims == 0:
        citation_coverage = 0.0
        citation_precision = 0.0
        citation_recall = 0.0
        broken_citation_rate = 0.0
    else:
        cited_claims = [c for c in claims if c.citation_valid and c.cited_ids]
        citation_coverage = len(cited_claims) / total_claims

        all_raw_tags = extract_citation_ids(result.report_markdown)
        broken_tags = sum(1 for c in claims if "G5_Broken_Or_Missing_Citation" in c.error_codes and c.cited_ids)
        broken_citation_rate = (broken_tags / len(all_raw_tags)) if all_raw_tags else 0.0

        if not cited_claims:
            citation_precision = 0.0
        else:
            precise_claims = sum(
                1 for c in cited_claims
                if "G4_Misattribution" not in c.error_codes
                and c.status in ("VERIFIED", "WARNING")
                and c.numeric_status not in ("MISMATCH", "UNIT_MISMATCH")
            )
            citation_precision = precise_claims / len(cited_claims)

        recalled_claims = sum(
            1 for c in claims
            if c.citation_valid
            and c.status == "VERIFIED"
        )
        citation_recall = recalled_claims / total_claims

    traceability_score = (
        0.35 * citation_coverage
        + 0.35 * citation_precision
        + 0.30 * citation_recall
    )

    overall_score = 0.30 * quality_score + 0.40 * accuracy_score + 0.30 * traceability_score

    return ReportMetrics(
        structure_score=round(structure_score, 4),
        completeness_score=round(completeness_score, 4),
        clarity_score=round(clarity_score, 4),
        quality_score=round(quality_score, 4),
        faithfulness=round(faithfulness, 4),
        numeric_accuracy=round(numeric_accuracy, 4),
        context_recall=round(context_recall, 4),
        context_precision=round(context_precision, 4),
        accuracy_score=round(accuracy_score, 4),
        citation_coverage=round(citation_coverage, 4),
        citation_precision=round(citation_precision, 4),
        citation_recall=round(citation_recall, 4),
        broken_citation_rate=round(broken_citation_rate, 4),
        traceability_score=round(traceability_score, 4),
        overall_score=round(overall_score, 4),
    )
