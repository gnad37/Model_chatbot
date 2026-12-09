"""Embedding engine supporting Gemini Neural Embeddings, HuggingFace, and TF-IDF+SVD fallback."""

from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Sequence

import httpx
import joblib
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion
from sklearn.preprocessing import normalize

logger = logging.getLogger(__name__)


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
        self._vectorizer: FeatureUnion | None = None
        self._svd: TruncatedSVD | None = None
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
        return "tfidf_svd"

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

        arr = np.asarray(all_vecs, dtype=np.float32)
        return np.asarray(normalize(arr, norm="l2", axis=1), dtype=np.float32)

    def fit_passages(self, passages: Sequence[str]) -> np.ndarray:
        """Fit embedding pipeline (if TF-IDF+SVD) and encode all passages into L2-normalized vectors."""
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

        # TF-IDF (word + char_wb) + optional TruncatedSVD fallback
        self._vectorizer = FeatureUnion(
            transformer_list=[
                (
                    "word",
                    TfidfVectorizer(
                        ngram_range=(1, 2),
                        sublinear_tf=True,
                        token_pattern=r"(?u)\b[A-Za-zÀ-ỹ0-9_.\-/%]+\b",
                    ),
                ),
                (
                    "char",
                    TfidfVectorizer(
                        analyzer="char_wb",
                        ngram_range=(3, 5),
                        sublinear_tf=True,
                        min_df=1,
                    ),
                ),
            ]
        )
        sparse_mat = self._vectorizer.fit_transform(texts)
        n_samples, n_features = sparse_mat.shape

        if n_samples >= 12 and n_features > 32:
            n_comp = min(self.svd_dim, n_samples - 1, n_features - 1)
            self._svd = TruncatedSVD(n_components=n_comp, random_state=42)
            dense = self._svd.fit_transform(sparse_mat)
        else:
            self._svd = None
            dense = sparse_mat.toarray()

        normed = normalize(dense, norm="l2", axis=1)
        return np.asarray(normed, dtype=np.float32)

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

        if self._vectorizer is None:
            raise RuntimeError("TF-IDF EmbeddingEngine must be fitted before encoding queries.")
        sparse_mat = self._vectorizer.transform(texts)
        dense = self._svd.transform(sparse_mat) if self._svd is not None else sparse_mat.toarray()
        normed = normalize(dense, norm="l2", axis=1)
        return np.asarray(normed, dtype=np.float32)

    def cosine_similarity_texts(self, text_a: str, text_b: str) -> float:
        """Compute cosine similarity between two texts."""
        if self.active_backend == "tfidf_svd" and self._vectorizer is None:
            vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5))
            mat = vec.fit_transform([text_a, text_b])
            sim = float((mat[0] @ mat[1].T).toarray()[0, 0])
            return max(0.0, min(1.0, sim))

        vecs = self.encode_queries([text_a, text_b])
        sim = float(np.dot(vecs[0], vecs[1]))
        return max(0.0, min(1.0, sim))

    def save_state(self, path: Path) -> None:
        if self.active_backend == "tfidf_svd" and self._vectorizer is not None:
            joblib.dump({"vectorizer": self._vectorizer, "svd": self._svd}, path)

    def load_state(self, path: Path) -> bool:
        if not path.exists():
            return False
        state = joblib.load(path)
        self._vectorizer = state["vectorizer"]
        self._svd = state["svd"]
        return True
