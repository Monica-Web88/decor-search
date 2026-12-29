"""Build the product catalog (thumbnails + metadata) that the index is built from.

Two sources are supported:

1. Amazon Berkeley Objects (ABO) - https://amazon-berkeley-objects.s3.amazonaws.com/index.html
   Download `abo-listings.tar` and `abo-images-small.tar`, extract them, then run:

       python -m scripts.prepare_data abo \
           --listings-dir /path/to/abo-listings/listings/metadata \
           --images-dir   /path/to/abo-images-small/images \
           --limit 5000

   Not sure which product types exist? Run the same command with `--list-types`.

2. Any folder of images, with one sub-folder per category:

       python -m scripts.prepare_data folder --images-dir /path/to/photos
       (photos/sofa/a.jpg, photos/lamp/b.jpg, ...)

Output (in backend/data by default):
    images/<id>.jpg   384px thumbnails served by the API
    catalog.json      item metadata (x/y map coordinates are added by build_index.py)
"""
from __future__ import annotations

import argparse
import csv
import gzip
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Iterator, Optional

from PIL import Image, ImageOps

from app.colors import dominant_color

THUMB_SIZE = 384
DEFAULT_ABO_TYPES = [
    "SOFA", "CHAIR", "TABLE", "DESK", "BED", "LAMP", "RUG", "OTTOMAN", "BENCH",
    "STOOL", "BOOKCASE", "SHELF", "CABINET", "DRESSER", "MIRROR", "VASE", "PILLOW",
]
CATEGORY_ALIASES = {"bookcase": "bookshelf", "shelf": "bookshelf", "light fixture": "lamp"}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


# --------------------------------------------------------------------------- shared
def normalise_category(raw: str) -> str:
    name = raw.strip().lower().replace("_", " ")
    return CATEGORY_ALIASES.get(name, name)


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40]


def save_thumbnail(src: Path, dest: Path) -> Optional[tuple[str, str]]:
    """Resize to a thumbnail and return (colour_name, colour_hex), or None if unreadable."""
    try:
        with Image.open(src) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((THUMB_SIZE, THUMB_SIZE))
            name, hex_value = dominant_color(img)
            dest.parent.mkdir(parents=True, exist_ok=True)
            img.save(dest, "JPEG", quality=85, optimize=True)
            return name, hex_value
    except Exception as exc:
        print(f"  skipped {src.name}: {exc}", file=sys.stderr)
        return None


def write_catalog(out_dir: Path, items: list[dict[str, Any]]) -> None:
    categories = sorted({i["category"] for i in items})
    for item in items:
        item.setdefault("x", 0.5)
        item.setdefault("y", 0.5)
    (out_dir / "catalog.json").write_text(
        json.dumps({"items": items, "categories": categories}, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    counts = Counter(i["category"] for i in items)
    print(f"\nWrote {len(items)} items to {out_dir / 'catalog.json'}")
    for cat, n in counts.most_common():
        print(f"  {cat:<14}{n}")
    print("\nNext: python -m scripts.build_index")


# ------------------------------------------------------------------------------ ABO
def iter_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                yield json.loads(line)


def english_value(entries: Any) -> Optional[str]:
    """ABO fields look like [{"language_tag": "en_US", "value": "..."}, ...] (plain strings also work)."""
    for entry in entries or []:
        if isinstance(entry, str):
            if entry.strip():
                return entry.strip()
            continue
        if str(entry.get("language_tag", "")).lower().startswith("en") and entry.get("value"):
            return str(entry["value"]).strip()
    return None


def first_value(entries: Any) -> str:
    """First value of a field stored as a list of {"value": ...} dicts or plain strings."""
    for entry in entries or []:
        value = entry if isinstance(entry, str) else entry.get("value", "")
        if value:
            return str(value)
    return ""


def load_abo_image_paths(images_dir: Path) -> dict[str, str]:
    for candidate in (images_dir / "metadata" / "images.csv.gz", images_dir / "metadata" / "images.csv"):
        if candidate.exists():
            opener = gzip.open if candidate.suffix == ".gz" else open
            with opener(candidate, "rt", encoding="utf-8", newline="") as handle:
                return {row["image_id"]: row["path"] for row in csv.DictReader(handle)}
    raise FileNotFoundError(f"Could not find images/metadata/images.csv(.gz) under {images_dir}")


def run_abo(args: argparse.Namespace) -> None:
    listing_files = sorted(
        p for p in Path(args.listings_dir).rglob("listings_*.json*") if p.suffix in {".json", ".gz"}
    )
    if not listing_files:
        sys.exit(f"No listings_*.json(.gz) files found under {args.listings_dir}")

    if args.list_types:
        counts: Counter[str] = Counter()
        for path in listing_files:
            for rec in iter_jsonl(path):
                counts[first_value(rec.get("product_type")) or "?"] += 1
        print("Most common product types (use --types to choose):")
        for name, n in counts.most_common(50):
            print(f"  {name:<30}{n}")
        return

    wanted = {t.strip().upper() for t in args.types.split(",")}
    image_paths = load_abo_image_paths(Path(args.images_dir))
    images_root = Path(args.images_dir) / "small"

    candidates: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for path in listing_files:
        for rec in iter_jsonl(path):
            product_type = first_value(rec.get("product_type"))
            title = english_value(rec.get("item_name"))
            image_id = rec.get("main_image_id")
            if product_type.upper() not in wanted or not title or image_id not in image_paths:
                continue
            candidates[normalise_category(product_type)].append(
                {
                    "source_id": rec.get("item_id", image_id),
                    "title": title,
                    "category": normalise_category(product_type),
                    "style": english_value(rec.get("style")),
                    "file": images_root / image_paths[image_id],
                }
            )

    rng = random.Random(args.seed)
    per_category = max(1, args.limit // max(1, len(candidates)))
    out_dir = Path(args.out)
    items: list[dict[str, Any]] = []

    for category, pool in sorted(candidates.items()):
        rng.shuffle(pool)
        kept = 0
        for rec in pool:
            if kept >= per_category:
                break
            item_id = f"{slugify(category)}-{rec['source_id']}"
            colour = save_thumbnail(rec["file"], out_dir / "images" / f"{item_id}.jpg")
            if colour is None:
                continue
            items.append(
                {
                    "id": item_id,
                    "title": rec["title"],
                    "category": category,
                    "color": colour[0],
                    "color_hex": colour[1],
                    "style": rec["style"],
                    "image": f"/images/{item_id}.jpg",
                }
            )
            kept += 1
        print(f"{category:<14}{kept} items")

    if not items:
        sys.exit("No items were prepared - check --types, --listings-dir and --images-dir.")
    write_catalog(out_dir, items)


# ---------------------------------------------------------------------------- folder
def run_folder(args: argparse.Namespace) -> None:
    root = Path(args.images_dir)
    out_dir = Path(args.out)
    items: list[dict[str, Any]] = []
    for category_dir in sorted(p for p in root.iterdir() if p.is_dir()):
        category = normalise_category(category_dir.name)
        files = sorted(p for p in category_dir.rglob("*") if p.suffix.lower() in IMAGE_EXTS)
        for n, file in enumerate(files[: args.per_category], start=1):
            item_id = f"{slugify(category)}-{n:04d}"
            colour = save_thumbnail(file, out_dir / "images" / f"{item_id}.jpg")
            if colour is None:
                continue
            items.append(
                {
                    "id": item_id,
                    "title": f"{colour[0].title()} {category.title()} {n}",
                    "category": category,
                    "color": colour[0],
                    "color_hex": colour[1],
                    "style": None,
                    "image": f"/images/{item_id}.jpg",
                }
            )
    if not items:
        sys.exit(f"No images found under {root} (expected one sub-folder per category).")
    write_catalog(out_dir, items)


# ------------------------------------------------------------------------------ CLI
def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="source", required=True)

    abo = sub.add_parser("abo", help="Amazon Berkeley Objects listings + small images")
    abo.add_argument("--listings-dir", required=True)
    abo.add_argument("--images-dir", required=True, help="The ABO `images` directory (contains metadata/ and small/)")
    abo.add_argument("--out", default="data")
    abo.add_argument("--types", default=",".join(DEFAULT_ABO_TYPES), help="Comma-separated ABO product types")
    abo.add_argument("--limit", type=int, default=5000, help="Approximate total items (split evenly across categories)")
    abo.add_argument("--seed", type=int, default=42)
    abo.add_argument("--list-types", action="store_true", help="Print the most common product types and exit")
    abo.set_defaults(func=run_abo)

    folder = sub.add_parser("folder", help="A folder of images with one sub-folder per category")
    folder.add_argument("--images-dir", required=True)
    folder.add_argument("--out", default="data")
    folder.add_argument("--per-category", type=int, default=800)
    folder.set_defaults(func=run_folder)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
