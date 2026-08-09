"""Conservative deterministic scoring for typed answer contracts."""

from __future__ import annotations

import math
import re
from typing import Any, Mapping


_QUANTITY = re.compile(
    r"(?P<value>[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s*"
    r"(?P<unit>[GMkKmunpµμ]?(?:rad/s|V/s|A/s|Wb|VA|var|Ω|ohms?|Hz|V|A|W|J|F|H|S|C|s)|deg(?:rees?)?|°|%)?",
    re.I,
)
_PREFIX = {
    "": 1.0, "G": 1e9, "M": 1e6, "k": 1e3, "K": 1e3,
    "m": 1e-3, "u": 1e-6, "µ": 1e-6, "μ": 1e-6,
    "n": 1e-9, "p": 1e-12,
}


def normalize_text(value: Any) -> str:
    text = str(value or "").casefold()
    text = text.replace("−", "-").replace("–", "-")
    text = re.sub(r"\\(?:mathrm|text)\{([^{}]*)\}", r"\1", text)
    text = re.sub(r"[\s$`{}\\]", "", text)
    return text.rstrip(".")


def normalize_unit(raw: Any) -> tuple[str, float]:
    unit = str(raw or "").strip().replace("Ω", "Ω").replace("\\Omega", "Ω")
    unit = unit.replace("{", "").replace("}", "")
    aliases = {
        "ohm": "Ω", "ohms": "Ω", "degree": "°", "degrees": "°",
        "deg": "°", "dimensionless": "1",
    }
    unit = aliases.get(unit.casefold(), unit)
    if not unit:
        return "", 1.0
    if unit in {"°", "%", "1", "var"}:
        return unit, 1.0

    match = re.fullmatch(
        r"([GMkKmunpµμ]?)(rad/s|V/s|A/s|Wb|VA|Ω|Hz|V|A|W|J|F|H|S|C|s)",
        unit,
        re.I,
    )
    if not match:
        return unit.casefold(), 1.0
    prefix, base = match.groups()
    canonical = {
        "rad/s": "rad/s", "v/s": "V/s", "a/s": "A/s", "wb": "Wb",
        "va": "VA", "hz": "Hz", "s": "s", "ω": "Ω",
    }.get(base.casefold(), base.upper())
    return canonical, _PREFIX.get(prefix, _PREFIX.get(prefix.casefold(), 1.0))


def extract_quantities(text: Any) -> list[dict[str, Any]]:
    source = re.sub(
        r"(?<=\d)\s*[x×]\s*10\s*\^\s*([-+]?\d+)",
        r"e\1",
        str(text or "").replace("−", "-"),
        flags=re.I,
    )
    values: list[dict[str, Any]] = []
    for match in _QUANTITY.finditer(source):
        number = float(match.group("value"))
        if not math.isfinite(number):
            continue
        raw_unit = match.group("unit") or ""
        unit, scale = normalize_unit(raw_unit)
        values.append({
            "value": number,
            "unit": unit,
            "scale": scale,
            "raw_unit": raw_unit,
        })
    return values


def _within_tolerance(predicted: float, gold: float, absolute: float, relative: float) -> bool:
    return abs(predicted - gold) <= max(absolute, relative * abs(gold))


def _score_numeric(contract: Mapping[str, Any], prediction: str) -> dict[str, Any]:
    quantities = extract_quantities(prediction)
    gold_unit, gold_scale = normalize_unit(contract.get("unit"))
    compatible = [
        quantity for quantity in quantities
        if quantity["unit"] and (not gold_unit or quantity["unit"] == gold_unit)
    ]
    if not compatible:
        compatible = [quantity for quantity in quantities if not quantity["unit"]]
    if not compatible or (gold_unit and not compatible[-1]["unit"]):
        return {"verdict": "needs_judge", "score": None, "method": "unsafe_parse"}

    gold = float(contract["value"])
    absolute = float(contract.get("absolute_tolerance") or contract.get("abs_tolerance") or 1e-9)
    relative = float(contract.get("relative_tolerance") or contract.get("rel_tolerance") or 0.0)
    converted = [
        quantity["value"] * quantity["scale"] / gold_scale
        for quantity in compatible
    ]
    matches = [_within_tolerance(value, gold, absolute, relative) for value in converted]
    if len(set(matches)) > 1:
        return {"verdict": "needs_judge", "score": None, "method": "ambiguous_values"}

    matched = matches[-1]
    return {
        "verdict": "correct" if matched else "incorrect",
        "score": 1.0 if matched else 0.0,
        "method": "numeric_tolerance",
    }


def _score_structured(contract: Mapping[str, Any], prediction: str) -> dict[str, Any]:
    fields = list(contract.get("items") or [])
    if (
        not fields
        or any(field.get("kind", "numeric") != "numeric" for field in fields)
        or any(field.get("direction_required") for field in fields)
    ):
        return {"verdict": "needs_judge", "score": None, "method": "semantic_fields"}

    quantities = extract_quantities(prediction)
    if len(quantities) != len(fields):
        return {"verdict": "needs_judge", "score": None, "method": "field_alignment"}

    field_scores: list[float] = []
    for field, quantity in zip(fields, quantities):
        gold_unit, gold_scale = normalize_unit(field.get("unit"))
        if gold_unit and quantity["unit"] != gold_unit:
            return {"verdict": "needs_judge", "score": None, "method": "unit_alignment"}
        predicted = quantity["value"] * quantity["scale"] / gold_scale
        gold = float(field["value"])
        absolute = float(field.get("absolute_tolerance") or field.get("abs_tolerance") or 1e-9)
        relative = float(field.get("relative_tolerance") or field.get("rel_tolerance") or 0.0)
        field_scores.append(float(_within_tolerance(predicted, gold, absolute, relative)))

    score = sum(field_scores) / len(field_scores)
    verdict = "correct" if score == 1.0 else ("incorrect" if score == 0.0 else "partial")
    return {"verdict": verdict, "score": score, "method": "structured_tolerance"}


def deterministic_score(record: Mapping[str, Any], prediction: Any) -> dict[str, Any]:
    """Return ``needs_judge`` whenever a rule decision is not conservative."""
    candidate = str(prediction or "").strip()
    if not candidate:
        return {"verdict": "invalid", "score": 0.0, "method": "empty_prediction"}
    if normalize_text(candidate) == normalize_text(record.get("short_answer")):
        return {"verdict": "correct", "score": 1.0, "method": "exact_match"}

    contract = record.get("answer") or {}
    answer_type = str(contract.get("type") or "semantic")
    if answer_type == "numeric":
        return _score_numeric(contract, candidate)
    if answer_type == "structured":
        return _score_structured(contract, candidate)
    if answer_type in {"boolean", "choice"}:
        return {"verdict": "incorrect", "score": 0.0, "method": "exact_match"}
    return {"verdict": "needs_judge", "score": None, "method": "semantic_fallback"}
