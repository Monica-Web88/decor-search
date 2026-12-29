"""Encode every catalog image with CLIP, build the FAISS index and the 2D UMAP map.

    python -m scripts.build_index [--data-dir data] [--model openai/clip-vit-base-patch32]

Reads:   data/catalog.json, data/images/*.jpg
Writes:  data/embeddings.npy   (N x D, L2-normalised float32)
         data/index.faiss      (inner product == cosine similarity on normalised vectors)
         data/index_meta.json  (model name, counts)
         data/catalog.json     (x / y map coordinates added, scaled to 0..1)
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from PIL import Image

from app.clip_encoder import ClipEncoder
from app.config import DEFAULT_CLIP_MODEL


def compute_umap(embeddings: np.ndarray, seed: int) -> np.ndarray:
    import umap

    n = len(embeddings)
    if n < 5:
        raise SystemExit("Need at least 5 items to compute a 2D map.")
    reducer = umap.UMAP(
        n_components=2,
        n_neighbors=min(15, n - 1),
        min_dist=0.1,
        metric="cosine",
        random_state=seed,
    )
    coords = reducer.fit_transform(embeddings)
    mins, maxs = coords.min(axis=0), coords.max(axis=0)
    return (coords - mins) / np.maximum(maxs - mins, 1e-9)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--model", default=DEFAULT_CLIP_MODEL)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    catalog_path = data_dir / "catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    items = catalog["items"]
    print(f"Encoding {len(items)} images with {args.model} ...")

    encoder = ClipEncoder(args.model)
    vectors: list[np.ndarray] = []
    started = time.time()
    for start in range(0, len(items), args.batch_size):
        batch = items[start : start + args.batch_size]
        images = []
        for item in batch:
            with Image.open(data_dir / item["image"].lstrip("/")) as img:
                images.append(img.convert("RGB"))
        vectors.append(encoder.encode_images(images, batch_size=args.batch_size))
        done = min(start + args.batch_size, len(items))
        print(f"  {done}/{len(items)}  ({time.time() - started:.0f}s)", end="\r")
    embeddings = np.concatenate(vectors, axis=0).astype("float32")
    print(f"\nEmbeddings: {embeddings.shape}")

    np.save(data_dir / "embeddings.npy", embeddings)

    try:
        import faiss

        index = faiss.IndexFlatIP(embeddings.shape[1])
        index.add(embeddings)
        faiss.write_index(index, str(data_dir / "index.faiss"))
        print("FAISS index written.")
    except ImportError:
        print("faiss not installed - skipping index.faiss (the API rebuilds an index at startup).")

    print("Running UMAP ...")
    coords = compute_umap(embeddings, args.seed)
    for item, (x, y) in zip(items, coords):
        item["x"], item["y"] = round(float(x), 5), round(float(y), 5)
    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=1), encoding="utf-8")

    (data_dir / "index_meta.json").write_text(
        json.dumps({"model": args.model, "count": len(items), "dim": int(embeddings.shape[1])}, indent=2)
    )
    print("Done. Start the API with: uvicorn app.main:app --port 8000")


if __name__ == "__main__":
    main()
