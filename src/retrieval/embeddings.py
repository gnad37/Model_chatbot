"""Embedding engine supporting Gemini Neural Embeddings, HuggingFace, and zero-dependency NumPy TF-IDF."""

from __future__ import annotations

import json
import logging
import math
import re
import time
from collections import Counter
from pathlib import Path
from typing import Sequence

import httpx
import numpy as np

logger = logging.getLogger(__name__)

WORD_TOKEN_RE = re.compile(r"[A-Za-zÀ-ỹ0-9_.\-/%]+")


def _l2_normalize_rows(arr: np.ndarray) -> np.ndarray:
    if arr.size == 0:
        return arr.astype(np.float32)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    return (arr / np.maximum(norms, 1e-12)).astype(np.float32)


def _extract_features(text: str) -> Counter[str]:
    """Extract word unigrams, bigrams, and char_wb 3-4-grams for Vietnamese/technical text."""
    low = text.lower()
    raw_words = [w.strip(".,:;!?()[]{}\"'`") for w in WORD_TOKEN_RE.findall(low)]
    words = [w for w in raw_words if w]

    counts: Counter[str] = Counter()
    for w in words:
        counts[f"w:{w}"] += 1
        # Split underscore/hyphen technical identifiers so sub-parts also match
        if "_" in w or "-" in w:
            for part in re.split(r"[_\-]+", w):
                if len(part) >= 2:
                    counts[f"w:{part}"] += 1
        padded = f" {w} "
        for n in (3, 4):
            if len(padded) >= n:
                for i in range(len(padded) - n + 1):
                    counts[f"c:{padded[i : i + n]}"] += 1

    for i in range(len(words) - 1):
        counts[f"b:{words[i]}_{words[i + 1]}"] += 1

    return counts


class _NumpyTfidfModel:
    """Fast, deterministic Pure-NumPy sublinear TF-IDF vectorizer (no sklearn/joblib needed)."""

    def __init__(self, max_features: int = 4096) -> None:
        self.max_features = max_features
        self.vocab: dict[str, int] = {}
        self.idf: np.ndarray = np.zeros((0,), dtype=np.float32)

    def fit_transform(self, texts: Sequence[str]) -> np.ndarray:
        n_docs = len(texts)
        if n_docs == 0:
            return np.zeros((0, 1), dtype=np.float32)

        doc_counters = [_extract_features(t) for t in texts]
        df: Counter[str] = Counter()
        for cnt in doc_counters:
            for term in cnt.keys():
                df[term] += 1

        # Prefer word & bigram terms, then highest DF character n-grams up to max_features
        sorted_terms = sorted(
            df.keys(),
            key=lambda term: (-df[term], 0 if term.startswith(("w:", "b:")) else 1, term),
        )[: self.max_features]

        self.vocab = {term: idx for idx, term in enumerate(sorted_terms)}
        n_feats = max(len(self.vocab), 1)
        self.idf = np.ones((n_feats,), dtype=np.float32)
        for term, idx in self.vocab.items():
            self.idf[idx] = math.log((1.0 + n_docs) / (1.0 + df[term])) + 1.0

        return self._vectorize_counters(doc_counters)

    def transform(self, texts: Sequence[str]) -> np.ndarray:
        if not self.vocab:
            raise RuntimeError("TF-IDF model must be fitted before transforming queries.")
        doc_counters = [_extract_features(t) for t in texts]
        return self._vectorize_counters(doc_counters)

    def _vectorize_counters(self, doc_counters: list[Counter[str]]) -> np.ndarray:
        n_docs = len(doc_counters)
        n_feats = max(len(self.vocab), 1)
        mat = np.zeros((n_docs, n_feats), dtype=np.float32)
        for row_idx, cnt in enumerate(doc_counters):
            for term, tf in cnt.items():
                col_idx = self.vocab.get(term)
                if col_idx is not None and tf > 0:
                    mat[row_idx, col_idx] = (1.0 + math.log(tf)) * float(self.idf[col_idx])
        return _l2_normalize_rows(mat)

    def to_dict(self) -> dict:
        return {
            "max_features": self.max_features,
            "vocab": self.vocab,
            "idf": [round(float(x), 6) for x in self.idf.tolist()],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "_NumpyTfidfModel":
        obj = cls(max_features=int(data.get("max_features", 4096)))
        obj.vocab = {str(k): int(v) for k, v in data["vocab"].items()}
        obj.idf = np.asarray(data["idf"], dtype=np.float32)
        return obj


def _hf_available_and_ready(model_name: str, allow_download: bool) -> bool:
    try:
        import sentence_transformers  # noqa: F401
    except Exception:
        return False

    if allow_download:
        return True

    try:
        from sentence_transformers import SentenceTransformer

        SentenceTransformer(model_name, local_files_only=True)
        return True
    except Exception:
        return False


class EmbeddingEngine:
    """Unified L2-normalized embedding engine for Vietnamese/English technical text."""

    def __init__(
        self,
        backend: str = "auto",
        model_name: str = "intfloat/multilingual-e5-small",
        allow_download: bool = False,
        svd_dim: int = 256,
        gemini_api_key: str = "",
        gemini_embedding_model: str = "gemini-embedding-001",
        gemini_embedding_dim: int = 768,
    ) -> None:
        self.requested_backend = backend
        self.model_name = model_name
        self.allow_download = allow_download
        self.svd_dim = svd_dim
        self.gemini_api_key = gemini_api_key.strip()
        self.gemini_embedding_model = gemini_embedding_model
        self.gemini_embedding_dim = gemini_embedding_dim

        self._hf_model = None
        self._tfidf: _NumpyTfidfModel | None = None
        self._query_cache: dict[str, np.ndarray] = {}
        self._gemini_blocked_until: float = 0.0

        if backend == "gemini":
            self.active_backend = "gemini" if self.gemini_api_key else "tfidf_svd"
        elif backend == "huggingface":
            self.active_backend = "huggingface"
        elif backend == "tfidf_svd":
            self.active_backend = "tfidf_svd"
        else:
            if _hf_available_and_ready(model_name, allow_download):
                self.active_backend = "huggingface"
            else:
                self.active_backend = "tfidf_svd"

    def effective_model_name(self) -> str:
        if self.active_backend == "gemini":
            return self.gemini_embedding_model
        if self.active_backend == "huggingface":
            return self.model_name
        return "numpy_tfidf"

    def _ensure_hf_model(self):
        if self._hf_model is None:
            from sentence_transformers import SentenceTransformer

            self._hf_model = SentenceTransformer(
                self.model_name,
                local_files_only=not self.allow_download,
            )
        return self._hf_model

    def _is_e5(self) -> bool:
        return "e5" in self.model_name.lower()

    def _encode_gemini(self, texts: list[str], task_type: str) -> np.ndarray:
        """Encode texts in batches via Gemini batchEmbedContents and L2-normalize."""
        if time.monotonic() < self._gemini_blocked_until:
            raise RuntimeError("Gemini embedding cooldown active after 429 rate limit")

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.gemini_embedding_model}:batchEmbedContents"
        )
        headers = {
            "x-goog-api-key": self.gemini_api_key,
            "Content-Type": "application/json",
        }
        all_vecs: list[list[float]] = []
        batch_size = 50
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            requests_payload = [
                {
                    "model": f"models/{self.gemini_embedding_model}",
                    "content": {"parts": [{"text": t[:6000]}]},
                    "taskType": task_type,
                    "outputDimensionality": self.gemini_embedding_dim,
                }
                for t in batch
            ]
            last_exc: Exception | None = None
            for attempt in range(2):
                try:
                    resp = httpx.post(
                        url,
                        headers=headers,
                        json={"requests": requests_payload},
                        timeout=20.0,
                    )
                    if resp.status_code in (429, 503):
                        if resp.status_code == 429:
                            self._gemini_blocked_until = time.monotonic() + 30.0
                        if attempt < 1:
                            time.sleep(1.5 * (2 ** attempt))
                            continue
                        raise RuntimeError(f"Gemini embedding HTTP {resp.status_code}")
                    resp.raise_for_status()
                    data = resp.json()
                    embs = data.get("embeddings", [])
                    if len(embs) != len(batch):
                        raise RuntimeError(f"Expected {len(batch)} embeddings, got {len(embs)}")
                    all_vecs.extend(e["values"] for e in embs)
                    last_exc = None
                    break
                except Exception as exc:
                    last_exc = exc
                    if attempt < 1 and "429" not in str(exc):
                        time.sleep(1.5)
                    else:
                        break
            if last_exc is not None:
                raise last_exc

        return _l2_normalize_rows(np.asarray(all_vecs, dtype=np.float32))

    def fit_passages(self, passages: Sequence[str]) -> np.ndarray:
        """Fit embedding pipeline (if TF-IDF) and encode all passages into L2-normalized vectors."""
        texts = list(passages)
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)

        if self.active_backend == "gemini":
            try:
                return self._encode_gemini(texts, task_type="RETRIEVAL_DOCUMENT")
            except Exception as exc:
                logger.warning("Gemini embedding failed (%s); falling back to tfidf_svd.", exc)
                self.active_backend = "tfidf_svd"

        if self.active_backend == "huggingface":
            try:
                model = self._ensure_hf_model()
                prefixed = [f"passage: {t}" for t in texts] if self._is_e5() else texts
                vecs = model.encode(prefixed, normalize_embeddings=True, show_progress_bar=False)
                return np.asarray(vecs, dtype=np.float32)
            except Exception as exc:
                logger.warning("HuggingFace embedding failed (%s); falling back to tfidf_svd.", exc)
                self.active_backend = "tfidf_svd"

        self._tfidf = _NumpyTfidfModel(max_features=4096)
        return self._tfidf.fit_transform(texts)

    def encode_queries(self, queries: Sequence[str]) -> np.ndarray:
        """Encode one or more query/claim strings into the same normalized vector space."""
        texts = list(queries)
        if not texts:
            return np.zeros((0, 1), dtype=np.float32)

        if self.active_backend == "gemini":
            missing = [t for t in texts if t not in self._query_cache]
            if missing:
                unique_missing = list(dict.fromkeys(missing))
                vecs = self._encode_gemini(unique_missing, task_type="RETRIEVAL_QUERY")
                if len(self._query_cache) > 1500:
                    self._query_cache.clear()
                for t, v in zip(unique_missing, vecs):
                    self._query_cache[t] = v
            return np.vstack([self._query_cache[t] for t in texts]).astype(np.float32)

        if self.active_backend == "huggingface":
            model = self._ensure_hf_model()
            prefixed = [f"query: {t}" for t in texts] if self._is_e5() else texts
            vecs = model.encode(prefixed, normalize_embeddings=True, show_progress_bar=False)
            return np.asarray(vecs, dtype=np.float32)

        if self._tfidf is None:
            raise RuntimeError("TF-IDF EmbeddingEngine must be fitted before encoding queries.")
        return self._tfidf.transform(texts)

    def cosine_similarity_texts(self, text_a: str, text_b: str) -> float:
        """Compute cosine similarity between two texts."""
        if self.active_backend == "tfidf_svd" and self._tfidf is None:
            vecs = _NumpyTfidfModel(max_features=1024).fit_transform([text_a, text_b])
            return max(0.0, min(1.0, float(np.dot(vecs[0], vecs[1]))))

        vecs = self.encode_queries([text_a, text_b])
        sim = float(np.dot(vecs[0], vecs[1]))
        return max(0.0, min(1.0, sim))

    def save_state(self, path: Path) -> None:
        if self.active_backend == "tfidf_svd" and self._tfidf is not None:
            path.write_text(json.dumps(self._tfidf.to_dict(), ensure_ascii=False), encoding="utf-8")

    def load_state(self, path: Path) -> bool:
        if not path.exists():
            return False
        data = json.loads(path.read_text(encoding="utf-8"))
        self._tfidf = _NumpyTfidfModel.from_dict(data)
        return True
