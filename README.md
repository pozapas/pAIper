<div align="center">

# pAIper — AI Research Review Console

**Pressure-test your manuscript before peer review.**
Venue-aware editorial scoring · citation-integrity checks · ranked revision plans

[![Download for Windows](https://img.shields.io/badge/Download-Windows%20Installer-22d3ee?style=for-the-badge&logo=windows&logoColor=white)](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-Setup-Windows-x64.exe)
[![Open the web app](https://img.shields.io/badge/Open-Web%20App-FF4B4B?style=for-the-badge&logo=streamlit&logoColor=white)](https://paiper.streamlit.app/)

[![Latest release](https://img.shields.io/github/v/release/pozapas/pAIper?label=release&color=22d3ee)](https://github.com/pozapas/pAIper/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/pozapas/pAIper/total?color=22d3ee)](https://github.com/pozapas/pAIper/releases)
![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11%20%7C%20Web%20%7C%20Python-0a0e1a)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

![pAIper research review console](docs/assets/paiper-readme-hero.png)

</div>

pAIper reads a research draft the way a strict associate editor would. It scores the manuscript against a structured editorial rubric, checks every citation against public scholarly indexes, evaluates fit for a target venue, and turns the result into a prioritized revision plan you can export to Word, PDF, Markdown, or JSON.

It is built for transportation, computer science, AI, computer vision, NLP, machine learning, robotics, and adjacent applied-research manuscripts.

---

## Contents

- [Three ways to use pAIper](#three-ways-to-use-paiper)
- [Windows desktop app](#windows-desktop-app)
  - [Install](#install)
  - [First launch: connect Claude](#first-launch-connect-claude)
  - [Everyday use](#everyday-use)
  - [Update and uninstall](#update-and-uninstall)
  - [Troubleshooting](#troubleshooting)
- [What pAIper does](#what-paiper-does)
- [Review workflow](#review-workflow)
- [Model providers and cost](#model-providers-and-cost)
- [Citation verification](#citation-verification)
- [Privacy](#privacy)
- [Run from source](#run-from-source)
- [Architecture](#architecture)
- [Build the Windows installer](#build-the-windows-installer)
- [Deployment](#deployment)
- [FAQ](#faq)
- [License](#license)

---

## Three ways to use pAIper

| | **Windows desktop app** | **Web app** | **Run from source** |
| --- | --- | --- | --- |
| Best for | Anyone on Windows, no coding needed | Trying pAIper instantly | Developers, macOS, Linux |
| Setup | Download one `.exe`, click **Next** | None, open the link | Python 3.10+, `pip install` |
| Admin rights | Not required | — | Not required |
| Where your manuscript goes | Your PC → the model provider you choose | Streamlit Cloud → your model provider | Your machine → your model provider |
| API key storage | Windows Credential Manager (remembered) | Browser session only (forgotten on close) | Environment / `.env` / sidebar |
| Fully offline with Ollama | Yes | No (cloud cannot reach your `localhost`) | Yes |
| Get it | [Download installer](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-Setup-Windows-x64.exe) | [paiper.streamlit.app](https://paiper.streamlit.app/) | [Instructions](#run-from-source) |

---

## Windows desktop app

A self-contained installer for Windows 10 and 11 (64-bit). It bundles its own Python and every dependency, so nothing else needs to be installed.

### Install

1. **Download** [`pAIper-Setup-Windows-x64.exe`](https://github.com/pozapas/pAIper/releases/latest/download/pAIper-Setup-Windows-x64.exe) (about 175 MB) from the [latest release](https://github.com/pozapas/pAIper/releases/latest).
2. **Run it.** The installer is not code-signed yet, so Windows SmartScreen may show *"Windows protected your PC"*. Click **More info → Run anyway**.
3. Click **Next** through the wizard. Optionally tick **Create a desktop shortcut**. Leave **Launch pAIper now** ticked and click **Finish**.

The app installs for your user account only, in `%LOCALAPPDATA%\Programs\pAIper`, so no administrator password is needed. That makes it suitable for managed university and company laptops.

> **Verify the download (optional).** Each release lists the installer's SHA-256 checksum. In PowerShell:
> ```powershell
> Get-FileHash .\pAIper-Setup-Windows-x64.exe -Algorithm SHA256
> ```

### First launch: connect Claude

pAIper uses **Claude (Anthropic)** by default. On first launch, after the welcome screen, it walks you through connecting a key:

```mermaid
flowchart LR
    A[Open pAIper] --> B{Key saved?}
    B -- yes --> R[Ready to review]
    B -- no --> C[Connect pAIper to Claude]
    C --> D[Click 'Get my Claude key'<br/>console.anthropic.com]
    D --> E[Create Key → copy]
    E --> F[Paste → Save key]
    F --> G{Key checked<br/>with Anthropic}
    G -- valid --> H[Stored in Windows<br/>Credential Manager] --> R
    G -- invalid --> F
    C -- Skip for now --> S[Choose another provider<br/>in the sidebar] --> R
```

- **Get a key:** sign in at [console.anthropic.com](https://console.anthropic.com/settings/keys), click **Create Key**, and copy it. Reviews are billed by Anthropic to your account, so add credit under **Billing** first.
- **The key is checked before it is saved.** A mistyped or revoked key is rejected with a clear message.
- **Prefer something else?** Click **Skip for now** and pick Gemini (free tier), OpenRouter, OpenAI, Mistral, or a local Ollama model under **Model & Privacy** in the sidebar.
- **Change it later:** the sidebar has **Remember this key on this computer** and **Forget saved key** buttons for every provider.

### Everyday use

- Start pAIper from the **Start menu** or the desktop shortcut. It opens in your default web browser.
- A small **pAIper** window stays open while the app runs. Click **Open pAIper** to bring the browser tab back, or **Quit pAIper** (or close the window) to stop it.
- Launching pAIper a second time while it is running just reopens the browser tab. It does not start a second copy.

### Update and uninstall

- **Update:** download the newer installer and run it. Your saved keys are kept.
- **Uninstall:** *Settings → Apps → Installed apps → pAIper → Uninstall*. This stops pAIper, removes its files, and deletes any API keys it saved in Credential Manager.

### Troubleshooting

| Symptom | Fix |
| --- | --- |
| *"Windows protected your PC"* | Expected for an unsigned installer. Click **More info → Run anyway**. |
| Antivirus quarantines the installer | Restore it and allow it, or ask IT to allow-list it. Compare the SHA-256 checksum with the release notes. |
| The pAIper window says *"could not start"* | Open the log at `%LOCALAPPDATA%\pAIper\pAIper.log` and include it in an [issue](https://github.com/pozapas/pAIper/issues). |
| Browser did not open | Click **Open pAIper** in the small pAIper window. |
| *"Anthropic rejected this key"* | Copy the whole key (it starts with `sk-ant-`), or create a new one. |
| *"Couldn't reach Anthropic"* | Check your internet connection, VPN, or proxy, then try again. |
| A review fails with a billing or credit error | Add credit to your Anthropic account under **Billing**. |

---

## What pAIper does

pAIper is not a passage-level grammar checker. It is a manuscript-readiness system:

- Reviews contribution, related work, methods, statistical validity, results, reproducibility, ethics, writing quality, technical correctness, and claim integrity.
- Produces an editorial recommendation, an overall score, evidence-backed findings, strengths, weaknesses, and revision priorities.
- Checks target-venue fit using curated venue profiles and submission expectations.
- Verifies citations against public scholarly indexes and flags missing, inconsistent, fabricated, or chimeric references.
- Runs a citation-only audit when you want reference verification without a full review.
- Exports results as Word, PDF, Markdown, and JSON.

| Capability | Description |
| --- | --- |
| Venue-aware review | Optional targeting for transportation journals, TRB, IEEE venues, CVPR, ACL, NeurIPS, ICLR, ICML, AAAI, KDD, SIGSPATIAL, CoRL, and related outlets. |
| Multi-pass review engine | Independent review passes, so one weak model response cannot collapse the whole report. |
| Citation verification | DOI-first checks followed by Crossref, Semantic Scholar, and OpenAlex lookups. |
| Citation-only mode | BibTeX files are verified directly, with no model provider or API key needed. |
| LaTeX bibliography support | Prompts for the matching `.bib` / `.bibtex` when citation checks are requested for `.tex` files. |
| Claim-integrity audit | Flags unsupported claims, overreach, missing evidence, and internal inconsistencies. |
| Export pipeline | In-app report plus DOCX, Markdown, PDF, and JSON downloads. |
| Provider flexibility | Anthropic (Claude), OpenRouter, Gemini, OpenAI, Mistral, and Ollama-compatible local endpoints. |

**Supported inputs:** PDF · DOCX · LaTeX · Markdown · plain text · arXiv URLs · BibTeX (for citation checks). PDF parsing uses PyMuPDF by default; Mistral OCR is available for scanned PDFs.

---

## Review workflow

1. Choose **Full review** or **Citation check only**.
2. Select a model provider (the desktop app defaults to Claude).
3. For a full review, choose a depth and, optionally, a target venue.
4. Upload a manuscript or paste an arXiv URL; optionally attach a `.bib` / `.bibtex` file.
5. Run it, then read the verdict, findings, venue fit, citation checks, and action plan.
6. Export the report for revision or for co-authors.

| Depth | Intended use | Coverage |
| --- | --- | --- |
| Fast | Early-draft triage | Contribution, methods, results, writing |
| Standard | Default pre-submission check | All core editorial dimensions, plus venue and citation options |
| Deep (Q1) | Final readiness pass | Everything in Standard, plus passage-level correctness and a hallucination check |

---

## Model providers and cost

| Provider | Key needed | Notes |
| --- | --- | --- |
| **Anthropic (Claude)** | Yes ([get a key](https://console.anthropic.com/settings/keys)) | Desktop default. Models: Claude Opus 5.5 (default), Sonnet 5.5, Haiku 5.5, Fable 5.1. |
| Google Gemini | Yes ([free tier](https://aistudio.google.com/app/apikey)) | Good no-cost option. |
| OpenRouter | Yes ([get a key](https://openrouter.ai/keys)) | One key for hundreds of models, including free `:free` models. |
| OpenAI | Yes | Pay-as-you-go. |
| Mistral | Yes | Also powers high-quality PDF OCR. |
| Ollama / Local | No | Runs on your own machine; fully private in the desktop app or a local run. |

**Cost** depends on the model, review depth, and manuscript length; pAIper shows a running token and cost estimate while it works. Opus gives the most thorough reviews; Sonnet and Haiku are cheaper and faster. For Claude models, **Advanced → Reasoning effort** in the sidebar sets how hard the model thinks (default *medium*). Higher effort is more thorough but costs more.

---

## Citation verification

Citation checks are deliberately conservative: pAIper reports uncertainty instead of inventing matches. It helps catch:

- Missing DOI or bibliographic metadata.
- Real papers cited with wrong authors, years, or venues.
- Chimeric citations whose title and metadata do not belong together.
- References that cannot be found in any public index.

LaTeX manuscripts usually contain citation keys such as `\cite{smith2024}`, not full metadata, so pAIper asks for the matching `.bib` file. In **Citation check only** mode, a BibTeX file is verified with no model at all. A manuscript without BibTeX can still be checked, but a model is needed to extract structured references first.

Citation checks depend on external services and are decision support, not a replacement for manual reference review.

---

## Privacy

| | Desktop app | Web app |
| --- | --- | --- |
| API keys | Saved only if you choose, in Windows Credential Manager on your PC | Kept in the browser session only |
| Manuscript text | Sent only to the model provider you select | Passes through Streamlit Cloud, then to your provider |
| Fully offline option | Ollama / Local | Not available |
| Citation checks | Query Crossref, Semantic Scholar, OpenAlex | Same |

Do not upload confidential or restricted manuscripts unless your chosen provider and environment meet your data-governance requirements.

---

## Run from source

Requires Python 3.10+.

```bash
git clone https://github.com/pozapas/pAIper.git
cd pAIper
python -m venv .venv
.venv\Scripts\activate          # macOS / Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Then open the local URL shown in the terminal.

**Private offline review with Ollama:**

```bash
ollama pull llama3.1:8b
ollama serve
streamlit run app.py
```

Select **Ollama / Local** and keep the endpoint at `http://localhost:11434`. pAIper reads the installed models and fills the Model list automatically.

---

## Architecture

```mermaid
flowchart TB
    subgraph Desktop["Windows desktop app"]
        L[launcher.pyw<br/>tray window, single instance] --> S
        K[(Windows Credential<br/>Manager)] <--> DS[desktop_settings.py]
    end
    S[Streamlit UI · app.py + ui/] --> E[Review engine · engine/]
    DS <--> S
    E --> P[Parsing<br/>PDF · DOCX · TeX · MD · arXiv]
    E --> R[Rubric passes]
    E --> C[Citation verifier]
    R --> LLM{{Model provider<br/>Claude · Gemini · OpenRouter<br/>OpenAI · Mistral · Ollama}}
    C --> IDX{{Crossref · Semantic Scholar · OpenAlex}}
    E --> X[Exporters<br/>DOCX · PDF · MD · JSON]
```

```text
app.py                  Streamlit application shell
desktop_settings.py     Desktop-only key storage (active only in the installed app)
engine/                 UI-independent review engine
engine/exporters/       Markdown, Word, and PDF exporters
ui/                     Theme, icons, and reusable Streamlit components
data/venues/            Venue profiles and checklists
desktop/                Windows launcher, icon, installer script, build script
docs/assets/            README and documentation assets
.streamlit/config.toml  Streamlit theme and upload settings
requirements.txt        Python dependencies
```

The engine never imports Streamlit, so it can sit behind a different front end. Desktop behaviour switches on only when the launcher sets `PAIPER_DESKTOP=1`, so the hosted web app is unaffected.

---

## Build the Windows installer

Requires [uv](https://docs.astral.sh/uv/) and [Inno Setup 6](https://jrsoftware.org/isinfo.php):

```powershell
winget install astral-sh.uv
winget install JRSoftware.InnoSetup --scope user
powershell -ExecutionPolicy Bypass -File desktop\build_installer.ps1 -Version 1.0.0
```

The script:

1. Copies a relocatable Python 3.12 runtime (python-build-standalone via uv).
2. Installs `requirements.txt` into it.
3. Stages the app, the launcher, and the icon, and precompiles everything.
4. Compiles a per-user Inno Setup installer into `dist\`.

To publish, attach the installer to a GitHub Release under the stable asset name `pAIper-Setup-Windows-x64.exe`, so the download button above always points at the newest version.

---

## Deployment

pAIper is a standard Streamlit app. It runs on Streamlit Community Cloud, Hugging Face Spaces, Render, Railway, or any server that supports long-running Python requests. You need:

- Python 3.10 or newer and the packages in `requirements.txt`.
- A secrets mechanism for provider keys if users should not paste their own.
- Enough request time for long manuscripts and deep reviews.

---

## FAQ

**Do I need to know Python to use pAIper?**
No. Use the Windows installer or the web app.

**Is there a Mac version?**
Not as an installer yet. Mac users can use the [web app](https://paiper.streamlit.app/) or [run from source](#run-from-source).

**Do I have to use Claude?**
No. Claude is the desktop default, but every provider in the table above works, including free Gemini and OpenRouter models and fully local Ollama models.

**Can I check citations without any API key?**
Yes. Choose **Citation check only** and upload a `.bib` / `.bibtex` file.

**Does pAIper keep my manuscripts?**
No. Uploads are processed in memory and in temporary files that are deleted after each run. See [Privacy](#privacy) for where text is sent.

---

## License

[MIT](LICENSE) © Amir Rafe
