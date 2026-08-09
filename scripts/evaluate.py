#!/usr/bin/env python3
"""Score CircuitReason-1K predictions under the reported protocol."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from circuitreason_eval import fixed_denominator_summary, parse_model_json, score_item  # noqa: E402


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def candidate_answer(row: dict[str, Any]) -> str:
    if row.get("status", "success") != "success":
        return ""
    if row.get("prediction") is not None:
        return str(row["prediction"])
    if isinstance(row.get("response"), str):
        try:
            return str(parse_model_json(row["response"]).get("answer", ""))
        except (ValueError, json.JSONDecodeError):
            return ""
    return ""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--judge-decisions", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    args = parser.parse_args()

    dataset = read_jsonl(args.dataset)
    predictions = {str(row["id"]): row for row in read_jsonl(args.predictions)}
    judge_decisions = (
        json.loads(args.judge_decisions.read_text(encoding="utf-8"))
        if args.judge_decisions else {}
    )

    scores: list[dict[str, Any]] = []
    for record in dataset:
        item_id = str(record["id"])
        prediction = candidate_answer(predictions.get(item_id, {}))
        result = score_item(record, prediction, judge_decisions.get(item_id, []))
        scores.append({"id": item_id, "prediction": prediction, **result})

    args.output.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in scores),
        encoding="utf-8",
    )
    summary = fixed_denominator_summary(scores, expected_total=len(dataset))
    args.summary.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
