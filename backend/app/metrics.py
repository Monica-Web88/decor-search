"""Retrieval metrics used in the evaluation (precision@k, recall@k)."""
from __future__ import annotations

from typing import Mapping, Sequence


def precision_at_k(ranked_ids: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of the top-k results that are relevant."""
    if k <= 0:
        raise ValueError("k must be positive")
    top = ranked_ids[:k]
    hits = sum(1 for item_id in top if item_id in relevant)
    # Divide by k (not len(top)) so a system that returns fewer than k results is penalised.
    return hits / k


def recall_at_k(ranked_ids: Sequence[str], relevant: set[str], k: int) -> float:
    """Fraction of all relevant items that appear in the top-k results."""
    if not relevant:
        raise ValueError("recall is undefined when there are no relevant items")
    hits = sum(1 for item_id in ranked_ids[:k] if item_id in relevant)
    return hits / len(relevant)


def evaluate_run(
    runs: Mapping[str, Sequence[str]],
    relevant: Mapping[str, set[str]],
    ks: Sequence[int],
) -> dict[str, dict[str, float]]:
    """Macro-average precision@k and recall@k over all queries that have relevant items."""
    queries = [q for q in runs if relevant.get(q)]
    out: dict[str, dict[str, float]] = {"precision": {}, "recall": {}}
    for k in ks:
        if not queries:
            out["precision"][str(k)] = 0.0
            out["recall"][str(k)] = 0.0
            continue
        out["precision"][str(k)] = sum(precision_at_k(runs[q], relevant[q], k) for q in queries) / len(queries)
        out["recall"][str(k)] = sum(recall_at_k(runs[q], relevant[q], k) for q in queries) / len(queries)
    return out
