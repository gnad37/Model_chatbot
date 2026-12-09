"""Corpus index persistence (chunks metadata, dense embeddings, and BM25 index)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from src.config import Settings, get_settings
from src.ingestion.chunker import chunk_corpus
from src.ingestion.loader import load_corpus_documents
from src.retrieval.embeddings import EmbeddingEngine
from src.schemas import ChunkRecord, DocumentMeta, RawDocument


TOKEN_RE = re.compile(r"[A-Za-zÀ-ỹ0-9_.\-%/]+")


def tokenize_technical(text: str) -> list[str]:
    """Tokenize Vietnamese & technical text while keeping metrics, units, and IDs intact."""
    raw_tokens = TOKEN_RE.findall(text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        clean = tok.strip(".,:;!?()[]{}\"'`")
        if not clean:
            continue
        tokens.append(clean)
        # Also index sub-parts of underscore/hyphen compound IDs (e.g. q4_k_m -> q4, k, m)
        if "_" in clean or "-" in clean:
            for part in re.split(r"[_\-]+", clean):
                if len(part) >= 2:
                    tokens.append(part)
    return tokens


class CorpusIndex:
    """In-memory and disk-persisted index for chunks, dense vectors, and BM25."""

    def __init__(
        self,
        settings: Settings | None = None,
        embedding_engine: EmbeddingEngine | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.embedding_engine = embedding_engine or EmbeddingEngine(
            backend=self.settings.embedding_backend,
            model_name=self.settings.embedding_model,
            allow_download=self.settings.allow_model_download,
            gemini_api_key=self.settings.gemini_api_key,
            gemini_embedding_model=self.settings.gemini_embedding_model,
            gemini_embedding_dim=self.settings.gemini_embedding_dim,
        )
        self.documents: list[DocumentMeta] = []
        self.chunks: list[ChunkRecord] = []
        self.chunk_map: dict[str, ChunkRecord] = {}
        self.chunk_idx_map: dict[str, int] = {}
        self.embeddings: np.ndarray = np.zeros((0, 1), dtype=np.float32)
        self.bm25: BM25Okapi | None = None

    def _populate_from_raw_documents(self, raw_docs: list[RawDocument]) -> None:
        """Chunk raw documents in-memory and build dense + BM25 indices without touching disk."""
        self.chunks = chunk_corpus(
            raw_docs,
            target_chars=self.settings.chunk_target_chars,
            overlap_chars=self.settings.chunk_overlap_chars,
        )
        self.chunk_map = {c.chunk_id: c for c in self.chunks}
        self.chunk_idx_map = {c.chunk_id: idx for idx, c in enumerate(self.chunks)}

        counts_per_doc: dict[str, int] = {}
        for ch in self.chunks:
            counts_per_doc[ch.doc_id] = counts_per_doc.get(ch.doc_id, 0) + 1

        self.documents = [
            DocumentMeta(
                doc_id=d.doc_id,
                title=d.title,
                category=d.category,
                version=d.version,
                date=d.date,
                source_path=d.source_path,
                chunk_count=counts_per_doc.get(d.doc_id, 0),
            )
            for d in raw_docs
        ]

        texts = [f"{c.doc_title}\n{c.text}" for c in self.chunks]
        self.embeddings = self.embedding_engine.fit_passages(texts)

        tokenized_corpus = [tokenize_technical(t) for t in texts]
        self.bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

    @classmethod
    def from_raw_documents(
        cls,
        raw_docs: list[RawDocument],
        settings: Settings | None = None,
    ) -> "CorpusIndex":
        """Build an ephemeral, stateless in-memory index for user-supplied source text."""
        cfg = settings or get_settings()
        fast_engine = EmbeddingEngine(backend="tfidf_svd", allow_download=False)
        obj = cls(settings=cfg, embedding_engine=fast_engine)
        obj._populate_from_raw_documents(raw_docs)
        return obj

    def build_from_corpus(self, save: bool = True) -> None:
        """Load all corpus files (plus uploaded docs if separate), chunk, fit embeddings + BM25."""
        raw_docs = load_corpus_documents(self.settings.corpus_dir)
        upload_dir = getattr(self.settings, "upload_corpus_dir", self.settings.corpus_dir)
        if upload_dir != self.settings.corpus_dir and upload_dir.exists():
            seen_ids = {d.doc_id for d in raw_docs}
            for extra_doc in load_corpus_documents(upload_dir):
                if extra_doc.doc_id not in seen_ids:
                    raw_docs.append(extra_doc)
                    seen_ids.add(extra_doc.doc_id)
        self._populate_from_raw_documents(raw_docs)

        if save:
            self.save()

    def save(self) -> None:
        """Persist index artifacts to data/index/."""
        idx_dir = self.settings.index_dir
        idx_dir.mkdir(parents=True, exist_ok=True)

        chunks_payload = [c.model_dump() for c in self.chunks]
        (idx_dir / "chunks.json").write_text(
            json.dumps(chunks_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        docs_payload = [d.model_dump() for d in self.documents]
        (idx_dir / "docs.json").write_text(
            json.dumps(docs_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        np.save(idx_dir / "embeddings.npy", self.embeddings)
        self.embedding_engine.save_state(idx_dir / "tfidf_state.json")

        meta = {
            "doc_count": len(self.documents),
            "chunk_count": len(self.chunks),
            "embedding_backend": self.embedding_engine.active_backend,
            "embedding_model": self.embedding_engine.effective_model_name(),
            "embedding_dim": int(self.embeddings.shape[1]) if self.embeddings.size else 0,
        }
        (idx_dir / "meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load_or_build(self) -> None:
        """Load persisted index if compatible with current backend, otherwise rebuild."""
        idx_dir = self.settings.index_dir
        chunks_path = idx_dir / "chunks.json"
        docs_path = idx_dir / "docs.json"
        emb_path = idx_dir / "embeddings.npy"
        meta_path = idx_dir / "meta.json"

        if chunks_path.exists() and docs_path.exists() and emb_path.exists() and meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            backend_ok = meta.get("embedding_backend") == self.embedding_engine.active_backend
            model_ok = meta.get("embedding_model") == self.embedding_engine.effective_model_name()
            dim_ok = (
                self.embedding_engine.active_backend != "gemini"
                or meta.get("embedding_dim") == self.embedding_engine.gemini_embedding_dim
            )
            if backend_ok and model_ok and dim_ok:
                raw_chunks = json.loads(chunks_path.read_text(encoding="utf-8"))
                raw_docs = json.loads(docs_path.read_text(encoding="utf-8"))
                self.chunks = [ChunkRecord(**c) for c in raw_chunks]
                self.documents = [DocumentMeta(**d) for d in raw_docs]
                self.chunk_map = {c.chunk_id: c for c in self.chunks}
                self.chunk_idx_map = {c.chunk_id: idx for idx, c in enumerate(self.chunks)}
                self.embeddings = np.load(emb_path)

                texts = [f"{c.doc_title}\n{c.text}" for c in self.chunks]
                tokenized_corpus = [tokenize_technical(t) for t in texts]
                self.bm25 = BM25Okapi(tokenized_corpus) if tokenized_corpus else None

                if self.embedding_engine.active_backend == "tfidf_svd":
                    loaded_state = self.embedding_engine.load_state(idx_dir / "tfidf_state.json")
                    if not loaded_state:
                        self.embeddings = self.embedding_engine.fit_passages(texts)
                return

        self.build_from_corpus(save=True)

    def get_chunk(self, chunk_id: str) -> ChunkRecord | None:
        return self.chunk_map.get(chunk_id)

    def get_chunk_embedding(self, chunk_id: str) -> np.ndarray | None:
        idx = self.chunk_idx_map.get(chunk_id)
        if idx is None or idx >= len(self.embeddings):
            return None
        return self.embeddings[idx]
