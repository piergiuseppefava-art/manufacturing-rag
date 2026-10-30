# Parsing and Chunking
# docling reads the file (layout, tables, OCR for scans) and splits it along
# its structure: headings become each chunk's section, tables stay whole or
# are split by rows with the header repeated.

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

from production_api.config import Settings

SUPPORTED_SUFFIXES = frozenset(
    {
        ".pdf", ".docx", ".pptx", ".xlsx", ".md", ".html", ".htm", ".csv",
        ".png", ".jpg", ".jpeg", ".tif", ".tiff",  # scans, read with OCR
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


class _MarkdownTables(ChunkingSerializerProvider):
    """Tables as Markdown rows. The default serializer lets a split fall in the
    middle of a row, separating e.g. a bolt size from its torque value."""

    def get_serializer(self, doc):
        return ChunkingDocSerializer(doc=doc, table_serializer=MarkdownTableSerializer())


class DocumentParser:
    def __init__(self, tokenizer: BaseTokenizer):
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
        return cls(tokenizer)

    def parse(self, path: Path) -> ParsedDocument:
        document = self._converter.convert(path).document
        chunks = []
        for raw in self._chunker.chunk(document):
            content = self._chunker.contextualize(raw)
            if not content.strip():
                continue
            pages = sorted(
                prov.page_no for item in raw.meta.doc_items for prov in item.prov
            )
            chunks.append(
                Chunk(
                    content=content,
                    section=" > ".join(raw.meta.headings) if raw.meta.headings else None,
                    page_start=pages[0] if pages else None,
                    page_end=pages[-1] if pages else None,
                    token_count=self._tokenizer.count_tokens(content),
                )
            )
        return ParsedDocument(title=path.stem, chunks=chunks)
