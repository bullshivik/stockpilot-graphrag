from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SOURCES = (
    PROJECT_ROOT / "product-requirements.md",
    PROJECT_ROOT / "sample-data" / "README.md",
)
STOP_WORDS = {
    "a", "an", "and", "are", "at", "be", "by", "for", "from", "how", "i", "in",
    "is", "it", "of", "on", "or", "the", "to", "was", "what", "when", "where", "which",
    "with",
}


@dataclass(frozen=True)
class DocumentChunk:
    chunk_id: str
    source: str
    chunk_index: int
    heading: str
    text: str


def _tokens(text: str) -> list[str]:
    return [
        token
        for token in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.casefold())
        if token not in STOP_WORDS and len(token) > 1
    ]


def _split_sections(text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, list[str]]] = [("Document", [])]
    for line in text.splitlines():
        if line.startswith("#"):
            sections.append((line.lstrip("# ").strip(), []))
        elif line.strip():
            sections[-1][1].append(line.strip())

    chunks = []
    for heading, lines in sections:
        content = " ".join(lines)
        if not content:
            continue
        paragraphs = re.split(r"\s(?=(?:[-*]|\d+\.)\s)", content)
        buffer = ""
        part = 0
        for paragraph in paragraphs:
            if buffer and len(buffer) + len(paragraph) > 1200:
                chunks.append((f"{heading} ({part + 1})" if part else heading, buffer.strip()))
                part += 1
                buffer = ""
            buffer = f"{buffer} {paragraph}".strip()
        if buffer:
            chunks.append((f"{heading} ({part + 1})" if part else heading, buffer.strip()))
    return chunks


def load_document_chunks(sources: tuple[Path, ...] = DEFAULT_SOURCES) -> list[DocumentChunk]:
    chunks = []
    for source in sources:
        text = source.read_text(encoding="utf-8-sig")
        relative_source = source.relative_to(PROJECT_ROOT).as_posix()
        for index, (heading, content) in enumerate(_split_sections(text)):
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{relative_source}#{index}",
                    source=relative_source,
                    chunk_index=index,
                    heading=heading,
                    text=content,
                )
            )
    return chunks


def retrieve_document_chunks(
    query: str,
    chunks: list[DocumentChunk],
    top_k: int = 3,
) -> list[dict[str, str | float]]:
    query_terms = set(_tokens(query))
    if not query_terms or top_k < 1:
        return []

    tokenized = [_tokens(chunk.text) for chunk in chunks]
    document_frequency = Counter(term for terms in tokenized for term in set(terms))
    ranked = []
    for chunk, terms in zip(chunks, tokenized):
        counts = Counter(terms)
        score = sum(
            counts[term] * (math.log((len(chunks) + 1) / (document_frequency[term] + 1)) + 1)
            for term in query_terms
        )
        if score > 0:
            ranked.append((score, chunk))

    ranked.sort(key=lambda result: (-result[0], result[1].source, result[1].heading))
    return [
        {
            "chunk_id": chunk.chunk_id,
            "source": chunk.source,
            "chunk_index": chunk.chunk_index,
            "heading": chunk.heading,
            "excerpt": chunk.text[:700],
            "score": round(score, 3),
        }
        for score, chunk in ranked[:top_k]
    ]