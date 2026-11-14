# Parsing and Chunking
# docling reads the file (layout, tables, OCR for scans) and splits it along
# its structure: headings become each chunk's section, tables stay whole or
# are split by rows with the header repeated. Excel files are the exception:
# spreadsheet.py reads them row by row.

from dataclasses import dataclass
from pathlib import Path

from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker.hierarchical_chunker import (
    ChunkingDocSerializer,
    ChunkingSerializerProvider,
)
from docling_core.transforms.chunker.hybrid_chunker import HybridChunker
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from docling_core.transforms.serializer.markdown import MarkdownTableSerializer
from docling_core.types.doc import DocItemLabel, DoclingDocument

from manufacturing_rag.config import Settings
from manufacturing_rag.ingestion.spreadsheet import read_workbook
from manufacturing_rag.ingestion.tabular import Table, read_csv

SUPPORTED_SUFFIXES = frozenset(
    {
        ".pdf",
        ".docx",
        ".pptx",
        ".xlsx",
        ".md",
        ".html",
        ".htm",
        ".csv",
        ".png",
        ".jpg",
        ".jpeg",
        ".tif",
        ".tiff",  # scans, read with OCR
    }
)


@dataclass(frozen=True)
class Chunk:
    content: str  # headings + body: what is embedded, searched and cited
    section: str | None
    page_start: int | None
    page_end: int | None
    token_count: int


@dataclass(frozen=True)
class ParsedDocument:
    title: str
    chunks: list[Chunk]
    warnings: tuple[str, ...] = ()  # e.g. hidden columns that were not indexed
    table: Table | None = None  # CSV exports: rows to compute on, not to search


class _MarkdownTables(ChunkingSerializerProvider):
    """Tables as Markdown rows. The default serializer lets a split fall in the
    middle of a row, separating e.g. a bolt size from its torque value."""

    def get_serializer(self, doc):
        return ChunkingDocSerializer(doc=doc, table_serializer=MarkdownTableSerializer())


@dataclass(frozen=True)
class _Part:
    headings: tuple[str, ...]
    text: str  # the section's own text
    pages: tuple[int, ...]
    body: str  # what docling would embed: headings (and captions) + text


def merge_sections(parts: list[_Part], fits) -> list[_Part]:
    """Consecutive sections under the same heading joined while `fits(text)`
    says the result is within the chunk size. A resolved case is split by
    docling into one short chunk per heading (symptom, diagnosis, solution...):
    a question about the solution then finds the symptom, and the solution,
    which names neither the alarm nor the problem, stays out (eval/finale,
    g11). Chapters with no heading above them, like a manual's "2. Sicurezza"
    and "3. Lubrificanti", stay apart: joined, each was found less often
    (eval/rapporti/sezioni-unite-companybrain-storico-2026-11-13.json)."""
    merged: list[list[_Part]] = []
    for part in parts:
        group = merged[-1] + [part] if merged else []
        if group and _common_prefix([p.headings for p in group]) and fits(_render(group)):
            merged[-1].append(part)
        else:
            merged.append([part])
    return [
        _Part(
            _merged_headings(group),
            _render(group),
            tuple(p for x in group for p in x.pages),
            _render(group),
        )
        if len(group) > 1
        else group[0]
        for group in merged
    ]


def _common_prefix(groups: list[tuple[str, ...]]) -> tuple[str, ...]:
    prefix = groups[0]
    for headings in groups[1:]:
        n = 0
        while n < min(len(prefix), len(headings)) and prefix[n] == headings[n]:
            n += 1
        prefix = prefix[:n]
    return prefix


def _merged_headings(group: list[_Part]) -> tuple[str, ...]:
    # "Case > Symptom | Diagnosis | Solution": every section stays visible, so
    # rules that look at section titles (safety notes) still see them.
    prefix = _common_prefix([p.headings for p in group])
    rest = list(dict.fromkeys(" > ".join(p.headings[len(prefix) :]) for p in group))
    rest = [r for r in rest if r]
    return (*prefix, " | ".join(rest)) if rest else prefix


def _render(group: list[_Part]) -> str:
    """Headings once, then each section's own headings and text."""
    if len(group) == 1:
        return group[0].body
    prefix = _common_prefix([p.headings for p in group])
    blocks = ["\n".join(prefix)] if prefix else []
    for part in group:
        blocks.append("\n".join([*part.headings[len(prefix) :], part.text]))
    return "\n\n".join(blocks)


class DocumentParser:
    def __init__(self, tokenizer: BaseTokenizer, merge: bool = False):
        self._merge = merge
        self._converter = DocumentConverter()
        self._chunker = HybridChunker(
            tokenizer=tokenizer,
            serializer_provider=_MarkdownTables(),
            repeat_table_header=True,
        )
        self._tokenizer = tokenizer

    @classmethod
    def from_settings(cls, settings: Settings) -> "DocumentParser":
        tokenizer = HuggingFaceTokenizer.from_pretrained(
            model_name=settings.chunk_tokenizer, max_tokens=settings.chunk_max_tokens
        )
        return cls(tokenizer, settings.chunk_merge_sections)

    def count_tokens(self, text: str) -> int:
        return self._tokenizer.count_tokens(text)

    def parse(self, path: Path) -> ParsedDocument:
        if path.suffix.lower() == ".xlsx":
            return self._parse_spreadsheet(path)
        if path.suffix.lower() == ".csv":
            return self._parse_table(path)
        document = self._converter.convert(path).document
        title = _document_title(document)
        # Every chunk names its document. Without this, the same section of two
        # near-identical manuals (press 3 and press 4) cannot be told apart.
        header = f"{path.stem} – {title}" if title else path.stem
        parts = []
        for raw in self._chunker.chunk(document):
            body = self._chunker.contextualize(raw)
            if not body.strip():
                continue
            parts.append(
                _Part(
                    tuple(raw.meta.headings or ()),
                    raw.text,
                    tuple(prov.page_no for item in raw.meta.doc_items for prov in item.prov),
                    body,
                )
            )
        if self._merge:
            limit = self._tokenizer.get_max_tokens()
            parts = merge_sections(
                parts, lambda text: self.count_tokens(f"{header}\n{text}") <= limit
            )
        chunks = []
        for part in parts:
            content = f"{header}\n{part.body}"
            pages = sorted(part.pages)
            chunks.append(
                Chunk(
                    content=content,
                    section=" > ".join(part.headings) if part.headings else None,
                    page_start=pages[0] if pages else None,
                    page_end=pages[-1] if pages else None,
                    token_count=self._tokenizer.count_tokens(content),
                )
            )
        return ParsedDocument(title=title or path.stem, chunks=chunks)

    def _parse_table(self, path: Path) -> ParsedDocument:
        """One descriptive chunk for search; the rows go to the data tables."""
        table = read_csv(path)
        content = f"{path.stem}\n{table.describe()}"
        chunk = Chunk(
            content=content,
            section=None,
            page_start=None,
            page_end=None,
            token_count=self._tokenizer.count_tokens(content),
        )
        return ParsedDocument(title=path.stem, chunks=[chunk], table=table)

    def _parse_spreadsheet(self, path: Path) -> ParsedDocument:
        blocks, warnings = read_workbook(path)
        chunks = []
        for block in blocks:
            content = f"{path.stem}\n{block.text}"
            chunks.append(
                Chunk(
                    content=content,
                    section=block.sheet,
                    page_start=None,
                    page_end=None,
                    token_count=self._tokenizer.count_tokens(content),
                )
            )
        return ParsedDocument(title=path.stem, chunks=chunks, warnings=tuple(warnings))


def _document_title(document: DoclingDocument) -> str | None:
    """A TITLE item, else a leading heading directly followed by another one.

    PDF cover titles are often labelled as ordinary headings; one with no text
    of its own before the next heading is the document's title, while "1 Scope"
    followed by a paragraph is not.
    """
    body = [
        item
        for item in document.texts
        if item.label not in (DocItemLabel.PAGE_HEADER, DocItemLabel.PAGE_FOOTER)
        and item.text.strip()
    ]
    for item in body:
        if item.label == DocItemLabel.TITLE:
            return item.text.strip()
    headings = (DocItemLabel.SECTION_HEADER, DocItemLabel.TITLE)
    if len(body) >= 2 and body[0].label in headings and body[1].label in headings:
        return body[0].text.strip()
    return None
