# Works on Hugging Face Spaces (Docker SDK, port 7860), Render, Fly.io, Railway, Cloud Run...
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

# libgomp is required by faiss / torch
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Spaces runs containers as uid 1000; other hosts are fine with it too.
RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    HF_HOME=/home/user/.cache/huggingface
WORKDIR $HOME/app

# CPU-only torch keeps the image far smaller than the default CUDA build.
COPY --chown=user requirements.txt .
RUN pip install --user torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install --user -r requirements.txt

# Bake the CLIP weights into the image so cold starts don't download ~600 MB.
ARG CLIP_MODEL=openai/clip-vit-base-patch32
ENV CLIP_MODEL=${CLIP_MODEL}
RUN python -c "import os; from transformers import CLIPModel, CLIPProcessor; m=os.environ['CLIP_MODEL']; CLIPModel.from_pretrained(m); CLIPProcessor.from_pretrained(m)"

COPY --chown=user app ./app
COPY --chown=user scripts ./scripts
# Built index + thumbnails (create them locally first with scripts.prepare_data and scripts.build_index).
COPY --chown=user data ./data

ENV PORT=7860
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT}"]
