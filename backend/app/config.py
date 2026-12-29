"""Runtime configuration, read from environment variables (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

DEFAULT_CLIP_MODEL = "openai/clip-vit-base-patch32"


def _split_csv(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    clip_model: str
    text_template: str
    allowed_origins: list[str]
    max_upload_mb: int

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


def get_settings() -> Settings:
    data_dir = Path(os.environ.get("DATA_DIR", BACKEND_DIR / "data")).resolve()
    return Settings(
        data_dir=data_dir,
        clip_model=os.environ.get("CLIP_MODEL", DEFAULT_CLIP_MODEL),
        # CLIP was trained on captions, so wrapping a bare query in a caption-like
        # template usually improves text-to-image retrieval.
        text_template=os.environ.get("TEXT_TEMPLATE", "a photo of {}"),
        allowed_origins=_split_csv(os.environ.get("ALLOWED_ORIGINS", "*")),
        max_upload_mb=int(os.environ.get("MAX_UPLOAD_MB", "8")),
    )
