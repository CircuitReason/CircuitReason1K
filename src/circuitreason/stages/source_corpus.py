"""Stage 1 — Source Corpus.

Build a traceable inventory from locally licensed circuit textbooks and
worked-solution materials. Raw PDFs are never copied into the release.
"""

from pathlib import Path

import fitz

from circuitreason.io import sha256, write_jsonl


def build_source_corpus(pdf_dir: str, output_file: str) -> list[dict]:
    records = []
    for index, pdf in enumerate(sorted(Path(pdf_dir).glob("*.pdf")), start=1):
        with fitz.open(pdf) as document:
            records.append(
                {
                    "book_id": f"book_{index:02d}",
                    "filename": pdf.name,
                    "pdf_path": str(pdf),
                    "language": "zh" if any("\u4e00" <= c <= "\u9fff" for c in pdf.name) else "en",
                    "pages": document.page_count,
                    "sha256": sha256(pdf),
                    "license_scope": "local_research_use",
                }
            )
    write_jsonl(output_file, records)
    return records
