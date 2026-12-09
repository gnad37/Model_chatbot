"""Numeric and unit extraction, normalization, and verification against source evidence."""

from __future__ import annotations

import re
from typing import Iterable

from src.schemas import NumericIssue, NumericMention


# Canonical unit conversions: unit -> (family, multiplier_to_canonical, canonical_unit)
UNIT_TABLE: dict[str, tuple[str, float, str]] = {
    "%": ("percent", 1.0, "%"),
    "ms": ("time", 1.0, "ms"),
    "msec": ("time", 1.0, "ms"),
    "s": ("time", 1000.0, "ms"),
    "sec": ("time", 1000.0, "ms"),
    "giây": ("time", 1000.0, "ms"),
    "phút": ("time", 60000.0, "ms"),
    "min": ("time", 60000.0, "ms"),
    "giờ": ("time", 3600000.0, "ms"),
    "kb": ("memory", 1.0 / 1024.0, "mb"),
    "mb": ("memory", 1.0, "mb"),
    "gb": ("memory", 1024.0, "mb"),
    "tb": ("memory", 1024.0 * 1024.0, "mb"),
    "w": ("power", 1.0, "w"),
    "kw": ("power", 1000.0, "w"),
    "tok/s": ("throughput_tok", 1.0, "tok/s"),
    "tokens/s": ("throughput_tok", 1.0, "tok/s"),
    "req/s": ("throughput_req", 1.0, "req/s"),
    "rps": ("throughput_req", 1.0, "req/s"),
    "qps": ("throughput_req", 1.0, "req/s"),
    "fps": ("throughput_fps", 1.0, "fps"),
    "usd": ("currency_usd", 1.0, "usd"),
    "$": ("currency_usd", 1.0, "usd"),
    "triệu": ("currency_vnd_m", 1.0, "triệu"),
    "tỷ": ("currency_vnd_m", 1000.0, "triệu"),
    "vnd": ("currency_vnd", 1.0, "vnd"),
    "điểm": ("score", 1.0, "điểm"),
    "ms/token": ("latency_per_tok", 1.0, "ms/token"),
}

CITATION_TAG_RE = re.compile(
    r"\[\s*[A-Za-z]{2,8}\d+(?:_[A-Za-z]?\d+)+(?:\s*,\s*[A-Za-z]{2,8}\d+(?:_[A-Za-z]?\d+)+)*\s*\]"
)
LIST_PREFIX_RE = re.compile(r"(?m)^\s*(?:#{1,6}\s*)?\d+(?:\.\d+)*[.)]\s+")
DATE_RE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{4}-\d{1,2}-\d{1,2}\b")
# Technical identifiers / model names / versions whose embedded digits are identifiers, not metrics
TECH_ID_RE = re.compile(
    r"\b(?:"
    r"(?:Qwen|Llama|Gemma|Mistral|Vistral|PhoBERT|SeaLLM|BGE|E5|DeBERTa|mDeBERTa|BERT|GPT|Claude|Gemini|YOLO|RoBERTa|PostgreSQL|MySQL|MongoDB|Redis|Python|CUDA|HTTP|TLS|RTX|GTX|A100|H100|L4|T4|TOP|Top|Chunk|DOC|RQ|Milestone|Cột mốc)"
    r"[\s\-_/]*\d+(?:[.\-]\d+)*(?:[A-Za-z_.\-]*\d*[A-Za-z]*)*"
    r"|v\d+(?:\.\d+)+"
    r"|P\d{2}"
    r"|(?:FP|BF|INT|Q)\d+(?:_K_[MS])?"
    r")\b",
    re.IGNORECASE,
)

# Regex matching numeric mentions with optional leading currency symbol or trailing unit
NUM_PATTERN = re.compile(
    r"(?P<prefix>\$)?"
    r"(?P<num>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)"
    r"(?:\s*(?P<unit>%|ms/token|tokens/s|tok/s|req/s|msec|ms|giây|sec|phút|min|giờ|kb|mb|gb|tb|kw|w|rps|qps|fps|usd|vnd|triệu|tỷ|điểm|s\b))?",
    re.IGNORECASE,
)

STOP_CONTEXT = {
    "và", "là", "của", "tại", "với", "trong", "cho", "từ", "đến", "trên", "dưới",
    "đạt", "khoảng", "mức", "gần", "hơn", "kém", "bằng", "nhiều", "ít", "khi",
    "the", "and", "for", "with", "from", "to", "in", "of", "at", "by", "is", "are",
}


def _clean_text_for_numbers(text: str) -> str:
    """Strip citation IDs, list numbers, dates, and model version tokens before number extraction."""
    cleaned = CITATION_TAG_RE.sub(" ", text)
    cleaned = LIST_PREFIX_RE.sub(" ", cleaned)
    cleaned = DATE_RE.sub(" ", cleaned)
    cleaned = TECH_ID_RE.sub(" ", cleaned)
    return cleaned


def _parse_float(num_str: str) -> float | None:
    """Parse both English (1,250.5 / 18.5) and Vietnamese (94,2) numbers safely."""
    if not num_str:
        return None
    s = num_str.strip()
    # Pattern like 1,250 or 1,250.50 -> comma is thousands separator
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?", s):
        s = s.replace(",", "")
    # Pattern like 94,2 (single comma, 1-2 decimal digits) -> comma is decimal separator
    elif re.fullmatch(r"\d+,\d{1,2}", s):
        s = s.replace(",", ".")
    elif "," in s and "." not in s:
        s = s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def _normalize_unit(prefix: str | None, unit: str | None) -> tuple[str, str, float, str]:
    """Return (display_unit, family, multiplier, canonical_unit)."""
    raw_u = (unit or prefix or "").strip()
    key = raw_u.lower()
    if key in UNIT_TABLE:
        family, mult, canon = UNIT_TABLE[key]
        return raw_u, family, mult, canon
    return raw_u, "", 1.0, key


def _extract_context(cleaned: str, start: int, end: int) -> list[str]:
    """Extract lowercase content words surrounding a numeric mention."""
    left = cleaned[max(0, start - 48) : start]
    right = cleaned[end : min(len(cleaned), end + 48)]
    tokens = re.findall(r"[A-Za-zÀ-ỹ0-9_]+", f"{left} {right}".lower())
    return [t for t in tokens if len(t) >= 2 and t not in STOP_CONTEXT and not t.isdigit()][:10]


def extract_numbers(text: str) -> list[NumericMention]:
    """Extract normalized NumericMention records from technical prose or tables."""
    cleaned = _clean_text_for_numbers(text)
    mentions: list[NumericMention] = []

    for m in NUM_PATTERN.finditer(cleaned):
        raw_num = m.group("num")
        val = _parse_float(raw_num)
        if val is None:
            continue

        prefix = m.group("prefix")
        unit = m.group("unit")
        # Ignore bare years like 2024..2030 when no unit is present
        if not unit and not prefix and 2020 <= val <= 2035 and float(val).is_integer():
            continue

        display_unit, _, mult, canon_unit = _normalize_unit(prefix, unit)
        raw_text = m.group(0).strip()
        canon_val = val * mult
        ctx = _extract_context(cleaned, m.start(), m.end())

        mentions.append(
            NumericMention(
                raw_text=raw_text,
                value=val,
                unit=display_unit,
                canonical_unit=canon_unit,
                canonical_value=canon_val,
                is_percentage=(canon_unit == "%"),
                context_tokens=ctx,
            )
        )
    return mentions


def _same_family(u1: str, u2: str) -> bool:
    if not u1 and not u2:
        return True
    if u1 == u2:
        return True
    f1 = UNIT_TABLE.get(u1.lower(), ("", 1.0, ""))[0]
    f2 = UNIT_TABLE.get(u2.lower(), ("", 1.0, ""))[0]
    return bool(f1 and f1 == f2)


def _approx_equal(a: float, b: float, tol: float) -> bool:
    if a == b:
        return True
    denom = max(abs(a), abs(b), 1.0)
    return abs(a - b) / denom <= tol


def _context_overlap(a: list[str], b: list[str]) -> float:
    if not a or not b:
        return 0.0
    sa, sb = set(a), set(b)
    return len(sa & sb) / max(len(sa | sb), 1)


def check_claim_numbers(
    claim_text: str,
    evidence_texts: Iterable[str],
    tolerance: float = 0.01,
) -> tuple[str, list[NumericIssue]]:
    """
    Compare numbers and units in a claim against concatenated cited evidence.

    Returns:
        (numeric_status, list[NumericIssue])
        numeric_status in {"NO_NUMBERS", "MATCH", "UNIT_MISMATCH", "MISMATCH", "UNSUPPORTED"}
    """
    claim_nums = extract_numbers(claim_text)
    if not claim_nums:
        return "NO_NUMBERS", []

    source_nums: list[NumericMention] = []
    for txt in evidence_texts:
        source_nums.extend(extract_numbers(txt))

    if not source_nums:
        issues = [
            NumericIssue(
                issue_type="UNSUPPORTED_NUMBER",
                claim_number=cm.raw_text,
                expected_number="",
                detail=f"Số liệu '{cm.raw_text}' không xuất hiện trong đoạn nguồn được trích dẫn.",
            )
            for cm in claim_nums
        ]
        return "UNSUPPORTED", issues

    issues: list[NumericIssue] = []
    has_unit_mismatch = False
    has_value_mismatch = False
    has_unsupported = False

    for cm in claim_nums:
        # 1. Exact or convertible canonical match in compatible unit family
        exact_match = False
        for sm in source_nums:
            if _same_family(cm.canonical_unit, sm.canonical_unit):
                if _approx_equal(cm.canonical_value, sm.canonical_value, tolerance):
                    exact_match = True
                    break
            elif not cm.canonical_unit and sm.canonical_unit:
                # Claim omitted unit (e.g. "đạt 94.2" vs "94.2%")
                if _approx_equal(cm.value, sm.value, tolerance):
                    exact_match = True
                    break
        if exact_match:
            continue

        # 2. Check for UNIT_MISMATCH: raw value matches source in same family, but unit differs!
        unit_err_src: NumericMention | None = None
        for sm in source_nums:
            if (
                cm.canonical_unit
                and sm.canonical_unit
                and cm.unit.lower() != sm.unit.lower()
                and _same_family(cm.canonical_unit, sm.canonical_unit)
                and _approx_equal(cm.value, sm.value, tolerance)
            ):
                unit_err_src = sm
                break

        if unit_err_src is not None:
            has_unit_mismatch = True
            issues.append(
                NumericIssue(
                    issue_type="UNIT_MISMATCH",
                    claim_number=cm.raw_text,
                    expected_number=unit_err_src.raw_text,
                    detail=(
                        f"Sai đơn vị đo: báo cáo ghi '{cm.raw_text}' "
                        f"nhưng nguồn gốc ghi '{unit_err_src.raw_text}'."
                    ),
                )
            )
            continue

        # 3. Look for closest source number in same unit/family (or overlapping context)
        same_family_cands = [
            sm for sm in source_nums
            if cm.canonical_unit and sm.canonical_unit and _same_family(cm.canonical_unit, sm.canonical_unit)
        ]
        if same_family_cands:
            best_src = max(
                same_family_cands,
                key=lambda sm: (
                    _context_overlap(cm.context_tokens, sm.context_tokens),
                    -abs(cm.canonical_value - sm.canonical_value) / max(abs(sm.canonical_value), 1.0),
                ),
            )
            has_value_mismatch = True
            issues.append(
                NumericIssue(
                    issue_type="VALUE_MISMATCH",
                    claim_number=cm.raw_text,
                    expected_number=best_src.raw_text,
                    detail=(
                        f"Sai lệch số liệu: báo cáo nêu '{cm.raw_text}', "
                        f"trong khi giá trị tương ứng ở nguồn là '{best_src.raw_text}'."
                    ),
                )
            )
            continue

        # 4. Bare number with strong context match against a different number in source
        ctx_cands = [
            (sm, _context_overlap(cm.context_tokens, sm.context_tokens))
            for sm in source_nums
        ]
        ctx_cands.sort(key=lambda pair: pair[1], reverse=True)
        if ctx_cands and ctx_cands[0][1] >= 0.15:
            best_src = ctx_cands[0][0]
            has_value_mismatch = True
            issues.append(
                NumericIssue(
                    issue_type="VALUE_MISMATCH",
                    claim_number=cm.raw_text,
                    expected_number=best_src.raw_text,
                    detail=(
                        f"Sai lệch số liệu theo ngữ cảnh: báo cáo nêu '{cm.raw_text}', "
                        f"nguồn gốc ghi '{best_src.raw_text}'."
                    ),
                )
            )
        else:
            has_unsupported = True
            issues.append(
                NumericIssue(
                    issue_type="UNSUPPORTED_NUMBER",
                    claim_number=cm.raw_text,
                    expected_number="",
                    detail=f"Không tìm thấy số liệu '{cm.raw_text}' trong đoạn nguồn được trích dẫn.",
                )
            )

    if not issues:
        return "MATCH", []
    if has_unit_mismatch:
        return "UNIT_MISMATCH", issues
    if has_value_mismatch:
        return "MISMATCH", issues
    if has_unsupported:
        return "UNSUPPORTED", issues
    return "MATCH", []
