"""Strict-majority aggregation for heterogeneous semantic Judges."""

from __future__ import annotations

from collections import Counter
from typing import Any, Mapping, Sequence

from .judge import validate_judge_output


def strict_majority_consensus(
    judge_outputs: Sequence[str | Mapping[str, Any] | None],
    *,
    minimum_expected_judges: int = 3,
    minimum_agreement: int = 2,
    confidence_threshold: float = 0.8,
) -> dict[str, Any]:
    """Aggregate over the full selected-Judge denominator."""
    expected = len(judge_outputs)
    valid: list[dict[str, Any]] = []
    returned = 0

    for output in judge_outputs:
        if output is None:
            continue
        try:
            decision = validate_judge_output(output)
        except (TypeError, ValueError):
            continue
        returned += 1
        if (
            decision["verdict"] in {"correct", "incorrect"}
            and not decision["reference_issue"]
            and decision["confidence"] >= confidence_threshold
        ):
            valid.append(decision)

    votes = Counter(decision["verdict"] for decision in valid)
    winner, count = votes.most_common(1)[0] if votes else ("", 0)
    resolved = (
        expected >= minimum_expected_judges
        and returned >= minimum_expected_judges
        and count >= minimum_agreement
        and count * 2 > expected
    )
    verdict = winner if resolved else "uncertain"
    return {
        "verdict": verdict,
        "score": 1.0 if verdict == "correct" else (0.0 if verdict == "incorrect" else None),
        "method": "strict_majority_consensus",
        "votes": dict(votes),
        "expected_judges": expected,
        "returned_judges": returned,
        "agreement": count,
    }
