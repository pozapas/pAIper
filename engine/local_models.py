"""Local model registry + local server / exo cluster helpers.

pAIper can review with models served on your own hardware: an exo cluster
(several Macs pooled together), LM Studio, mlx_lm.server, Ollama, vLLM, llama.cpp
— anything that speaks the OpenAI-compatible `/v1/chat/completions` API.

Two things live here:

  * **Endpoints** — named servers (base URL + optional key). The `exo` kind also
    unlocks cluster controls: see nodes, load a model onto the cluster, unload it.
  * **Saved models** — model profiles you set up once (Llama, Gemma, GPT-OSS,
    Qwen, DeepSeek, ...), each with its own output budget, temperature, reasoning
    effort, parallelism and timeout. They show up in the sidebar model picker.

Both are kept in `local_models.json` in the per-user pAIper data folder. Pure
stdlib; nothing here imports Streamlit.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

# ─────────────────────────────────────────────────────────────────────────────
# Storage
# ─────────────────────────────────────────────────────────────────────────────


def user_data_dir() -> Path:
    """Per-user pAIper folder (macOS: ~/Library/Application Support/pAIper)."""
    override = os.environ.get("PAIPER_DATA_DIR")
    if override:
        d = Path(override)
    elif sys.platform == "darwin":
        d = Path.home() / "Library" / "Application Support" / "pAIper"
    elif os.name == "nt":
        d = Path(os.environ.get("APPDATA") or Path.home()) / "pAIper"
    else:
        d = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "pAIper"
    d.mkdir(parents=True, exist_ok=True)
    return d


def registry_path() -> Path:
    return user_data_dir() / "local_models.json"


# ─────────────────────────────────────────────────────────────────────────────
# Data model
# ─────────────────────────────────────────────────────────────────────────────

ENDPOINT_KINDS = {
    "exo": "exo cluster (OpenAI-compatible + cluster controls)",
    "mlx": "MLX server on this Mac (pAIper starts and stops it)",
    "openai": "OpenAI-compatible server (LM Studio, mlx_lm.server, vLLM, llama.cpp, Ollama /v1)",
}

FAMILIES = [
    "llama", "gemma", "gpt-oss", "qwen", "deepseek", "mistral", "glm", "kimi",
    "minimax", "nemotron", "phi", "muse", "other",
]

# Hints shown in the model editor and used as defaults when adding a model.
FAMILY_DEFAULTS: dict[str, dict[str, Any]] = {
    "gpt-oss": {"reasoning_effort": "medium", "max_output_tokens": 16384,
                "hint": "Reasoning model. Effort low/medium/high trades speed for depth."},
    "qwen": {"max_output_tokens": 16384,
             "hint": "Qwen3.x may think before answering; pAIper strips <think> blocks."},
    "deepseek": {"max_output_tokens": 16384, "hint": "R1/V3 reasoning output is stripped automatically."},
    "glm": {"max_output_tokens": 16384, "hint": "Thinking model; give it a generous output budget."},
    "kimi": {"max_output_tokens": 16384, "hint": "Very large; usually needs the whole cluster."},
    "muse": {"max_output_tokens": 16384, "hint": "Meta's 2026 open model; served by pAIper's MLX server."},
    "minimax": {"max_output_tokens": 16384, "hint": "Thinking model; strong long-context reviewer."},
    "llama": {"max_output_tokens": 8192, "hint": "Non-reasoning; fast, follows JSON instructions well."},
    "gemma": {"max_output_tokens": 8192, "hint": "Compact and fast; good for quick or fast-depth reviews."},
    "nemotron": {"max_output_tokens": 8192, "hint": ""},
    "mistral": {"max_output_tokens": 8192, "hint": ""},
    "phi": {"max_output_tokens": 8192, "hint": ""},
    "other": {"max_output_tokens": 8192, "hint": ""},
}

_FAMILY_PATTERNS = [
    ("gpt-oss", r"gpt-?oss"),
    ("nemotron", r"nemotron"),
    ("llama", r"llama"),
    ("gemma", r"gemma"),
    ("qwen", r"qwen|qwq"),
    ("deepseek", r"deepseek"),
    ("mistral", r"mistral|mixtral|magistral|devstral"),
    ("glm", r"glm"),
    ("kimi", r"kimi"),
    ("minimax", r"minimax"),
    ("phi", r"\bphi"),
    ("muse", r"muse"),
]


def detect_family(model_id: str) -> str:
    m = (model_id or "").lower()
    for fam, pat in _FAMILY_PATTERNS:
        if re.search(pat, m):
            return fam
    return "other"


def pretty_name(model_id: str) -> str:
    """'mlx-community/Qwen3.5-122B-A10B-4bit' -> 'Qwen3.5 122B A10B 4bit'."""
    tail = (model_id or "").split("/")[-1]
    return re.sub(r"[-_]+", " ", tail).strip() or model_id


@dataclass
class Endpoint:
    id: str
    name: str
    kind: str = "openai"          # "exo" | "openai"
    base_url: str = "http://localhost:52415/v1"
    api_key: str = ""

    @property
    def v1(self) -> str:
        return normalize_v1(self.base_url)

    @property
    def root(self) -> str:
        """Server root without the trailing /v1 (exo cluster routes live there)."""
        return re.sub(r"/v1$", "", self.v1)


@dataclass
class LocalModel:
    id: str
    label: str
    endpoint: str                       # Endpoint.id
    model_id: str                       # exact ID the server expects
    family: str = "other"
    max_output_tokens: int = 8192       # floor for every review call
    temperature: float | None = None    # None = server / model default
    reasoning_effort: str = ""          # "", "low", "medium", "high"
    max_parallel: int = 2               # concurrent requests pAIper may send
    timeout_s: int = 1800               # per request
    context_length: int = 0             # informational
    min_nodes: int = 1                  # exo: machines to spread the model over
    extra_body: dict = field(default_factory=dict)  # merged into every request
    notes: str = ""


DEFAULT_ENDPOINTS = [
    Endpoint("exo", "exo cluster (this Mac)", "exo", "http://localhost:52415/v1"),
    Endpoint("mlx", "MLX server (this Mac)", "mlx", "http://127.0.0.1:8090/v1"),
    Endpoint("lmstudio", "LM Studio", "openai", "http://localhost:1234/v1"),
    Endpoint("ollama", "Ollama (OpenAI API)", "openai", "http://localhost:11434/v1"),
]

# Models kept after the Dec 2026 bake-off (see bakeoff/REPORT.md): Qwen3.8-27B was the best
# local reviewer (94% of seeded errors found vs 98% for Claude Opus 5.5). Muse Glimmer is not
# supported by exo 1.0.71, so it runs on pAIper's own MLX server.
DEFAULT_MODELS = [
    LocalModel("qwen3.8-27b", "Qwen3.8-27B (best local reviewer)", "exo", "mlx-community/Qwen3.8-27B-8bit",
               "qwen", 16384, None, "", 2, 3600, 262144,
               notes="Bake-off: 94% of seeded errors, 2 false claims in 4 papers. ~35 min per Deep review."),
    LocalModel("muse-glimmer-30b", "Meta Muse Glimmer 30B", "mlx", "mlx-community/Muse-Glimmer-30B-8bit",
               "muse", 16384, None, "", 1, 3600, 131072,
               notes="Bake-off: 81% of seeded errors. ~21 min per Deep review. Runs on this Mac."),
    LocalModel("gemma-4-31b", "Gemma 4 31B", "exo", "mlx-community/gemma-4-31b-it-8bit",
               "gemma", 8192, 0.2, "", 2, 2400, 262144,
               notes="Bake-off: 56% of seeded errors, few false claims. ~21 min per Deep review."),
]


REGISTRY_VERSION = 2


@dataclass
class Registry:
    endpoints: list[Endpoint] = field(default_factory=list)
    models: list[LocalModel] = field(default_factory=list)

    # ── lookup ──
    def endpoint(self, endpoint_id: str) -> Endpoint | None:
        return next((e for e in self.endpoints if e.id == endpoint_id), None)

    def model(self, model_key: str) -> LocalModel | None:
        return next((m for m in self.models if m.id == model_key), None)

    # ── edit ──
    def upsert_endpoint(self, ep: Endpoint) -> None:
        self.endpoints = [e for e in self.endpoints if e.id != ep.id] + [ep]

    def remove_endpoint(self, endpoint_id: str) -> None:
        self.endpoints = [e for e in self.endpoints if e.id != endpoint_id]
        self.models = [m for m in self.models if m.endpoint != endpoint_id]

    def upsert_model(self, m: LocalModel) -> None:
        for i, old in enumerate(self.models):
            if old.id == m.id:
                self.models[i] = m
                return
        self.models.append(m)

    def remove_model(self, model_key: str) -> None:
        self.models = [m for m in self.models if m.id != model_key]

    def unique_model_key(self, base: str) -> str:
        slug = re.sub(r"[^a-z0-9.]+", "-", base.lower()).strip("-") or "model"
        key, n = slug, 2
        existing = {m.id for m in self.models}
        while key in existing:
            key, n = f"{slug}-{n}", n + 1
        return key

    def unique_endpoint_key(self, base: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-") or "server"
        key, n = slug, 2
        existing = {e.id for e in self.endpoints}
        while key in existing:
            key, n = f"{slug}-{n}", n + 1
        return key

    # ── persistence ──
    def to_dict(self) -> dict:
        return {"version": REGISTRY_VERSION,
                "endpoints": [asdict(e) for e in self.endpoints],
                "models": [asdict(m) for m in self.models]}

    def save(self, path: Path | None = None) -> None:
        p = path or registry_path()
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")
        tmp.replace(p)


def _from_dict(cls, data: dict):
    names = set(cls.__dataclass_fields__)
    return cls(**{k: v for k, v in data.items() if k in names})


def default_registry() -> Registry:
    import copy

    return Registry(copy.deepcopy(DEFAULT_ENDPOINTS), copy.deepcopy(DEFAULT_MODELS))


def load_registry(path: Path | None = None) -> Registry:
    p = path or registry_path()
    if not p.exists():
        reg = default_registry()
        try:
            reg.save(p)
        except OSError:
            pass
        return reg
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        if int(data.get("version", 1)) < REGISTRY_VERSION:
            # v2: the model line-up changed after the bake-off. Keep a backup, keep the user's
            # own servers, add the MLX server, and replace the model list with the new defaults.
            p.with_suffix(".v1.bak").write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
            reg = default_registry()
            for e in data.get("endpoints", []):
                old_mlx = e.get("id") == "mlx" and e.get("kind") != "mlx"  # replaced by the built-in server
                if not old_mlx and not reg.endpoint(e.get("id", "")):
                    reg.endpoints.append(_from_dict(Endpoint, e))
            reg.save(p)
            return reg
        return Registry(
            [_from_dict(Endpoint, e) for e in data.get("endpoints", [])],
            [_from_dict(LocalModel, m) for m in data.get("models", [])],
        )
    except Exception:
        return default_registry()


# ─────────────────────────────────────────────────────────────────────────────
# HTTP helpers
# ─────────────────────────────────────────────────────────────────────────────


def normalize_v1(url: str) -> str:
    url = (url or "").strip().rstrip("/")
    if url and "://" not in url:
        url = "http://" + url
    if not url.endswith("/v1"):
        url += "/v1"
    return url


def _request(method: str, url: str, body: Any = None, api_key: str = "", timeout: float = 5.0) -> Any:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    return json.loads(raw) if raw.strip() else {}


def list_server_models(ep: Endpoint, timeout: float = 4.0) -> tuple[list[dict], str]:
    """Models the server advertises at /v1/models. Returns (models, error)."""
    try:
        data = _request("GET", f"{ep.v1}/models", api_key=ep.api_key, timeout=timeout)
    except urllib.error.HTTPError as exc:
        return [], f"{ep.name} returned HTTP {exc.code}."
    except Exception:
        return [], f"{ep.name} is not reachable at {ep.v1}."
    out = []
    for m in data.get("data", []) or []:
        mid = str(m.get("id", "")).strip()
        if not mid:
            continue
        out.append({
            "id": mid,
            "name": m.get("name") or pretty_name(mid),
            "size_gb": round((m.get("storage_size_megabytes") or 0) / 1024, 1),
            "context_length": int(m.get("context_length") or 0),
            "family": m.get("family") or detect_family(mid),
            "capabilities": m.get("capabilities") or [],
        })
    return out, ""


# ─────────────────────────────────────────────────────────────────────────────
# exo cluster
# ─────────────────────────────────────────────────────────────────────────────


@dataclass
class ExoNode:
    node_id: str
    name: str
    chip: str
    ram_total_gb: float
    ram_free_gb: float


@dataclass
class ExoInstance:
    instance_id: str
    model_id: str
    nodes: int
    ready: bool
    status: str


@dataclass
class ExoState:
    nodes: list[ExoNode]
    instances: list[ExoInstance]
    rdma: bool

    @property
    def total_ram_gb(self) -> float:
        return sum(n.ram_total_gb for n in self.nodes)

    @property
    def free_ram_gb(self) -> float:
        return sum(n.ram_free_gb for n in self.nodes)

    def running_model_ids(self) -> set[str]:
        return {i.model_id for i in self.instances}

    def ready_model_ids(self) -> set[str]:
        return {i.model_id for i in self.instances if i.ready}


def _gb(v: Any) -> float:
    try:
        return round(float((v or {}).get("inBytes", 0)) / 1024**3, 1)
    except Exception:
        return 0.0


def exo_state(ep: Endpoint, timeout: float = 4.0) -> tuple[ExoState | None, str]:
    try:
        d = _request("GET", f"{ep.root}/state", api_key=ep.api_key, timeout=timeout)
    except Exception:
        return None, f"exo is not reachable at {ep.root}. Open the EXO app on this Mac."

    idents = d.get("nodeIdentities") or {}
    mem = d.get("nodeMemory") or {}
    node_ids = (d.get("topology") or {}).get("nodes") or list(idents)
    nodes = []
    for nid in node_ids:
        ident = idents.get(nid) or {}
        m = mem.get(nid) or {}
        nodes.append(ExoNode(nid, ident.get("friendlyName") or nid[-6:], ident.get("chipId") or "",
                             _gb(m.get("ramTotal")), _gb(m.get("ramAvailable"))))

    runners = d.get("runners") or {}
    instances = []
    for iid, wrapper in (d.get("instances") or {}).items():
        inst = next(iter(wrapper.values()), {}) if isinstance(wrapper, dict) else {}
        sa = inst.get("shardAssignments") or {}
        runner_ids = list((sa.get("runnerToShard") or {}).keys())
        statuses = [next(iter((runners.get(r) or {"RunnerPending": {}}).keys()), "RunnerPending")
                    for r in runner_ids]
        ready = bool(statuses) and all(s == "RunnerReady" or s == "RunnerRunning" for s in statuses)
        label = "ready" if ready else (
            "failed" if any("Fail" in s for s in statuses) else "loading")
        instances.append(ExoInstance(iid, sa.get("modelId", ""), len(sa.get("nodeToRunner") or {}),
                                     ready, label))

    conns = json.dumps((d.get("topology") or {}).get("connections") or {})
    return ExoState(nodes, instances, "rdma" in conns.lower()), ""


def exo_load_model(ep: Endpoint, model_id: str, min_nodes: int = 1,
                   sharding: str = "Pipeline", instance_meta: str = "MlxRing") -> tuple[bool, str]:
    """Ask exo to place (download if needed + load) a model on the cluster."""
    body = {"model_id": model_id, "sharding": sharding, "instance_meta": instance_meta,
            "min_nodes": max(1, int(min_nodes))}
    try:
        _request("POST", f"{ep.root}/place_instance", body, api_key=ep.api_key, timeout=30)
        return True, f"exo is loading {pretty_name(model_id)}. Large models take a few minutes."
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        return False, f"exo refused to load the model (HTTP {exc.code}): {detail}"
    except Exception as exc:
        return False, f"Could not reach exo: {exc}"


def exo_unload(ep: Endpoint, instance_id: str) -> tuple[bool, str]:
    try:
        _request("DELETE", f"{ep.root}/instance/{urllib.parse.quote(instance_id)}",
                 api_key=ep.api_key, timeout=30)
        return True, "Model unloaded."
    except Exception as exc:
        return False, f"Could not unload: {exc}"


def exo_add_custom_model(ep: Endpoint, hf_model_id: str) -> tuple[bool, str]:
    """Register a Hugging Face MLX repo (e.g. mlx-community/...) with exo."""
    try:
        _request("POST", f"{ep.root}/models/add", {"model_id": hf_model_id.strip()},
                 api_key=ep.api_key, timeout=60)
        return True, f"Added {hf_model_id} to the exo catalog."
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")[:300]
        return False, f"exo could not add that model (HTTP {exc.code}): {detail}"
    except Exception as exc:
        return False, f"Could not reach exo: {exc}"


# ─────────────────────────────────────────────────────────────────────────────
# Output cleanup
# ─────────────────────────────────────────────────────────────────────────────

_THINK_RE = re.compile(r"<(think|thinking|reasoning)>.*?</\1>", re.DOTALL | re.IGNORECASE)
_HARMONY_FINAL_RE = re.compile(r"<\|channel\|>final<\|message\|>(.*?)(?:<\|end\|>|<\|return\|>|$)", re.DOTALL)


def strip_reasoning(text: str) -> str:
    """Drop chain-of-thought that some local servers leave inside `content`."""
    if not text:
        return ""
    m = _HARMONY_FINAL_RE.search(text)          # gpt-oss "harmony" format
    if m:
        text = m.group(1)
    # Muse Glimmer: "...to=self<|message|>notes<|eom|><|start|>assistant to=user<|message|>answer"
    if "to=user<|message|>" in text:
        text = text.rsplit("to=user<|message|>", 1)[1]
    elif "to=self<|message|>" in text and "<|eom|>" in text:
        text = text.rsplit("<|eom|>", 1)[1]
    text = re.sub(r"<\|(?:eom|end|return|eot_id|im_end|endoftext)\|>.*$", "", text, flags=re.S)
    text = _THINK_RE.sub("", text)
    # An unterminated opening tag means the answer follows a dangling </think>.
    if "</think>" in text:
        text = text.split("</think>")[-1]
    return text.strip()


# ─────────────────────────────────────────────────────────────────────────────
# pAIper-managed MLX server (for models exo does not support yet, e.g. Muse Glimmer)
# ─────────────────────────────────────────────────────────────────────────────


def mlx_server_status(ep: Endpoint, timeout: float = 2.0) -> tuple[bool, list[str]]:
    """(running, model ids it serves)."""
    try:
        data = _request("GET", f"{ep.v1}/models", timeout=timeout)
        return True, [m.get("id", "") for m in data.get("data", [])]
    except Exception:
        return False, []


def mlx_server_available() -> bool:
    import importlib.util

    return importlib.util.find_spec("mlx_lm") is not None


def start_mlx_server(ep: Endpoint, model_id: str) -> tuple[bool, str]:
    """Start `mlx_lm server` for one model. It lives in pAIper's process group, so quitting
    pAIper stops it too. The first start downloads the model if it is not cached."""
    import subprocess

    if not mlx_server_available():
        return False, "The MLX server needs the mlx-lm package (included in the Mac app)."
    running, _ = mlx_server_status(ep)
    if running:
        stop_mlx_server(ep)
    u = urllib.parse.urlparse(ep.v1)
    log_dir = Path.home() / "Library" / "Logs" / "pAIper"
    log_dir.mkdir(parents=True, exist_ok=True)
    log = open(log_dir / "mlx_server.log", "a")
    proc = subprocess.Popen(
        [sys.executable, "-m", "mlx_lm", "server", "--model", model_id,
         "--host", u.hostname or "127.0.0.1", "--port", str(u.port or 8090)],
        stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    (user_data_dir() / "mlx_server.pid").write_text(str(proc.pid))
    return True, (f"Starting the MLX server for {pretty_name(model_id)}. Loading takes about a "
                  "minute (longer the first time, while the model downloads).")


def stop_mlx_server(ep: Endpoint | None = None) -> None:
    import signal

    pid_file = user_data_dir() / "mlx_server.pid"
    try:
        os.kill(int(pid_file.read_text()), signal.SIGTERM)
    except Exception:
        pass
    pid_file.unlink(missing_ok=True)
