"""Document chunking for RAG ingestion."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List


@dataclass
class TextChunk:
    content: str
    chunk_index: int
    start_char: int
    end_char: int


_SENTENCE_SPLIT = re.compile(r"(?<=[。！？.!?\n])\s*")


def chunk_text(
    text: str,
    *,
    max_chars: int = 512,
    overlap_chars: int = 64,
) -> List[TextChunk]:
    """Split text into overlapping chunks at sentence boundaries.

    Prefers splitting at sentence-ending punctuation (Chinese and Latin).
    Falls back to hard splitting when a single sentence exceeds *max_chars*.
    """
    if not text or not text.strip():
        return []

    sentences = _SENTENCE_SPLIT.split(text.strip())
    sentences = [s for s in sentences if s.strip()]

    if not sentences:
        return [TextChunk(content=text.strip(), chunk_index=0, start_char=0, end_char=len(text.strip()))]

    chunks: List[TextChunk] = []
    buf: List[str] = []
    buf_len = 0
    global_offset = 0

    for sent in sentences:
        if buf_len + len(sent) > max_chars and buf:
            chunk_text_str = "".join(buf)
            chunks.append(TextChunk(
                content=chunk_text_str,
                chunk_index=len(chunks),
                start_char=global_offset,
                end_char=global_offset + len(chunk_text_str),
            ))
            overlap_target = overlap_chars
            kept: List[str] = []
            kept_len = 0
            for s in reversed(buf):
                if kept_len + len(s) > overlap_target:
                    break
                kept.insert(0, s)
                kept_len += len(s)
            global_offset += len(chunk_text_str) - kept_len
            buf = kept
            buf_len = kept_len

        if len(sent) > max_chars:
            for i in range(0, len(sent), max_chars - overlap_chars):
                part = sent[i : i + max_chars]
                combined = "".join(buf) + part if buf else part
                chunks.append(TextChunk(
                    content=combined,
                    chunk_index=len(chunks),
                    start_char=global_offset,
                    end_char=global_offset + len(combined),
                ))
                global_offset += len(combined) - overlap_chars
                buf = []
                buf_len = 0
        else:
            buf.append(sent)
            buf_len += len(sent)

    if buf:
        chunk_text_str = "".join(buf)
        chunks.append(TextChunk(
            content=chunk_text_str,
            chunk_index=len(chunks),
            start_char=global_offset,
            end_char=global_offset + len(chunk_text_str),
        ))

    return chunks
