"""CLI script to build and verify the corpus Vector + BM25 index."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.config import get_settings
from src.retrieval.index_store import CorpusIndex


def main() -> None:
    settings = get_settings()
    index = CorpusIndex(settings=settings)
    index.build_from_corpus(save=True)
    print(
        f"Index built successfully: {len(index.documents)} documents, "
        f"{len(index.chunks)} chunks, backend={index.embedding_engine.active_backend}, "
        f"dim={index.embeddings.shape[1] if index.embeddings.size else 0}"
    )


if __name__ == "__main__":
    main()
