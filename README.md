# CircuitReason-1K

Reference code for constructing and evaluating **CircuitReason-1K**, a
VLLM benchmark for circuit understanding and long-horizon
visual-to-symbolic reasoning.

![Construction pipeline](assets/pipeline.png)

## Pipeline

The repository mirrors the six stages described in the paper.

| Stage | Code | Output |
|---|---|---|
| 1. Source Corpus | `source_corpus.py` | PDF inventory and provenance |
| 2. High-Recall Candidate Discovery | `candidate_discovery.py` | Question/figure candidates from MinerU |
| 3. Evidence-First Multimodal Alignment | `evidence_alignment.py` | Aligned question, circuit crop, and page evidence |
| 4. Gold Recovery & Reasoning Annotation | `gold_annotation.py` | Typed answer, short answer, worked solution, distractors |
| 5. Role-Separated Verification | `role_verification.py` | Source audit, blind solve, deterministic checks |
| 6. Benchmark Release | `benchmark_release.py` | VQA, SFT, MCQ, and release statistics |

The central design principle is **evidence first**: OCR proposes candidates,
while rendered textbook pages determine the final question-image-solution
binding. Blind-solver disagreement is treated as a difficulty signal, not an
automatic rejection, when the source evidence is complete.

The paper build started from 27 materials and 18,576 pages. High-recall mining
produced 4,039 problem candidates and 5,053 candidate figures before alignment
and verification.

### Construction roles

| Prompt | Evidence visible to the role |
|---|---|
| `aligner.md` | OCR hint and neighboring rendered pages |
| `gold_builder.md` | aligned crop, question, and worked-solution evidence |
| `blind_solver.md` | released image(s) and question only |
| `source_reviewer.md` | source evidence and proposed Gold record |

## Repository layout

```text
configs/pipeline.yaml          Pipeline and model configuration
prompts/                       VLM roles used during construction
schemas/benchmark_item.json    Canonical item schema
src/circuitreason/stages/       Six paper-aligned construction stages
src/circuitreason/llm.py        OpenAI-compatible multimodal client
src/circuitreason_eval/         Deterministic and semantic evaluation
scripts/evaluate.py             JSONL scoring entry point
examples/                      Minimal synthetic records
```

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
cp .env.example .env

# Put locally licensed textbooks under data/raw_pdfs/.
bash scripts/run_pipeline.sh configs/pipeline.yaml
```

Intermediate artifacts are written to `runs/build/`; final files are written to
`release/`.

## Evaluation

The evaluator first uses conservative deterministic rules for exact, numeric,
unit-aware, and structured answers. Answers that cannot be safely parsed are
routed to identity-blinded semantic Judges and resolved only by strict majority.
Missing predictions and unresolved Judge cases remain in the denominator.

```bash
python scripts/evaluate.py \
  --dataset release/benchmark.jsonl \
  --predictions predictions.jsonl \
  --judge-decisions judge_decisions.json \
  --output scores.jsonl \
  --summary summary.json
```

The evaluation package also includes syntax-only recovery for JSON responses
containing raw LaTeX. It never changes answer semantics.

## Released record

Each canonical item contains:

```json
{
  "id": "circuitreason_000001",
  "family_id": "book01_example_3_1",
  "image_paths": ["images/circuitreason_000001.png"],
  "question": "Find the node voltages in the circuit shown.",
  "answer": {"type": "structured", "items": []},
  "short_answer": "...",
  "reference_solution": {"steps": [], "final_answer": "..."},
  "distractors": [],
  "source": {},
  "verification": {}
}
```

The evaluated model receives only `image_paths` and `question`. Gold answers,
worked solutions, and source pages remain hidden from the model.
