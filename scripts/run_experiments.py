"""Run full 30-task automated benchmark (Baseline vs Proposed), log JSON/CSV, and plot charts."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import Settings, get_settings
from src.evaluation.error_taxonomy import RunErrorAudit, audit_run_errors, build_taxonomy_matrix
from src.evaluation.metrics import evaluate_report
from src.generation.llm_client import UnifiedLLMClient
from src.generation.pipelines import BaselineRAGPipeline, ProposedTraceableRAGPipeline
from src.retrieval.embeddings import EmbeddingEngine
from src.retrieval.index_store import CorpusIndex
from src.schemas import EvalTask
from src.verification.nli_checker import NLIChecker
from src.verification.verifier import VerificationWorkflow


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def _generate_charts(
    flat_rows: list[dict],
    taxonomy_rows: list[dict],
    charts_dir: Path,
) -> list[str]:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]
        plt.rcParams["axes.unicode_minus"] = False
        charts_dir.mkdir(parents=True, exist_ok=True)
    except (ImportError, OSError):
        return []

    generated: list[str] = []

    b_rows = [r for r in flat_rows if r["pipeline"] == "baseline"]
    p_rows = [r for r in flat_rows if r["pipeline"] == "proposed"]

    # Chart 1: 3 Pillars (Quality, Accuracy, Traceability, Overall)
    pillars = [
        ("quality_score", "Quality\n(Chất lượng)"),
        ("accuracy_score", "Accuracy\n(Độ chính xác)"),
        ("traceability_score", "Traceability\n(Truy vết)"),
        ("overall_score", "Overall\n(Tổng hợp)"),
    ]
    b_means = [float(np.mean([r[c] for r in b_rows])) for c, _ in pillars]
    b_stds = [float(np.std([r[c] for r in b_rows], ddof=0)) for c, _ in pillars]
    p_means = [float(np.mean([r[c] for r in p_rows])) for c, _ in pillars]
    p_stds = [float(np.std([r[c] for r in p_rows], ddof=0)) for c, _ in pillars]

    x = np.arange(len(pillars))
    width = 0.35
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=150)
    rects1 = ax.bar(x - width / 2, b_means, width, yerr=b_stds, capsize=4, label="Baseline RAG", color="#64748b", alpha=0.9)
    rects2 = ax.bar(x + width / 2, p_means, width, yerr=p_stds, capsize=4, label="Proposed Traceable RAG", color="#2563eb", alpha=0.92)

    ax.set_ylabel("Điểm chuẩn hóa (0.0 – 1.0)")
    ax.set_title("So sánh Ba Trụ cột Đánh giá: Baseline vs Proposed System (N = %d tác vụ)" % len(b_rows), pad=26)
    ax.set_xticks(x)
    ax.set_xticklabels([lbl for _, lbl in pillars])
    ax.set_ylim(0, 1.20)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.08), ncol=2, frameon=True)

    for idx_r, r in enumerate(list(rects1) + list(rects2)):
        h = r.get_height()
        err = b_stds[idx_r] if idx_r < len(b_stds) else p_stds[idx_r - len(b_stds)]
        ax.annotate(f"{h:.2f}", xy=(r.get_x() + r.get_width() / 2, h + err), xytext=(0, 4), textcoords="offset points", ha="center", va="bottom", fontsize=8.5, fontweight="bold")

    p1 = charts_dir / "chart_1_three_pillars.png"
    fig.tight_layout()
    fig.savefig(p1)
    plt.close(fig)
    generated.append(str(p1))

    # Chart 2: Detailed Sub-metrics (RAGAS & Citation Precision/Recall)
    sub_cols = [
        ("faithfulness", "Faithfulness"),
        ("numeric_accuracy", "Numeric Acc."),
        ("context_recall", "Context Recall"),
        ("citation_coverage", "Citation Cov."),
        ("citation_precision", "Citation Prec."),
        ("citation_recall", "Citation Rec."),
    ]
    b_sub = [float(np.mean([r[c] for r in b_rows])) for c, _ in sub_cols]
    p_sub = [float(np.mean([r[c] for r in p_rows])) for c, _ in sub_cols]

    x2 = np.arange(len(sub_cols))
    fig, ax = plt.subplots(figsize=(10.5, 5.2), dpi=150)
    r1 = ax.bar(x2 - width / 2, b_sub, width, label="Baseline RAG", color="#94a3b8")
    r2 = ax.bar(x2 + width / 2, p_sub, width, label="Proposed System", color="#059669")
    ax.set_ylabel("Giá trị trung bình (0.0 – 1.0)")
    ax.set_title("Chi tiết chỉ số RAGAS & Khả năng Trích dẫn (Citation Precision/Recall)")
    ax.set_xticks(x2)
    ax.set_xticklabels([lbl for _, lbl in sub_cols], rotation=12)
    ax.set_ylim(0, 1.15)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend()

    for r in list(r1) + list(r2):
        h = r.get_height()
        ax.annotate(f"{h:.2f}", xy=(r.get_x() + r.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=8)

    p2 = charts_dir / "chart_2_citation_and_faithfulness.png"
    fig.tight_layout()
    fig.savefig(p2)
    plt.close(fig)
    generated.append(str(p2))

    # Chart 3: Error Taxonomy Comparison
    key_codes = [r for r in taxonomy_rows if r["baseline_count"] > 0 or r["proposed_count"] > 0 or r["error_code"].startswith(("R1", "G1", "G2", "G3", "G4", "G5"))]
    labels = [r["error_code"].replace("_", "\n", 1) for r in key_codes]
    b_rates = [r["baseline_rate_pct"] for r in key_codes]
    p_rates = [r["proposed_rate_pct"] for r in key_codes]

    x3 = np.arange(len(labels))
    fig, ax = plt.subplots(figsize=(11, 5.4), dpi=150)
    er1 = ax.bar(x3 - width / 2, b_rates, width, label="Baseline RAG (% lỗi)", color="#ef4444", alpha=0.85)
    er2 = ax.bar(x3 + width / 2, p_rates, width, label="Proposed System (% lỗi)", color="#3b82f6", alpha=0.88)
    ax.set_ylabel("Tỷ lệ lỗi (%)")
    ax.set_title("Phân bố Lỗi theo Error Taxonomy: Baseline RAG vs Proposed System")
    ax.set_xticks(x3)
    ax.set_xticklabels(labels, fontsize=7.5, rotation=15)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.legend()

    for r in list(er1) + list(er2):
        h = r.get_height()
        ax.annotate(f"{h:.1f}%", xy=(r.get_x() + r.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", va="bottom", fontsize=7.5)

    p3 = charts_dir / "chart_3_error_taxonomy.png"
    fig.tight_layout()
    fig.savefig(p3)
    plt.close(fig)
    generated.append(str(p3))

    return generated


def run_benchmark_experiment(
    tasks_path: Path | None = None,
    limit: int | None = None,
    embedding_backend: str | None = None,
    nli_backend: str | None = None,
    llm_provider: str | None = None,
    max_workers: int = 1,
    time_budget_s: float | None = None,
) -> dict:
    """Execute full Baseline vs Proposed experiment and persist logs, summaries, and charts.

    max_workers > 1 runs the pipeline calls concurrently. time_budget_s stops
    waiting once exceeded and keeps only the tasks that fully finished, so a
    serverless request can return before the platform's hard timeout.
    """
    settings = get_settings()
    if embedding_backend or nli_backend or llm_provider:
        settings = Settings(
            embedding_backend=embedding_backend or settings.embedding_backend,
            nli_backend=nli_backend or settings.nli_backend,
            llm_provider=llm_provider or settings.llm_provider,
        )
        settings.ensure_directories()

    tasks_file = tasks_path or (settings.benchmark_dir / "eval_tasks.json")
    raw_tasks = json.loads(tasks_file.read_text(encoding="utf-8"))
    tasks = [EvalTask(**t) for t in raw_tasks]
    if limit is not None and limit > 0:
        tasks = tasks[:limit]

    emb_engine = EmbeddingEngine(
        backend=settings.embedding_backend,
        model_name=settings.embedding_model,
        allow_download=settings.allow_model_download,
        gemini_api_key=settings.gemini_api_key,
        gemini_embedding_model=settings.gemini_embedding_model,
        gemini_embedding_dim=settings.gemini_embedding_dim,
    )
    index = CorpusIndex(settings=settings, embedding_engine=emb_engine)
    index.load_or_build()

    nli_checker = NLIChecker(
        backend=settings.nli_backend,
        model_name=settings.nli_model,
        allow_download=settings.allow_model_download,
    )
    verifier = VerificationWorkflow(index=index, settings=settings, nli_checker=nli_checker)
    llm_client = UnifiedLLMClient(settings=settings)

    baseline_pipe = BaselineRAGPipeline(index=index, llm_client=llm_client, verifier=verifier, settings=settings)
    proposed_pipe = ProposedTraceableRAGPipeline(index=index, llm_client=llm_client, verifier=verifier, settings=settings)

    run_logs: list[dict] = []
    flat_rows: list[dict] = []
    baseline_audits: list[RunErrorAudit] = []
    proposed_audits: list[RunErrorAudit] = []

    requested_count = len(tasks)
    pipeline_results: dict[tuple[int, str], object] = {}
    if max_workers <= 1 and time_budget_s is None:
        for i, task in enumerate(tasks):
            pipeline_results[(i, "baseline")] = baseline_pipe.run(task.query)
            pipeline_results[(i, "proposed")] = proposed_pipe.run(task.query)
    else:
        deadline = time.monotonic() + time_budget_s if time_budget_s else None
        pool = ThreadPoolExecutor(max_workers=max(1, max_workers))
        futures = {}
        for i, task in enumerate(tasks):
            futures[pool.submit(baseline_pipe.run, task.query)] = (i, "baseline")
            futures[pool.submit(proposed_pipe.run, task.query)] = (i, "proposed")
        pending = set(futures)
        try:
            while pending:
                remaining = None if deadline is None else deadline - time.monotonic()
                if remaining is not None and remaining <= 0:
                    break
                done, pending = wait(pending, timeout=remaining, return_when=FIRST_COMPLETED)
                for fut in done:
                    try:
                        pipeline_results[futures[fut]] = fut.result()
                    except Exception as exc:  # keep other tasks if one pipeline crashes
                        print(f"Pipeline {futures[fut]} failed: {exc}", flush=True)
        finally:
            # Don't block on stragglers past the budget; drop queued work.
            pool.shutdown(wait=False, cancel_futures=True)

    completed = [
        (i, task)
        for i, task in enumerate(tasks)
        if (i, "baseline") in pipeline_results and (i, "proposed") in pipeline_results
    ]
    if not completed:
        raise TimeoutError("Không có đề nào chạy xong trong thời gian cho phép.")
    tasks = [task for _, task in completed]

    for idx, (i, task) in enumerate(completed, start=1):
        b_res = pipeline_results[(i, "baseline")]
        b_res.metrics = evaluate_report(b_res, task)
        b_audit = audit_run_errors(b_res, task)
        baseline_audits.append(b_audit)

        p_res = pipeline_results[(i, "proposed")]
        p_res.metrics = evaluate_report(p_res, task)
        p_audit = audit_run_errors(p_res, task)
        proposed_audits.append(p_audit)

        print(
            f"[{idx}/{len(completed)}] {task.task_id} | Base={b_res.metrics.overall_score:.3f} ({b_res.llm_mode}, {b_res.latency_ms:.0f}ms) | "
            f"Prop={p_res.metrics.overall_score:.3f} ({p_res.llm_mode}, {p_res.latency_ms:.0f}ms)",
            flush=True,
        )

        for res in (b_res, p_res):
            m = res.metrics
            vs = res.verification_summary
            row = {
                "task_id": task.task_id,
                "report_type": task.report_type,
                "pipeline": res.pipeline_name,
                "llm_mode": res.llm_mode,
                "embedding_backend": res.embedding_backend,
                "nli_backend": res.nli_backend,
                "retrieved_chunk_ids": ";".join(rc.chunk.chunk_id for rc in res.retrieved_chunks),
                "total_claims": vs.total_claims,
                "verified_claims": vs.verified_count,
                "warning_claims": vs.warning_count,
                "error_claims": vs.error_count,
                "structure_score": m.structure_score,
                "completeness_score": m.completeness_score,
                "clarity_score": m.clarity_score,
                "quality_score": m.quality_score,
                "faithfulness": m.faithfulness,
                "numeric_accuracy": m.numeric_accuracy,
                "context_recall": m.context_recall,
                "context_precision": m.context_precision,
                "accuracy_score": m.accuracy_score,
                "citation_coverage": m.citation_coverage,
                "citation_precision": m.citation_precision,
                "citation_recall": m.citation_recall,
                "broken_citation_rate": m.broken_citation_rate,
                "traceability_score": m.traceability_score,
                "overall_score": m.overall_score,
                "latency_ms": res.latency_ms,
                "flagged_error_codes": json.dumps(vs.flagged_error_codes, ensure_ascii=False),
            }
            flat_rows.append(row)

            run_logs.append(
                {
                    "task_id": task.task_id,
                    "report_type": task.report_type,
                    "pipeline": res.pipeline_name,
                    "llm_mode": res.llm_mode,
                    "retrieved_chunks": [rc.chunk.chunk_id for rc in res.retrieved_chunks],
                    "verification_summary": vs.model_dump(),
                    "metrics": m.model_dump(),
                    "latency_ms": res.latency_ms,
                }
            )

    (settings.logs_dir / "experiment_runs.json").write_text(
        json.dumps(run_logs, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    _write_csv(settings.logs_dir / "experiment_runs.csv", flat_rows)

    # Summary comparison table (Mean +- Std)
    metric_cols = [
        "quality_score",
        "structure_score",
        "completeness_score",
        "clarity_score",
        "accuracy_score",
        "faithfulness",
        "numeric_accuracy",
        "context_recall",
        "context_precision",
        "traceability_score",
        "citation_coverage",
        "citation_precision",
        "citation_recall",
        "overall_score",
        "latency_ms",
    ]
    b_rows = [r for r in flat_rows if r["pipeline"] == "baseline"]
    p_rows = [r for r in flat_rows if r["pipeline"] == "proposed"]

    summary_rows = []
    for col in metric_cols:
        b_vals = [float(r[col]) for r in b_rows]
        p_vals = [float(r[col]) for r in p_rows]
        bm = float(np.mean(b_vals))
        bs = float(np.std(b_vals, ddof=0))
        pm = float(np.mean(p_vals))
        ps = float(np.std(p_vals, ddof=0))
        delta = pm - bm
        rel_pct = ((pm - bm) / bm * 100.0) if bm > 1e-6 else (100.0 if pm > 0 else 0.0)
        summary_rows.append(
            {
                "metric": col,
                "baseline_mean": round(bm, 4),
                "baseline_std": round(bs, 4),
                "proposed_mean": round(pm, 4),
                "proposed_std": round(ps, 4),
                "delta": round(delta, 4),
                "relative_change_pct": round(rel_pct, 2),
            }
        )

    out_reports_dir = getattr(settings, "runtime_reports_dir", settings.reports_dir)
    out_charts_dir = getattr(settings, "runtime_charts_dir", settings.charts_dir)
    _write_csv(out_reports_dir / "summary_comparison.csv", summary_rows)

    taxonomy_rows = build_taxonomy_matrix(baseline_audits, proposed_audits)
    _write_csv(out_reports_dir / "error_taxonomy_matrix.csv", taxonomy_rows)

    chart_paths = _generate_charts(flat_rows, taxonomy_rows, out_charts_dir)

    summary_payload = {
        "task_count": len(tasks),
        "requested_task_count": requested_count,
        "llm_mode": llm_client.active_provider,
        "embedding_backend": index.embedding_engine.active_backend,
        "nli_backend": verifier.nli_checker.active_backend,
        "summary_comparison": summary_rows,
        "error_taxonomy_matrix": taxonomy_rows,
        "charts": [Path(p).name for p in chart_paths] or [
            "chart_1_three_pillars.png",
            "chart_2_citation_and_faithfulness.png",
            "chart_3_error_taxonomy.png",
        ],
    }
    (out_reports_dir / "summary_comparison.json").write_text(
        json.dumps(summary_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary_payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Run 30-task Baseline vs Proposed benchmark.")
    parser.add_argument("--tasks", type=str, default=None, help="Path to eval_tasks.json")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of tasks")
    parser.add_argument("--embedding-backend", type=str, default=None)
    parser.add_argument("--nli-backend", type=str, default=None)
    parser.add_argument("--llm-provider", type=str, default=None)
    args = parser.parse_args()

    res = run_benchmark_experiment(
        tasks_path=Path(args.tasks) if args.tasks else None,
        limit=args.limit,
        embedding_backend=args.embedding_backend,
        nli_backend=args.nli_backend,
        llm_provider=args.llm_provider,
    )
    print(f"Completed {res['task_count']} tasks (LLM={res['llm_mode']}, Emb={res['embedding_backend']}, NLI={res['nli_backend']}).")
    for row in res["summary_comparison"]:
        if row["metric"] in ("quality_score", "accuracy_score", "traceability_score", "overall_score", "faithfulness", "citation_coverage", "citation_precision", "context_recall"):
            print(
                f"  {row['metric']:<20s} | Baseline: {row['baseline_mean']:.4f} | "
                f"Proposed: {row['proposed_mean']:.4f} | Delta: {row['delta']:+.4f}"
            )


if __name__ == "__main__":
    main()
