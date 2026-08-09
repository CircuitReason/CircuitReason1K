"""Minimal six-stage command-line entry point."""

import argparse
from pathlib import Path

from circuitreason.io import load_yaml, read_jsonl
from circuitreason.llm import MultimodalClient
from circuitreason.stages.benchmark_release import release_benchmark
from circuitreason.stages.candidate_discovery import discover_candidates, run_mineru
from circuitreason.stages.evidence_alignment import align_candidates
from circuitreason.stages.gold_annotation import build_gold_items
from circuitreason.stages.role_verification import verify_items
from circuitreason.stages.source_corpus import build_source_corpus


def main() -> None:
    parser = argparse.ArgumentParser(description="Construct CircuitReason-1K in six stages.")
    parser.add_argument("config", nargs="?", default="configs/pipeline.yaml")
    parser.add_argument("--from-stage", type=int, default=1, choices=range(1, 7))
    args = parser.parse_args()

    config = load_yaml(args.config)
    paths = config["paths"]
    work = Path(paths["work_dir"])
    work.mkdir(parents=True, exist_ok=True)

    corpus_file = work / "01_source_corpus.jsonl"
    candidate_file = work / "02_candidates.jsonl"
    corpus = (
        build_source_corpus(paths["raw_pdfs"], corpus_file)
        if args.from_stage <= 1 else read_jsonl(corpus_file)
    )

    mineru_dir = work / "mineru"
    if args.from_stage <= 2:
        run_mineru(corpus, paths["raw_pdfs"], mineru_dir, config["mineru"]["command"])
        candidates = discover_candidates(mineru_dir, candidate_file)
    else:
        candidates = read_jsonl(candidate_file)

    models = config["models"]
    if args.from_stage <= 3:
        aligned = align_candidates(
            candidates,
            {book["book_id"]: book for book in corpus},
            MultimodalClient(models["aligner"]),
            {**paths, **config["alignment"]},
        )
    else:
        aligned = read_jsonl(work / "03_aligned.jsonl")

    if args.from_stage <= 4:
        gold = build_gold_items(aligned, MultimodalClient(models["gold_builder"]), paths)
    else:
        gold = read_jsonl(work / "04_gold_candidates.jsonl")

    if args.from_stage <= 5:
        verified = verify_items(
            gold,
            MultimodalClient(models["source_reviewer"]),
            MultimodalClient(models["blind_solver"]),
            paths,
        )
    else:
        verified = read_jsonl(work / "05_verified.jsonl")

    release_benchmark(
        verified,
        paths["release_dir"],
        config["release"].get("id_prefix", "circuitreason"),
    )


if __name__ == "__main__":
    main()
