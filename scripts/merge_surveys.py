"""Merge collected participant survey .json exports into unified CSV/JSON, stats, and Chart 4."""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.analyze_survey import (
    analyze_responses,
    normalize_survey_records,
    records_to_flat_rows,
)
from src.config import get_settings


def _collect_json_files(inputs: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_file() and p.suffix.lower() == ".json":
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(f for f in p.rglob("*.json") if f.is_file()))
    return files


def _load_records_from_file(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        if isinstance(data.get("merged_records"), list):
            return [item for item in data["merged_records"] if isinstance(item, dict)]
        return [data]
    return []


def format_markdown_summary(stats: dict[str, Any]) -> str:
    n = stats.get("n_respondents", 0)
    mttv = stats.get("mttv_seconds", {})
    acc = stats.get("error_detection_accuracy", {})
    likert = stats.get("likert_rubric", {})
    wf = stats.get("verification_workflow_ratings", {})
    pref = stats.get("preference_counts", {})

    def _lik_row(label: str, key: str) -> str:
        item = likert.get(key, {})
        b = item.get("baseline_mean", 0)
        p = item.get("proposed_mean", 0)
        diff = p - b
        return f"| {label} | {b:.2f}/5 | {p:.2f}/5 | {diff:+.2f} |"

    b_err = acc.get("baseline_mean", 0) * 100.0
    p_err = acc.get("proposed_mean", 0) * 100.0
    lines = [
        f"### Tổng hợp Khảo sát Đánh giá Chéo Thực tế (N = {n} lượt)",
        "",
        "| Tiêu chí đánh giá | AI Thường (Baseline) | Hệ thống Đề xuất | Chênh lệch / Cải thiện |",
        "| :--- | :--- | :--- | :--- |",
        f"| Thời gian kiểm chứng (MTTV) | {mttv.get('baseline_mean', 0):.1f}s | {mttv.get('proposed_mean', 0):.1f}s | Giảm {mttv.get('reduction_pct', 0):.1f}% |",
        f"| Tỷ lệ phát hiện đúng lỗi | {b_err:.1f}% | {p_err:.1f}% | {p_err - b_err:+.1f}% |",
        _lik_row("Chất lượng báo cáo (Quality)", "quality"),
        _lik_row("Độ chính xác thông số (Accuracy)", "accuracy"),
        _lik_row("Khả năng truy xuất nguồn (Traceability)", "traceability"),
        "",
        f"- **Tính hữu ích nhãn kiểm chứng:** {wf.get('helpfulness_mean', 0):.2f}/5",
        f"- **Giảm tải nhận thức:** {wf.get('cognitive_load_reduction_mean', 0):.2f}/5",
        f"- **Độ tin cậy vào hệ thống:** {wf.get('trust_mean', 0):.2f}/5",
        f"- **Mức độ ưu tiên chọn:** Proposed = {pref.get('proposed', 0)} | Baseline = {pref.get('baseline', 0)} | Tương đương = {pref.get('equal', 0)}",
    ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gộp các tệp phiếu khảo sát (.json) thu thập từ thành viên/người dùng và xuất bảng + biểu đồ."
    )
    parser.add_argument(
        "inputs",
        nargs="+",
        help="Một hoặc nhiều đường dẫn tới tệp .json hoặc thư mục chứa các tệp .json.",
    )
    args = parser.parse_args()

    json_files = _collect_json_files(args.inputs)
    if not json_files:
        print("Không tìm thấy tệp .json nào từ đường dẫn đã cung cấp.")
        sys.exit(1)

    raw_records: list[dict[str, Any]] = []
    for jf in json_files:
        try:
            raw_records.extend(_load_records_from_file(jf))
        except Exception as exc:
            print(f"Cảnh báo: Bỏ qua tệp lỗi {jf}: {exc}")

    clean_records, dup_count = normalize_survey_records(raw_records)
    if not clean_records:
        print("Không có bản ghi khảo sát hợp lệ nào sau khi kiểm tra.")
        sys.exit(1)

    quality_rows = [r for r in clean_records if not r.get("low_quality", False)]
    excluded_low_q = len(clean_records) - len(quality_rows)

    settings = get_settings()
    settings.ensure_directories()

    out_json = settings.survey_output_dir / "survey_responses.json"
    out_csv = settings.survey_output_dir / "survey_responses.csv"
    out_json.write_text(json.dumps(clean_records, ensure_ascii=False, indent=2), encoding="utf-8")

    flat = records_to_flat_rows(clean_records)
    if flat:
        with out_csv.open("w", encoding="utf-8-sig", newline="") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(flat[0].keys()))
            writer.writeheader()
            writer.writerows(flat)

    stats = analyze_responses(quality_rows or clean_records, settings.charts_dir, is_synthetic_demo=False)
    if isinstance(stats, dict):
        stats["n_excluded_low_quality"] = excluded_low_q
    out_report = settings.reports_dir / "survey_analysis.json"
    out_report.write_text(json.dumps(stats, ensure_ascii=False, indent=2), encoding="utf-8")

    print(
        f"Đã gộp {len(clean_records)} phiếu hợp lệ từ {len(json_files)} tệp "
        f"(loại bỏ {dup_count} bản trùng, loại {excluded_low_q} phiếu quá nhanh)."
    )
    print(f"- JSON: {out_json}")
    print(f"- CSV : {out_csv}")
    print(f"- Phân tích: {out_report}")
    print(f"- Biểu đồ : {settings.charts_dir / 'chart_4_survey_mttv_likert.png'}")
    print()
    print(format_markdown_summary(stats))


if __name__ == "__main__":
    main()
