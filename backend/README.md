---
title: DecorLens API
emoji: 🛋️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# DecorLens API (FastAPI + CLIP + FAISS)

The Python half of DecorLens. It embeds text and images with CLIP, searches them with FAISS, and runs the BM25
keyword baseline used for the evaluation.

The block of YAML above is only needed when this folder is pushed to a **Hugging Face Space** (Docker SDK).
Everywhere else it is ignored. See the repository's top-level `README.md` for the full guide.

## Run locally

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt                       # torch + transformers + faiss-cpu + umap-learn
cp .env.example .env                                  # optional

python -m scripts.prepare_data folder --images-dir /path/to/photos   # or: abo ...
python -m scripts.build_index        # CLIP embeddings + FAISS index + UMAP map
python -m scripts.evaluate           # precision@k / recall@k vs the keyword baseline

uvicorn app.main:app --reload --port 8000             # docs at http://localhost:8000/docs
```

## Endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | `status` (`ok` / `no_index`), item count, model, index type |
| GET | `/api/catalog` | Every item with its 2D map position (powers the embedding map) |
| POST | `/api/search` | Form fields: `query`, `file`, `k`, `mode` (`semantic` or `keyword`), `alpha`. Text, image, or both |
| GET | `/api/similar/{id}?k=12` | "More like this" for a catalog item |
| GET | `/api/evaluation` | Contents of `data/evaluation.json` written by `scripts.evaluate` |
| GET | `/images/{file}` | Product thumbnails |

## Deploy to a Hugging Face Space

1. Create a new Space, choose **Docker**, and pick the free CPU hardware.
2. Copy the contents of this folder into the Space repository: `app/`, `scripts/`, `data/` (with the built
   `catalog.json`, `embeddings.npy`, `index.faiss`, `index_meta.json`, `evaluation.json` and `images/`),
   `Dockerfile`, `requirements.txt` and this `README.md`.
3. If the push is rejected because of large files, run `git lfs track "*.npy" "*.faiss"` first.
4. Wait for the build, then open `https://<your-user>-<space-name>.hf.space/api/health`.
5. Put that URL in Vercel as `VITE_API_URL`.

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

The engine, BM25 and metric tests use a stub encoder, so they need neither torch nor a model download.
The HTTP tests are skipped automatically unless `fastapi` and `httpx` are installed.
