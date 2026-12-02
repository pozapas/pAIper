# Changelog

All notable changes to pAIper are documented here. Versions follow [semantic versioning](https://semver.org).

## [1.3.0] — 2026-12-02

### Added
- **macOS app** for Apple silicon (`pAIper-macOS-AppleSilicon.dmg`) with a native control
  window, Keychain key storage, and local models selected by default.
- **Local models provider** for any OpenAI-compatible server: exo clusters, a built-in MLX
  server, LM Studio, Ollama, vLLM and llama.cpp.
- **Model manager**: add, tune, test, load and unload models; browse a server's catalogue by
  family with a memory-fit check; add Hugging Face MLX repositories to exo; view cluster memory.
- **Built-in MLX server** (macOS) for models exo does not support yet, started and stopped by pAIper.
- **Evaluated default models**: Qwen3.8-27B, Meta Muse Glimmer 30B, Gemma 4 31B.
- **Layout-aware PDF parsing** on macOS: Chandra OCR 2 (default) and Granite-Docling, with
  per-page progress. Word documents are parsed with Docling, keeping tables and equations.
- **Benchmark** of local models and PDF parsers with data, figures and scripts
  ([docs/BENCHMARKS.md](docs/BENCHMARKS.md), [`benchmarks/`](benchmarks)).
- GitHub Actions workflow that builds the Windows and macOS installers on every release tag.

### Changed
- Standard and Deep reviews give every pass the full manuscript when it fits (60 k / 100 k tokens).
- Claude model list updated to Opus 5.5, Sonnet 5.5, Haiku 5.5 and Fable 5.2.

### Fixed
- Numbered subsections were not assigned to their parent section, so review passes saw only a
  fraction of the paper and could report missing abstracts or statistics.
- Malformed JSON from a model could be mistaken for a nested fragment, silently emptying a review
  pass; the repair retry now runs instead.
- Reasoning text from thinking models (including two-channel formats) is removed before parsing.
- Titles damaged by manuscript line numbers or Markdown emphasis are cleaned.

## [1.0.0] — 2026-11-09

- First Windows desktop release: per-user installer, launcher window, Credential Manager key
  storage, Claude as the default provider.
