"""End-to-end tests for Baseline vs Proposed pipelines, 3-pillar metrics, and Error Taxonomy."""

from __future__ import annotations

import json
from pathlib import Path

from src.config import Settings
from src.evaluation.error_taxonomy import audit_run_errors
from src.evaluation.metrics import evaluate_report
from src.generation.llm_client import UnifiedLLMClient
from src.generation.pipelines import BaselineRAGPipeline, ProposedTraceableRAGPipeline
from src.retrieval.embeddings import EmbeddingEngine
from src.retrieval.index_store import CorpusIndex
from src.schemas import EvalTask
from src.verification.nli_checker import NLIChecker
from src.verification.verifier import VerificationWorkflow


def test_proposed_outperforms_baseline_on_traceability_and_faithfulness(tmp_path: Path):
    settings = Settings(
        llm_provider="local_extractive",
        embedding_backend="tfidf_svd",
        nli_backend="heuristic",
        index_dir=tmp_path / "idx",
    )
    index = CorpusIndex(settings=settings, embedding_engine=EmbeddingEngine(backend="tfidf_svd"))
    index.build_from_corpus(save=False)
    verifier = VerificationWorkflow(index=index, settings=settings, nli_checker=NLIChecker(backend="heuristic"))
    llm = UnifiedLLMClient(settings=settings)

    base_pipe = BaselineRAGPipeline(index=index, llm_client=llm, verifier=verifier, settings=settings)
    prop_pipe = ProposedTraceableRAGPipeline(index=index, llm_client=llm, verifier=verifier, settings=settings)

    tasks_raw = json.loads((settings.benchmark_dir / "eval_tasks.json").read_text(encoding="utf-8"))
    task = EvalTask(**tasks_raw[1])  # TASK_02: Quantization Q4_K_M vs FP16

    b_res = base_pipe.run(task.query)
    b_res.metrics = evaluate_report(b_res, task)
    b_audit = audit_run_errors(b_res, task)

    p_res = prop_pipe.run(task.query)
    p_res.metrics = evaluate_report(p_res, task)
    p_audit = audit_run_errors(p_res, task)

    # Metrics stay bounded [0, 1]
    for m in (b_res.metrics, p_res.metrics):
        assert 0.0 <= m.quality_score <= 1.0
        assert 0.0 <= m.accuracy_score <= 1.0
        assert 0.0 <= m.traceability_score <= 1.0
        assert 0.0 <= m.overall_score <= 1.0

    # Proposed must achieve markedly higher traceability & overall quality than Baseline
    assert p_res.metrics.citation_coverage >= 0.85
    assert b_res.metrics.citation_coverage == 0.0
    assert p_res.metrics.traceability_score > b_res.metrics.traceability_score
    assert p_res.metrics.faithfulness >= b_res.metrics.faithfulness
    assert b_audit.counts["G5_Broken_Or_Missing_Citation"] > p_audit.counts["G5_Broken_Or_Missing_Citation"]
