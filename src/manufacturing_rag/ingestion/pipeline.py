# Ingestion Pipeline
# file -> hash check -> parse/chunk -> embed -> store, one file at a time.
# A failing file is reported and skipped; the others still go through.

import argparse
import hashlib
import mimetypes
from dataclasses import dataclass
from pathlib import Path

import psycopg

from manufacturing_rag.ingestion import store
from manufacturing_rag.ingestion.credentials import credential_locations
from manufacturing_rag.ingestion.embeddings import EMBEDDING_DIMENSIONS, Embedder
from manufacturing_rag.ingestion.metadata import detect_language, match_group
from manufacturing_rag.ingestion.parsing import SUPPORTED_SUFFIXES, DocumentParser

SOURCE = "filesystem"


@dataclass(frozen=True)
class FileResult:
    path: str
    # added | updated | unchanged | reclassified | skipped | conflict | error | archived
    status: str
    detail: str = ""
    warning: str | None = None  # e.g. the document seems to contain passwords


class Ingestor:
    def __init__(
        self,
        conn: psycopg.Connection,
        parser: DocumentParser,
        embedder: Embedder,
        doc_code_pattern: str,
        revision_pattern: str,
    ):
        self.conn = conn
        self.parser = parser
        self.embedder = embedder
        self.doc_code_pattern = doc_code_pattern
        self.revision_pattern = revision_pattern

    def ingest(
        self, path: Path, allowed_levels: list[int], prune: bool = True, force: bool = False
    ) -> list[FileResult]:
        """Ingest a file, or every file under a folder.

        With `prune`, active documents under the folder whose file is gone are
        archived, so deleted procedures stop being answered from. With `force`,
        unchanged files are read and indexed again: needed after a change to
        how documents are read.
        """
        path = path.resolve()
        if path.is_file():
            return [self.ingest_file(path, allowed_levels, force)]
        if not path.is_dir():
            raise FileNotFoundError(path)

        files = sorted(
            p
            for p in path.rglob("*")
            if p.is_file()
            and not any(part.startswith((".", "~$")) for part in p.relative_to(path).parts)
        )
        # Archive removed files first: a new revision that replaces a removed
        # file (same document code, new file name) must not conflict with it.
        archived = []
        if prune:
            seen = [str(p) for p in files]
            archived = store.archive_missing(self.conn, SOURCE, f"{path}/", seen)
        results = [self.ingest_file(p, allowed_levels, force) for p in files]
        return results + [
            FileResult(source_id, "archived", "file no longer present") for source_id in archived
        ]

    def ingest_file(self, path: Path, allowed_levels: list[int], force: bool = False) -> FileResult:
        source_id = str(path)
        if path.suffix.lower() not in SUPPORTED_SUFFIXES:
            return FileResult(source_id, "skipped", f"unsupported type {path.suffix or '(none)'}")
        try:
            return self._ingest_supported(path, source_id, allowed_levels, force)
        except Exception as exc:  # noqa: BLE001 - one bad file must not stop the run
            return FileResult(source_id, "error", f"{type(exc).__name__}: {exc}")

    def _ingest_supported(
        self, path: Path, source_id: str, allowed_levels: list[int], force: bool
    ) -> FileResult:
        content_hash = _sha256(path)
        state = store.stored_state(
            self.conn, SOURCE, source_id, content_hash, self.embedder.model_name
        )
        if state is store.StoredState.UNCHANGED and not force:
            if store.update_levels(self.conn, SOURCE, source_id, allowed_levels):
                return FileResult(source_id, "reclassified", f"levels {allowed_levels}")
            return FileResult(source_id, "unchanged")

        parsed = self.parser.parse(path)
        if not parsed.chunks:
            reason = "; ".join(parsed.warnings) or "scan with failed OCR?"
            return FileResult(source_id, "error", f"no text extracted ({reason})")

        embeddings = self.embedder.embed_documents([c.content for c in parsed.chunks])
        bad = [len(e) for e in embeddings if len(e) != EMBEDDING_DIMENSIONS]
        if bad:
            return FileResult(
                source_id,
                "error",
                f"embedding has {bad[0]} dimensions, expected {EMBEDDING_DIMENSIONS}",
            )

        language = detect_language(" ".join(c.content for c in parsed.chunks))
        version = store.DocumentVersion(
            source=SOURCE,
            source_id=source_id,
            title=parsed.title,
            content_hash=content_hash,
            allowed_levels=allowed_levels,
            doc_code=match_group(self.doc_code_pattern, path.stem),
            revision=match_group(self.revision_pattern, path.stem),
            language=language,
            mime_type=mimetypes.guess_type(path.name)[0],
        )
        try:
            store.save_version(
                self.conn,
                version,
                parsed.chunks,
                embeddings,
                self.embedder.model_name,
                parsed.table,
            )
        except psycopg.errors.UniqueViolation:
            holder = store.active_holder_of_code(self.conn, version.doc_code, language)
            return FileResult(
                source_id,
                "conflict",
                f"{version.doc_code} ({language}) is already active from {holder}; "
                "archive or rename one of the two files",
            )
        status = "added" if state is store.StoredState.NEW else "updated"
        locations = credential_locations(parsed.chunks)
        warnings = list(parsed.warnings)
        if locations:
            warnings.append(
                f"possible credentials ({', '.join(locations)}): anyone allowed to read "
                "this document can get them as an answer; remove them from the source"
            )
        if parsed.table is not None:
            columns = ", ".join(f"{c.name}:{c.type}" for c in parsed.table.columns)
            detail = f"table, {len(parsed.table.rows)} rows ({columns})"
        else:
            detail = f"{len(parsed.chunks)} chunks"
        return FileResult(source_id, status, detail, "; ".join(warnings) or None)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def parse_levels(value: str) -> list[int]:
    """'1', '2', '1,2' -> readers besides level 3; '3' -> level 3 only."""
    levels = sorted({part.strip() for part in value.split(",")})
    if levels == ["3"]:
        return []
    if not levels or any(level not in ("1", "2") for level in levels):
        raise argparse.ArgumentTypeError("use 1, 2, 1,2 or 3")
    return [int(level) for level in levels]


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `manufacturing-rag-ingest` script."""
    from manufacturing_rag.config import get_settings
    from manufacturing_rag.db.connection import connect
    from manufacturing_rag.ingestion.embeddings import build_embedder

    arg_parser = argparse.ArgumentParser(
        prog="manufacturing-rag-ingest", description="Index local files or folders."
    )
    arg_parser.add_argument("path", type=Path)
    arg_parser.add_argument(
        "--levels",
        required=True,
        type=parse_levels,
        help="who can read these documents: 1, 2, 1,2 (both) or 3 (level 3 only)",
    )
    arg_parser.add_argument(
        "--no-prune",
        action="store_true",
        help="do not archive documents whose file was removed from the folder",
    )
    arg_parser.add_argument(
        "--force",
        action="store_true",
        help="read and index unchanged files again (after a change to how documents are read)",
    )
    args = arg_parser.parse_args(argv)

    settings = get_settings()
    if settings.supabase_db_url is None:
        raise SystemExit("SUPABASE_DB_URL is not set")

    with connect(settings.supabase_db_url.get_secret_value(), settings.db_schema) as conn:
        ingestor = Ingestor(
            conn,
            DocumentParser.from_settings(settings),
            build_embedder(settings),
            settings.doc_code_pattern,
            settings.revision_pattern,
        )
        results = ingestor.ingest(args.path, args.levels, prune=not args.no_prune, force=args.force)

    for result in results:
        print(f"{result.status:<12} {result.path}  {result.detail}".rstrip())
        if result.warning:
            print(f"{'':<12} WARNING: {result.warning}")
    counts: dict[str, int] = {}
    for result in results:
        counts[result.status] = counts.get(result.status, 0) + 1
    print("\n" + ", ".join(f"{n} {status}" for status, n in sorted(counts.items())))
    warnings = sum(1 for result in results if result.warning)
    if warnings:
        print(f"{warnings} file(s) with warnings: see WARNING lines above")
    if counts.get("error") or counts.get("conflict"):
        raise SystemExit(1)
