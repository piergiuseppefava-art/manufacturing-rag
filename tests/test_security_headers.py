"""Security headers on every response of the API and of the page it serves."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from manufacturing_rag import main
from manufacturing_rag.main import SecurityHeaders, content_security_policy
from tests.test_web_serving import client, served, web_dir  # noqa: F401

ALWAYS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "same-origin",
}


def directives(policy: str) -> dict[str, list[str]]:
    parts = [part.split() for part in policy.split(";") if part.strip()]
    return {name: values for name, *values in parts}


@pytest.mark.parametrize("path", ["/", "/assets/index-abc.js", "/api/health", "/health", "/nope"])
def test_every_response_carries_the_headers(served, path):  # noqa: F811
    response = served.get(path)
    for name, value in ALWAYS.items():
        assert response.headers[name] == value
    assert "content-security-policy" in response.headers


def test_answers_carry_the_headers(served):  # noqa: F811
    response = served.post("/api/chat", json={"message": "Coppia della vite M10?"})
    assert response.status_code == 200
    assert response.headers["x-frame-options"] == "DENY"


def test_no_hsts_outside_production(served):  # noqa: F811
    assert "strict-transport-security" not in served.get("/health").headers


def tiny_app(**options) -> TestClient:
    app = FastAPI()

    @app.get("/ping")
    def ping():
        return {"ok": True}

    app.add_middleware(SecurityHeaders, **options)
    return TestClient(app)


def test_hsts_in_production():
    response = tiny_app(policy="default-src 'self'", hsts=True).get("/ping")
    assert response.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"


def test_the_policy_allows_only_the_page_itself_and_supabase():
    policy = directives(content_security_policy("https://abcd1234.supabase.co"))
    assert policy["default-src"] == ["'self'"]
    assert policy["script-src"] == ["'self'"]  # no inline script, no eval
    assert policy["style-src"] == ["'self'"]
    assert policy["font-src"] == ["'self'"]  # the fonts are served with the page
    assert policy["connect-src"] == [
        "'self'",
        "https://abcd1234.supabase.co",
        "wss://abcd1234.supabase.co",
    ]
    assert policy["frame-ancestors"] == ["'none'"]
    assert policy["object-src"] == ["'none'"]
    assert policy["base-uri"] == ["'self'"]
    assert policy["form-action"] == ["'self'"]


def test_without_a_known_project_any_supabase_project_is_allowed():
    policy = directives(content_security_policy(None))
    assert policy["connect-src"] == ["'self'", "https://*.supabase.co", "wss://*.supabase.co"]


def test_the_api_uses_the_configured_supabase_project():
    expected = content_security_policy(main.supabase_url(main.settings))
    assert expected == main.SECURITY_POLICY


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/api/docs"])
def test_the_development_documentation_keeps_its_cdn_scripts(client, path):  # noqa: F811
    """Swagger UI and ReDoc load scripts from a CDN and run an inline one;
    they exist only outside production (DOCUMENTATION_OFF)."""
    response = client.get(path)
    assert response.status_code == 200
    assert "content-security-policy" not in response.headers
    assert response.headers["x-content-type-options"] == "nosniff"
