"""HTTP-level tests. Skipped automatically when fastapi/httpx are not installed."""
import io

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("httpx")

from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from tests.test_engine import StubEncoder, engine  # noqa: E402,F401  (fixture re-used)


@pytest.fixture()
def client(engine, tmp_path):  # noqa: F811
    settings = Settings(
        data_dir=tmp_path, clip_model="stub", text_template="{}", allowed_origins=["*"], max_upload_mb=1
    )
    with TestClient(create_app(settings=settings, engine=engine)) as test_client:
        yield test_client


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and body["items"] == 5


def test_catalog_lists_items(client):
    body = client.get("/api/catalog").json()
    assert len(body["items"]) == 5 and "sofa" in body["categories"]


def test_text_search(client):
    response = client.post("/api/search", data={"query": "couch", "k": "2"})
    assert response.status_code == 200
    assert response.json()["results"][0]["category"] == "sofa"


def test_keyword_mode_returns_baseline_results(client):
    response = client.post("/api/search", data={"query": "couch", "mode": "keyword"})
    assert response.status_code == 200
    assert response.json()["results"] == [] and response.json()["method"] == "keyword"


def test_image_search(client):
    buffer = io.BytesIO()
    Image.new("RGB", (16, 16), (255, 0, 0)).save(buffer, "PNG")
    response = client.post("/api/search", files={"file": ("red.png", buffer.getvalue(), "image/png")}, data={"k": "2"})
    assert response.status_code == 200
    assert {r["category"] for r in response.json()["results"]} == {"lamp"}


def test_search_requires_input(client):
    assert client.post("/api/search", data={"k": "5"}).status_code == 422


def test_bad_image_is_rejected(client):
    response = client.post("/api/search", files={"file": ("x.png", b"not an image", "image/png")})
    assert response.status_code == 400


def test_similar_and_404(client):
    assert client.get("/api/similar/sofa-1?k=2").status_code == 200
    assert client.get("/api/similar/unknown").status_code == 404


def test_evaluation_not_available_by_default(client):
    assert client.get("/api/evaluation").json() == {"available": False}
