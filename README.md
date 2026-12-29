# DecorLens: Semantic Visual Search Engine for Home Decor Using CLIP Embeddings

> **Project description.** This project develops a web-based visual search system that lets users find home decor
> and furniture products using either natural-language descriptions or example images. The system uses OpenAI's CLIP
> model to convert both images and text into a shared embedding space, and FAISS to retrieve the most semantically
> similar items efficiently. An interactive 2D visualization, built with UMAP dimensionality reduction and D3.js, lets
> users explore how products cluster by style, color, and category, and see how their query relates to the catalog.
> The system is evaluated using retrieval metrics (precision@k, recall@k) and compared against a keyword-based
> baseline to demonstrate the benefit of semantic search. The application is deployed as a full-stack web app with a
> FastAPI backend and a React frontend.

## What is in the box

| Feature | Where it lives |
| --- | --- |
| Search by text, by photo, or both ("this chair, but in navy") | `backend/app/engine.py`, `frontend/src/components/SearchBar.jsx` |
| CLIP embeddings (`openai/clip-vit-base-patch32`) | `backend/app/clip_encoder.py` |
| FAISS nearest-neighbour index (NumPy fallback if FAISS is not installed) | `backend/app/engine.py` |
| Interactive 2D embedding map: zoom, pan, hover previews, query marker | `frontend/src/components/EmbeddingMap.jsx` (D3) |
| UMAP layout of the catalog | `backend/scripts/build_index.py` |
| BM25 keyword baseline and a side-by-side **Compare** view | `backend/app/keyword.py`, `frontend/src/App.jsx` |
| precision@k / recall@k evaluation, shown in an Evaluation tab | `backend/scripts/evaluate.py`, `frontend/src/components/EvaluationPanel.jsx` |
| Blue-on-white UI, animated hover tiles, skeleton loaders, mobile layout | `frontend/src/styles.css` |
| Demo mode that works with **no backend at all** | `frontend/src/demo.js`, `frontend/public/demo/` |

## How the pieces fit

```
Browser (React + D3)  ──►  Vercel (static site)
        │
        │  VITE_API_URL
        ▼
FastAPI backend  ──►  CLIP (text + image → 512-d vectors)
(Hugging Face Space)  FAISS (nearest neighbours)   BM25 (keyword baseline)
        │
        └── data/  catalog.json · embeddings.npy · index.faiss · images/ · evaluation.json
```

If `VITE_API_URL` is not set (or the backend is asleep or down), the site falls back to **demo mode**. It shows a
small bundled catalog of 144 generated illustrations (8 categories × 18 items) searched with a simple synonym table,
and it labels itself "Demo mode" in a banner and a header pill. Demo mode is **not** CLIP, and its map layout is
hand-placed rather than UMAP. It exists so the Vercel deployment always shows something working.

## Repository layout

```
decor-search/
├── frontend/                 React 18 + Vite + D3  → deploy to Vercel
│   ├── src/                  App, components, api client, demo mode, styles
│   ├── public/demo/          demo catalog + 144 SVG illustrations
│   └── vercel.json
├── backend/                  FastAPI + CLIP + FAISS  → deploy to Hugging Face Spaces / Render
│   ├── app/                  API, search engine, CLIP wrapper, BM25, metrics
│   ├── scripts/              prepare_data → build_index → evaluate
│   ├── tests/                pytest suite (no GPU or model download needed)
│   ├── data/                 generated index goes here (git-ignored by default)
│   └── Dockerfile
├── vercel.json               lets you deploy from the repo root too (see below)
└── README.md
```

## 1. Try the frontend (no backend, 2 minutes)

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173  (demo mode)
```

## 2. Run the full stack locally with real CLIP

You need Python 3.10+ and roughly 2 GB of free disk for PyTorch and the CLIP weights.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# a) Prepare a catalog (pick one)
#    Your own photos, one sub-folder per category (photos/sofa/*.jpg, photos/lamp/*.jpg ...):
python -m scripts.prepare_data folder --images-dir /path/to/photos
#    Amazon Berkeley Objects (see "Getting a dataset" below):
python -m scripts.prepare_data abo --listings-dir <...>/listings/metadata --images-dir <...>/images --limit 5000

# b) Embed every image, build the FAISS index and the UMAP map
python -m scripts.build_index

# c) Measure semantic search against the keyword baseline
python -m scripts.evaluate

# d) Start the API (interactive docs at http://localhost:8000/docs)
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cd frontend
echo "VITE_API_URL=http://localhost:8000" > .env.local
npm run dev
```

The header pill switches from "Demo data" to "Live · CLIP ViT-B/32".

### Getting a dataset

The **Amazon Berkeley Objects (ABO)** dataset has product photos plus metadata. From its download page you need
the *listings* archive and the *small images* archive. Extract both, then:

```bash
python -m scripts.prepare_data abo --listings-dir <extracted>/listings/metadata --images-dir <extracted>/images --list-types
```

That prints the product types that exist, so you can choose with `--types`. Check the ABO licence terms before
publishing the product photos in a public portfolio site; the dataset is intended for research use.

Not sure about the exact file layout of your download? Use the `folder` source instead. It only needs images sorted
into sub-folders per category.

## 3. Deploy

The frontend deploys to **Vercel**. The backend deploys to **Hugging Face Spaces** (free CPU, Docker) or Render.

### Why the backend is not on Vercel

CLIP needs PyTorch, which is far larger than Vercel's serverless function size limit, and it needs the model loaded
in memory. Vercel is great for the React app; the model has to live on a host that runs containers.

### Step A: backend on Hugging Face Spaces

1. Complete section 2 so that `backend/data/` contains the built index.
2. Create a Space (SDK: **Docker**, hardware: CPU basic).
3. Copy these into the Space repo: `app/`, `scripts/`, `data/`, `Dockerfile`, `requirements.txt`, `README.md`
   (all from `backend/`). The root `.gitignore` excludes `backend/data/*`, so copy the files directly, or delete
   those lines if you push the whole repo.
4. Push, wait for the build, and open `https://<user>-<space>.hf.space/api/health`. You should see
   `"status": "ok"`.

Render, Fly.io, Railway and Cloud Run also work: point them at `backend/` and its `Dockerfile` (the container
listens on `$PORT`, default 7860).

### Step B: frontend on Vercel

1. Push this repository to GitHub.
2. In Vercel choose **Add New → Project** and import it.
3. Set **Root Directory** to `frontend`. Vercel detects Vite automatically.
   (If you leave it at the repo root, the root `vercel.json` runs the same build, so that works as well.)
4. Add an environment variable `VITE_API_URL` with your Space URL (no trailing slash). Leave it out to ship the
   demo-mode site.
5. Click **Deploy**.

`VITE_API_URL` is read at build time, so redeploy after changing it. To lock the API down, set `ALLOWED_ORIGINS` to
your Vercel URL in the backend's environment (default `*`).

Command-line alternative: `cd frontend && npx vercel`.

> Free Spaces go to sleep when idle. The first request after a pause can take about a minute, and the site shows a
> "Connecting…" banner and falls back to demo mode with a **Retry connection** button if the backend does not answer.

## How the evaluation works

`scripts/evaluate.py` treats a catalog item as relevant to a query when its labels match the query's labels. A query
such as `{"query": "a grey couch", "category": "sofa", "color": "grey"}` has every grey sofa as its relevant set.
Queries are written with everyday synonyms ("couch", "armchair", "carpet") because the BM25 baseline only sees the
literal words in a listing's title and description, which is exactly where semantic search should win. It reports
macro-averaged precision@k and recall@k for k = 1, 5, 10 for both systems and writes `data/evaluation.json`.

Be careful how you describe the results in your write-up:

- Relevance comes from catalog labels, and in the `folder` workflow the colour label is detected from the image
  itself. State this in your methodology section.
- Recall@k is capped when a query has more than k relevant items, so compare the two systems against each other
  rather than against 100%.
- Add your own hand-written queries with `--queries my_queries.json` (a list of
  `{query, category?, color?, style?}`) for a more convincing test set.

## API

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/health` | `status`, item count, model, index type |
| GET | `/api/catalog` | items with 2D map coordinates |
| POST | `/api/search` | form fields `query`, `file`, `k`, `mode` (`semantic` / `keyword`), `alpha` |
| GET | `/api/similar/{id}` | nearest neighbours of a catalog item |
| GET | `/api/evaluation` | the saved evaluation results |

## Known limits

- The query marker on the map is placed at the similarity-weighted centre of the top 5 matches. It is an
  approximation, not a true UMAP projection of the query.
- Searching with a photo *and* text blends the two embeddings (`alpha`, default 0.5). The UI does not expose
  `alpha`; the API does.
- There is no `package-lock.json`. Run `npm install` once in `frontend/` and commit the lockfile so Vercel
  builds are reproducible.

## Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```
