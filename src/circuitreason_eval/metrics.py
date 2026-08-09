"""Fixed-denominator benchmark metrics."""

from __future__ import annotations

from typing import Any, Iterable, Mapping


def fixed_denominator_summary(
    score_rows: Iterable[Mapping[str, Any]],
    expected_total: int,
) -> dict[str, Any]:
    rows = list(score_rows)
    if expected_total < 1:
        raise ValueError("expected_total must be positive")
    ids = [row.get("id") for row in rows if row.get("id") is not None]
    if len(ids) != len(set(ids)):
        raise ValueError("duplicate score IDs")

    correct = sum(row.get("verdict") == "correct" for row in rows)
    score_sum = sum(float(row["score"]) for row in rows if row.get("score") is not None)
    return {
        "expected_total": expected_total,
        "score_rows": len(rows),
        "missing_rows": max(0, expected_total - len(rows)),
        "correct": correct,
        "incorrect": sum(row.get("verdict") == "incorrect" for row in rows),
        "partial": sum(row.get("verdict") == "partial" for row in rows),
        "uncertain_or_invalid": sum(
            row.get("verdict") in {"uncertain", "invalid", "needs_judge"}
            for row in rows
        ),
        "exact_accuracy": correct / expected_total,
        "mean_score": score_sum / expected_total,
    }
