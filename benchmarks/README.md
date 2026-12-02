# Benchmarks

Data, figures and scripts behind [docs/BENCHMARKS.md](../docs/BENCHMARKS.md).

| Path | Contents |
|---|---|
| `data/review_runs.csv` | One row per model × manuscript: detection score (of 8), false claims, pre-existing errors found, minutes, tokens, recommendation |
| `data/seeded_error_detection.csv` | One row per model × manuscript × seeded error: error type and verdict (`yes` / `partial` / `no`) |
| `data/parser_benchmark.csv` | One row per PDF parser: equations exact, tables correct, line-number artefacts, seconds per page |
| `make_figures.py` | Rebuilds every figure in `docs/benchmarks/` (light and dark) from the CSVs |
| `run_bakeoff.py` | Runs a pAIper Deep review of every test manuscript with every model |
| `judge.py` | Scores each review against its answer key and prints the summary table |
| `score_parsers.py` | Scores parser outputs on equations, tables and artefacts |

## Rebuild the figures

```bash
pip install matplotlib
python benchmarks/make_figures.py
```

## Run the evaluation on your own manuscripts

The manuscripts used in the study are unpublished and not distributed. To evaluate models on
your own work, create:

```text
benchmarks/testset/papers/<id>.md            manuscript text with seeded errors
benchmarks/testset/ground_truth/<id>.json    answer key
```

Answer key format:

```json
{
  "paper": "p1",
  "errors": [
    {"id": "E1", "type": "numeric_inconsistency", "section": "4.2 Results",
     "original": "…exact original sentence…", "modified": "…exact edited sentence…",
     "description": "One sentence: what is wrong and why a reviewer should flag it.",
     "evidence": "Where the paper contradicts it (e.g. Table 3)."}
  ],
  "baseline_issues": ["Optional: genuine errors already present in the original"]
}
```

Then, from the repository root:

```bash
python benchmarks/run_bakeoff.py qwen3.8-27b gemma-4-31b    # local models via exo
python benchmarks/run_bakeoff.py opus-5.5                   # reference (needs ANTHROPIC_API_KEY)
python benchmarks/judge.py                                  # score and print the table
```

`benchmarks/testset/` and `benchmarks/runs/` are git-ignored so manuscripts and reviews stay local.
