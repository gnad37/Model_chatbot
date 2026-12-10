"""Load technical reference documents (.md, .txt, .pdf) with metadata extraction."""

from __future__ import annotations

import io
import re
import xml.etree.ElementTree as ET
import zipfile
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


DOCX_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def _extract_docx_paragraph_text(p_elem: ET.Element) -> str:
    texts = [t.text for t in p_elem.iter(f"{DOCX_W_NS}t") if t.text]
    return re.sub(r"\s+", " ", "".join(texts)).strip()


def _extract_docx_table_markdown(tbl_elem: ET.Element) -> str:
    rows: list[list[str]] = []
    for tr in tbl_elem.findall(f"{DOCX_W_NS}tr"):
        row_cells: list[str] = []
        for tc in tr.findall(f"{DOCX_W_NS}tc"):
            p_parts = [_extract_docx_paragraph_text(p) for p in tc.findall(f"{DOCX_W_NS}p")]
            cell_text = " ".join(part for part in p_parts if part).strip().replace("|", "/")
            row_cells.append(cell_text)
        if any(row_cells):
            rows.append(row_cells)
    if not rows:
        return ""
    col_count = max(len(r) for r in rows)
    norm_rows = [r + [""] * (col_count - len(r)) for r in rows]
    lines = ["| " + " | ".join(norm_rows[0]) + " |", "| " + " | ".join([":---"] * col_count) + " |"]
    for row in norm_rows[1:]:
        lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


_DOCX_MAX_UNCOMPRESSED = 40 * 1024 * 1024  # zip-bomb guard
_XML_ENTITY_RE = re.compile(rb"<!(DOCTYPE|ENTITY)", re.IGNORECASE)


def _extract_docx_markdown(content_bytes: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(content_bytes)) as zf:
            # Zip-bomb guard: reject archives whose declared decompressed size is huge.
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            if total_uncompressed > _DOCX_MAX_UNCOMPRESSED:
                raise ValueError("Tệp .docx giải nén vượt quá giới hạn an toàn.")
            if "word/document.xml" not in zf.namelist():
                raise ValueError("Tệp .docx không hợp lệ (thiếu word/document.xml).")
            xml_bytes = zf.read("word/document.xml")
    except zipfile.BadZipFile as exc:
        raise ValueError("Tệp .docx bị hỏng hoặc không đúng định dạng.") from exc

    # XXE / billion-laughs guard: stdlib ElementTree does not resolve external
    # entities, but reject any DOCTYPE/ENTITY declaration outright to be safe.
    if _XML_ENTITY_RE.search(xml_bytes):
        raise ValueError("Tệp .docx chứa khai báo thực thể XML không được phép.")

    root = ET.fromstring(xml_bytes)
    body = root.find(f"{DOCX_W_NS}body")
    if body is None:
        return ""

    blocks: list[str] = []
    for child in list(body):
        if child.tag == f"{DOCX_W_NS}p":
            txt = _extract_docx_paragraph_text(child)
            if not txt:
                continue
            p_pr = child.find(f"{DOCX_W_NS}pPr")
            style_el = p_pr.find(f"{DOCX_W_NS}pStyle") if p_pr is not None else None
            style_val = (style_el.attrib.get(f"{DOCX_W_NS}val") or "") if style_el is not None else ""
            low_style = style_val.lower()
            if "heading1" in low_style or low_style == "title":
                blocks.append(f"# {txt}")
            elif "heading2" in low_style:
                blocks.append(f"## {txt}")
            elif "heading3" in low_style:
                blocks.append(f"### {txt}")
            else:
                blocks.append(txt)
        elif child.tag == f"{DOCX_W_NS}tbl":
            tbl_md = _extract_docx_table_markdown(child)
            if tbl_md:
                blocks.append(tbl_md)
    return "\n\n".join(blocks).strip()


def extract_text_from_upload(filename: str, content_bytes: bytes) -> tuple[str, str]:
    """Extract readable Markdown/text and inferred title from an uploaded .md, .txt, .pdf, or .docx file."""
    path = Path(filename or "uploaded_doc.txt")
    suffix = path.suffix.lower()
    if suffix not in {".md", ".txt", ".pdf", ".docx"}:
        raise ValueError("Chỉ hỗ trợ tệp .md, .txt, .pdf hoặc .docx.")
    if not content_bytes:
        raise ValueError("Tệp tải lên rỗng.")

    if suffix in {".md", ".txt"}:
        try:
            raw_text = content_bytes.decode("utf-8-sig")
        except UnicodeDecodeError:
            raw_text = content_bytes.decode("utf-8", errors="replace")
        meta, body = _parse_frontmatter(raw_text)
        body = body.strip()
        title = meta.get("title") or _infer_title(body, path.stem)
    elif suffix == ".pdf":
        reader = PdfReader(io.BytesIO(content_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        body = "\n\n".join(pages).strip()
        title = _infer_title(body, path.stem)
    else:
        body = _extract_docx_markdown(content_bytes)
        title = _infer_title(body, path.stem)

    if not body or len(body) < 10:
        raise ValueError("Không trích xuất được nội dung văn bản đủ dài từ tệp đã chọn.")
    return title, body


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
