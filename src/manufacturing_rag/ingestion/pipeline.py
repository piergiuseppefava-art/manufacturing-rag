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
from manufacturing_rag.ingestion.instructions import instruction_locations
from manufacturing_rag.ingestion.metadata import detect_language, match_group
from manufacturing_rag.ingestion.parsing import SUPPORTED_SUFFIXES, DocumentParser
from manufacturing_rag.ingestion.validity import (
    ALWAYS,
    VALIDITY_FILE,
    Period,
    ValidityError,
    read_all,
    read_validity,
)

SOURCE = "filesystem"


@dataclass(frozen=True)
class FileResult:
    path: str
    # added | updated | unchanged | reclassified | renamed | restored | skipped
    # | conflict | error | archived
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
        self.periods: dict[Path, Period] = {}  # from _validita.csv files

    def ingest(
        self, path: Path, allowed_levels: list[int], prune: bool = True, force: bool = False
    ) -> list[FileResult]:
        """Ingest a file, or every file under a folder.

        With `prune`, active documents under the folder whose file is gone are
        archived, so deleted procedures stop being answered from. With `force`,
        unchanged files are read and indexed again: needed after a change to
        how documents are read.

        Validity periods come from _validita.csv files (see validity.py);
        raises ValidityError, before anything is written, if one is wrong.
        """
        path = path.resolve()
        if path.is_file():
            self.periods = read_validity(path.parent)
            return [self.ingest_file(path, allowed_levels, force)]
        if not path.is_dir():
            raise FileNotFoundError(path)

        self.periods = read_all(path)
        files = sorted(
            p
            for p in path.rglob("*")
            if p.is_file()
            and p.name != VALIDITY_FILE
            and not any(part.startswith((".", "~$")) for part in p.relative_to(path).parts)
        )
        unknown = [
            FileResult(str(listed), "skipped", f"listed in {VALIDITY_FILE}, file not found")
            for listed in sorted(set(self.periods) - set(files))
        ]
        # A file with the content of a vanished one was renamed or moved: it
        # keeps its document and chunks. The other vanished files are archived
        # before the rest is read, so a new revision that replaces a removed
        # file (same document code, new file name) does not conflict with it.
        renamed: dict[Path, FileResult] = {}
        archived = []
        if prune:
            seen = [str(p) for p in files]
            if not force:
                renamed = self._renames(path, files, seen, allowed_levels)
            archived = store.archive_missing(self.conn, SOURCE, f"{path}/", seen)
        results = [renamed.get(p) or self.ingest_file(p, allowed_levels, force) for p in files]
        return (
            results
            + [
                FileResult(source_id, "archived", "file no longer present")
                for source_id in archived
            ]
            + unknown
        )

    def _renames(
        self, folder: Path, files: list[Path], seen: list[str], allowed_levels: list[int]
    ) -> dict[Path, FileResult]:
        missing = store.missing_active(
            self.conn, SOURCE, f"{folder}/", seen, self.embedder.model_name
        )
        if not missing:
            return {}
        results = {}
        for path in files:
            if path.suffix.lower() not in SUPPORTED_SUFFIXES or store.has_active(
                self.conn, SOURCE, str(path)
            ):
                continue
            content_hash = _sha256(path)
            old = next(
                (
                    m
                    for m in missing
                    if m.content_hash == content_hash
                    and Path(m.source_id).suffix.lower() == path.suffix.lower()
                ),
                None,
            )
            if old is None:
                continue
            missing.remove(old)
            try:
                results[path] = self._rename(old, path, content_hash, allowed_levels)
            except Exception as exc:  # noqa: BLE001 - one bad file must not stop the run
                results[path] = FileResult(str(path), "error", f"{type(exc).__name__}: {exc}")
        return results

    def _rename(
        self,
        old: store.MissingDocument,
        path: Path,
        content_hash: str,
        allowed_levels: list[int],
    ) -> FileResult:
        """Point the document at its new file name without reading the file.

        Each chunk starts with the file name (see DocumentParser.parse), so
        that first line is rewritten and the chunk embedded again: cheap next
        to reading the file, which for a scanned PDF means OCR.
        """
        old_stem, new_stem = Path(old.source_id).stem, path.stem
        updates = []
        stored = store.load_chunks(self.conn, old.id)
        renamed = [
            (chunk_id, new_stem + chunk.content[len(old_stem) :])
            for chunk_id, chunk in stored
            if chunk.content.startswith(old_stem)
        ]
        if renamed:
            embeddings = self.embedder.embed_documents([content for _, content in renamed])
            updates = [
                store.ChunkUpdate(chunk_id, content, self.parser.count_tokens(content), embedding)
                for (chunk_id, content), embedding in zip(renamed, embeddings, strict=True)
            ]
        language = self.conn.execute(
            "select language from documents where id = %s", (old.id,)
        ).fetchone()[0]
        version = store.DocumentVersion(
            source=SOURCE,
            source_id=str(path),
            title=new_stem if old.title == old_stem else old.title,
            content_hash=content_hash,
            allowed_levels=allowed_levels,
            doc_code=match_group(self.doc_code_pattern, new_stem),
            revision=match_group(self.revision_pattern, new_stem),
            language=language,
            valid_from=self.period(path).valid_from,
            valid_to=self.period(path).valid_to,
        )
        has_table = self.conn.execute(
            "select exists (select from data_tables where document_id = %s)", (old.id,)
        ).fetchone()[0]
        try:
            store.rename(self.conn, old.id, version, updates, new_stem if has_table else None)
        except store.CODE_CONFLICT:
            return self._conflict(version, other_than=old.source_id)
        chunks = [chunk for _, chunk in store.load_chunks(self.conn, old.id)]
        return FileResult(
            str(path),
            "renamed",
            f"from {Path(old.source_id).name}, not read again",
            _content_warning(chunks),
        )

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
        period = self.period(path)
        if state is store.StoredState.UNCHANGED and not force:
            return self._update_metadata(path, allowed_levels, period)
        if not force:
            restored = self._reactivate(source_id, content_hash, allowed_levels, state)
            if restored is not None:
                return restored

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
            valid_from=period.valid_from,
            valid_to=period.valid_to,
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
        except store.CODE_CONFLICT:
            return self._conflict(version)
        status = "added" if state is store.StoredState.NEW else "updated"
        warnings = list(parsed.warnings)
        content = _content_warning(parsed.chunks)
        if content:
            warnings.append(content)
        if parsed.table is not None:
            columns = ", ".join(f"{c.name}:{c.type}" for c in parsed.table.columns)
            detail = f"table, {len(parsed.table.rows)} rows ({columns})"
        else:
            detail = f"{len(parsed.chunks)} chunks"
        if period != ALWAYS:
            detail += f"; {period}"
        return FileResult(source_id, status, detail, "; ".join(warnings) or None)

    def _reactivate(
        self,
        source_id: str,
        content_hash: str,
        allowed_levels: list[int],
        state: store.StoredState,
    ) -> FileResult | None:
        """A file put back, or brought back to an earlier content: its stored
        version becomes active again, without reading the file."""
        try:
            document_id = store.reactivate(
                self.conn,
                SOURCE,
                source_id,
                content_hash,
                self.embedder.model_name,
                allowed_levels,
                Path(source_id).stem,
                self.period(Path(source_id)).valid_from,
                self.period(Path(source_id)).valid_to,
            )
        except store.CODE_CONFLICT:
            return None  # read it normally: that path reports the conflict
        if document_id is None:
            return None
        chunks = [chunk for _, chunk in store.load_chunks(self.conn, document_id)]
        if state is store.StoredState.NEW:
            status, detail = "restored", "stored version active again, not read again"
        else:
            status, detail = "updated", "earlier stored version active again, not read again"
        return FileResult(source_id, status, detail, _content_warning(chunks))

    def period(self, path: Path) -> Period:
        return self.periods.get(path, ALWAYS)

    def _update_metadata(self, path: Path, allowed_levels: list[int], period: Period) -> FileResult:
        """An unchanged file: new levels or a new validity period are applied
        without reading it."""
        source_id = str(path)
        try:
            changed = store.update_metadata(
                self.conn, SOURCE, source_id, allowed_levels, period.valid_from, period.valid_to
            )
        except store.CODE_CONFLICT:
            doc_code, language = self.conn.execute(
                "select doc_code, language from documents"
                " where source = %s and source_id = %s and status = 'active'",
                (SOURCE, source_id),
            ).fetchone()
            holder = store.active_holder_of_code(
                self.conn, doc_code, language, period.valid_from, period.valid_to, source_id
            )
            return FileResult(
                source_id,
                "conflict",
                f"{doc_code} ({language}) {period} overlaps the version in {holder}; "
                f"fix the dates in {VALIDITY_FILE} (the previous period is kept)",
            )
        if not changed:
            return FileResult(source_id, "unchanged")
        details = []
        if "levels" in changed:
            details.append(f"levels {allowed_levels}")
        if "validity" in changed:
            details.append(str(period) if period != ALWAYS else "valid without limits")
        return FileResult(source_id, "reclassified", "; ".join(details))

    def _conflict(
        self, version: store.DocumentVersion, other_than: str | None = None
    ) -> FileResult:
        holder = store.active_holder_of_code(
            self.conn,
            version.doc_code,
            version.language,
            version.valid_from,
            version.valid_to,
            other_than,
        )
        if version.valid_from or version.valid_to:
            period = Period(version.valid_from, version.valid_to)
            fix = f"its period ({period}) overlaps; fix the dates in {VALIDITY_FILE}"
        else:
            fix = f"archive or rename one of the two files, or give them periods in {VALIDITY_FILE}"
        return FileResult(
            version.source_id,
            "conflict",
            f"{version.doc_code} ({version.language}) is already active from {holder}; {fix}",
        )


def _content_warning(chunks) -> str | None:
    """What a person should check in a document's text: secrets, and
    instructions addressed to an AI."""
    warnings = []
    locations = credential_locations(chunks)
    if locations:
        warnings.append(
            f"possible credentials ({', '.join(locations)}): anyone allowed to read "
            "this document can get them as an answer; remove them from the source"
        )
    locations = instruction_locations(chunks)
    if locations:
        warnings.append(
            f"possible instructions to the AI ({', '.join(locations)}): the model is told "
            "to ignore them, but check where this text comes from and remove it"
        )
    return "; ".join(warnings) or None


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
        try:
            results = ingestor.ingest(
                args.path, args.levels, prune=not args.no_prune, force=args.force
            )
        except ValidityError as exc:
            raise SystemExit(f"nothing indexed: {exc}") from exc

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
