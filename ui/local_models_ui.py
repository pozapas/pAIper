"""Streamlit UI for local models: the sidebar picker and the model manager dialog.

The data layer (registry, exo cluster calls) lives in engine/local_models.py.
"""

from __future__ import annotations

import json
import time

import streamlit as st

from engine import local_models as LM
from engine.local_models import Endpoint, LocalModel

EFFORTS = ["", "low", "medium", "high"]


def _registry() -> LM.Registry:
    return LM.load_registry()


@st.cache_data(ttl=5, show_spinner=False)
def _cached_state(root: str, api_key: str):
    ep = Endpoint("tmp", "exo", "exo", root + "/v1", api_key)
    return LM.exo_state(ep)


@st.cache_data(ttl=5, show_spinner=False)
def _cached_mlx(v1: str):
    return LM.mlx_server_status(Endpoint("tmp", "mlx", "mlx", v1))


def _mlx_start_button(lm: LocalModel, ep: Endpoint, key: str, use_container_width: bool = True) -> None:
    if st.button("Start on this Mac", key=key, icon=":material/play_arrow:",
                 use_container_width=use_container_width,
                 help="Starts pAIper's MLX server with this model. It stops when you quit pAIper."):
        ok, msg = LM.start_mlx_server(ep, lm.model_id)
        (st.success if ok else st.error)(msg)
        _cached_mlx.clear()


@st.cache_data(ttl=30, show_spinner=False)
def _cached_catalog(v1: str, api_key: str, name: str):
    return LM.list_server_models(Endpoint("tmp", name, "openai", v1, api_key))


def _status(lm: LocalModel, reg: LM.Registry) -> tuple[str, str]:
    """(icon, text) for a saved model's availability."""
    ep = reg.endpoint(lm.endpoint)
    if ep is None:
        return "⚠️", "server missing"
    if ep.kind == "mlx":
        running, served = _cached_mlx(ep.v1)
        if running and (lm.model_id in served or not served):
            return "🟢", "running on this Mac"
        if running:
            return "⚪", "MLX server has another model"
        return "⚪", "not started"
    if ep.kind != "exo":
        return "◻️", ep.name
    state, err = _cached_state(ep.root, ep.api_key)
    if state is None:
        return "⚠️", "exo offline"
    inst = [i for i in state.instances if i.model_id == lm.model_id]
    if any(i.ready for i in inst):
        return "🟢", "loaded"
    if inst:
        return "🟡", inst[0].status
    return "⚪", "not loaded"


def test_model(lm: LocalModel, ep: Endpoint) -> tuple[bool, str]:
    from engine.llm import LLMClient

    probe = LocalModel(**{**lm.__dict__, "max_output_tokens": 1024, "timeout_s": 300, "max_parallel": 1})
    client = LLMClient(provider_id="local", model=lm.model_id, local_model=probe, local_endpoint=ep)
    t0 = time.time()
    try:
        out = client.json("Return only JSON.", 'Return exactly {"ok": true}.', max_tokens=256)
    except Exception as exc:
        return False, str(exc)
    dt = time.time() - t0
    tok = client.usage.completion_tokens
    if isinstance(out, dict) and out.get("ok") is True:
        return True, f"Works. {dt:.1f}s, {tok} output tokens ({tok / max(dt, 0.01):.0f} tok/s incl. thinking)."
    return False, f"Answered in {dt:.1f}s but not with valid JSON. Reviews may need JSON repair retries."


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar picker
# ─────────────────────────────────────────────────────────────────────────────


def render_local_picker() -> tuple[LocalModel | None, Endpoint | None]:
    reg = _registry()
    if st.button("Manage local models", icon=":material/tune:", use_container_width=True):
        model_manager_dialog()

    if not reg.models:
        st.warning("No local models yet. Open **Manage local models** to add one.",
                   icon=":material/add_circle:")
        return None, None

    labels = {}
    for m in reg.models:
        icon, text = _status(m, reg)
        labels[m.id] = f"{icon} {m.label}  ·  {text}"
    keys = [m.id for m in reg.models]
    default = st.session_state.get("local_model_key")
    if default not in keys:
        ready = [m.id for m in reg.models if labels[m.id].startswith("🟢")]
        default = ready[0] if ready else keys[0]
    key = st.selectbox("Model", keys, index=keys.index(default), format_func=lambda k: labels[k],
                       key="local_model_key")
    lm = reg.model(key)
    ep = reg.endpoint(lm.endpoint) if lm else None
    if lm is None or ep is None:
        st.error("This model's server was removed. Edit it in Manage local models.")
        return None, None

    hint = LM.FAMILY_DEFAULTS.get(lm.family, {}).get("hint", "")
    st.caption(f"`{lm.model_id}` on **{ep.name}**" + (f" — {hint}" if hint else ""))

    if ep.kind == "mlx":
        icon, text = _status(lm, reg)
        if text != "running on this Mac":
            st.info("This model runs on pAIper's own MLX server on this Mac (about 33 GB of memory).",
                    icon=":material/memory:")
            _mlx_start_button(lm, ep, "mlx_start_sidebar")
            st.caption("Give it about a minute to load, then refresh. Stop exo models on this Mac "
                       "first if memory is tight.")
    if ep.kind == "exo":
        icon, text = _status(lm, reg)
        if text == "not loaded":
            st.info("This model is not loaded on the cluster yet.", icon=":material/memory:")
            if st.button(f"Load on cluster ({lm.min_nodes} Mac{'s' if lm.min_nodes > 1 else ''})",
                         icon=":material/play_arrow:", use_container_width=True):
                ok, msg = LM.exo_load_model(ep, lm.model_id, lm.min_nodes)
                (st.success if ok else st.error)(msg)
                _cached_state.clear()
        elif text not in ("loaded",):
            st.caption(f"Cluster status: {text}. Refresh in a moment.")
    return lm, ep


# ─────────────────────────────────────────────────────────────────────────────
# Manager dialog
# ─────────────────────────────────────────────────────────────────────────────


@st.dialog("Local models", width="large")
def model_manager_dialog() -> None:
    reg = _registry()
    t_models, t_add, t_cluster, t_servers = st.tabs(["My models", "Add a model", "Cluster", "Servers"])
    with t_models:
        _tab_my_models(reg)
    with t_add:
        _tab_add(reg)
    with t_cluster:
        _tab_cluster(reg)
    with t_servers:
        _tab_servers(reg)
    st.divider()
    if st.button("Done", type="primary"):
        st.rerun()


def _model_form(m: LocalModel, reg: LM.Registry, prefix: str) -> LocalModel:
    ep_ids = [e.id for e in reg.endpoints]
    ep_names = {e.id: e.name for e in reg.endpoints}
    c1, c2 = st.columns(2)
    label = c1.text_input("Display name", m.label, key=f"{prefix}label")
    endpoint = c2.selectbox("Server", ep_ids, index=ep_ids.index(m.endpoint) if m.endpoint in ep_ids else 0,
                            format_func=lambda e: ep_names[e], key=f"{prefix}ep")
    c1, c2 = st.columns([3, 1])
    model_id = c1.text_input("Model ID (exactly as the server names it)", m.model_id, key=f"{prefix}mid")
    fam_idx = LM.FAMILIES.index(m.family) if m.family in LM.FAMILIES else LM.FAMILIES.index("other")
    family = c2.selectbox("Family", LM.FAMILIES, index=fam_idx, key=f"{prefix}fam")

    c1, c2, c3 = st.columns(3)
    max_out = c1.number_input("Min output tokens", 1024, 131072, int(m.max_output_tokens), step=1024,
                              key=f"{prefix}max", help="Floor for every call. Thinking models need more.")
    use_default_temp = c2.checkbox("Model's default temperature", m.temperature is None, key=f"{prefix}dt")
    temperature = None if use_default_temp else c2.slider(
        "Temperature", 0.0, 1.5, float(m.temperature if m.temperature is not None else 0.2), 0.05,
        key=f"{prefix}temp")
    effort = c3.selectbox("Reasoning effort", EFFORTS,
                          index=EFFORTS.index(m.reasoning_effort) if m.reasoning_effort in EFFORTS else 0,
                          format_func=lambda e: e or "(not sent)", key=f"{prefix}eff",
                          help="Sent as reasoning_effort (GPT-OSS and other reasoning models).")

    c1, c2, c3 = st.columns(3)
    parallel = c1.number_input("Parallel requests", 1, 8, int(m.max_parallel), key=f"{prefix}par",
                               help="How many review passes may hit this model at once.")
    timeout = c2.number_input("Timeout per call (s)", 60, 7200, int(m.timeout_s), step=60, key=f"{prefix}to")
    min_nodes = c3.number_input("Macs to use (exo)", 1, 16, int(m.min_nodes), key=f"{prefix}nodes",
                                help="1 = fastest if it fits on one Mac. 2+ = spread a bigger model "
                                     "across the cluster.")
    extra = st.text_area("Extra request fields (JSON, optional)",
                         json.dumps(m.extra_body) if m.extra_body else "", key=f"{prefix}extra",
                         placeholder='{"top_p": 0.9}  or  {"chat_template_kwargs": {"enable_thinking": false}}',
                         height=68)
    try:
        extra_body = json.loads(extra) if extra.strip() else {}
        if not isinstance(extra_body, dict):
            raise ValueError
    except ValueError:
        st.error("Extra request fields must be a JSON object.")
        extra_body = m.extra_body
    return LocalModel(m.id, label.strip() or LM.pretty_name(model_id), endpoint, model_id.strip(), family,
                      int(max_out), temperature, effort, int(parallel), int(timeout), m.context_length,
                      int(min_nodes), extra_body, m.notes)


def _tab_my_models(reg: LM.Registry) -> None:
    if not reg.models:
        st.info("No models yet. Use **Add a model**.")
    for m in list(reg.models):
        icon, text = _status(m, reg)
        with st.expander(f"{icon} {m.label}  ·  {m.family}  ·  {text}"):
            new = _model_form(m, reg, f"m_{m.id}_")
            ep = reg.endpoint(new.endpoint)
            b1, b2, b3, b4 = st.columns(4)
            if b1.button("Save", key=f"save_{m.id}", type="primary", use_container_width=True):
                reg.upsert_model(new)
                reg.save()
                st.toast(f"Saved {new.label}.")
            if b2.button("Test", key=f"test_{m.id}", use_container_width=True) and ep:
                with st.spinner(f"Asking {new.label}…"):
                    ok, msg = test_model(new, ep)
                (st.success if ok else st.error)(msg)
            if ep and ep.kind == "mlx":
                with b3:
                    _mlx_start_button(new, ep, f"mlxstart_{m.id}")
            if ep and ep.kind == "exo":
                if b3.button("Load on cluster", key=f"load_{m.id}", use_container_width=True):
                    ok, msg = LM.exo_load_model(ep, new.model_id, new.min_nodes)
                    (st.success if ok else st.error)(msg)
                    _cached_state.clear()
            if b4.button("Remove", key=f"del_{m.id}", use_container_width=True):
                reg.remove_model(m.id)
                reg.save()
                st.rerun(scope="fragment")
    st.caption(f"Saved in `{LM.registry_path()}`")


def _tab_add(reg: LM.Registry) -> None:
    if not reg.endpoints:
        st.info("Add a server first (Servers tab).")
        return
    ep_ids = [e.id for e in reg.endpoints]
    ep_id = st.selectbox("Server", ep_ids, format_func=lambda e: reg.endpoint(e).name, key="add_ep")
    ep = reg.endpoint(ep_id)
    catalog, err = _cached_catalog(ep.v1, ep.api_key, ep.name)
    if err:
        st.warning(err + " You can still add a model ID by hand below.")

    running: set[str] = set()
    if ep.kind == "exo":
        state, _ = _cached_state(ep.root, ep.api_key)
        running = state.running_model_ids() if state else set()

    chosen = None
    if catalog:
        fams = sorted({c["family"] for c in catalog})
        c1, c2 = st.columns([2, 1])
        q = c1.text_input("Search", placeholder="llama, gemma, gpt-oss, qwen, 70b, 4bit…", key="add_q")
        pick_fams = c2.multiselect("Families", fams, key="add_fams")
        rows = [c for c in catalog
                if (not pick_fams or c["family"] in pick_fams)
                and all(t in c["id"].lower() for t in q.lower().split())]
        rows.sort(key=lambda c: (c["id"] not in running, c["family"], c["size_gb"]))
        st.caption(f"{len(rows)} of {len(catalog)} models on {ep.name}"
                   + (" · 🟢 = loaded on cluster" if ep.kind == "exo" else ""))
        if rows:
            def _fmt(i: int) -> str:
                c = rows[i]
                size = f" · {c['size_gb']} GB" if c["size_gb"] else ""
                ctx = f" · {c['context_length'] // 1024}k ctx" if c["context_length"] else ""
                live = "🟢 " if c["id"] in running else ""
                return f"{live}{c['id']}{size}{ctx}"

            idx = st.selectbox("Model", range(len(rows)), format_func=_fmt, key="add_pick")
            chosen = rows[idx]
            if ep.kind == "exo" and chosen["size_gb"]:
                state, _ = _cached_state(ep.root, ep.api_key)
                if state and state.nodes:
                    per_mac = max(n.ram_total_gb for n in state.nodes)
                    need = chosen["size_gb"] * 1.15
                    if need > state.total_ram_gb * 0.92:
                        st.error(f"~{need:.0f} GB with cache: too big even for the whole cluster "
                                 f"({state.total_ram_gb:.0f} GB).")
                    elif need > per_mac * 0.85:
                        st.info(f"~{need:.0f} GB: needs {max(2, int(need // (per_mac * 0.85)) + 1)} Macs. "
                                "It will be spread across the cluster.")
                    else:
                        st.success(f"~{need:.0f} GB: fits on one Mac (fastest).")

    manual = st.text_input("…or type a model ID", key="add_manual",
                           placeholder="e.g. qwen3-coder:30b or mlx-community/Some-Model-4bit")
    model_id = manual.strip() or (chosen["id"] if chosen else "")
    if not model_id:
        return
    fam = LM.detect_family(model_id)
    d = LM.FAMILY_DEFAULTS.get(fam, LM.FAMILY_DEFAULTS["other"])
    min_nodes = 1
    if ep.kind == "exo" and chosen and chosen["id"] == model_id and chosen["size_gb"]:
        state, _ = _cached_state(ep.root, ep.api_key)
        if state and state.nodes:
            per_mac = max(n.ram_total_gb for n in state.nodes)
            min_nodes = max(1, min(len(state.nodes), int((chosen["size_gb"] * 1.15) // (per_mac * 0.85)) + 1))
    draft = LocalModel(
        id=reg.unique_model_key(LM.pretty_name(model_id)), label=LM.pretty_name(model_id),
        endpoint=ep.id, model_id=model_id, family=fam,
        max_output_tokens=d.get("max_output_tokens", 8192),
        temperature=None if fam in ("gpt-oss", "qwen", "deepseek", "glm", "kimi", "minimax") else 0.2,
        reasoning_effort=d.get("reasoning_effort", ""),
        max_parallel=1 if min_nodes > 1 else 2,
        timeout_s=2400 if min_nodes > 1 else 1800,
        context_length=(chosen or {}).get("context_length", 0) if chosen and chosen["id"] == model_id else 0,
        min_nodes=min_nodes,
    )
    st.markdown("**Settings**")
    new = _model_form(draft, reg, f"new_{draft.id}_")
    c1, c2 = st.columns(2)
    if c1.button("Add to my models", type="primary", use_container_width=True):
        reg.upsert_model(new)
        reg.save()
        st.success(f"Added {new.label}. It now appears in the sidebar model list.")
    if ep.kind == "exo" and c2.button("Add and load on cluster", use_container_width=True):
        reg.upsert_model(new)
        reg.save()
        ok, msg = LM.exo_load_model(ep, new.model_id, new.min_nodes)
        (st.success if ok else st.error)(msg)
        _cached_state.clear()

    if ep.kind == "exo":
        with st.expander("Model not in exo's list? Add a Hugging Face MLX repo"):
            repo = st.text_input("Hugging Face repo", placeholder="mlx-community/Llama-4-Scout-17B-16E-Instruct-4bit",
                                 key="add_hf")
            if st.button("Add to exo catalog", key="add_hf_btn") and repo.strip():
                ok, msg = LM.exo_add_custom_model(ep, repo)
                (st.success if ok else st.error)(msg)
                _cached_catalog.clear()


def _tab_cluster(reg: LM.Registry) -> None:
    exos = [e for e in reg.endpoints if e.kind == "exo"]
    if not exos:
        st.info("No exo server configured. Add one in the Servers tab (kind: exo).")
        return
    ep = exos[0] if len(exos) == 1 else reg.endpoint(
        st.selectbox("exo server", [e.id for e in exos], format_func=lambda e: reg.endpoint(e).name))
    if st.button("Refresh", icon=":material/refresh:"):
        _cached_state.clear()
    state, err = _cached_state(ep.root, ep.api_key)
    if state is None:
        st.error(err)
        return
    st.markdown(f"**{len(state.nodes)} Mac(s)** · {state.total_ram_gb:.0f} GB total · "
                f"{state.free_ram_gb:.0f} GB free" + (" · RDMA over Thunderbolt" if state.rdma else ""))
    for n in state.nodes:
        used = 1 - (n.ram_free_gb / n.ram_total_gb if n.ram_total_gb else 0)
        st.progress(min(max(used, 0.0), 1.0),
                    text=f"{n.name} ({n.chip}) — {n.ram_total_gb - n.ram_free_gb:.0f} / {n.ram_total_gb:.0f} GB used")
    st.markdown("**Loaded models**")
    if not state.instances:
        st.caption("Nothing loaded. Load a model from My models or Add a model.")
    for inst in state.instances:
        c1, c2 = st.columns([4, 1])
        c1.markdown(f"{'🟢' if inst.ready else '🟡'} `{inst.model_id}` · {inst.nodes} Mac(s) · {inst.status}")
        if c2.button("Unload", key=f"unload_{inst.instance_id}", use_container_width=True):
            ok, msg = LM.exo_unload(ep, inst.instance_id)
            (st.success if ok else st.error)(msg)
            _cached_state.clear()
    st.markdown(f"[Open the exo dashboard]({ep.root}) for downloads and placement details.")


def _tab_servers(reg: LM.Registry) -> None:
    for e in list(reg.endpoints):
        with st.expander(f"{e.name} · {e.v1}"):
            name = st.text_input("Name", e.name, key=f"s_{e.id}_name")
            kinds = list(LM.ENDPOINT_KINDS)
            kind = st.selectbox("Kind", kinds, index=kinds.index(e.kind) if e.kind in kinds else 1,
                                format_func=lambda k: LM.ENDPOINT_KINDS[k], key=f"s_{e.id}_kind")
            url = st.text_input("Base URL", e.base_url, key=f"s_{e.id}_url",
                                help="OpenAI-compatible base, e.g. http://192.168.1.20:52415/v1")
            key = st.text_input("API key (optional)", e.api_key, type="password", key=f"s_{e.id}_key")
            b1, b2, b3 = st.columns(3)
            new = Endpoint(e.id, name.strip() or e.name, kind, url.strip(), key.strip())
            if b1.button("Save", key=f"s_{e.id}_save", type="primary", use_container_width=True):
                reg.upsert_endpoint(new)
                reg.save()
                _cached_catalog.clear()
                st.toast("Server saved.")
            if b2.button("Test", key=f"s_{e.id}_test", use_container_width=True):
                models, err = LM.list_server_models(new)
                (st.error(err) if err else st.success(f"Reachable · {len(models)} model(s) listed."))
            if b3.button("Remove", key=f"s_{e.id}_del", use_container_width=True):
                reg.remove_endpoint(e.id)
                reg.save()
                st.rerun(scope="fragment")
    st.markdown("**Add a server**")
    c1, c2 = st.columns(2)
    name = c1.text_input("Name", placeholder="Lab Mac Studio (LM Studio)", key="s_new_name")
    kind = c2.selectbox("Kind", list(LM.ENDPOINT_KINDS), index=1,
                        format_func=lambda k: LM.ENDPOINT_KINDS[k], key="s_new_kind")
    url = st.text_input("Base URL", placeholder="http://localhost:1234/v1", key="s_new_url")
    if st.button("Add server") and name.strip() and url.strip():
        reg.upsert_endpoint(Endpoint(reg.unique_endpoint_key(name), name.strip(), kind, url.strip()))
        reg.save()
        st.rerun(scope="fragment")
