"""Stage 2 — High-Recall Candidate Discovery.

MinerU supplies layout blocks. This stage deliberately favors recall: it keeps
nearby question, formula, figure, and solution-reference blocks for later
multimodal alignment instead of deciding the Gold sample from OCR alone.
"""

import json
import re
import subprocess
from pathlib import Path

from circuitreason.io import write_jsonl

QUESTION = re.compile(r"\b(example|problem|exercise|find|determine|calculate)\b|例\s*\d|求|计算", re.I)
SOLUTION = re.compile(r"\b(solution|answer)\b|解答|解[:：]", re.I)


def run_mineru(corpus: list[dict], pdf_dir: str, output_dir: str, command: list[str]) -> None:
    for book in corpus:
        pdf = Path(pdf_dir) / book["filename"]
        target = Path(output_dir) / book["book_id"]
        cmd = [part.format(pdf=str(pdf), output=str(target)) for part in command]
        subprocess.run(cmd, check=True)


def _content_lists(root: Path):
    yield from root.rglob("*content_list.json")


def discover_candidates(mineru_dir: str, output_file: str) -> list[dict]:
    root = Path(mineru_dir)
    candidates = []
    for content_file in _content_lists(root):
        blocks = json.loads(content_file.read_text(encoding="utf-8"))
        if isinstance(blocks, dict):
            blocks = blocks.get("content_list", blocks.get("blocks", []))

        figures = [
            block for block in blocks
            if block.get("type") in {"image", "figure"} or block.get("img_path")
        ]
        texts = [block for block in blocks if block.get("text")]
        for block in texts:
            text = block["text"].strip()
            if not QUESTION.search(text):
                continue
            page = int(block.get("page_idx", block.get("page", 0)))
            nearby_figures = [
                figure for figure in figures
                if abs(int(figure.get("page_idx", figure.get("page", 0))) - page) <= 1
            ]
            solution_hints = [
                item for item in texts
                if SOLUTION.search(item.get("text", ""))
                and int(item.get("page_idx", item.get("page", 0))) >= page
            ][:5]
            candidates.append(
                {
                    "candidate_id": f"candidate_{len(candidates) + 1:06d}",
                    "book_id": content_file.relative_to(root).parts[0],
                    "mineru_file": str(content_file),
                    "question_page": page,
                    "question_ocr": text,
                    "question_bbox": block.get("bbox"),
                    "figure_candidates": nearby_figures,
                    "solution_hints": solution_hints,
                }
            )
    write_jsonl(output_file, candidates)
    return candidates
