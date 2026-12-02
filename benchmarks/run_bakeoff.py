"""pAIper model evaluation: a Deep review of every test manuscript with every contender.

Layout (create it yourself; manuscripts are not distributed):
    benchmarks/testset/papers/<id>.md           manuscripts with seeded errors
    benchmarks/testset/ground_truth/<id>.json   answer keys (see benchmarks/README.md)

Usage:  python benchmarks/run_bakeoff.py [contender ...]   (default: all, in order)
Outputs: benchmarks/runs/<contender>/<id>.json, .md (review), .meta.json (timing, tokens)
Resumable: finished (contender, paper) pairs are skipped.

Keys: ANTHROPIC_API_KEY (reference model) is read from the environment or the repo's .env.
Local models are served by exo (http://localhost:52415) or any OpenAI-compatible server.
"""

from __future__ import annotations

import json
import os
import sys
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
APP = HERE.parent  # repository root
sys.path.insert(0, str(APP))
os.environ.setdefault("PAIPER_DATA_DIR", str(HERE / ".paiper_data"))
TESTSET = HERE / "testset"

from engine.engine import ReviewOptions, run_review  # noqa: E402
from engine.exporters.md_export import report_to_markdown  # noqa: E402
from engine.llm import LLMClient  # noqa: E402
from engine.local_models import Endpoint, LocalModel  # noqa: E402

EXO = "http://localhost:52415"
PAPERS = sorted(p.stem for p in (TESTSET / "papers").glob("*.md"))
DEPTH = "deep"


def load_env_file(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip().replace("\r", "")
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env_file(APP / ".env")

# name -> settings. Every model gets its strongest reasonable setting.
CONTENDERS: dict[str, dict] = {
    "opus-5.5": {"kind": "openrouter", "model": "anthropic/claude-opus-5.5", "effort": "high"},
    "gpt-oss-120b": {"kind": "exo", "model": "mlx-community/gpt-oss-120b-MXFP4-Q8", "nodes": 1,
                     "effort": "high", "max_out": 16384},
    "qwen3.8-27b": {"kind": "exo", "model": "mlx-community/Qwen3.8-27B-8bit", "nodes": 1, "max_out": 16384},
    "qwen3.5-122b": {"kind": "exo", "model": "mlx-community/Qwen3.5-122B-A10B-6bit", "nodes": 2,
                     "max_out": 16384},
    "gemma-4-31b": {"kind": "exo", "model": "mlx-community/gemma-4-31b-it-8bit", "nodes": 1, "max_out": 8192},
    # Not supported by exo 1.0.71: serve it with  python -m mlx_lm server --model <id> --port 8090
    "muse-glimmer-30b": {"kind": "openai", "model": "mlx-community/Muse-Glimmer-30B-8bit",
                         "base_url": "http://127.0.0.1:8090/v1", "max_out": 16384, "parallel": 1},
    "minimax-m2.7": {"kind": "exo", "model": "mlx-community/MiniMax-M2.7-4bit", "nodes": 2, "max_out": 16384,
                     "parallel": 1},  # 2 parallel requests ran out of memory on the 35k-token paper
}


def log(msg: str) -> None:
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(HERE / "runs" / "bakeoff.log", "a") as f:
        f.write(line + "\n")


# ── exo helpers ──────────────────────────────────────────────────────────────

def _req(method: str, path: str, body=None, timeout=60):
    r = urllib.request.Request(EXO + path, data=json.dumps(body).encode() if body is not None else None,
                               headers={"Content-Type": "application/json"}, method=method)
    with urllib.request.urlopen(r, timeout=timeout) as resp:
        raw = resp.read().decode()
    return json.loads(raw) if raw.strip() else {}


def exo_instances() -> dict:
    out = {}
    st = _req("GET", "/state")
    runners = st.get("runners") or {}
    for iid, w in (st.get("instances") or {}).items():
        sa = next(iter(w.values()))["shardAssignments"]
        stat = [next(iter((runners.get(r) or {"Pending": {}}).keys())) for r in sa["runnerToShard"]]
        out[iid] = (sa["modelId"], stat)
    return out


def exo_ensure(model: str, nodes: int, timeout_s: int = 4 * 3600) -> None:
    inst = exo_instances()
    if any(m == model and all(s in ("RunnerReady", "RunnerRunning") for s in st) for m, st in inst.values()):
        return
    for iid, (m, _) in inst.items():
        log(f"unloading {m}")
        _req("DELETE", f"/instance/{iid}")
    time.sleep(20)
    meta = "MlxJaccl" if nodes > 1 else "MlxRing"
    log(f"placing {model} on {nodes} Mac(s) via {meta} (downloads first if needed)")
    _req("POST", "/place_instance", {"model_id": model, "sharding": "Pipeline", "instance_meta": meta,
                                     "min_nodes": nodes})
    t0, last = time.time(), ""
    while time.time() - t0 < timeout_s:
        time.sleep(30)
        inst = exo_instances()
        mine = [st for m, st in inst.values() if m == model]
        status = ",".join(mine[0]) if mine else "no instance"
        if status != last:
            log(f"  {model}: {status}")
            last = status
        if mine and all(s in ("RunnerReady", "RunnerRunning") for s in mine[0]):
            return
        if mine and any("Fail" in s for s in mine[0]):
            raise RuntimeError(f"exo failed to load {model}: {status}")
        if not mine and time.time() - t0 > 600:
            raise RuntimeError(f"exo did not create an instance for {model}")
    raise TimeoutError(f"{model} not ready after {timeout_s}s")


# ── run ──────────────────────────────────────────────────────────────────────

def make_client(name: str, cfg: dict) -> LLMClient:
    if cfg["kind"] == "openrouter" and os.environ.get("ANTHROPIC_API_KEY"):
        # Direct Anthropic API (preferred when a key is available).
        return LLMClient(provider_id="anthropic", model="claude-opus-5-5",
                         api_key=os.environ["ANTHROPIC_API_KEY"], reasoning_effort=cfg.get("effort"),
                         default_max_tokens=8192)
    if cfg["kind"] == "openrouter":
        return LLMClient(provider_id="openrouter", model=cfg["model"],
                         api_key=os.environ.get("OPENROUTER_API_KEY", ""),
                         reasoning_effort=cfg.get("effort"), default_max_tokens=8192)
    if cfg["kind"] == "openai":
        lm = LocalModel(id=name, label=name, endpoint="srv", model_id=cfg["model"], family="other",
                        max_output_tokens=cfg.get("max_out", 16384), temperature=None,
                        reasoning_effort=cfg.get("effort", ""), max_parallel=cfg.get("parallel", 1),
                        timeout_s=3600)
        ep = Endpoint("srv", "local server", "openai", cfg["base_url"])
        return LLMClient(provider_id="local", model=cfg["model"], local_model=lm, local_endpoint=ep,
                         default_max_tokens=8192)
    lm = LocalModel(id=name, label=name, endpoint="exo", model_id=cfg["model"], family="other",
                    max_output_tokens=cfg.get("max_out", 16384), temperature=None,
                    reasoning_effort=cfg.get("effort", ""), max_parallel=cfg.get("parallel", 2),
                    timeout_s=2400, min_nodes=cfg.get("nodes", 1))
    ep = Endpoint("exo", "exo cluster", "exo", EXO + "/v1")
    return LLMClient(provider_id="local", model=cfg["model"], local_model=lm, local_endpoint=ep,
                     default_max_tokens=8192)


def run_contender(name: str) -> None:
    cfg = CONTENDERS[name]
    out_dir = HERE / "runs" / name
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [p for p in PAPERS if not (out_dir / f"{p}.json").exists()]
    if not todo:
        log(f"{name}: already done")
        return
    if cfg["kind"] == "exo":
        exo_ensure(cfg["model"], cfg.get("nodes", 1))
    for paper in todo:
        llm = make_client(name, cfg)
        t0 = time.time()
        log(f"{name} × {paper}: reviewing ({DEPTH})")
        try:
            rep = run_review(str(TESTSET / "papers" / f"{paper}.md"), llm,
                             ReviewOptions(depth=DEPTH, concurrent=True, check_citations=False),
                             )
        except Exception as exc:
            log(f"{name} × {paper}: FAILED {type(exc).__name__}: {str(exc)[:300]}")
            (out_dir / f"{paper}.error.txt").write_text(traceback.format_exc())
            continue
        secs = time.time() - t0
        (out_dir / f"{paper}.md").write_text(report_to_markdown(rep))
        (out_dir / f"{paper}.meta.json").write_text(json.dumps({
            "contender": name, "model": cfg["model"], "paper": paper, "seconds": round(secs),
            "prompt_tokens": llm.usage.prompt_tokens, "completion_tokens": llm.usage.completion_tokens,
            "calls": llm.usage.calls, "cost_usd": llm.usage.cost_usd if llm.usage.cost_known else None,
            "recommendation": rep.recommendation, "overall_score": rep.overall_score}, indent=2))
        (out_dir / f"{paper}.json").write_text(json.dumps(rep.to_dict(), indent=2, default=str))
        log(f"{name} × {paper}: done in {secs / 60:.1f} min — {rep.recommendation} ({rep.overall_score:.1f})")


def main() -> None:
    names = sys.argv[1:] or list(CONTENDERS)
    for name in names:
        try:
            run_contender(name)
        except Exception as exc:
            log(f"{name}: SKIPPED — {type(exc).__name__}: {str(exc)[:300]}")


if __name__ == "__main__":
    main()
