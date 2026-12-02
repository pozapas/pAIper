<div align="center">

# pAIper — AI Research Review Console

**Pressure-test your manuscript before peer review.**
Venue-aware editorial scoring · citation-integrity checks · ranked revision plans · private on-premise review

[![Download for Windows](https://img.shields.io/badge/Windows-Download%20installer-22d3ee?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-Setup-Windows-x64.exe)
[![Download for macOS](https://img.shields.io/badge/macOS-Download%20for%20Apple%20silicon-22d3ee?style=for-the-badge&logo=apple&logoColor=white)](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-macOS-AppleSilicon.dmg)
[![Open the web app](https://img.shields.io/badge/Web-Open%20the%20app-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://paiper.streamlit.app/)

[![Latest release](https://img.shields.io/github/v/release/pozapas/pAIper?label=release&color=22d3ee)](https://github.com/pozapas/pAIper/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/pozapas/pAIper/total?color=22d3ee)](https://github.com/pozapas/pAIper/releases)
[![Build installers](https://github.com/pozapas/pAIper/actions/workflows/release.yml/badge.svg)](https://github.com/pozapas/pAIper/actions/workflows/release.yml)
![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20%7C%20macOS%2013%2B%20%7C%20Web-0a0e1a)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![pAIper research review console](docs/assets/paiper-readme-hero.png)

</div>

pAIper reads a research draft the way a strict associate editor would. It scores the manuscript
against a structured editorial rubric, checks every citation against public scholarly indexes,
evaluates fit for a target venue, and turns the result into a prioritised revision plan you can
export to Word, PDF, Markdown, or JSON.

It runs with cloud models or **entirely on your own hardware**. In our evaluation, a 27-billion-
parameter model on a single Mac found **94 %** of the errors a frontier cloud model found, with the
same precision ([results](#how-good-are-local-models)).

It is built for transportation, computer science, AI, computer vision, NLP, machine learning,
robotics, and adjacent applied-research manuscripts.

---

## Contents

- [Install in two minutes](#install-in-two-minutes)
  - [Windows](#windows)
  - [macOS (Apple silicon)](#macos-apple-silicon)
  - [First launch](#first-launch)
- [What's new in 1.3](#whats-new-in-13)
- [Private, on-premise review with local models](#private-on-premise-review-with-local-models)
- [How good are local models?](#how-good-are-local-models)
- [What pAIper does](#what-paiper-does)
- [Review workflow](#review-workflow)
- [Model providers and cost](#model-providers-and-cost)
- [Document parsing](#document-parsing)
- [Citation verification](#citation-verification)
- [Privacy](#privacy)
- [Run from source](#run-from-source)
- [Architecture](#architecture)
- [Build the installers](#build-the-installers)
- [FAQ](#faq)
- [Citing pAIper](#citing-paiper)
- [License](#license)

---

## Install in two minutes

| | **Windows** | **macOS** | **Web** |
| --- | --- | --- | --- |
| Download | [`pAIper-Setup-Windows-x64.exe`](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-Setup-Windows-x64.exe) | [`pAIper-macOS-AppleSilicon.dmg`](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-macOS-AppleSilicon.dmg) | [paiper.streamlit.app](https://paiper.streamlit.app/) |
| Requires | Windows 10 or 11, 64-bit | macOS 13+ on Apple silicon (M1 or newer) | A browser |
| Admin rights | Not needed | Not needed | — |
| Python or setup | None — everything is bundled | None — everything is bundled | None |
| Local models | LM Studio, Ollama, exo, any OpenAI-compatible server | Same, plus built-in MLX server and layout-aware PDF parsing | Not available |
| API keys saved in | Windows Credential Manager | macOS Keychain | Browser session only |

### Windows

1. **Download** [`pAIper-Setup-Windows-x64.exe`](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-Setup-Windows-x64.exe).
2. **Run it.** The installer is not code-signed, so SmartScreen may say *"Windows protected your
   PC"*. Click **More info → Run anyway**.
3. Click **Next** through the wizard and **Finish**. pAIper opens in your browser.

It installs for your user account only (`%LOCALAPPDATA%\Programs\pAIper`), so it works on managed
university and company laptops. Start it later from the **Start menu**.

### macOS (Apple silicon)

1. **Download** [`pAIper-macOS-AppleSilicon.dmg`](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-macOS-AppleSilicon.dmg) and open it.
2. **Drag pAIper into Applications.**
3. **First open only:** the app is not notarised by Apple, so macOS blocks the first launch. Open
   **System Settings → Privacy & Security**, scroll down, and click **Open Anyway** next to
   *"pAIper was blocked"*. Or run this once in Terminal:

   ```bash
   xattr -dr com.apple.quarantine /Applications/pAIper.app
   ```

After that, open pAIper from Launchpad or Spotlight like any other app.

> **Verify a download (optional).** Each release lists SHA-256 checksums.
> Windows: `Get-FileHash .\pAIper-Setup-Windows-x64.exe -Algorithm SHA256` ·
> macOS: `shasum -a 256 ~/Downloads/pAIper-macOS-AppleSilicon.dmg`

### First launch

A small **pAIper** window opens and pAIper starts in your default browser. Keep the small window
open while you work; closing it (or **Quit**) stops pAIper. Launching it again just reopens the tab.

- **Windows** asks once for a Claude API key ([get one](https://console.anthropic.com/settings/keys)),
  checks it, and stores it in Credential Manager. Click **Skip** to use another provider instead.
- **macOS** starts with **Local models** selected. Pick a model in the sidebar, or switch the
  provider to a cloud service.

| Symptom | Fix |
| --- | --- |
| *"Windows protected your PC"* | Expected for an unsigned installer: **More info → Run anyway**. |
| *"pAIper can't be opened"* / *"is damaged"* on macOS | Use **Open Anyway** or the `xattr` command above. |
| The pAIper window says *"could not start"* | Send the log in an [issue](https://github.com/pozapas/pAIper/issues): `%LOCALAPPDATA%\pAIper\pAIper.log` (Windows) or `~/Library/Logs/pAIper/pAIper.log` (macOS). |
| Browser did not open | Click **Open pAIper** in the small window. |
| A local model shows ⚪ *not loaded* | Click **Load on cluster** (exo) or **Start on this Mac** (MLX server), wait a minute, refresh. |

**Update:** install the newer version over the old one; keys and model settings are kept.
**Uninstall:** Windows — *Settings → Apps → pAIper → Uninstall*. macOS — drag pAIper to the Bin.

---

## What's new in 1.3

- **macOS app** for Apple silicon, alongside the Windows installer.
- **Local models with a model manager:** add, tune, test, load and unload Qwen, Gemma, Llama,
  Meta Muse, gpt-oss and other open models on one Mac or an exo cluster.
- **Evaluated defaults:** Qwen3.8-27B, Meta Muse Glimmer 30B and Gemma 4 31B, chosen by a
  controlled [benchmark](docs/BENCHMARKS.md).
- **Layout-aware PDF parsing** (Chandra OCR 2, Granite-Docling) that keeps equations as LaTeX and
  tables intact; **Word files** now keep their tables and equations.
- **More accurate reviews with every model:** Deep and Standard reviews now give every pass the
  full paper, subsections are mapped to their parent section, and malformed model output is
  repaired instead of silently dropped.

See [CHANGELOG.md](CHANGELOG.md) for details.

---

## Private, on-premise review with local models

Choose **Local models** as the provider to keep manuscripts on your own machines. pAIper talks to
any OpenAI-compatible server:

| Server | Use it for |
| --- | --- |
| [exo](https://github.com/exo-explore/exo) | Pool several Macs into one cluster; pAIper can load and unload models on it |
| Built-in MLX server (macOS app) | Models exo does not support yet, e.g. Meta Muse Glimmer. Click **Start on this Mac** |
| [LM Studio](https://lmstudio.ai), [Ollama](https://ollama.com), vLLM, llama.cpp | A single machine, Windows or Mac |

**Manage local models** (sidebar) opens a model manager:

- **My models** — per-model output budget, temperature, reasoning effort, parallel requests,
  timeout, number of Macs, and extra request fields; **Test** sends a short JSON request and
  reports speed.
- **Add a model** — browse the server's catalogue by family with a memory-fit check, type any
  model ID, or add a Hugging Face MLX repository to exo.
- **Cluster** — machines, memory in use, loaded models, unload.
- **Servers** — add other servers, for example another workstation on your network.

| Default model | Memory | Seeded errors found | Minutes per Deep review |
| --- | --- | --- | --- |
| **Qwen3.8-27B** (recommended) | 28 GB | 94 % | ≈ 35 |
| Meta Muse Glimmer 30B | 33 GB | 81 % | ≈ 21 |
| Gemma 4 31B | 32 GB | 56 % | ≈ 21 |

---

## How good are local models?

We seeded four unpublished manuscripts with eight known errors each (numeric inconsistencies,
misread statistics, sample-size mismatches, causal overclaims, methodological flaws, wrong
formulas, internal contradictions, impossible citations) and had each model write a full Deep
review. A judge scored every review against the answer key. Detection rate is

$$
D_m = \frac{1}{PK} \sum_{p=1}^{P} \sum_{k=1}^{K} s_{m,p,k}, \qquad s \in \{0, \tfrac{1}{2}, 1\},\; P = 4,\; K = 8
$$

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/benchmarks/detection-dark.png">
  <img alt="Seeded-error detection: Claude Opus 5.5 98%, Qwen3.8-27B 94%, Meta Muse Glimmer 30B 81%, gpt-oss-120b 70%, Qwen3.5-122B-A10B 69%, MiniMax M2.7 64%, Gemma 4 31B 56%." src="docs/benchmarks/detection-light.png">
</picture>

| Model | Detection | 95 % CI | False claims / review | Minutes / review |
| --- | --- | --- | --- | --- |
| Claude Opus 5.5 (cloud reference) | 98.4 % | 86.7–99.8 | 0.50 | 2.6 |
| **Qwen3.8-27B** (1 Mac) | **93.8 %** | 79.9–98.3 | **0.50** | 35.3 |
| Meta Muse Glimmer 30B (1 Mac) | 81.2 % | 64.7–91.1 | 1.50 | 20.9 |
| gpt-oss-120b (1 Mac) | 70.3 % | 53.0–83.3 | 2.25 | 6.8 |
| Qwen3.5-122B-A10B (2 Macs) | 68.8 % | 51.4–82.0 | 1.25 | 17.7 |
| MiniMax M2.7 (2 Macs) | 64.1 % | 46.8–78.3 | 5.50 | 15.9 |
| Gemma 4 31B (1 Mac) | 56.2 % | 39.3–71.8 | 1.00 | 21.1 |

Larger was not better: both two-machine models scored below the 27–30 B single-machine models.
The full method, error-type breakdown, PDF-parser study and threats to validity are in
**[docs/BENCHMARKS.md](docs/BENCHMARKS.md)**; data and scripts are in [`benchmarks/`](benchmarks).

---

## What pAIper does

pAIper is not a passage-level grammar checker. It is a manuscript-readiness system:

- Reviews contribution, related work, methods, statistical validity, results, reproducibility,
  writing quality, technical correctness, and claim integrity.
- Produces an editorial recommendation, an overall score, evidence-backed findings, strengths,
  weaknesses, and revision priorities.
- Checks target-venue fit using curated venue profiles and submission expectations.
- Verifies citations against public scholarly indexes and flags missing, inconsistent,
  fabricated, or chimeric references.
- Runs a citation-only audit when you want reference verification without a full review.
- Exports results as Word, PDF, Markdown, and JSON.

| Capability | Description |
| --- | --- |
| Venue-aware review | Optional targeting for transportation journals, TRB, IEEE venues, CVPR, ACL, NeurIPS, ICLR, ICML, AAAI, KDD, SIGSPATIAL, CoRL, and related outlets. |
| Multi-pass review engine | Independent review passes with full-paper context, so one weak model response cannot collapse the whole report. |
| Citation verification | DOI-first checks followed by Crossref, Semantic Scholar, and OpenAlex lookups. |
| Citation-only mode | BibTeX files are verified directly, with no model provider or API key needed. |
| Claim-integrity audit | Flags unsupported claims, overreach, missing evidence, and internal inconsistencies. |
| Export pipeline | In-app report plus DOCX, Markdown, PDF, and JSON downloads. |
| Provider flexibility | Anthropic (Claude), OpenRouter, Gemini, OpenAI, Mistral, Ollama, and local OpenAI-compatible servers. |

**Supported inputs:** PDF · DOCX · LaTeX · Markdown · plain text · arXiv URLs · BibTeX (for citation checks).

---

## Review workflow

1. Choose **Full review** or **Citation check only**.
2. Select a model provider (Windows defaults to Claude; macOS to local models).
3. For a full review, choose a depth and, optionally, a target venue.
4. Upload a manuscript or paste an arXiv URL; optionally attach a `.bib` / `.bibtex` file.
5. Run it, then read the verdict, findings, venue fit, citation checks, and action plan.
6. Export the report for revision or for co-authors.

| Depth | Intended use | Coverage |
| --- | --- | --- |
| Fast | Early-draft triage | Contribution, methods, results, writing (focused sections) |
| Standard | Default pre-submission check | All core editorial dimensions; full paper in every pass up to 60 k tokens |
| Deep (Q1) | Final readiness pass | Standard plus passage-level correctness and a hallucination check; full paper up to 100 k tokens |

---

## Model providers and cost

| Provider | Key needed | Notes |
| --- | --- | --- |
| **Anthropic (Claude)** | Yes ([get a key](https://console.anthropic.com/settings/keys)) | Windows default. Claude Opus 5.5, Sonnet 5.5, Haiku 5.5, Fable 5.2. |
| **Local models** | No | Qwen3.8-27B, Meta Muse Glimmer, Gemma 4 and any model your server offers. Nothing leaves your machines. |
| Google Gemini | Yes ([free tier](https://aistudio.google.com/app/apikey)) | Good no-cost option. |
| OpenRouter | Yes ([get a key](https://openrouter.ai/keys)) | One key for hundreds of models, including free `:free` models. |
| OpenAI | Yes | Pay-as-you-go. |
| Mistral | Yes | Also powers cloud PDF OCR. |
| Ollama | No | Single-machine local models. |

**Cost** depends on model, depth and manuscript length; pAIper shows a running token and cost
estimate. A Deep review with Claude Opus 5.5 costs about US \$2–3 for a 20–35 k-token paper.
Local models cost nothing per review.

---

## Document parsing

| Engine | Where | Strengths |
| --- | --- | --- |
| **Auto** (default) | All | Chandra OCR 2 on Apple-silicon Macs, then Granite-Docling; elsewhere Mistral OCR if a key is set, else PyMuPDF |
| Chandra OCR 2 | macOS (local) | Most accurate on display and inline equations and complex tables; removes line numbers and running headers. ≈ 9 s / page |
| Granite-Docling | macOS (local) | Equations as LaTeX, tables kept, permissive licence. ≈ 4–6 s / page |
| PyMuPDF | All | Instant text extraction; equations are not preserved |
| Mistral OCR | All (cloud) | High-quality cloud OCR; sends the PDF to Mistral |

Word files are parsed with Docling on macOS (tables and equations kept) and python-docx elsewhere.
LaTeX sources are read directly. The parser comparison is in [docs/BENCHMARKS.md § 5](docs/BENCHMARKS.md#5--pdf-parsing).

---

## Citation verification

Citation checks are deliberately conservative: pAIper reports uncertainty instead of inventing
matches. They help catch missing DOIs or metadata, real papers cited with wrong authors, years or
venues, chimeric citations, and references that no public index contains.

LaTeX manuscripts usually contain citation keys such as `\cite{smith2024}`, so pAIper asks for the
matching `.bib` file. In **Citation check only** mode, a BibTeX file is verified with no model at
all. Citation checks depend on external services and support, not replace, manual reference review.

---

## Privacy

| | Desktop apps | Web app |
| --- | --- | --- |
| API keys | Saved only if you choose, in Windows Credential Manager or macOS Keychain | Browser session only |
| Manuscript text | Sent only to the provider you select; never leaves your machines with local models | Passes through Streamlit Cloud, then to your provider |
| PDF parsing | Local on macOS (Chandra / Granite); Mistral OCR only if you choose it | PyMuPDF or Mistral OCR |
| Citation checks | Query Crossref, Semantic Scholar, OpenAlex | Same |

Do not upload confidential or restricted manuscripts to a cloud provider unless it meets your
data-governance requirements; use local models instead.

---

## Run from source

Requires Python 3.10+ (3.12 recommended).

```bash
git clone https://github.com/pozapas/pAIper.git
cd pAIper
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

On Apple-silicon Macs, `requirements.txt` also installs Docling, mlx-vlm and mlx-lm for local
parsing and the built-in MLX server.

---

## Architecture

```mermaid
flowchart TB
    subgraph Desktop["Desktop apps (Windows · macOS)"]
        L[Launcher<br/>small control window, single instance] --> S
        K[(Credential Manager /<br/>Keychain)] <--> DS[desktop_settings.py]
    end
    S[Streamlit UI · app.py + ui/] --> E[Review engine · engine/]
    DS <--> S
    E --> P[Parsing · engine/parsing.py + doc_parsers.py<br/>Chandra · Granite-Docling · PyMuPDF · Docling DOCX · TeX]
    E --> R[Rubric passes<br/>full-paper context]
    E --> C[Citation verifier]
    R --> LLM{{Cloud: Claude · Gemini · OpenRouter · OpenAI · Mistral}}
    R --> LOC{{Local: exo cluster · MLX server · LM Studio · Ollama}}
    C --> IDX{{Crossref · Semantic Scholar · OpenAlex}}
    E --> X[Exporters · DOCX · PDF · MD · JSON]
```

```text
app.py                     Streamlit application shell
desktop_settings.py        Desktop key storage (Credential Manager / Keychain)
engine/                    UI-independent review engine
engine/local_models.py     Local model registry, exo cluster control, MLX server
engine/doc_parsers.py      Layout-aware parsers (Chandra OCR 2, Granite-Docling, Docling DOCX)
engine/exporters/          Markdown, Word, and PDF exporters
ui/                        Theme, components, local-model manager
data/venues/               Venue profiles and checklists
desktop/                   Windows launcher and installer; desktop/mac/ macOS app
benchmarks/                Evaluation data, figures and scripts
docs/                      Benchmark report and figures
```

The engine never imports Streamlit, so it can sit behind a different front end.

---

## Build the installers

Both installers are built by GitHub Actions on every version tag
([`release.yml`](.github/workflows/release.yml)) and attached to the release under stable names.
To build locally:

**Windows** — requires [uv](https://docs.astral.sh/uv/) and [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```powershell
winget install astral-sh.uv
winget install JRSoftware.InnoSetup --scope user
powershell -ExecutionPolicy Bypass -File desktop\build_installer.ps1 -Version 1.3.0
```

**macOS** — requires [uv](https://docs.astral.sh/uv/) (`brew install uv`):

```bash
bash desktop/mac/build_mac_app.sh 1.3.0
```

The macOS script bundles a relocatable Python runtime and every dependency into `pAIper.app`,
signs it ad hoc and packs a `.dmg`. Set `SIGN_ID` (Developer ID) and `NOTARY_PROFILE` to sign and
notarise it for distribution without Gatekeeper prompts.

---

## FAQ

**Do I need to know Python?** No. Use the Windows installer, the Mac app, or the web app.

**Does the Mac app run on Intel Macs?** No; it needs Apple silicon (M1 or newer). Intel Macs can
use the web app or run from source.

**Which local model should I use?** Qwen3.8-27B for the most thorough review; it found 94 % of
seeded errors with very few false claims. It needs about 28 GB of free memory.

**Do I have to use Claude?** No. Every provider in the table works, including free Gemini models
and fully local models.

**Can I check citations without any API key?** Yes. Choose **Citation check only** and upload a
`.bib` / `.bibtex` file.

**Does pAIper keep my manuscripts?** No. Uploads are processed in memory and in temporary files
that are deleted after each run.

---

## Citing pAIper

If pAIper or its benchmark supports your work, please cite it (see [CITATION.cff](CITATION.cff)):

```bibtex
@software{rafe_paiper_2026,
  author  = {Rafe, Amir},
  title   = {{pAIper}: AI Research Review Console},
  version = {1.3.0},
  year    = {2026},
  url     = {https://github.com/pozapas/pAIper}
}
```

---

## License

[MIT](LICENSE) © Amir Rafe
