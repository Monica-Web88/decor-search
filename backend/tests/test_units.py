"""Pure-logic tests: BM25 baseline, retrieval metrics and dominant-colour detection."""
import pytest
from PIL import Image

from app.colors import dominant_color
from app.keyword import BM25Index, tokenize
from app.metrics import evaluate_run, precision_at_k, recall_at_k
from scripts.prepare_data import english_value, first_value


def test_tokenize_lowercases_and_drops_stopwords():
    assert tokenize("The Velvet SOFA, with legs!") == ["velvet", "sofa", "legs"]


def test_bm25_ranks_matching_document_first():
    docs = ["grey velvet sofa", "oak dining table", "brass floor lamp"]
    index = BM25Index(docs)
    ranked = index.search("sofa", k=3)
    assert [doc for doc, _ in ranked] == [0]  # only the matching doc has a score


def test_bm25_cannot_match_synonyms():
    """The whole point of the baseline: 'couch' never matches a listing titled 'sofa'."""
    index = BM25Index(["grey velvet sofa", "oak dining table"])
    assert index.search("couch", k=5) == []


def test_bm25_prefers_rarer_terms():
    index = BM25Index(["blue sofa", "blue chair", "blue lamp", "red sofa"])
    best_doc, _ = index.search("red sofa", k=1)[0]
    assert best_doc == 3


def test_precision_and_recall():
    ranked = ["a", "b", "c", "d", "e"]
    relevant = {"a", "c", "z"}
    assert precision_at_k(ranked, relevant, 5) == pytest.approx(2 / 5)
    assert recall_at_k(ranked, relevant, 5) == pytest.approx(2 / 3)
    assert precision_at_k(ranked, relevant, 1) == 1.0
    assert recall_at_k(ranked, relevant, 1) == pytest.approx(1 / 3)


def test_precision_penalises_short_result_lists():
    assert precision_at_k(["a"], {"a"}, 10) == pytest.approx(0.1)


def test_recall_requires_relevant_items():
    with pytest.raises(ValueError):
        recall_at_k(["a"], set(), 5)


def test_evaluate_run_macro_average():
    runs = {"q1": ["a", "b"], "q2": ["x", "y"]}
    relevant = {"q1": {"a"}, "q2": {"y"}}
    out = evaluate_run(runs, relevant, [1, 2])
    assert out["precision"]["1"] == pytest.approx(0.5)  # q1 hit, q2 miss
    assert out["recall"]["2"] == pytest.approx(1.0)


@pytest.mark.parametrize(
    "rgb,expected",
    [((200, 40, 40), "red"), ((50, 100, 200), "blue"), ((60, 140, 80), "green")],
)
def test_dominant_color_ignores_white_background(rgb, expected):
    image = Image.new("RGB", (100, 100), (255, 255, 255))
    image.paste(Image.new("RGB", (50, 50), rgb), (25, 25))
    name, hex_value = dominant_color(image)
    assert name == expected
    assert hex_value.startswith("#") and len(hex_value) == 7


def test_abo_field_helpers_accept_dicts_and_plain_strings():
    entries = [{"language_tag": "de_DE", "value": "Sofa"}, {"language_tag": "en_US", "value": " Velvet Sofa "}]
    assert english_value(entries) == "Velvet Sofa"
    assert english_value(["Plain title"]) == "Plain title"
    assert english_value(None) is None
    assert first_value([{"value": "SOFA"}]) == "SOFA"
    assert first_value(["CHAIR"]) == "CHAIR"
    assert first_value([]) == ""
