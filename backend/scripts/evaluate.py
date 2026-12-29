"""Compare CLIP semantic search against the BM25 keyword baseline.

    python -m scripts.evaluate [--data-dir data] [--queries my_queries.json]

Ground truth comes from the catalog labels. A query such as
    {"query": "a grey couch", "category": "sofa", "color": "grey"}
treats every item whose category AND colour match as relevant. Queries are
deliberately written with everyday synonyms ("couch", "armchair") because the
keyword baseline only sees the listing text, which is where semantic search
should help. Supply your own file for hand-written queries; otherwise queries
are generated from the catalog.

Writes data/evaluation.json, which the web app's Evaluation tab displays.
"""
from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.clip_encoder import ClipEncoder
from app.config import DEFAULT_CLIP_MODEL
from app.engine import SearchEngine
from app.metrics import evaluate_run, precision_at_k, recall_at_k

KS = [1, 5, 10]

SYNONYMS: dict[str, list[str]] = {
    "sofa": ["couch", "settee", "lounge sofa"],
    "chair": ["armchair", "seat", "accent chair"],
    "table": ["tabletop", "dining table", "side table"],
    "desk": ["writing desk", "work table", "study desk"],
    "bed": ["bed frame", "sleeping bed", "bedstead"],
    "lamp": ["light", "table lamp", "reading light"],
    "rug": ["carpet", "floor mat", "area rug"],
    "bookshelf": ["bookcase", "shelving unit", "shelves"],
    "mirror": ["looking glass", "wall mirror"],
    "stool": ["bar stool", "small seat"],
    "bench": ["seating bench", "long seat"],
    "ottoman": ["footstool", "pouf"],
    "cabinet": ["storage cabinet", "cupboard"],
    "dresser": ["chest of drawers", "bedroom drawers"],
}


def generate_queries(items: list[dict[str, Any]], min_relevant: int, max_queries: int, seed: int) -> list[dict]:
    rng = random.Random(seed)
    pairs: dict[tuple[str, str], int] = {}
    cats: dict[str, int] = {}
    for item in items:
        pairs[(item["category"], item["color"])] = pairs.get((item["category"], item["color"]), 0) + 1
        cats[item["category"]] = cats.get(item["category"], 0) + 1

    queries: list[dict] = []
    for (category, color), count in sorted(pairs.items()):
        if count >= min_relevant:
            word = rng.choice(SYNONYMS.get(category, [category]))
            queries.append({"query": f"a {color} {word}", "category": category, "color": color})
    for category, count in sorted(cats.items()):
        if count >= min_relevant:
            word = rng.choice(SYNONYMS.get(category, [category]))
            queries.append({"query": f"a {word} for the home", "category": category})

    rng.shuffle(queries)
    return queries[:max_queries]


def relevant_ids(items: list[dict[str, Any]], spec: dict[str, Any]) -> set[str]:
    fields = [f for f in ("category", "color", "style") if spec.get(f)]
    return {i["id"] for i in items if all(str(i.get(f, "")).lower() == str(spec[f]).lower() for f in fields)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--model", default=DEFAULT_CLIP_MODEL)
    parser.add_argument("--queries", help="JSON file: [{query, category?, color?, style?}, ...]")
    parser.add_argument("--min-relevant", type=int, default=3, help="Skip generated queries with fewer relevant items")
    parser.add_argument("--max-queries", type=int, default=150)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    engine = SearchEngine(data_dir, ClipEncoder(args.model))
    specs = (
        json.loads(Path(args.queries).read_text(encoding="utf-8"))
        if args.queries
        else generate_queries(engine.items, args.min_relevant, args.max_queries, args.seed)
    )

    runs = {"semantic": {}, "keyword": {}}
    relevant: dict[str, set[str]] = {}
    top_k = max(KS)

    for spec in specs:
        query = spec["query"]
        rel = relevant_ids(engine.items, spec)
        if not rel:
            continue
        relevant[query] = rel
        runs["semantic"][query] = [r["id"] for r in engine.search_text(query, top_k)["results"]]
        runs["keyword"][query] = [r["id"] for r in engine.search_keyword(query, top_k)["results"]]

    if not relevant:
        raise SystemExit("No usable queries - check that your labels match the catalog.")

    summary = {name: evaluate_run(run, relevant, KS) for name, run in runs.items()}

    per_query = []
    for query, rel in relevant.items():
        row: dict[str, Any] = {"query": query, "relevant": len(rel)}
        for name in runs:
            row[name] = {
                "precision@10": precision_at_k(runs[name][query], rel, 10),
                "recall@10": recall_at_k(runs[name][query], rel, 10),
            }
        per_query.append(row)
    per_query.sort(key=lambda r: r["semantic"]["recall@10"] - r["keyword"]["recall@10"], reverse=True)

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": engine.encoder.model_name,
        "catalog_size": len(engine.items),
        "num_queries": len(relevant),
        "ks": KS,
        "semantic": summary["semantic"],
        "keyword": summary["keyword"],
        "per_query": per_query,
        "notes": (
            "Relevance is defined by catalog labels (category and colour). Recall@k is capped when a query "
            "has more than k relevant items, so compare systems against each other rather than against 100%."
        ),
    }
    out = data_dir / "evaluation.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print(f"{len(relevant)} queries over {len(engine.items)} items\n")
    print(f"{'':<12}" + "".join(f"P@{k:<7}R@{k:<7}" for k in KS))
    for name in ("keyword", "semantic"):
        row = "".join(f"{summary[name]['precision'][str(k)]:<9.3f}{summary[name]['recall'][str(k)]:<9.3f}" for k in KS)
        print(f"{name:<12}{row}")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
