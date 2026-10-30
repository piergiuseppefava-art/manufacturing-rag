import hashlib
import re

import pytest
from docling_core.transforms.chunker.tokenizer.base import BaseTokenizer

from production_api.config import get_settings
from production_api.ingestion.embeddings import EMBEDDING_DIMENSIONS
from production_api.ingestion.parsing import DocumentParser
from production_api.ingestion.pipeline import Ingestor

LUBRIFICAZIONE = """# Manutenzione pressa 3

## 4 Lubrificazione

Lubrificare le guide ogni 500 ore di funzionamento con grasso al litio.
Non usare olio motore per la lubrificazione delle guide della pressa.
"""


class WordTokenizer(BaseTokenizer):
    """Counts words: no tokenizer download in tests."""

    max_tokens: int = 30

    def count_tokens(self, text):
        return len(text.split())

    def get_max_tokens(self):
        return self.max_tokens

    def get_tokenizer(self):
        return None


class FakeEmbedder:
    """Deterministic one-hot vectors, chosen by a hash of the text."""

    def __init__(self, model_name="fake-model", dimensions=EMBEDDING_DIMENSIONS, value=1.0):
        self.model_name = model_name
        self.dimensions = dimensions
        self.value = value
        self.calls = 0

    def embed_documents(self, texts):
        self.calls += 1
        vectors = []
        for text in texts:
            axis = int(hashlib.sha256(text.encode()).hexdigest(), 16) % self.dimensions
            vector = [0.0] * self.dimensions
            vector[axis] = self.value
            vectors.append(vector)
        return vectors

    def embed_query(self, text):
        return self.embed_documents([text])[0]


@pytest.fixture(scope="module")
def parser():
    return DocumentParser(WordTokenizer())


@pytest.fixture
def make_ingestor(conn, parser):
    settings = get_settings()

    def make(embedder=None):
        return Ingestor(
            conn,
            parser,
            embedder or FakeEmbedder(),
            settings.doc_code_pattern,
            settings.revision_pattern,
        )

    return make


@pytest.fixture
def docs(tmp_path):
    folder = tmp_path / "manuali"
    folder.mkdir()
    (folder / "SOP-012_rev C.md").write_text(LUBRIFICAZIONE)
    return folder


def statuses(results):
    return {r.path.rsplit("/", 1)[-1]: r.status for r in results}


def documents(conn):
    return conn.execute(
        "select title, status, allowed_levels, doc_code, revision, language"
        " from documents order by id"
    ).fetchall()


# === Adding and updating ===


def test_new_file_is_added_with_metadata_and_sections(conn, make_ingestor, docs):
    results = make_ingestor().ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "added"}
    assert documents(conn) == [("SOP-012_rev C", "active", [1], "SOP-012", "C", "it")]
    chunks = conn.execute("select section, embedding_model, content from chunks").fetchall()
    assert len(chunks) == 1
    section, model, content = chunks[0]
    assert section == "Manutenzione pressa 3 > 4 Lubrificazione"
    assert model == "fake-model"
    assert "500 ore" in content


def test_unchanged_file_is_not_parsed_again(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    embedder = FakeEmbedder()
    results = make_ingestor(embedder).ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "unchanged"}
    assert embedder.calls == 0
    assert len(documents(conn)) == 1


def test_modified_file_supersedes_previous_version(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    (docs / "SOP-012_rev C.md").write_text(LUBRIFICAZIONE.replace("500", "400"))
    results = make_ingestor().ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "updated"}
    assert [row[1] for row in documents(conn)] == ["superseded", "active"]
    active_text = conn.execute(
        "select string_agg(c.content, ' ') from chunks c"
        " join documents d on d.id = c.document_id where d.status = 'active'"
    ).fetchone()[0]
    assert "400 ore" in active_text and "500 ore" not in active_text


def test_new_levels_reclassify_without_reparsing(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    embedder = FakeEmbedder()
    results = make_ingestor(embedder).ingest(docs, [1, 2])

    assert statuses(results) == {"SOP-012_rev C.md": "reclassified"}
    assert embedder.calls == 0
    assert documents(conn)[0][2] == [1, 2]


def test_changing_embedding_model_reembeds_unchanged_files(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    results = make_ingestor(FakeEmbedder(model_name="other-model")).ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "updated"}
    models = conn.execute("select distinct embedding_model from chunks").fetchall()
    assert models == [("other-model",)]


# === Removed files ===


def test_removed_file_is_archived(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    (docs / "SOP-012_rev C.md").unlink()
    results = make_ingestor().ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "archived"}
    assert documents(conn)[0][1] == "archived"


def test_no_prune_keeps_removed_file_active(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    (docs / "SOP-012_rev C.md").unlink()
    make_ingestor().ingest(docs, [1], prune=False)

    assert documents(conn)[0][1] == "active"


def test_pruning_does_not_touch_sibling_folders(conn, make_ingestor, docs, tmp_path):
    sibling = tmp_path / "manuali-old"
    sibling.mkdir()
    (sibling / "vecchio.md").write_text(LUBRIFICAZIONE)
    make_ingestor().ingest(sibling, [1])
    make_ingestor().ingest(docs, [1])

    assert [row[1] for row in documents(conn)] == ["active", "active"]


# === Skipped files and failures ===


def test_unsupported_hidden_and_lock_files(conn, make_ingestor, docs):
    (docs / "disegno.dwg").write_bytes(b"\x00")
    (docs / ".DS_Store").write_bytes(b"\x00")
    (docs / "~$bozza.docx").write_bytes(b"\x00")
    results = make_ingestor().ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "added", "disegno.dwg": "skipped"}


def test_document_code_conflict_keeps_first_file(conn, make_ingestor, docs):
    (docs / "copia").mkdir()
    (docs / "copia" / "SOP-012 bozza.md").write_text(LUBRIFICAZIONE.replace("500", "600"))
    results = make_ingestor().ingest(docs, [1])

    assert statuses(results) == {"SOP-012 bozza.md": "conflict", "SOP-012_rev C.md": "added"}
    conflict = next(r for r in results if r.status == "conflict")
    assert "SOP-012_rev C.md" in conflict.detail
    assert len(documents(conn)) == 1


def test_code_conflict_detected_when_language_is_unknown(conn, make_ingestor, docs):
    (docs / "SOP-012_rev C.md").write_text("# SOP-012\n\nM8 25 Nm")
    (docs / "copia").mkdir()
    (docs / "copia" / "SOP-012 bozza.md").write_text("# SOP-012\n\nM8 30 Nm")
    results = make_ingestor().ingest(docs, [1])

    assert sorted(statuses(results).values()) == ["added", "conflict"]
    assert [row[5] for row in documents(conn)] == [None]


def test_file_without_text_is_an_error(conn, make_ingestor, docs):
    (docs / "vuoto.md").write_text("")
    results = make_ingestor().ingest(docs, [1])

    assert statuses(results)["vuoto.md"] == "error"
    assert len(documents(conn)) == 1


def test_wrong_embedding_size_stores_nothing(conn, make_ingestor, docs):
    results = make_ingestor(FakeEmbedder(dimensions=384)).ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "error"}
    assert documents(conn) == []


def test_failed_update_keeps_previous_version_active(conn, make_ingestor, docs):
    make_ingestor().ingest(docs, [1])
    (docs / "SOP-012_rev C.md").write_text(LUBRIFICAZIONE.replace("500", "400"))
    # pgvector rejects NaN, so the write fails after the old version was superseded.
    results = make_ingestor(FakeEmbedder(value=float("nan"))).ingest(docs, [1])

    assert statuses(results) == {"SOP-012_rev C.md": "error"}
    assert [row[1] for row in documents(conn)] == ["active"]
    assert conn.execute("select count(*) from chunks").fetchone() == (1,)


# === Tables ===


def test_table_rows_are_never_split(parser, tmp_path):
    rows = [(f"M{size}", torque) for size, torque in
            [(6, 10), (8, 25), (10, 49), (12, 85), (14, 135), (16, 210), (20, 410)]]
    table = "| Vite | Classe | Coppia (Nm) |\n|---|---|---|\n" + "".join(
        f"| {bolt} | 8.8 | {torque} |\n" for bolt, torque in rows
    )
    path = tmp_path / "coppie.md"
    path.write_text("# Coppie di serraggio\n\n" + table)

    chunks = parser.parse(path).chunks

    assert len(chunks) > 1  # the table is split...
    found = []
    for chunk in chunks:
        assert re.search(r"\| Vite +\| +Classe +\| +Coppia \(Nm\) +\|", chunk.content)
        found += re.findall(r"\| (M\d+) +\| +8\.8 +\| +(\d+) +\|", chunk.content)
    # ...but every row appears whole, with its own torque value, exactly once.
    assert found == [(bolt, str(torque)) for bolt, torque in rows]
