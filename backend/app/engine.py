"""The search engine: CLIP embeddings + FAISS nearest-neighbour search + BM25 baseline."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path
from typing import Any, Optional, Protocol

import numpy as np
from PIL import Image

from .keyword import BM25Index

logger = logging.getLogger(__name__)

try:  # FAISS is the intended index, but keep the app usable where wheels are unavailable.
    import faiss  # type: ignore

    HAS_FAISS = True
except Exception:  # pragma: no cover - depends on the platform
    faiss = None
    HAS_FAISS = False


class Encoder(Protocol):
    model_name: str

    def encode_texts(self, texts: list[str]) -> np.ndarray: ...

    def encode_images(self, images: list[Image.Image]) -> np.ndarray: ...


class NumpyCosineIndex:
    """Brute-force fallback with the same `search` signature as a FAISS flat index."""

    def __init__(self, vectors: np.ndarray) -> None:
        self.vectors = vectors

    def search(self, queries: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
        sims = queries @ self.vectors.T
        k = min(k, sims.shape[1])
        order = np.argsort(-sims, axis=1)[:, :k]
        return np.take_along_axis(sims, order, axis=1), order


def load_index(path: Path, vectors: np.ndarray):
    """Load a saved FAISS index, build one from the vectors, or fall back to NumPy."""
    if HAS_FAISS:
        if path.exists():
            return faiss.read_index(str(path))
        index = faiss.IndexFlatIP(vectors.shape[1])
        index.add(vectors)
        return index
    logger.warning("faiss is not installed - using a slower NumPy index (same results).")
    return NumpyCosineIndex(vectors)


def item_text(item: dict[str, Any]) -> str:
    """The text a keyword engine would index for a listing (title + description only)."""
    return f"{item.get('title', '')} {item.get('description', '')}".strip()


class SearchEngine:
    def __init__(self, data_dir: Path, encoder: Encoder, text_template: str = "a photo of {}") -> None:
        self.data_dir = Path(data_dir)
        self.encoder = encoder
        self.text_template = text_template

        catalog = json.loads((self.data_dir / "catalog.json").read_text(encoding="utf-8"))
        self.items: list[dict[str, Any]] = catalog["items"]
        self.categories: list[str] = catalog.get("categories") or sorted({i["category"] for i in self.items})

        self.embeddings = np.load(self.data_dir / "embeddings.npy").astype("float32")
        if len(self.embeddings) != len(self.items):
            raise ValueError(
                f"catalog has {len(self.items)} items but embeddings.npy has {len(self.embeddings)} rows. "
                "Re-run scripts/build_index.py."
            )

        self.index = load_index(self.data_dir / "index.faiss", self.embeddings)
        self.keyword_index = BM25Index([item_text(i) for i in self.items])
        self.id_to_idx = {item["id"]: idx for idx, item in enumerate(self.items)}

        meta_path = self.data_dir / "index_meta.json"
        self.index_model: Optional[str] = None
        if meta_path.exists():
            self.index_model = json.loads(meta_path.read_text()).get("model")
            if self.index_model and self.index_model != encoder.model_name:
                logger.warning(
                    "Index was built with %s but the query encoder is %s - results will be meaningless.",
                    self.index_model,
                    encoder.model_name,
                )

    # ------------------------------------------------------------------ helpers
    @property
    def index_kind(self) -> str:
        return "faiss" if HAS_FAISS else "numpy"

    def public_item(self, idx: int) -> dict[str, Any]:
        item = self.items[idx]
        return {
            "id": item["id"],
            "title": item["title"],
            "category": item["category"],
            "color": item["color"],
            "color_hex": item["color_hex"],
            "style": item.get("style"),
            "image": item["image"],
            "x": float(item["x"]),
            "y": float(item["y"]),
        }

    def _knn(self, vector: np.ndarray, k: int, exclude_idx: Optional[int] = None) -> list[tuple[int, float]]:
        query = np.ascontiguousarray(vector.reshape(1, -1), dtype="float32")
        fetch = min(k + (1 if exclude_idx is not None else 0), len(self.items))
        scores, ids = self.index.search(query, fetch)
        hits = [(int(i), float(s)) for i, s in zip(ids[0], scores[0]) if i >= 0 and i != exclude_idx]
        return hits[:k]

    def _query_point(self, hits: list[tuple[int, float]]) -> Optional[dict[str, float]]:
        """Place the query on the 2D map at the similarity-weighted centre of its best matches."""
        top = hits[:5]
        if not top:
            return None
        weights = np.array([max(score, 1e-6) for _, score in top], dtype="float64")
        xs = np.array([self.items[i]["x"] for i, _ in top], dtype="float64")
        ys = np.array([self.items[i]["y"] for i, _ in top], dtype="float64")
        return {"x": float((xs * weights).sum() / weights.sum()), "y": float((ys * weights).sum() / weights.sum())}

    def _package(self, hits: list[tuple[int, float]], query_type: str, method: str, started: float) -> dict[str, Any]:
        return {
            "query_type": query_type,
            "method": method,
            "latency_ms": round((time.perf_counter() - started) * 1000, 1),
            "results": [{**self.public_item(i), "score": round(s, 4)} for i, s in hits],
            "query_point": self._query_point(hits),
        }

    def _text_vector(self, query: str) -> np.ndarray:
        return self.encoder.encode_texts([self.text_template.format(query.strip())])[0]

    # ------------------------------------------------------------------ public
    def search_text(self, query: str, k: int) -> dict[str, Any]:
        started = time.perf_counter()
        return self._package(self._knn(self._text_vector(query), k), "text", "clip", started)

    def search_image(self, image: Image.Image, k: int) -> dict[str, Any]:
        started = time.perf_counter()
        vector = self.encoder.encode_images([image])[0]
        return self._package(self._knn(vector, k), "image", "clip", started)

    def search_hybrid(self, query: str, image: Image.Image, k: int, alpha: float = 0.5) -> dict[str, Any]:
        """Blend an example image with a text tweak ("this chair, but in blue")."""
        started = time.perf_counter()
        image_vec = self.encoder.encode_images([image])[0]
        text_vec = self._text_vector(query)
        blended = alpha * image_vec + (1.0 - alpha) * text_vec
        blended = blended / max(float(np.linalg.norm(blended)), 1e-12)
        return self._package(self._knn(blended, k), "hybrid", "clip", started)

    def search_keyword(self, query: str, k: int) -> dict[str, Any]:
        started = time.perf_counter()
        hits = self.keyword_index.search(query, k)
        return self._package(hits, "text", "keyword", started)

    def similar(self, item_id: str, k: int) -> dict[str, Any]:
        started = time.perf_counter()
        idx = self.id_to_idx.get(item_id)
        if idx is None:
            raise KeyError(item_id)
        hits = self._knn(self.embeddings[idx], k, exclude_idx=idx)
        return self._package(hits, "similar", "clip", started)
