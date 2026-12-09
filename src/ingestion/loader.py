"""Load technical reference documents (.md, .txt, .pdf) with metadata extraction."""

from __future__ import annotations

import re
from pathlib import Path
from pypdf import PdfReader

from src.schemas import RawDocument


FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, str], str]:
    """Extract simple key: value metadata block from top of Markdown files."""
    match = FRONTMATTER_RE.match(raw_text)
    if not match:
        return {}, raw_text

    meta: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip().lower()] = val.strip().strip('"').strip("'")
    body = raw_text[match.end() :].strip()
    return meta, body


def _infer_doc_id(path: Path, index_fallback: int) -> str:
    m = re.match(r"^(DOC\d+)", path.stem, re.IGNORECASE)
    if m:
        return m.group(1).upper()
    return f"DOC{index_fallback:02d}"


def _infer_title(body: str, fallback: str) -> str:
    for line in body.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip()
    return fallback


def load_single_document(file_path: Path, index_fallback: int = 1) -> RawDocument:
    """Load one .md, .txt, or .pdf file into a RawDocument."""
    suffix = file_path.suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        raw_text = "\n\n".join(pages).strip()
        meta: dict[str, str] = {}
        body = raw_text
    else:
        raw_text = file_path.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw_text)

    doc_id = meta.get("doc_id") or _infer_doc_id(file_path, index_fallback)
    title = meta.get("title") or _infer_title(body, file_path.stem)
    category = meta.get("category", "Báo cáo kỹ thuật")
    version = meta.get("version", "1.0")
    date = meta.get("date", "2026-09")

    return RawDocument(
        doc_id=doc_id.upper(),
        title=title,
        category=category,
        version=version,
        date=date,
        source_path=str(file_path),
        content=body,
    )


def load_corpus_documents(corpus_dir: Path) -> list[RawDocument]:
    """Load all supported reference documents sorted by filename."""
    supported = {".md", ".txt", ".pdf"}
    files = sorted(
        [p for p in corpus_dir.iterdir() if p.is_file() and p.suffix.lower() in supported],
        key=lambda p: p.name.lower(),
    )
    docs: list[RawDocument] = []
    for idx, fpath in enumerate(files, start=1):
        docs.append(load_single_document(fpath, index_fallback=idx))
    return docs
