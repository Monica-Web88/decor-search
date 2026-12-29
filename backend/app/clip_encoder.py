"""Thin wrapper around Hugging Face CLIP that returns L2-normalised embeddings.

The model is loaded lazily so that importing this module (and running the unit
tests) does not require torch or a model download.
"""
from __future__ import annotations

import logging
from typing import Iterable, Sequence

import numpy as np
from PIL import Image

logger = logging.getLogger(__name__)


class ClipEncoder:
    def __init__(self, model_name: str, device: str | None = None) -> None:
        self.model_name = model_name
        self._device_pref = device
        self._model = None
        self._processor = None
        self._torch = None
        self.device = "cpu"

    # ------------------------------------------------------------------ loading
    def _load(self) -> None:
        if self._model is not None:
            return
        import torch
        from transformers import CLIPModel, CLIPProcessor

        self._torch = torch
        if self._device_pref:
            self.device = self._device_pref
        elif torch.cuda.is_available():
            self.device = "cuda"
        elif getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
            self.device = "mps"
        else:
            self.device = "cpu"

        logger.info("Loading CLIP model %s on %s", self.model_name, self.device)
        self._processor = CLIPProcessor.from_pretrained(self.model_name)
        self._model = CLIPModel.from_pretrained(self.model_name).to(self.device).eval()

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _as_tensor(output, torch_module):
        """Different transformers versions return a tensor or a model-output object."""
        if torch_module.is_tensor(output):
            return output
        for attr in ("text_embeds", "image_embeds", "pooler_output"):
            value = getattr(output, attr, None)
            if value is not None:
                return value
        return output[0]

    def _normalise(self, features) -> np.ndarray:
        torch = self._torch
        features = features / features.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        return features.detach().cpu().numpy().astype("float32")

    # --------------------------------------------------------------------- API
    def encode_texts(self, texts: Sequence[str], batch_size: int = 64) -> np.ndarray:
        self._load()
        torch = self._torch
        chunks = []
        for start in range(0, len(texts), batch_size):
            batch = list(texts[start : start + batch_size])
            inputs = self._processor(
                text=batch, return_tensors="pt", padding=True, truncation=True, max_length=77
            ).to(self.device)
            with torch.no_grad():
                feats = self._as_tensor(self._model.get_text_features(**inputs), torch)
            chunks.append(self._normalise(feats))
        return np.concatenate(chunks, axis=0)

    def encode_images(self, images: Iterable[Image.Image], batch_size: int = 32) -> np.ndarray:
        self._load()
        torch = self._torch
        images = list(images)
        chunks = []
        for start in range(0, len(images), batch_size):
            batch = [img.convert("RGB") for img in images[start : start + batch_size]]
            inputs = self._processor(images=batch, return_tensors="pt").to(self.device)
            with torch.no_grad():
                feats = self._as_tensor(self._model.get_image_features(**inputs), torch)
            chunks.append(self._normalise(feats))
        return np.concatenate(chunks, axis=0)
