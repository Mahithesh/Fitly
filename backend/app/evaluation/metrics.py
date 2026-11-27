"""Precision@5 and Recall@5.

Precision@5 = (relevant jobs inside the top 5) / 5.
Recall@5 = (relevant jobs inside the top 5) / (all jobs labeled relevant).

The denominator of precision is always 5. If a search returns fewer than five
jobs, the empty positions count as not relevant. A job id that appears twice
in the top 5 is counted once; the repeat uses up a position without adding a hit.
A query with no relevant jobs has no defined recall, so recall_at_k returns
None and macro_average skips it.
"""


def _hits(retrieved: list[int], relevant: set[int], k: int) -> int:
    return len(set(retrieved[:k]) & set(relevant))


def precision_at_k(retrieved: list[int], relevant: set[int], k: int = 5) -> float:
    if k <= 0:
        return 0.0
    return _hits(retrieved, relevant, k) / k


def recall_at_k(retrieved: list[int], relevant: set[int], k: int = 5) -> float | None:
    if not relevant:
        return None
    if k <= 0:
        return 0.0
    return _hits(retrieved, relevant, k) / len(relevant)


def macro_average(values: list[float | None]) -> float:
    defined = [value for value in values if value is not None]
    if not defined:
        return 0.0
    return sum(defined) / len(defined)
