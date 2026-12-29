"""End-to-end engine test using a stub encoder (no torch / model download needed)."""
import json

import numpy as np
import pytest
from PIL import Image

from app.engine import SearchEngine

# Four axes: sofa, lamp, chair, other. Items are unit vectors pointing mostly along one axis.
AXES = {"sofa": 0, "lamp": 1, "chair": 2}


def unit(vec):
    vec = np.asarray(vec, dtype="float32")
    return vec / np.linalg.norm(vec)


class StubEncoder:
    model_name = "stub"

    def encode_texts(self, texts):
        out = []
        for text in texts:
            vec = np.zeros(4, dtype="float32")
            for word, axis in AXES.items():
                if word in text or ("couch" in text and word == "sofa"):  # "couch" ~ "sofa" semantically
                    vec[axis] = 1.0
            out.append(unit(vec if vec.any() else [0, 0, 0, 1]))
        return np.stack(out)

    def encode_images(self, images):
        # Red images look like lamps, everything else like sofas.
        out = []
        for image in images:
            r, g, b = image.convert("RGB").resize((1, 1)).getpixel((0, 0))
            out.append(unit([0, 1, 0, 0] if r > 200 and g < 80 else [1, 0, 0, 0]))
        return np.stack(out)


@pytest.fixture()
def engine(tmp_path):
    specs = [
        ("sofa-1", "Velvet Sofa", "sofa", [1, 0.1, 0, 0], (0.1, 0.1)),
        ("sofa-2", "Linen Sofa", "sofa", [1, 0, 0.1, 0], (0.2, 0.1)),
        ("lamp-1", "Brass Lamp", "lamp", [0.1, 1, 0, 0], (0.8, 0.8)),
        ("lamp-2", "Glass Lamp", "lamp", [0, 1, 0.1, 0], (0.9, 0.8)),
        ("chair-1", "Oak Chair", "chair", [0, 0.1, 1, 0], (0.5, 0.5)),
    ]
    items, vectors = [], []
    for item_id, title, category, vec, (x, y) in specs:
        items.append(
            {"id": item_id, "title": title, "category": category, "color": "grey", "color_hex": "#999999",
             "style": None, "image": f"/images/{item_id}.jpg", "x": x, "y": y}
        )
        vectors.append(unit(vec))
    (tmp_path / "catalog.json").write_text(json.dumps({"items": items}))
    np.save(tmp_path / "embeddings.npy", np.stack(vectors))
    return SearchEngine(tmp_path, StubEncoder(), text_template="{}")


def test_text_search_finds_semantic_match_without_shared_words(engine):
    result = engine.search_text("couch", k=2)
    assert result["method"] == "clip"
    assert {r["id"] for r in result["results"]} == {"sofa-1", "sofa-2"}


def test_keyword_baseline_misses_the_same_query(engine):
    assert engine.search_keyword("couch", k=5)["results"] == []
    assert engine.search_keyword("sofa", k=5)["results"][0]["category"] == "sofa"


def test_image_search_uses_the_image_embedding(engine):
    red = Image.new("RGB", (32, 32), (255, 0, 0))
    ids = {r["id"] for r in engine.search_image(red, k=2)["results"]}
    assert ids == {"lamp-1", "lamp-2"}


def test_hybrid_search_blends_image_and_text(engine):
    sofa_like = Image.new("RGB", (32, 32), (10, 10, 10))
    result = engine.search_hybrid("lamp", sofa_like, k=5, alpha=0.5)
    assert result["query_type"] == "hybrid"
    assert len(result["results"]) == 5


def test_similar_excludes_the_item_itself(engine):
    result = engine.similar("sofa-1", k=3)
    ids = [r["id"] for r in result["results"]]
    assert "sofa-1" not in ids
    assert ids[0] == "sofa-2"


def test_similar_unknown_id_raises(engine):
    with pytest.raises(KeyError):
        engine.similar("nope", k=3)


def test_query_point_is_inside_the_cluster_of_matches(engine):
    point = engine.search_text("couch", k=2)["query_point"]
    assert 0.1 <= point["x"] <= 0.2 and point["y"] == pytest.approx(0.1)


def test_scores_are_sorted_descending_and_k_is_respected(engine):
    result = engine.search_text("lamp", k=3)
    scores = [r["score"] for r in result["results"]]
    assert len(scores) == 3 and scores == sorted(scores, reverse=True)


def test_mismatched_embeddings_raise(tmp_path):
    (tmp_path / "catalog.json").write_text(json.dumps({"items": [
        {"id": "a", "title": "A", "category": "x", "color": "grey", "color_hex": "#999999",
         "image": "/images/a.jpg", "x": 0, "y": 0}]}))
    np.save(tmp_path / "embeddings.npy", np.zeros((2, 4), dtype="float32"))
    with pytest.raises(ValueError):
        SearchEngine(tmp_path, StubEncoder())
