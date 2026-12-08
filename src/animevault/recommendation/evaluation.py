from __future__ import annotations

import math
from typing import Iterable, Mapping


def precision_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int) -> float:
    if k <= 0:
        return 0.0
    top = list(retrieved)[:k]
    return len(set(top) & set(relevant)) / k


def recall_at_k(retrieved: Iterable[str], relevant: Iterable[str], k: int) -> float:
    if k <= 0 or not relevant:
        return 0.0
    top = list(retrieved)[:k]
    return len(set(top) & set(relevant)) / len(relevant)


def ndcg_at_k(
    retrieved: Iterable[str],
    relevance: Mapping[str, float],
    k: int,
) -> float:
    if k <= 0:
        return 0.0

    def dcg(grades: list[float]) -> float:
        return sum(
            (2**grade - 1) / math.log2(rank + 2)
            for rank, grade in enumerate(grades[:k], start=1)
        )

    gains = [float(relevance.get(item, 0)) for item in list(retrieved)[:k]]
    ideal = sorted(
        (float(relevance.get(item, 0)) for item in retrieved),
        reverse=True,
    )[:k]
    ideal_dcg = dcg(ideal)
    return dcg(gains) / ideal_dcg if ideal_dcg else 0.0
