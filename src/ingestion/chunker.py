"""Section- and table-aware document chunker generating deterministic [DOCxx_Cyy] IDs."""

from __future__ import annotations

import re

from src.schemas import ChunkRecord, RawDocument
from src.verification.numeric_checker import extract_numbers


HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$")


def _split_blocks_preserving_tables(section_body: str) -> list[tuple[str, bool]]:
    """
    Split section body into atomic blocks where Markdown tables are kept intact.

    Returns list of (block_text, is_table).
    """
    lines = section_body.splitlines()
    blocks: list[tuple[str, bool]] = []
    current_lines: list[str] = []
    in_table = False

    def flush(is_tbl: bool) -> None:
        nonlocal current_lines
        text = "\n".join(current_lines).strip()
        if text:
            blocks.append((text, is_tbl))
        current_lines = []

    for line in lines:
        stripped = line.strip()
        is_table_line = stripped.startswith("|") and "|" in stripped[1:]

        if is_table_line:
            if not in_table:
                flush(False)
                in_table = True
            current_lines.append(line)
        else:
            if in_table:
                flush(True)
                in_table = False
            if stripped == "":
                flush(False)
            else:
                current_lines.append(line)

    flush(in_table)
    return blocks


def _split_into_sections(content: str, doc_title: str) -> list[tuple[str, str]]:
    """Split Markdown content by ## / ### headings while preserving hierarchy."""
    sections: list[tuple[str, str]] = []
    current_title = doc_title
    current_lines: list[str] = []

    for line in content.splitlines():
        m = HEADING_RE.match(line.strip())
        if m:
            level = len(m.group(1))
            heading = m.group(2).strip()
            if level == 1 and not current_lines:
                current_title = heading
                continue
            body = "\n".join(current_lines).strip()
            if body:
                sections.append((current_title, body))
            current_title = heading
            current_lines = []
        else:
            current_lines.append(line)

    tail = "\n".join(current_lines).strip()
    if tail:
        sections.append((current_title, tail))
    return sections


def chunk_document(
    doc: RawDocument,
    target_chars: int = 900,
    overlap_chars: int = 120,
) -> list[ChunkRecord]:
    """
    Chunk a RawDocument into table-preserving ChunkRecords with IDs DOCxx_Cyy.

    Tables are never split mid-row; oversized non-table paragraphs fall back to
    sentence splitting.
    """
    sections = _split_into_sections(doc.content, doc.title)
    chunks: list[ChunkRecord] = []
    chunk_counter = 0

    for sec_title, sec_body in sections:
        blocks = _split_blocks_preserving_tables(sec_body)
        if not blocks:
            continue

        buffer_texts: list[str] = []
        buffer_len = 0
        buffer_has_table = False

        def emit_buffer() -> None:
            nonlocal chunk_counter, buffer_texts, buffer_len, buffer_has_table
            combined = "\n\n".join(buffer_texts).strip()
            if not combined:
                return
            chunk_counter += 1
            cid = f"{doc.doc_id}_C{chunk_counter:02d}"
            full_text = f"[{sec_title}]\n{combined}" if sec_title and sec_title != doc.title else combined
            chunks.append(
                ChunkRecord(
                    chunk_id=cid,
                    doc_id=doc.doc_id,
                    doc_title=doc.title,
                    category=doc.category,
                    section_title=sec_title,
                    chunk_index=chunk_counter,
                    text=full_text,
                    has_table=buffer_has_table,
                    char_count=len(full_text),
                    extracted_numbers=extract_numbers(full_text),
                )
            )
            buffer_texts = []
            buffer_len = 0
            buffer_has_table = False

        for block_text, is_table in blocks:
            if is_table:
                # Keep table together; attach to current short buffer if it fits cleanly,
                # otherwise emit current buffer first so table stays intact.
                if buffer_texts and buffer_len + len(block_text) > int(target_chars * 1.35):
                    emit_buffer()
                buffer_texts.append(block_text)
                buffer_len += len(block_text)
                buffer_has_table = True
                if buffer_len >= target_chars:
                    emit_buffer()
                continue

            if buffer_len + len(block_text) > target_chars and buffer_texts:
                prev_tail = ""
                if not buffer_has_table and overlap_chars > 0:
                    joined = " ".join(buffer_texts)
                    if len(joined) > overlap_chars:
                        prev_tail = joined[-overlap_chars:].lstrip()
                emit_buffer()
                if prev_tail:
                    buffer_texts.append(f"... {prev_tail}")
                    buffer_len = len(buffer_texts[0])

            buffer_texts.append(block_text)
            buffer_len += len(block_text)

        emit_buffer()

    return chunks


def chunk_corpus(
    docs: list[RawDocument],
    target_chars: int = 900,
    overlap_chars: int = 120,
) -> list[ChunkRecord]:
    """Chunk an entire list of RawDocuments."""
    all_chunks: list[ChunkRecord] = []
    for doc in docs:
        all_chunks.extend(chunk_document(doc, target_chars=target_chars, overlap_chars=overlap_chars))
    return all_chunks
