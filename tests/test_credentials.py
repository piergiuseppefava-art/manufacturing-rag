import pytest

from manufacturing_rag.ingestion.credentials import credential_locations
from manufacturing_rag.ingestion.parsing import Chunk


def chunk(content, page=None, section=None):
    return Chunk(content=content, section=section, page_start=page, page_end=page, token_count=1)


@pytest.mark.parametrize(
    "text",
    [
        "Accesso manutentore: password: Pr3ss4!2024",
        "PWD = admin123",
        "Parola chiave: Lin3a2",
        "PIN: 4821",
        "api_key=abcd1234efgh5678",
        "-----BEGIN RSA PRIVATE KEY-----",
        "token sk-proj-abcdefghijklmnopqrstuvwx",
        "AKIAABCDEFGHIJKLMNOP",
    ],
)
def test_credentials_are_found(text):
    assert credential_locations([chunk(text, page=4)]) == ["p. 4"]


@pytest.mark.parametrize(
    "text",
    [
        "La password va richiesta al responsabile di reparto.",
        "Cambiare la password al primo accesso.",
        "Pin di centraggio dello stampo: verificare l'usura.",
    ],
)
def test_mentions_of_passwords_are_not_credentials(text):
    assert credential_locations([chunk(text)]) == []


def test_location_falls_back_to_section_then_chunk_number():
    chunks = [chunk("ok"), chunk("password: x1y2z3", section="Accesso"), chunk("pwd: abc123")]
    assert credential_locations(chunks) == ["Accesso", "chunk 3"]
