"""Baseline Dense Retriever vs Proposed Hybrid (BM25 + Dense + RRF) Retriever."""

from __future__ import annotations

import numpy as np

from src.retrieval.index_store import CorpusIndex, tokenize_technical
from src.schemas import RetrievedChunk


METRIC_HINT_KEYWORDS = {
    "bảng", "số liệu", "thông số", "độ trễ", "tốc độ", "vram", "ram", "chi phí",
    "tỷ lệ", "benchmark", "so sánh", "hiệu năng", "p95", "p99", "recall", "precision",
    "f1", "mttv", "tco", "teds", "vmlu", "qps", "req/s", "tok/s", "ms", "gb", "%",
}


class BaselineRetriever:
    """Standard single-signal dense cosine Top-K retriever without metadata fusion."""

    def __init__(self, index: CorpusIndex, top_k: int = 4) -> None:
        self.index = index
        self.top_k = top_k

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        if not self.index.chunks:
            return []

        k = top_k or self.top_k
        q_vec = self.index.embedding_engine.encode_queries([query])[0]
        dense_scores = np.dot(self.index.embeddings, q_vec)

        top_indices = np.argsort(dense_scores)[::-1][:k]
        results: list[RetrievedChunk] = []
        for rank, idx in enumerate(top_indices, start=1):
            score = float(dense_scores[idx])
            results.append(
                RetrievedChunk(
                    chunk=self.index.chunks[int(idx)],
                    score=score,
                    bm25_score=0.0,
                    dense_score=score,
                    rank=rank,
                )
            )
        return results


class ProposedHybridRetriever:
    """Hybrid BM25 + Dense Cosine fused with Reciprocal Rank Fusion (RRF) + table/entity boost."""

    def __init__(self, index: CorpusIndex, top_k: int = 6, rrf_k: int = 60) -> None:
        self.index = index
        self.top_k = top_k
        self.rrf_k = rrf_k

    def retrieve(self, query: str, top_k: int | None = None) -> list[RetrievedChunk]:
        n = len(self.index.chunks)
        if n == 0:
            return []

        k = top_k or self.top_k
        q_vec = self.index.embedding_engine.encode_queries([query])[0]
        dense_scores = np.dot(self.index.embeddings, q_vec)

        q_tokens = tokenize_technical(query)
        if self.index.bm25 is not None and q_tokens:
            bm25_scores = np.asarray(self.index.bm25.get_scores(q_tokens), dtype=np.float32)
        else:
            bm25_scores = np.zeros(n, dtype=np.float32)

        dense_order = np.argsort(dense_scores)[::-1]
        bm25_order = np.argsort(bm25_scores)[::-1]

        dense_ranks = np.empty(n, dtype=np.int32)
        bm25_ranks = np.empty(n, dtype=np.int32)
        for r, idx in enumerate(dense_order, start=1):
            dense_ranks[idx] = r
        for r, idx in enumerate(bm25_order, start=1):
            bm25_ranks[idx] = r

        q_tok_set = set(q_tokens)
        wants_metrics = bool(q_tok_set & METRIC_HINT_KEYWORDS)

        # Compute RRF score + light lexical & table boost
        fused_scores = np.zeros(n, dtype=np.float32)
        for idx, ch in enumerate(self.index.chunks):
            rrf = (1.0 / (self.rrf_k + int(dense_ranks[idx]))) + (1.0 / (self.rrf_k + int(bm25_ranks[idx])))
            # Boost exact doc_id mention (e.g. DOC01) or rich table chunks when metrics are requested
            doc_boost = 0.015 if ch.doc_id.lower() in q_tok_set else 0.0
            table_boost = 0.004 if (wants_metrics and ch.has_table) else 0.0
            fused_scores[idx] = rrf + doc_boost + table_boost

        top_indices = np.argsort(fused_scores)[::-1][:k]

        # Normalize dense+bm25 for display interpretability while sorting by RRF
        max_bm25 = float(np.max(bm25_scores)) if np.max(bm25_scores) > 0 else 1.0
        results: list[RetrievedChunk] = []
        for rank, idx in enumerate(top_indices, start=1):
            i = int(idx)
            results.append(
                RetrievedChunk(
                    chunk=self.index.chunks[i],
                    score=float(fused_scores[i]),
                    bm25_score=float(bm25_scores[i] / max_bm25),
                    dense_score=float(dense_scores[i]),
                    rank=rank,
                )
            )
        return results
