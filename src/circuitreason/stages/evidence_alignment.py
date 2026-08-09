"""Stage 3 — Evidence-First Multimodal Alignment.

OCR is used only to retrieve evidence. A VLM sees rendered source pages around
the candidate and returns exact question/figure coordinates. The released
circuit image is then re-cropped from the original PDF at high resolution.
"""

from pathlib import Path

import fitz

from circuitreason.io import load_prompt, write_jsonl


def render_evidence_window(pdf_path: str, page: int, output_dir: str, radius: int = 1) -> list[str]:
    paths = []
    with fitz.open(pdf_path) as document:
        for page_index in range(max(0, page - radius), min(document.page_count, page + radius + 1)):
            pixmap = document[page_index].get_pixmap(dpi=180, alpha=False)
            path = Path(output_dir) / f"page_{page_index:05d}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            pixmap.save(path)
            paths.append(str(path))
    return paths


def render_selected_pages(pdf_path: str, pages: list[int], output_dir: str) -> list[str]:
    paths = []
    with fitz.open(pdf_path) as document:
        for page_index in sorted(set(pages)):
            if not 0 <= page_index < document.page_count:
                continue
            pixmap = document[page_index].get_pixmap(dpi=180, alpha=False)
            path = Path(output_dir) / f"page_{page_index:05d}.jpg"
            path.parent.mkdir(parents=True, exist_ok=True)
            pixmap.save(path)
            paths.append(str(path))
    return paths


def recrop(pdf_path: str, page: int, bbox: list[float], output_path: str, dpi: int = 340) -> str:
    with fitz.open(pdf_path) as document:
        source_page = document[page]
        width, height = source_page.rect.width, source_page.rect.height
        x0, y0, x1, y1 = bbox
        clip = fitz.Rect(x0 * width, y0 * height, x1 * width, y1 * height)
        pixmap = source_page.get_pixmap(dpi=dpi, clip=clip, alpha=False)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        pixmap.save(output_path)
    return output_path


def align_candidates(candidates: list[dict], books: dict, client, config: dict) -> list[dict]:
    prompt = load_prompt("prompts/aligner.md")
    accepted = []
    for candidate in candidates:
        book = books[candidate["book_id"]]
        images = render_evidence_window(
            book["pdf_path"],
            candidate["question_page"],
            f'{config["work_dir"]}/evidence/{candidate["candidate_id"]}',
            config.get("page_radius", 1),
        )
        result = client.complete_json(
            prompt,
            {
                "candidate_id": candidate["candidate_id"],
                "question_ocr": candidate["question_ocr"],
                "question_page": candidate["question_page"],
            },
            images,
        )

        gates = result["gates"]
        required = (
            "exact_question_figure_binding",
            "crop_integrity",
            "self_contained_question",
            "legible_circuit",
            "no_final_answer_leakage",
        )
        if not all(gates.get(name, False) for name in required):
            continue

        crop_paths = []
        for index, crop in enumerate(result["crops"]):
            crop_paths.append(
                recrop(
                    book["pdf_path"],
                    crop["page"],
                    crop["bbox_normalized"],
                    f'{config["work_dir"]}/aligned/{candidate["candidate_id"]}_{index}.png',
                    config.get("render_dpi", 340),
                )
            )
        solution_paths = render_selected_pages(
            book["pdf_path"],
            result["solution_page_candidates"],
            f'{config["work_dir"]}/solutions/{candidate["candidate_id"]}',
        )
        accepted.append(
            {
                **candidate,
                "canonical_question": result["canonical_question"],
                "problem_id": result["problem_id"],
                "image_paths": crop_paths,
                "evidence_pages": result["evidence_pages"],
                "solution_page_candidates": result["solution_page_candidates"],
                "source_page_paths": images,
                "solution_page_paths": solution_paths,
                "alignment": result,
            }
        )
    write_jsonl(f'{config["work_dir"]}/03_aligned.jsonl', accepted)
    return accepted
