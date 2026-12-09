"""Tests for table-preserving chunking and Hybrid RRF vs Dense Baseline retrieval."""

from __future__ import annotations

from pathlib import Path

from src.config import Settings
from src.ingestion.chunker import chunk_document
from src.ingestion.loader import load_corpus_documents
from src.retrieval.embeddings import EmbeddingEngine
from src.retrieval.index_store import CorpusIndex
from src.retrieval.retriever import BaselineRetriever, ProposedHybridRetriever
from src.schemas import RawDocument


def test_table_preserving_chunking_keeps_table_intact():
    doc = RawDocument(
        doc_id="DOC99",
        title="Test Technical Spec",
        content=(
            "# Test Technical Spec\n\n"
            "## 1. Giới thiệu\n"
            "Đây là đoạn mô tả ngắn về hệ thống kiểm thử tự động.\n\n"
            "## 2. Bảng kết quả\n"
            "| Cấu hình | VRAM | Độ trễ | Tốc độ |\n"
            "| :--- | :--- | :--- | :--- |\n"
            "| Q4_K_M | 4.8 GB | 215 ms | 38.4 tok/s |\n"
            "| FP16 | 14.4 GB | 1840 ms | 4.6 tok/s |\n"
        ),
    )
    chunks = chunk_document(doc, target_chars=300, overlap_chars=50)
    assert len(chunks) >= 2
    assert chunks[0].chunk_id == "DOC99_C01"
    table_chunks = [c for c in chunks if c.has_table]
    assert len(table_chunks) == 1
    assert "| Q4_K_M | 4.8 GB | 215 ms | 38.4 tok/s |" in table_chunks[0].text
    assert "| FP16 | 14.4 GB | 1840 ms | 4.6 tok/s |" in table_chunks[0].text


def test_corpus_loads_and_hybrid_retrieves_exact_id(tmp_path: Path):
    settings = Settings(
        embedding_backend="tfidf_svd",
        nli_backend="heuristic",
        index_dir=tmp_path / "index",
    )
    emb = EmbeddingEngine(backend="tfidf_svd")
    index = CorpusIndex(settings=settings, embedding_engine=emb)
    index.build_from_corpus(save=False)

    assert len(index.documents) >= 20
    assert len(index.chunks) >= 50

    base_ret = BaselineRetriever(index=index, top_k=4)
    prop_ret = ProposedHybridRetriever(index=index, top_k=6)

    query = "So sánh Q4_K_M và FP16 về VRAM và độ trễ TTFT trên RTX 3050 6GB trong DOC02"
    b_res = base_ret.retrieve(query)
    p_res = prop_ret.retrieve(query)

    assert len(b_res) == 4
    assert len(p_res) == 6
    assert any(rc.chunk.doc_id == "DOC02" for rc in p_res)
