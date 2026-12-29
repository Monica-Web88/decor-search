"""Pydantic response models (they also power the interactive docs at /docs)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class Item(BaseModel):
    id: str
    title: str
    category: str
    color: str
    color_hex: str
    style: Optional[str] = None
    image: str
    x: float
    y: float


class Hit(Item):
    score: float


class QueryPoint(BaseModel):
    x: float
    y: float


class SearchResponse(BaseModel):
    query_type: str  # text | image | hybrid | similar
    method: str  # clip | keyword
    latency_ms: float
    results: list[Hit]
    query_point: Optional[QueryPoint] = None


class CatalogResponse(BaseModel):
    items: list[Item]
    categories: list[str]


class HealthResponse(BaseModel):
    status: str
    items: int
    model: str
    index: str
