"""FastAPI application.

Run locally:  uvicorn app.main:app --reload --port 8000
Docs:         http://localhost:8000/docs
"""
from __future__ import annotations

import io
import json
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps

from .clip_encoder import ClipEncoder
from .config import Settings, get_settings
from .engine import SearchEngine
from .schemas import CatalogResponse, HealthResponse, SearchResponse

logger = logging.getLogger("decor-search")
logging.basicConfig(level=logging.INFO)


def create_app(settings: Optional[Settings] = None, engine: Optional[SearchEngine] = None) -> FastAPI:
    """App factory. Tests can inject their own settings/engine."""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.engine = engine
        app.state.load_error = None
        if app.state.engine is None:
            try:
                encoder = ClipEncoder(settings.clip_model)
                app.state.engine = SearchEngine(settings.data_dir, encoder, settings.text_template)
                logger.info("Loaded %d items from %s", len(app.state.engine.items), settings.data_dir)
            except FileNotFoundError as exc:
                app.state.load_error = (
                    f"Index files not found ({exc.filename}). Run `python -m scripts.prepare_data` and "
                    "`python -m scripts.build_index` first."
                )
                logger.error(app.state.load_error)
            except Exception as exc:  # keep the process alive so /api/health can explain the problem
                app.state.load_error = f"Failed to load search index: {exc}"
                logger.exception("Failed to load search index")
        yield

    app = FastAPI(
        title="Decor Visual Search API",
        description="Semantic visual search for home decor using CLIP embeddings and FAISS.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    images_dir = settings.data_dir / "images"
    images_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/images", StaticFiles(directory=images_dir), name="images")

    # ------------------------------------------------------------------ helpers
    def get_engine() -> SearchEngine:
        eng: Optional[SearchEngine] = app.state.engine
        if eng is None:
            raise HTTPException(status_code=503, detail=app.state.load_error or "Search index is not loaded.")
        return eng

    def read_upload(upload: UploadFile) -> Image.Image:
        data = upload.file.read(settings.max_upload_bytes + 1)
        if len(data) > settings.max_upload_bytes:
            raise HTTPException(status_code=413, detail=f"Image is larger than {settings.max_upload_mb} MB.")
        try:
            image = Image.open(io.BytesIO(data))
            image.load()
            return ImageOps.exif_transpose(image).convert("RGB")
        except Exception:
            raise HTTPException(status_code=400, detail="Could not read that file as an image.")

    # ---------------------------------------------------------------- endpoints
    @app.get("/", include_in_schema=False)
    def root():
        return {"name": "Decor Visual Search API", "docs": "/docs", "health": "/api/health"}

    @app.get("/api/health", response_model=HealthResponse)
    def health():
        eng: Optional[SearchEngine] = app.state.engine
        if eng is None:
            return HealthResponse(status="no_index", items=0, model=settings.clip_model, index="none")
        return HealthResponse(status="ok", items=len(eng.items), model=eng.encoder.model_name, index=eng.index_kind)

    @app.get("/api/catalog", response_model=CatalogResponse)
    def catalog():
        eng = get_engine()
        return {"items": [eng.public_item(i) for i in range(len(eng.items))], "categories": eng.categories}

    @app.post("/api/search", response_model=SearchResponse)
    def search(
        query: Optional[str] = Form(None),
        file: Optional[UploadFile] = File(None),
        k: int = Form(12),
        mode: str = Form("semantic"),
        alpha: float = Form(0.5),
    ):
        """Text search, image search, or both (hybrid). `mode=keyword` runs the BM25 baseline."""
        eng = get_engine()
        text = (query or "").strip()
        has_file = file is not None and bool(file.filename)

        if not 1 <= k <= 50:
            raise HTTPException(status_code=422, detail="k must be between 1 and 50.")
        if mode not in {"semantic", "keyword"}:
            raise HTTPException(status_code=422, detail="mode must be 'semantic' or 'keyword'.")
        if not text and not has_file:
            raise HTTPException(status_code=422, detail="Provide a text query, an image, or both.")

        if mode == "keyword":
            if not text:
                raise HTTPException(status_code=422, detail="Keyword mode needs a text query.")
            return eng.search_keyword(text, k)

        if has_file:
            image = read_upload(file)
            if text:
                return eng.search_hybrid(text, image, k, alpha=min(max(alpha, 0.0), 1.0))
            return eng.search_image(image, k)
        return eng.search_text(text, k)

    @app.get("/api/similar/{item_id}", response_model=SearchResponse)
    def similar(item_id: str, k: int = Query(12, ge=1, le=50)):
        eng = get_engine()
        try:
            return eng.similar(item_id, k)
        except KeyError:
            raise HTTPException(status_code=404, detail="Unknown item id.")

    @app.get("/api/evaluation")
    def evaluation():
        path = settings.data_dir / "evaluation.json"
        if not path.exists():
            return {"available": False}
        return {"available": True, **json.loads(path.read_text(encoding="utf-8"))}

    return app


app = create_app()
