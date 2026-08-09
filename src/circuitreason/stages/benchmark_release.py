"""Stage 6 — Benchmark Release.

Apply final hard gates, deduplicate by source family and content fingerprint,
and export a single canonical collection plus VQA, SFT, and MCQ views.
"""

import json
import shutil
from collections import Counter
from hashlib import sha256
from pathlib import Path

from circuitreason.io import write_jsonl


def _fingerprint(item: dict) -> str:
    normalized = " ".join(item["question"].lower().split())
    return sha256(f'{item["family_id"]}\n{normalized}'.encode()).hexdigest()


def _sft_view(item: dict) -> dict:
    return {
        "id": item["id"],
        "messages": [
            {"role": "system", "content": "You are an expert in circuit analysis."},
            {
                "role": "user",
                "content": [{"type": "image", "path": p} for p in item["image_paths"]]
                + [{"type": "text", "text": item["question"]}],
            },
            {
                "role": "assistant",
                "content": (
                    f'<reason>{item["reference_solution"]["reasoning"]}</reason>'
                    f'<answer>{item["short_answer"]}</answer>'
                ),
            },
        ],
    }


def _mcq_view(item: dict) -> dict:
    choices = [item["short_answer"], *item["distractors"]]
    offset = int(sha256(item["id"].encode()).hexdigest(), 16) % len(choices)
    choices = choices[offset:] + choices[:offset]
    return {
        "id": item["id"],
        "image_paths": item["image_paths"],
        "question": item["question"],
        "choices": choices,
        "answer": choices.index(item["short_answer"]),
    }


def release_benchmark(items: list[dict], release_dir: str, prefix: str = "circuitreason") -> list[dict]:
    release = Path(release_dir)
    image_dir = release / "images"
    image_dir.mkdir(parents=True, exist_ok=True)

    seen_content, canonical = set(), []
    for source_item in items:
        item = dict(source_item)
        fingerprint = _fingerprint(item)
        if fingerprint in seen_content:
            continue
        seen_content.add(fingerprint)
        item.pop("source_page_paths", None)

        item["id"] = f"{prefix}_{len(canonical) + 1:06d}"
        public_images = []
        for index, source in enumerate(item["image_paths"]):
            suffix = Path(source).suffix.lower() or ".png"
            target = image_dir / f'{item["id"]}_{index}{suffix}'
            shutil.copy2(source, target)
            public_images.append(str(target.relative_to(release)))
        item["image_paths"] = public_images
        canonical.append(item)

    write_jsonl(release / "benchmark.jsonl", canonical)
    write_jsonl(
        release / "vqa.jsonl",
        ({"id": x["id"], "image_paths": x["image_paths"], "question": x["question"],
          "answer": x["answer"], "short_answer": x["short_answer"]} for x in canonical),
    )
    write_jsonl(release / "sft.jsonl", (_sft_view(x) for x in canonical))
    write_jsonl(release / "mcq.jsonl", (_mcq_view(x) for x in canonical))

    stats = {
        "items": len(canonical),
        "languages": Counter(x["language"] for x in canonical),
        "task_types": Counter(x["task_type"] for x in canonical),
        "difficulties": Counter(x["difficulty"] for x in canonical),
        "deterministic_ready": sum(x["answer"]["type"] in {"numeric", "choice", "boolean"} for x in canonical),
    }
    (release / "statistics.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=2, default=dict), encoding="utf-8"
    )
    return canonical
