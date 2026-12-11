"""Statistical analysis for Human-in-the-Loop A/B Blind Peer-Review Survey (MTTV + Likert 5)."""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any

import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import get_settings


def _valid_rubric(rubric: Any) -> bool:
    if not isinstance(rubric, dict):
        return False
    return all(k in rubric and isinstance(rubric[k], (int, float)) for k in ("quality", "accuracy", "traceability"))


def normalize_survey_records(raw_records: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], int]:
    """Validate, unwrap, and deduplicate exported survey response records."""
    required_numeric = (
        "baseline_mttv_seconds",
        "proposed_mttv_seconds",
        "baseline_claim_accuracy",
        "proposed_claim_accuracy",
        "verification_workflow_helpfulness",
        "cognitive_load_reduction",
        "trust_in_system",
    )
    clean: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str, str]] = set()
    duplicates_skipped = 0

    for item in raw_records:
        if not isinstance(item, dict):
            continue
        rec = item.get("record") if isinstance(item.get("record"), dict) else item
        if not all(k in rec and isinstance(rec[k], (int, float)) for k in required_numeric):
            continue
        if not (_valid_rubric(rec.get("baseline_rubric")) and _valid_rubric(rec.get("proposed_rubric"))):
            continue

        ts = str(rec.get("timestamp", "")).strip()
        if ts:
            key = (ts, str(rec.get("participant_id", "")).strip(), str(rec.get("scenario_id", "")).strip())
            if key in seen_keys:
                duplicates_skipped += 1
                continue
            seen_keys.add(key)

        clean.append(
            {
                "timestamp": ts,
                "participant_id": str(rec.get("participant_id", "anon")),
                "role_group": str(rec.get("role_group", "student_it_ai")),
                "scenario_id": str(rec.get("scenario_id", "")),
                "shown_as_a": str(rec.get("shown_as_a", "baseline")),
                "shown_as_b": str(rec.get("shown_as_b", "proposed")),
                "baseline_mttv_seconds": float(rec["baseline_mttv_seconds"]),
                "proposed_mttv_seconds": float(rec["proposed_mttv_seconds"]),
                "baseline_claim_accuracy": float(rec["baseline_claim_accuracy"]),
                "proposed_claim_accuracy": float(rec["proposed_claim_accuracy"]),
                "baseline_rubric": {
                    "quality": int(rec["baseline_rubric"]["quality"]),
                    "accuracy": int(rec["baseline_rubric"]["accuracy"]),
                    "traceability": int(rec["baseline_rubric"]["traceability"]),
                },
                "proposed_rubric": {
                    "quality": int(rec["proposed_rubric"]["quality"]),
                    "accuracy": int(rec["proposed_rubric"]["accuracy"]),
                    "traceability": int(rec["proposed_rubric"]["traceability"]),
                },
                "verification_workflow_helpfulness": int(rec["verification_workflow_helpfulness"]),
                "cognitive_load_reduction": int(rec["cognitive_load_reduction"]),
                "trust_in_system": int(rec["trust_in_system"]),
                "preferred_system": str(rec.get("preferred_system", "equal")),
                "low_quality": bool(rec.get("low_quality", False)),
                "open_feedback": str(rec.get("open_feedback", "")),
            }
        )
    return clean, duplicates_skipped


def records_to_flat_rows(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Flatten nested survey records into CSV-friendly rows."""
    return [
        {
            "timestamp": r.get("timestamp", ""),
            "participant_id": r.get("participant_id", ""),
            "role_group": r.get("role_group", ""),
            "scenario_id": r.get("scenario_id", ""),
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
            "preferred_system": r.get("preferred_system", "equal"),
            "low_quality": bool(r.get("low_quality", False)),
            "open_feedback": r.get("open_feedback", ""),
        }
        for r in records
    ]


def _paired_tests(baseline_vals: list[float], proposed_vals: list[float]) -> dict:
    if len(baseline_vals) < 3:
        return {"t_stat": None, "t_pvalue": None, "wilcoxon_stat": None, "wilcoxon_pvalue": None}
    diffs = np.asarray(proposed_vals) - np.asarray(baseline_vals)
    if np.allclose(diffs, 0.0):
        return {"t_stat": 0.0, "t_pvalue": 1.0, "wilcoxon_stat": 0.0, "wilcoxon_pvalue": 1.0}
    try:
        from scipy import stats
    except ImportError:
        return {"t_stat": None, "t_pvalue": None, "wilcoxon_stat": None, "wilcoxon_pvalue": None}
    t_res = stats.ttest_rel(proposed_vals, baseline_vals)
    try:
        w_res = stats.wilcoxon(proposed_vals, baseline_vals)
        w_stat, w_p = float(w_res.statistic), float(w_res.pvalue)
    except Exception:
        w_stat, w_p = None, None
    return {
        "t_stat": round(float(t_res.statistic), 4),
        "t_pvalue": round(float(t_res.pvalue), 6),
        "wilcoxon_stat": round(w_stat, 4) if w_stat is not None else None,
        "wilcoxon_pvalue": round(w_p, 6) if w_p is not None else None,
    }


def analyze_responses(responses: list[dict], charts_dir: Path, is_synthetic_demo: bool = False) -> dict:
    """Compute descriptive + inferential statistics and save Chart 4."""
    if not responses:
        return {"n_respondents": 0, "message": "Chưa có dữ liệu khảo sát."}

    b_mttv = [float(r["baseline_mttv_seconds"]) for r in responses]
    p_mttv = [float(r["proposed_mttv_seconds"]) for r in responses]
    b_err_acc = [float(r["baseline_claim_accuracy"]) for r in responses]
    p_err_acc = [float(r["proposed_claim_accuracy"]) for r in responses]

    b_qual = [float(r["baseline_rubric"]["quality"]) for r in responses]
    p_qual = [float(r["proposed_rubric"]["quality"]) for r in responses]
    b_acc = [float(r["baseline_rubric"]["accuracy"]) for r in responses]
    p_acc = [float(r["proposed_rubric"]["accuracy"]) for r in responses]
    b_trace = [float(r["baseline_rubric"]["traceability"]) for r in responses]
    p_trace = [float(r["proposed_rubric"]["traceability"]) for r in responses]

    wf_help = [float(r["verification_workflow_helpfulness"]) for r in responses]
    cog_red = [float(r["cognitive_load_reduction"]) for r in responses]
    trust = [float(r["trust_in_system"]) for r in responses]

    mttv_b_mean = float(np.mean(b_mttv))
    mttv_p_mean = float(np.mean(p_mttv))
    mttv_reduction_pct = ((mttv_b_mean - mttv_p_mean) / mttv_b_mean * 100.0) if mttv_b_mean > 0 else 0.0

    pref_counts = {"proposed": 0, "baseline": 0, "equal": 0}
    for r in responses:
        pv = r.get("preferred_system", "equal")
        pref_counts[pv] = pref_counts.get(pv, 0) + 1

    analysis = {
        "n_respondents": len(responses),
        "is_synthetic_demo": is_synthetic_demo,
        "by_role_group": {
            "student_it_ai": sum(1 for r in responses if r.get("role_group") == "student_it_ai"),
            "expert_reviewer": sum(1 for r in responses if r.get("role_group") == "expert_reviewer"),
        },
        "mttv_seconds": {
            "baseline_mean": round(mttv_b_mean, 2),
            "baseline_std": round(float(np.std(b_mttv, ddof=0)), 2),
            "proposed_mean": round(mttv_p_mean, 2),
            "proposed_std": round(float(np.std(p_mttv, ddof=0)), 2),
            "reduction_pct": round(mttv_reduction_pct, 2),
            "tests": _paired_tests(b_mttv, p_mttv),
        },
        "error_detection_accuracy": {
            "baseline_mean": round(float(np.mean(b_err_acc)), 4),
            "proposed_mean": round(float(np.mean(p_err_acc)), 4),
            "tests": _paired_tests(b_err_acc, p_err_acc),
        },
        "likert_rubric": {
            "quality": {"baseline_mean": round(float(np.mean(b_qual)), 2), "proposed_mean": round(float(np.mean(p_qual)), 2), "tests": _paired_tests(b_qual, p_qual)},
            "accuracy": {"baseline_mean": round(float(np.mean(b_acc)), 2), "proposed_mean": round(float(np.mean(p_acc)), 2), "tests": _paired_tests(b_acc, p_acc)},
            "traceability": {"baseline_mean": round(float(np.mean(b_trace)), 2), "proposed_mean": round(float(np.mean(p_trace)), 2), "tests": _paired_tests(b_trace, p_trace)},
        },
        "verification_workflow_ratings": {
            "helpfulness_mean": round(float(np.mean(wf_help)), 2),
            "cognitive_load_reduction_mean": round(float(np.mean(cog_red)), 2),
            "trust_mean": round(float(np.mean(trust)), 2),
        },
        "preference_counts": pref_counts,
    }

    # Generate Chart 4: MTTV + Likert 5 comparison (optional if matplotlib installed & dir writable)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        plt.rcParams["font.sans-serif"] = ["DejaVu Sans", "Arial"]
        plt.rcParams["axes.unicode_minus"] = False

        charts_dir.mkdir(parents=True, exist_ok=True)
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 4.8), dpi=150)

        # Panel 1: MTTV
        bars = ax1.bar(
            ["Baseline RAG", "Proposed System"],
            [mttv_b_mean, mttv_p_mean],
            color=["#64748b", "#2563eb"],
            width=0.48,
        )
        ax1.set_ylabel("Thời gian xác minh trung bình (giây)")
        title_suffix = " [Dữ liệu kiểm thử Schema]" if is_synthetic_demo else f" (N={len(responses)})"
        ax1.set_title(f"MTTV (Giảm {mttv_reduction_pct:.1f}%){title_suffix}")
        ax1.grid(axis="y", linestyle="--", alpha=0.35)
        for b in bars:
            h = b.get_height()
            ax1.annotate(f"{h:.1f}s", xy=(b.get_x() + b.get_width() / 2, h), xytext=(0, 4), textcoords="offset points", ha="center", fontweight="bold")

        # Panel 2: Likert 5 Rubric
        cats = ["Quality", "Accuracy", "Traceability"]
        b_lik = [analysis["likert_rubric"]["quality"]["baseline_mean"], analysis["likert_rubric"]["accuracy"]["baseline_mean"], analysis["likert_rubric"]["traceability"]["baseline_mean"]]
        p_lik = [analysis["likert_rubric"]["quality"]["proposed_mean"], analysis["likert_rubric"]["accuracy"]["proposed_mean"], analysis["likert_rubric"]["traceability"]["proposed_mean"]]
        x = np.arange(len(cats))
        w = 0.35
        r1 = ax2.bar(x - w / 2, b_lik, w, label="Baseline RAG", color="#94a3b8")
        r2 = ax2.bar(x + w / 2, p_lik, w, label="Proposed System", color="#059669")
        ax2.set_ylim(0, 5.6)
        ax2.set_ylabel("Điểm Likert trung bình (1–5)")
        ax2.set_title("Điểm Rubric 3 Trụ cột (Likert 5)")
        ax2.set_xticks(x)
        ax2.set_xticklabels(cats)
        ax2.grid(axis="y", linestyle="--", alpha=0.35)
        ax2.legend()
        for r in list(r1) + list(r2):
            h = r.get_height()
            ax2.annotate(f"{h:.2f}", xy=(r.get_x() + r.get_width() / 2, h), xytext=(0, 3), textcoords="offset points", ha="center", fontsize=8.5)

        chart_name = "chart_4_demo_schema_survey.png" if is_synthetic_demo else "chart_4_survey_mttv_likert.png"
        fig.tight_layout()
        fig.savefig(charts_dir / chart_name)
        plt.close(fig)
    except (ImportError, OSError):
        pass

    return analysis


def _create_synthetic_schema_test(n: int = 32) -> list[dict]:
    """Generate schema-testing synthetic responses (only used with --demo-schema flag)."""
    rng = random.Random(42)
    rows = []
    for i in range(1, n + 1):
        role = "expert_reviewer" if i <= 7 else "student_it_ai"
        b_mttv = round(rng.uniform(320, 480), 1)
        p_mttv = round(rng.uniform(135, 210), 1)
        rows.append(
            {
                "participant_id": f"SCHEMA_TEST_{i:02d}",
                "role_group": role,
                "scenario_id": f"SCN_{((i - 1) % 5) + 1:02d}",
                "baseline_mttv_seconds": b_mttv,
                "proposed_mttv_seconds": p_mttv,
                "baseline_claim_accuracy": round(rng.choice([0.6, 0.6, 0.8]), 2),
                "proposed_claim_accuracy": round(rng.choice([0.8, 1.0, 1.0]), 2),
                "baseline_rubric": {
                    "quality": rng.choice([3, 4, 4]),
                    "accuracy": rng.choice([2, 3, 3]),
                    "traceability": rng.choice([1, 2, 2]),
                },
                "proposed_rubric": {
                    "quality": rng.choice([4, 5, 5]),
                    "accuracy": rng.choice([4, 5, 5]),
                    "traceability": rng.choice([4, 5, 5]),
                },
                "verification_workflow_helpfulness": rng.choice([4, 5, 5]),
                "cognitive_load_reduction": rng.choice([4, 4, 5]),
                "trust_in_system": rng.choice([4, 5, 5]),
                "preferred_system": "proposed",
            }
        )
    return rows


def main() -> None:
    # Windows consoles default to cp1252, which cannot print Vietnamese text.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(description="Analyze A/B Human-in-the-Loop Survey data.")
    parser.add_argument("--demo-schema", action="store_true", help="Test pipeline with clearly-labeled synthetic schema check.")
    args = parser.parse_args()

    settings = get_settings()
    settings.ensure_directories()

    if args.demo_schema:
        demo_path = settings.survey_output_dir / "demo_schema_responses.json"
        rows = _create_synthetic_schema_test(32)
        demo_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        res = analyze_responses(rows, settings.charts_dir, is_synthetic_demo=True)
        (settings.reports_dir / "survey_demo_schema_analysis.json").write_text(
            json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print("[DEMO SCHEMA TEST] Verified statistical analysis & chart export on N=32 synthetic test records.")
        print(f"  MTTV Baseline={res['mttv_seconds']['baseline_mean']}s vs Proposed={res['mttv_seconds']['proposed_mean']}s (reduction={res['mttv_seconds']['reduction_pct']}%)")
        return

    resp_path = settings.survey_output_dir / "survey_responses.json"
    if not resp_path.exists():
        print("Chưa có dữ liệu khảo sát thực tế tại outputs/survey/survey_responses.json.")
        print("Hãy mở giao diện Web Tab 'Khảo sát A/B & Đo MTTV' để thu thập dữ liệu hoặc chạy với --demo-schema để kiểm thử script.")
        return

    rows = json.loads(resp_path.read_text(encoding="utf-8"))
    res = analyze_responses(rows, settings.charts_dir, is_synthetic_demo=False)
    (settings.reports_dir / "survey_analysis.json").write_text(
        json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"Analyzed {res['n_respondents']} real survey submissions -> outputs/reports/survey_analysis.json")


if __name__ == "__main__":
    main()
