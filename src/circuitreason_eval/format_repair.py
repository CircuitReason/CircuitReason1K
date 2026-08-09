"""Syntax-only recovery for JSON strings containing raw LaTeX."""

from __future__ import annotations

import json
import re
from typing import Any


_VALID_ESCAPES = {'"', "\\", "/", "b", "f", "n", "r", "t"}
_LATEX_COMMAND = re.compile(r"[A-Za-z]+")
_AMBIGUOUS_COMMANDS = {
    "bar", "begin", "beta", "boldsymbol", "boxed", "breve", "bullet",
    "frac", "nabla", "neg", "neq", "not", "nu", "rangle", "rho",
    "right", "rm", "tan", "tau", "text", "theta", "tilde", "times",
    "to", "triangle", "underbrace", "underline", "uparrow", "upsilon",
}


def _strip_fence(source: str) -> str:
    text = source.strip()
    match = re.fullmatch(r"```(?:json)?\s*([\s\S]*?)\s*```", text, re.I)
    return match.group(1).strip() if match else text


def _quote_closes_string(source: str, index: int) -> bool:
    index += 1
    while index < len(source) and source[index].isspace():
        index += 1
    return index == len(source) or source[index] in ":,}]"


def repair_json_source(source: str) -> str:
    """Repair transport syntax without changing answer semantics."""
    source = _strip_fence(source)
    output: list[str] = []
    in_string = False
    index = 0

    while index < len(source):
        char = source[index]
        if not in_string:
            output.append(char)
            in_string = char == '"'
            index += 1
            continue

        if char == '"':
            if _quote_closes_string(source, index):
                output.append(char)
                in_string = False
            else:
                output.append('\\"')
            index += 1
            continue

        if char in "\n\r\t":
            output.append({"\n": "\\n", "\r": "\\r", "\t": "\\t"}[char])
            index += 1
            continue

        if char != "\\":
            output.append(char)
            index += 1
            continue

        if index + 1 >= len(source):
            output.append("\\\\")
            index += 1
            continue

        following = source[index + 1]
        command = _LATEX_COMMAND.match(source, index + 1)
        if command and command.group(0) in _AMBIGUOUS_COMMANDS:
            output.append("\\\\")
            index += 1
        elif following in {'"', "\\", "/"}:
            output.extend((char, following))
            index += 2
        elif following == "u" and re.fullmatch(
            r"[0-9a-fA-F]{4}", source[index + 2:index + 6]
        ):
            output.append(source[index:index + 6])
            index += 6
        elif following in _VALID_ESCAPES:
            output.extend((char, following))
            index += 2
        else:
            output.append("\\\\")
            index += 1

    return "".join(output)


def parse_model_json(source: str) -> dict[str, Any]:
    value = json.loads(repair_json_source(source))
    if not isinstance(value, dict):
        raise ValueError("model response must be a JSON object")
    return value
