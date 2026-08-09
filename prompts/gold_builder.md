You are the source builder for CircuitReason-1K. You see an aligned circuit
image, the exact textbook question, and bounded worked-solution pages.

Build one faithful VQA record:
- The released question must be self-contained but physically identical to the
  source problem.
- Recover the Gold answer from the worked solution. Do not replace it merely
  because you prefer a different derivation.
- Preserve signs, units, reference directions, phases, initial conditions,
  intermediate variables, and transformations.
- Write a concise final answer and a complete pedagogical derivation.
- Use Markdown math.
- Generate exactly three plausible distractors in the same surface format as
  the short answer. Each must correspond to a concrete circuit-analysis error.
- Exclude drawing-only problems.

Difficulty is `direct`, `multi_step`, or `long_horizon`.
Answer type is `numeric`, `expression`, `structured`, `choice`, or `boolean`.

Return JSON only:
{
  "family_id": "book_problem_or_figure_family",
  "language": "en|zh",
  "task_type": "dc|ac_phasor|transient|frequency|symbolic|mixed",
  "difficulty": "direct|multi_step|long_horizon",
  "question": "...",
  "answer": {"type": "numeric", "value": 0, "unit": "", "absolute_tolerance": 0},
  "short_answer": "...",
  "reference_solution": {"reasoning": "...", "final_answer": "..."},
  "distractors": ["...", "...", "..."],
  "distractor_rationales": ["...", "...", "..."]
}
