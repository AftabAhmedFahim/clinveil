"""Phase 0 smoke tests for the ClinVeil API and CLI."""

from fastapi.testclient import TestClient

from clinveil.api import app
from clinveil.cli import build_parser


def test_health_endpoint() -> None:
    """Health endpoint returns ok status."""
    client = TestClient(app)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_cli_lists_commands() -> None:
    """CLI parser registers all planned subcommands."""
    help_text = build_parser().format_help()
    for command in ("run", "answer", "break", "serve"):
        assert command in help_text
