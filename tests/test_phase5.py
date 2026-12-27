"""Phase 5 tests for static frontend serving and SPA fallback safety."""

from pathlib import Path

from fastapi.testclient import TestClient

from clinveil.api import create_app


def test_serves_built_frontend_and_keeps_api_404(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>ClinVeil SPA</body></html>", encoding="utf-8")
    (assets_dir / "app.js").write_text("console.log('ok');", encoding="utf-8")

    client = TestClient(create_app(tmp_path / "build", frontend_dist=dist_dir))

    root = client.get("/")
    assert root.status_code == 200
    assert "ClinVeil SPA" in root.text

    asset = client.get("/assets/app.js")
    assert asset.status_code == 200
    assert "console.log" in asset.text

    spa = client.get("/query")
    assert spa.status_code == 200
    assert "ClinVeil SPA" in spa.text

    missing_api = client.get("/api/does-not-exist")
    assert missing_api.status_code == 404
    assert missing_api.json() == {"detail": "Not found"}
