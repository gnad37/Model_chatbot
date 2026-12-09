"""Natural Language Inference (NLI) checker supporting HuggingFace mDeBERTa and heuristic fallback."""

from __future__ import annotations

import logging
import re

from src.verification.numeric_checker import check_claim_numbers

logger = logging.getLogger(__name__)

VN_STOPWORDS = {
    "và", "là", "của", "các", "những", "cho", "với", "trong", "trên", "dưới",
    "từ", "đến", "tại", "khi", "này", "đó", "được", "bị", "theo", "như", "về",
    "một", "hai", "ba", "bốn", "năm", "thì", "mà", "nên", "vì", "do", "bằng",
    "rất", "khá", "hơn", "nhất", "cùng", "đã", "đang", "sẽ", "có", "thể",
    "the", "and", "for", "with", "from", "into", "that", "this", "are", "was",
}

ANTONYM_GROUPS = [
    ({"tăng", "cao hơn", "nhiều hơn", "vượt", "nhanh hơn", "lớn hơn", "đắt hơn"},
     {"giảm", "thấp hơn", "ít hơn", "kém", "chậm hơn", "nhỏ hơn", "rẻ hơn"}),
    ({"bật", "kích hoạt", "sử dụng", "hỗ trợ"},
     {"tắt", "loại bỏ", "không hỗ trợ", "bỏ qua"}),
    ({"tốt nhất", "cao nhất", "thấp nhất"},
     set()),
]

NEGATION_MARKERS = ("không ", "chưa ", "không hề ", "hoàn toàn loại bỏ", "không cần ")


def _hf_nli_ready(model_name: str, allow_download: bool) -> bool:
    try:
        import transformers  # noqa: F401
        import torch  # noqa: F401
    except Exception:
        return False

    if allow_download:
        return True

    try:
        from transformers import AutoTokenizer

        AutoTokenizer.from_pretrained(model_name, local_files_only=True)
        return True
    except Exception:
        return False


def _content_tokens(text: str) -> set[str]:
    clean = text.replace("|", " ")
    toks = re.findall(r"[A-Za-zÀ-ỹ0-9_.\-%]+", clean.lower())
    return {t.strip(".,:;!?()[]{}\"'`") for t in toks if len(t) >= 2 and t not in VN_STOPWORDS}


def _best_aligned_sentence(premise: str, hypothesis: str) -> str:
    """Find the single sentence or table row in premise most aligned with hypothesis."""
    h_toks = _content_tokens(hypothesis)
    if not h_toks:
        return premise
    segments = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+", premise) if len(s.strip()) >= 12]
    if not segments:
        return premise

    best_seg = segments[0]
    best_overlap = -1.0
    for seg in segments:
        s_toks = _content_tokens(seg)
        overlap = len(h_toks & s_toks) / max(len(h_toks), 1)
        if overlap > best_overlap:
            best_overlap = overlap
            best_seg = seg
    return best_seg if best_overlap >= 0.25 else premise


def _has_directional_contradiction(premise: str, hypothesis: str) -> bool:
    aligned = _best_aligned_sentence(premise, hypothesis)
    p_low = f" {aligned.lower()} "
    h_low = f" {hypothesis.lower()} "

    # Check antonym flips on the aligned evidence sentence
    for group_a, group_b in ANTONYM_GROUPS:
        if not group_b:
            continue
        p_in_a = any(w in p_low for w in group_a)
        p_in_b = any(w in p_low for w in group_b)
        h_in_a = any(w in h_low for w in group_a)
        h_in_b = any(w in h_low for w in group_b)
        if (p_in_a and not p_in_b and h_in_b and not h_in_a) or (
            p_in_b and not p_in_a and h_in_a and not h_in_b
        ):
            return True

    # Check negation polarity inversion only against the aligned evidence sentence
    p_neg = any(m in p_low for m in NEGATION_MARKERS)
    h_neg = any(m in h_low for m in NEGATION_MARKERS)
    if p_neg != h_neg:
        p_toks = _content_tokens(aligned)
        h_toks = _content_tokens(hypothesis)
        if len(p_toks & h_toks) >= 4:
            if not ("không" in h_low and "không" in p_low):
                return True
    return False


class NLIChecker:
    """Natural Language Inference evaluator returning entailment/neutral/contradiction scores."""

    def __init__(
        self,
        backend: str = "auto",
        model_name: str = "MoritzLaurer/mDeBERTa-v3-base-mnli-xnli",
        allow_download: bool = False,
    ) -> None:
        self.requested_backend = backend
        self.model_name = model_name
        self.allow_download = allow_download
        self._pipeline = None

        if backend == "huggingface":
            self.active_backend = "huggingface"
        elif backend == "heuristic":
            self.active_backend = "heuristic"
        else:
            self.active_backend = (
                "huggingface" if _hf_nli_ready(model_name, allow_download) else "heuristic"
            )

    def _ensure_pipeline(self):
        if self._pipeline is None:
            from transformers import AutoModelForSequenceClassification, AutoTokenizer, pipeline

            tokenizer = AutoTokenizer.from_pretrained(
                self.model_name, local_files_only=not self.allow_download
            )
            model = AutoModelForSequenceClassification.from_pretrained(
                self.model_name, local_files_only=not self.allow_download
            )
            self._pipeline = pipeline(
                "text-classification",
                model=model,
                tokenizer=tokenizer,
                top_k=None,
                truncation=True,
                max_length=512,
            )
        return self._pipeline

    def predict(self, premise: str, hypothesis: str) -> tuple[str, dict[str, float]]:
        """
        Evaluate whether `premise` supports `hypothesis`.

        Returns:
            (label, {"entailment": p1, "neutral": p2, "contradiction": p3})
        """
        if not premise.strip() or not hypothesis.strip():
            return "neutral", {"entailment": 0.1, "neutral": 0.8, "contradiction": 0.1}

        if self.active_backend == "huggingface":
            try:
                clf = self._ensure_pipeline()
                raw = clf({"text": premise[:1800], "text_pair": hypothesis[:500]})
                items = raw[0] if isinstance(raw, list) and raw and isinstance(raw[0], list) else raw
                scores = {"entailment": 0.0, "neutral": 0.0, "contradiction": 0.0}
                for item in items:
                    lbl = item["label"].lower()
                    if "entail" in lbl:
                        scores["entailment"] = float(item["score"])
                    elif "contra" in lbl:
                        scores["contradiction"] = float(item["score"])
                    else:
                        scores["neutral"] = float(item["score"])
                best = max(scores, key=lambda k: scores[k])
                return best, scores
            except Exception as exc:
                logger.warning("HuggingFace NLI failed (%s); falling back to heuristic.", exc)
                self.active_backend = "heuristic"

        return self._heuristic_predict(premise, hypothesis)

    def _heuristic_predict(self, premise: str, hypothesis: str) -> tuple[str, dict[str, float]]:
        p_toks = _content_tokens(premise)
        h_toks = _content_tokens(hypothesis)
        if not h_toks:
            return "neutral", {"entailment": 0.2, "neutral": 0.7, "contradiction": 0.1}

        coverage = len(h_toks & p_toks) / max(len(h_toks), 1)
        num_status, _ = check_claim_numbers(hypothesis, [premise])
        dir_contra = _has_directional_contradiction(premise, hypothesis)

        # Strong contradiction signals
        if num_status in ("MISMATCH", "UNIT_MISMATCH") or dir_contra:
            contra = min(0.92, 0.58 + 0.30 * coverage)
            entail = max(0.04, 0.20 * (1.0 - contra))
            neutral = max(0.04, 1.0 - contra - entail)
            scores = {
                "entailment": round(entail, 4),
                "neutral": round(neutral, 4),
                "contradiction": round(contra, 4),
            }
            return "contradiction", scores

        # Numeric match + reasonable lexical coverage -> Entailment
        if num_status == "MATCH" and coverage >= 0.30:
            entail = min(0.95, 0.52 + 0.45 * coverage)
            neutral = max(0.03, (1.0 - entail) * 0.80)
            contra = max(0.02, 1.0 - entail - neutral)
            scores = {
                "entailment": round(entail, 4),
                "neutral": round(neutral, 4),
                "contradiction": round(contra, 4),
            }
            return "entailment", scores

        # Pure qualitative claim with high token overlap
        if num_status == "NO_NUMBERS" and coverage >= 0.46:
            entail = min(0.90, 0.40 + 0.55 * coverage)
            neutral = max(0.05, (1.0 - entail) * 0.80)
            contra = max(0.02, 1.0 - entail - neutral)
            scores = {
                "entailment": round(entail, 4),
                "neutral": round(neutral, 4),
                "contradiction": round(contra, 4),
            }
            return "entailment", scores

        # Extrinsic or ungrounded claims
        if num_status == "UNSUPPORTED" or coverage < 0.35:
            neutral = min(0.86, 0.55 + 0.30 * (1.0 - coverage))
            entail = max(0.08, (1.0 - neutral) * 0.65)
            contra = max(0.04, 1.0 - neutral - entail)
            scores = {
                "entailment": round(entail, 4),
                "neutral": round(neutral, 4),
                "contradiction": round(contra, 4),
            }
            return "neutral", scores

        # Borderline support
        entail = round(0.45 + 0.25 * coverage, 4)
        neutral = round(max(0.05, 0.92 - entail), 4)
        contra = round(max(0.02, 1.0 - entail - neutral), 4)
        best = "entailment" if entail >= neutral else "neutral"
        return best, {"entailment": entail, "neutral": neutral, "contradiction": contra}
