"""Route each prediction to deterministic or semantic evaluation."""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .consensus import strict_majority_consensus
from .deterministic import deterministic_score


def score_item(
    record: Mapping[str, Any],
    prediction: Any,
    judge_outputs: Sequence[str | Mapping[str, Any] | None] = (),
) -> dict[str, Any]:
    deterministic = deterministic_score(record, prediction)
    if deterministic["verdict"] != "needs_judge":
        return deterministic
    if not judge_outputs:
        return {
            "verdict": "uncertain",
            "score": None,
            "method": "semantic_consensus_missing",
        }
    return strict_majority_consensus(judge_outputs)
