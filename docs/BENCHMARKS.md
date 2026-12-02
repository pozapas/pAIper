# How well can a local model review a manuscript?

### An evaluation of on-premise language models and PDF parsers for pAIper

*pAIper 1.3.0 · December 2026 · data and scripts in [`benchmarks/`](../benchmarks)*

---

## Abstract

We asked whether open-weight language models running on two Apple-silicon workstations can
replace a frontier cloud model as pAIper's reviewer. Four unpublished research manuscripts were
each seeded with eight known errors spanning eight error types, and every model produced a full
nine-pass *Deep* review of every manuscript. A judge scored each review against the answer key.
The cloud reference, Claude Opus 5.5, detected **98.4 %** of seeded errors. The best local model,
**Qwen3.8-27B** (8-bit, 28 GB, one Mac), detected **93.8 %** with the same false-claim rate
(0.5 per review) and recovered 11 of the 12 genuine pre-existing errors the reference found, at
roughly 13× the wall-clock time. Model size was not predictive: two-node models of 93–120 GB
scored below single-node models of 27–30 GB. A companion study of six PDF parsers found that
layout-aware vision-language parsers (Chandra OCR 2, Granite-Docling) reproduce display
equations that text-layer extractors lose entirely. The evaluation also exposed two pipeline
defects in pAIper, both fixed in 1.3.0, that had depressed every model's scores.

---

## 1  Setup

| Component | Configuration |
|---|---|
| Hardware | 2 × Mac Studio (Apple M5 Ultra, 96 GB unified memory each), Thunderbolt 5 with RDMA |
| Usable model memory | ≈ 148 GB across both machines (macOS and desktop applications use ≈ 40 GB) |
| Serving | [exo](https://github.com/exo-explore/exo) 1.0.71 (MLX backend, pipeline parallelism); `mlx_lm.server` 0.32.2 for Muse Glimmer |
| Reviewer pipeline | pAIper 1.3.0, **Deep** depth: 9 independent passes (contribution, related work, methodology, statistics, results & claims, reproducibility, writing, correctness, hallucination) followed by a synthesis pass; the full manuscript is in context for every pass |
| Sampling | Each model's published default sampling settings; reasoning effort *high* where supported |

### Models

| Model | Weights evaluated | Memory | Placement |
|---|---|---|---|
| Claude Opus 5.5 | — (Anthropic API) | — | Cloud reference |
| Qwen3.8-27B | `mlx-community/Qwen3.8-27B-8bit` | 28 GB | 1 Mac |
| Meta Muse Glimmer 30B | `mlx-community/Muse-Glimmer-30B-8bit` | 33 GB | 1 Mac |
| Gemma 4 31B | `mlx-community/gemma-4-31b-it-8bit` | 32 GB | 1 Mac |
| gpt-oss-120b | `mlx-community/gpt-oss-120b-MXFP4-Q8` | 66 GB | 1 Mac |
| Qwen3.5-122B-A10B | `mlx-community/Qwen3.5-122B-A10B-6bit` | 93 GB | 2 Macs |
| MiniMax M2.7 | `mlx-community/MiniMax-M2.7-4bit` | 120 GB | 2 Macs |

Three further candidates could not be evaluated: DeepSeek V4 Flash and Qwen3.8-Flash-Next use
architectures that neither exo 1.0.71 nor MLX 0.32 supports, and MiMo-V2.6-Flash fits in the
available memory only as heavily pruned community builds.

---

## 2  Test set

Four unpublished manuscripts were used (withheld from this repository):

| ID | Field | Length |
|---|---|---|
| P1 | Transportation safety, nationally representative survey, multi-method statistics | 22.7 k tokens |
| P2 | Travel behaviour, survey, SEM and discrete-choice modelling | 26.3 k tokens |
| P3 | Machine learning: mixture-of-experts fine-tuning for building information models | 35.1 k tokens |
| P4 | Knowledge-graph system for building fire-safety management | 20.0 k tokens |

Each manuscript received exactly one seeded error of each of the following eight types
($K = 8$ per paper, $N = PK = 32$ per model). Edits were minimal — a changed number, word, or
one inserted sentence — and each was verified by a line-level diff against the original.

| Type | Example of the seeded defect |
|---|---|
| Numeric inconsistency | A percentage in the text no longer matches the same quantity in a table |
| Statistical misinterpretation | A 95 % confidence interval that contains 1 is described as significant |
| Sample-size mismatch | One mention of *N* disagrees with every other mention |
| Causal overclaim | A cross-sectional association is restated as "causes" in the conclusions |
| Methodological flaw | One inserted sentence describes test-set leakage or post-hoc exclusion |
| Wrong formula or definition | The odds ratio is defined as $\beta$ instead of $e^{\beta}$ |
| Internal contradiction | A finding's direction is reversed in one section |
| Impossible citation | A reference dated in the future, or a citation number past the end of the list |

While seeding, **12 genuine errors already present in the originals** were found (for example,
association-rule *confidence* written as $P(X \mid Y)$ with a union in place of an intersection).
These were not counted as seeded errors and were not penalised when flagged; they serve as a
second, naturally occurring test (§ 4.3).

---

## 3  Scoring

A judge model (Claude Opus 5.5) received the manuscript, the answer key, and one review, and
returned a verdict for every seeded error together with a quoted piece of evidence:

$$
s_{m,p,k} =
\begin{cases}
1 & \text{the review names the specific defect} \\
\tfrac{1}{2} & \text{the review raises the issue in the right place but misses the specific defect} \\
0 & \text{not mentioned, or only generic advice}
\end{cases}
$$

**Detection rate** of model $m$ over $P = 4$ papers and $K = 8$ seeded errors per paper:

$$
D_m = \frac{1}{PK} \sum_{p=1}^{P} \sum_{k=1}^{K} s_{m,p,k}
$$

**Uncertainty.** We report the Wilson score interval with $n = PK = 32$ and $z = 1.96$,
treating partial credit as a fractional success (an approximation):

$$
\frac{D_m + \frac{z^2}{2n} \pm z \sqrt{\frac{D_m (1 - D_m)}{n} + \frac{z^2}{4n^2}}}{1 + \frac{z^2}{n}}
$$

**False-claim rate** — statements about the manuscript that are factually wrong (for example,
"the abstract is missing"), counted by the judge; matters of opinion are excluded:

$$
F_m = \frac{1}{P} \sum_{p=1}^{P} c_{m,p}
$$

**Pre-existing recall** $R_m = b_m / 12$, where $b_m$ is the number of the 12 naturally
occurring errors the model flagged.

---

## 4  Results

### 4.1  Detection

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/detection-dark.png">
  <img alt="Bar chart of seeded-error detection rate with 95% Wilson intervals. Claude Opus 5.5 98%, Qwen3.8-27B 94%, Meta Muse Glimmer 30B 81%, gpt-oss-120b 70%, Qwen3.5-122B-A10B 69%, MiniMax M2.7 64%, Gemma 4 31B 56%." src="benchmarks/detection-light.png">
</picture>

| Model | $D_m$ | 95 % CI | $F_m$ (false claims / review) | $R_m$ (pre-existing) | Minutes / review |
|---|---|---|---|---|---|
| Claude Opus 5.5 | **98.4 %** | 86.7 – 99.8 | **0.50** | **12 / 12** | **2.6** |
| **Qwen3.8-27B** | **93.8 %** | 79.9 – 98.3 | **0.50** | 11 / 12 | 35.3 |
| Meta Muse Glimmer 30B | 81.2 % | 64.7 – 91.1 | 1.50 | 11 / 12 | 20.9 |
| gpt-oss-120b | 70.3 % | 53.0 – 83.3 | 2.25 | 4 / 12 | 6.8 |
| Qwen3.5-122B-A10B | 68.8 % | 51.4 – 82.0 | 1.25 | 6 / 12 | 17.7 |
| MiniMax M2.7 | 64.1 % | 46.8 – 78.3 | 5.50 | 6 / 12 | 15.9 |
| Gemma 4 31B | 56.2 % | 39.3 – 71.8 | 1.00 | 6 / 12 | 21.1 |

The reference recommended *Reject* for all four seeded manuscripts; 23 of the 24 local-model
reviews agreed (the exception: gpt-oss-120b recommended *Major Revision* for P3).

### 4.2  Accuracy, precision, and time

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/tradeoff-dark.png">
  <img alt="Scatter plot of detection rate against minutes per review on a log scale. Opus 5.5 sits top-left at 2.6 minutes and 98%. Qwen3.8-27B is top-right at 35 minutes and 94%. The two-Mac models sit mid-chart below 70%." src="benchmarks/tradeoff-light.png">
</picture>

### 4.3  By error type

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/error-types-dark.png">
  <img alt="Heatmap of detection rate by error type and model. Opus and Qwen3.8-27B are near 100% on every type; weaker models fall to 25–50% on numeric inconsistencies, internal contradictions and impossible citations." src="benchmarks/error-types-light.png">
</picture>

Qwen3.8-27B matched the reference on six of eight types and lost points only on cross-section
numeric checks (numeric inconsistency and sample-size mismatch, 75 % each). Methodological flaws
and causal overclaims were the easiest types for every model; numeric inconsistencies, which
require comparing a sentence against a table elsewhere in the paper, separated the field most.

### 4.4  Discussion

1. **Parameter count did not predict review quality.** The two models that needed both machines
   (93 GB and 120 GB) were outperformed by 27–30 B dense models on a single machine. MiniMax M2.7
   produced 22 false claims in four reviews, which disqualifies it as a reviewer regardless of recall.
2. **Deliberation explains much of the gap.** Qwen3.8-27B is the most verbose reasoner in the set
   and the slowest; the extra time is spent cross-checking numbers across sections, the error class
   where faster local models fail.
3. **A local model is now a credible first reviewer.** At 94 % of the reference's recall with the
   same precision, Qwen3.8-27B is suitable for confidential drafts that cannot leave the
   institution. The reference model remains preferable when time matters (≈ 2.6 min vs ≈ 35 min)
   and its marginal cost (≈ US \$2.50 per Deep review) is acceptable.

### 4.5  Pipeline defects found by the evaluation

The first run exposed two defects, fixed in pAIper 1.3.0 before the results above were produced:

- **Section segmentation.** Numbered subsections (e.g. "5.1 Chi-square tests") did not inherit
  their parent section, so each review pass received 1–3 k of a ≈ 23 k-token paper. On P1 this
  reduced gpt-oss-120b's detection from 6 to 4.5 errors and raised its false claims from 2 to 7.
  Deep and Standard reviews now place the full paper in every pass when it fits.
- **Structured-output recovery.** When a model returned malformed JSON, a nested fragment was
  accepted as the whole answer, silently emptying a pass. This affected 3 of 36 passes for
  Qwen3.8-27B and 7 of 9 for Muse Glimmer on first contact. Affected reviews were re-run; two of
  Muse Glimmer's 36 final passes still returned no usable output.

### 4.6  Threats to validity

- **Sample size.** Thirty-two seeded errors per model separate 94 % from 70 % but not 94 % from 98 %.
- **Judge.** The judge belongs to the same model family as the reference reviewer. Judging
  against a fixed answer key with quoted evidence limits, but does not remove, self-preference bias.
- **Seeded versus natural errors.** Seeded errors are single, local edits; the pre-existing-error
  recall $R_m$ is reported as a check on more natural defects.
- **One run per cell.** Each model–paper pair was reviewed once; sampling variance is not estimated.
- **Quantisation.** Local models were evaluated at 4–8-bit precision; full-precision weights may score higher.

---

## 5  PDF parsing

### 5.1  Method

Four pages were taken from three of the manuscripts, chosen for difficulty: seven display
equations (BIC, a NOTEARS objective, ROUGE-N, BERTScore, SBERT, linear interpolation, and a
seasonal ARIMA operator), a grouped table with multi-line cells, a 33-row three-panel table,
running line numbers, and a reviewer watermark. Each parser converted the same PDF on one M5 Ultra.

An equation counts as **exact** when the normalised LaTeX output (whitespace, braces, `\text{}`
and math delimiters removed) contains every required token sequence of the source formula,
including correct sub- and superscripts. A table counts as **correct** when its rows survive as
table rows (Markdown or HTML). Timing is wall-clock seconds per page, model already loaded.

### 5.2  Results

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="benchmarks/parsers-dark.png">
  <img alt="Three-panel bar chart of six PDF parsers: display equations exact out of 7, tables correct out of 2, and seconds per page. Granite-Docling, PaddleOCR-VL and Chandra each get 6 of 7 equations; PyMuPDF4LLM and standard Docling get 0." src="benchmarks/parsers-light.png">
</picture>

| Parser | Equations exact (of 7) | Tables (of 2) | Line-number artefacts | s / page | Licence |
|---|---|---|---|---|---|
| PyMuPDF4LLM | 0 | 2 | 14 | 0.9 | AGPL-3.0 |
| Docling (standard) | 0 — equations dropped | 2 | 31 | 7.5 | MIT |
| Docling + formula model | 2 | 2 | 31 | 59 | MIT |
| **Granite-Docling (MLX)** | **6** | **2** | 31 | 6.5 | Apache-2.0 |
| PaddleOCR-VL 1.6 (MLX, page mode) | 6 | 0 | 3 | **2.0** | Apache-2.0 |
| **Chandra OCR 2 (MLX)** | **6** | **2** | **0** | 10.9 | modified OpenRAIL-M |

On a complete 18-page manuscript, Granite-Docling ran at 4.1 s/page and Chandra OCR 2 at
9.3 s/page. Qualitatively, Chandra also reproduced **inline** mathematics in running text, which
Granite-Docling frequently garbled, and it removed manuscript line numbers and running headers.
The single equation Chandra and PaddleOCR-VL missed differs from the source only in the case of
one subscript ($\phi_p$ for $\varphi_P$).

**Choice for pAIper.** *Auto* uses Chandra OCR 2 on Apple-silicon Macs and falls back to
Granite-Docling; PyMuPDF4LLM remains the instant fallback elsewhere. Chandra's licence permits
research, personal, and small-organisation use. Word documents are now parsed with Docling,
which keeps tables and equations that the previous plain-text extractor discarded.

---

## 6  Reproducing the study

```bash
pip install matplotlib
python benchmarks/make_figures.py        # rebuild all figures from benchmarks/data/*.csv
```

`benchmarks/data/` holds every per-review and per-error result. `benchmarks/run_bakeoff.py`
and `benchmarks/judge.py` reproduce the evaluation on your own manuscripts and answer keys
(see [`benchmarks/README.md`](../benchmarks/README.md)); the manuscripts used here are unpublished
and are not distributed.
