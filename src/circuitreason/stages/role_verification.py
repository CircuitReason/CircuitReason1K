"""Stage 5 — Role-Separated Verification.

Three views are kept separate:
  * source reviewer: source pages + question + proposed Gold;
  * blind solver: released image(s) + question only;
  * deterministic verifier: typed values, units, signs, phases, and slots.

A blind-solver disagreement triggers source re-examination. It does not by
itself overwrite source-grounded Gold or discard a potentially difficult item.
"""

import math

from circuitreason.io import load_prompt, write_jsonl


def _numeric_agreement(gold: dict, prediction: dict) -> bool | None:
    if gold.get("type") != "numeric" or prediction.get("type") != "numeric":
        return None
    if gold.get("unit") != prediction.get("unit"):
        return False
    expected, observed = float(gold["value"]), float(prediction["value"])
    tolerance = max(float(gold.get("absolute_tolerance", 1e-6)), abs(expected) * 0.02)
    return math.isclose(expected, observed, abs_tol=tolerance, rel_tol=0.0)


def verify_items(items: list[dict], source_client, blind_client, config: dict) -> list[dict]:
    source_prompt = load_prompt("prompts/source_reviewer.md")
    blind_prompt = load_prompt("prompts/blind_solver.md")
    verified = []
    for item in items:
        source_review = source_client.complete_json(
            source_prompt,
            {
                "question": item["question"],
                "answer": item["answer"],
                "short_answer": item["short_answer"],
                "reference_solution": item["reference_solution"],
                "source": item["source"],
            },
            item["source_page_paths"],
        )
        blind = blind_client.complete_json(
            blind_prompt,
            {"question": item["question"], "answer_schema": item["answer"].get("type")},
            item["image_paths"],
        )
        deterministic = _numeric_agreement(item["answer"], blind.get("answer", {}))
        disagreement = deterministic is False or blind.get("agrees_with_gold") is False

        item["verification"] = {
            "source_review": source_review,
            "blind_prediction": blind,
            "deterministic_agreement": deterministic,
            "hard_disagreement": bool(disagreement and source_review.get("gold_supported")),
            "status": "verified" if source_review.get("gold_supported") else "manual_review",
        }
        if item["verification"]["status"] == "verified":
            verified.append(item)
    write_jsonl(f'{config["work_dir"]}/05_verified.jsonl', verified)
    return verified
