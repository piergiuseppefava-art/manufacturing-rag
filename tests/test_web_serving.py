"""The API serves the built web app at / and answers the page under /api,
like the Vite development server does."""

import pytest
from fastapi.testclient import TestClient

from manufacturing_rag import main
from manufacturing_rag.cache import ResponseCache
from tests.test_api import FakeRag


@pytest.fixture
def web_dir(tmp_path):
    (tmp_path / "index.html").write_text('<div id="root"></div>')
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "index-abc.js").write_text("console.log('app')")
    return tmp_path


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "build_rag_service", lambda settings: FakeRag())
    monkeypatch.setattr(main, "build_authenticator", lambda settings, rag: None)
    monkeypatch.setattr(main, "build_audit_log", lambda rag: None)
    monkeypatch.setattr(main, "cache", ResponseCache(ttl_seconds=60))
    main.app.dependency_overrides[main.current_user] = lambda: main.User("u1", None, 1)
    main.limiter.reset()
    with TestClient(main.app) as c:
        yield c
    main.app.dependency_overrides.clear()


@pytest.fixture
def served(web_dir, client):
    mount = main.mount_web_app(main.app, str(web_dir))
    yield client
    main.app.routes.remove(mount)


def test_the_page_and_its_files_are_served(served):
    page = served.get("/")
    assert page.status_code == 200
    assert '<div id="root">' in page.text
    assert served.get("/assets/index-abc.js").text == "console.log('app')"


def test_the_api_answers_under_api_and_at_its_own_paths(served):
    assert served.get("/api/health").json() == served.get("/health").json()
    answer = served.post("/api/chat", json={"message": "Coppia della vite M10?"})
    assert answer.status_code == 200
    assert answer.json()["status"] == "answered"


def test_the_api_keeps_its_errors_under_api(served):
    assert served.get("/api/nothing-here").status_code == 404
    assert served.get("/nothing-here").status_code == 404


def test_without_a_web_dir_only_the_api_answers(client):
    assert client.get("/").status_code == 404
    assert client.get("/api/health").status_code == 200


def test_a_web_dir_without_a_build_is_refused(tmp_path):
    with pytest.raises(RuntimeError, match=r"index\.html"):
        main.mount_web_app(main.app, str(tmp_path))


# === API documentation: development only ===

DOCUMENTATION = ["/docs", "/redoc", "/openapi.json"]


def test_development_serves_the_api_documentation(client):
    for path in DOCUMENTATION:
        assert client.get(path).status_code == 200, path


def test_production_hides_the_api_documentation(tmp_path):
    """The module builds its app from the settings at import: import it in a
    fresh interpreter with APP_ENV=production, away from the project's .env."""
    import os
    import subprocess
    import sys

    script = (
        "from fastapi.testclient import TestClient\n"
        "from manufacturing_rag.main import app\n"
        "client = TestClient(app)\n"
        f"for path in {DOCUMENTATION!r}:\n"
        "    print(path, client.get(path).status_code, client.get('/api' + path).status_code)\n"
    )
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("SUPABASE", "API_DB", "WEB_DIR"))
    }
    env |= {"APP_ENV": "production", "ANTHROPIC_API_KEY": "test-key"}
    result = subprocess.run(
        [sys.executable, "-c", script],
        cwd=tmp_path,  # no .env there
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert result.stdout.split("\n")[:3] == [f"{path} 404 404" for path in DOCUMENTATION]
