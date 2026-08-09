"""Stage 4 — Gold Recovery & Reasoning Annotation.

The source builder receives aligned circuit crops and bounded worked-solution
pages. It canonicalizes the question while preserving the textbook's equations,
intermediate variables, physical conventions, and final answer.
"""

from circuitreason.io import load_prompt, write_jsonl


def build_gold_items(aligned: list[dict], client, config: dict) -> list[dict]:
    prompt = load_prompt("prompts/gold_builder.md")
    items = []
    for sample in aligned:
        source_images = sample["image_paths"] + sample["solution_page_paths"]
        result = client.complete_json(
            prompt,
            {
                "problem_id": sample["problem_id"],
                "question": sample["canonical_question"],
                "question_ocr": sample["question_ocr"],
                "source_solution_ocr": sample.get("solution_ocr", ""),
            },
            source_images,
        )
        items.append(
            {
                "candidate_id": sample["candidate_id"],
                "family_id": result["family_id"],
                "language": result["language"],
                "task_type": result["task_type"],
                "difficulty": result["difficulty"],
                "image_paths": sample["image_paths"],
                "question": result["question"],
                "answer": result["answer"],
                "short_answer": result["short_answer"],
                "reference_solution": result["reference_solution"],
                "distractors": result["distractors"],
                "distractor_rationales": result["distractor_rationales"],
                "source": {
                    "book_id": sample["book_id"],
                    "problem_id": sample["problem_id"],
                    "question_pages": sample["evidence_pages"],
                    "solution_pages": sample["solution_page_candidates"],
                },
                "source_page_paths": sample["source_page_paths"] + sample["solution_page_paths"],
                "construction": {"alignment": sample["alignment"]},
            }
        )
    write_jsonl(f'{config["work_dir"]}/04_gold_candidates.jsonl', items)
    return items
