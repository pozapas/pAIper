"""Score bake-off reviews against the planted-error answer keys.

For every runs/<contender>/<paper>.md, a judge model (Opus 5.5 via OpenRouter)
gets the manuscript, the answer key and the review, and decides for each planted
error whether the review caught it (yes / partial / no). It also lists review
claims that are factually wrong about the manuscript (false alarms).

Usage:  python benchmarks/judge.py            -> writes runs/<contender>/<paper>.judge.json, prints a table
        python benchmarks/judge.py --table    -> table only (no new judging)
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

from openai import OpenAI

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from run_bakeoff import CONTENDERS, PAPERS, TESTSET  # noqa: E402  (also loads the repo .env)

JUDGE_MODEL = "anthropic/claude-opus-5.5"

SYSTEM = """You are a meticulous evaluator of AI-written peer reviews.
A manuscript was seeded with known errors (the answer key). Decide, for each seeded error,
whether the review identifies it. Be strict and literal:
- "yes": the review explicitly points to this specific problem (right location or the specific
  number/claim/definition) and says what is wrong, even in different words.
- "partial": the review raises the general issue in the right area but misses the specific
  defect (e.g., "check consistency of reported numbers" without naming the inconsistent value).
- "no": not mentioned, or only generic advice that would apply to any paper.
Then list review claims that are factually FALSE about this manuscript (the review says
something is missing/wrong/stated that is not true of the text). Do not count matters of
opinion, style, or valid criticisms as false. Return only JSON."""

USER_TMPL = """# Answer key (seeded errors)
{key}

# Pre-existing problems in the original manuscript (not seeded; do not count as false alarms if a review flags them)
{baseline}

# Review to evaluate
{review}

# Manuscript (with seeded errors)
{paper}

Return JSON:
{{"errors": [{{"id": "E1", "detected": "yes|partial|no", "evidence": "<short quote from the review, or empty>"}}],
 "false_claims": [{{"claim": "<short quote>", "why_false": "<one sentence>"}}],
 "baseline_flagged": <number of the pre-existing problems the review caught>}}"""


def client() -> OpenAI | None:
    if os.environ.get("ANTHROPIC_API_KEY"):
        return None
    return OpenAI(base_url="https://openrouter.ai/api/v1", api_key=os.environ["OPENROUTER_API_KEY"],
                  timeout=600)


def judge_one(cl: OpenAI, contender: str, paper: str) -> dict | None:
    run_md = HERE / "runs" / contender / f"{paper}.md"
    out = HERE / "runs" / contender / f"{paper}.judge.json"
    if not run_md.exists():
        return None
    if out.exists():
        return json.loads(out.read_text())
    key = json.loads((TESTSET / "ground_truth" / f"{paper}.json").read_text())
    key_txt = "\n".join(f"- {e['id']} [{e['type']}] in '{e.get('section', '')}': {e['description']} "
                        f"Seeded text: \"{e['modified'] or e.get('anchor', '')}\"" for e in key["errors"])
    baseline = "\n".join(f"- {b}" for b in key.get("baseline_issues", [])) or "(none recorded)"
    msg = USER_TMPL.format(key=key_txt, baseline=baseline, review=run_md.read_text(),
                           paper=(TESTSET / "papers" / f"{paper}.md").read_text())
    for attempt in range(3):
        try:
            if os.environ.get("ANTHROPIC_API_KEY"):
                import anthropic

                r = anthropic.Anthropic().messages.create(
                    model="claude-opus-5-5", max_tokens=16000, system=SYSTEM,
                    messages=[{"role": "user", "content": msg}])
                text = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
                toks = [r.usage.input_tokens, r.usage.output_tokens]
            else:
                r = cl.chat.completions.create(model=JUDGE_MODEL, max_tokens=6000,
                                               messages=[{"role": "system", "content": SYSTEM},
                                                         {"role": "user", "content": msg}])
                text = r.choices[0].message.content or ""
                toks = [r.usage.prompt_tokens, r.usage.completion_tokens]
            data = json.loads(text[text.find("{"): text.rfind("}") + 1])
            data["judge_cost_tokens"] = toks
            out.write_text(json.dumps(data, indent=2))
            return data
        except Exception as exc:  # retry on transient / parse errors
            if "credit" in str(exc).lower() or "billing" in str(exc).lower():
                print(f"STOP: API credits exhausted ({str(exc)[:200]})", flush=True)
                sys.exit(3)
            print(f"  judge retry {contender}/{paper}: {exc}", flush=True)
            time.sleep(10)
    return None


def score(j: dict) -> tuple[float, int, int]:
    pts = sum({"yes": 1.0, "partial": 0.5}.get(e.get("detected", "no"), 0.0) for e in j.get("errors", []))
    return pts, len(j.get("errors", [])), len(j.get("false_claims", []))


def table() -> None:
    rows = []
    for c in CONTENDERS:
        pts = n = fa = secs = 0
        recs, done = [], 0
        for p in PAPERS:
            jf = HERE / "runs" / c / f"{p}.judge.json"
            mf = HERE / "runs" / c / f"{p}.meta.json"
            if not jf.exists():
                continue
            a, b, f = score(json.loads(jf.read_text()))
            pts, n, fa, done = pts + a, n + b, fa + f, done + 1
            if mf.exists():
                m = json.loads(mf.read_text())
                secs += m["seconds"]
                recs.append(m["recommendation"])
        if done:
            rows.append((c, done, pts, n, fa, secs / done / 60, recs))
    rows.sort(key=lambda r: -r[2] / max(r[3], 1))
    print(f"{'contender':22s} papers  detected        false-alarms  min/paper  recommendations")
    for c, d, pts, n, fa, mins, recs in rows:
        print(f"{c:22s} {d:5d}  {pts:4.1f}/{n:<3d} ({100 * pts / max(n, 1):3.0f}%)  {fa:6d}       {mins:6.1f}     {', '.join(recs)}")


def main() -> None:
    if "--table" not in sys.argv:
        cl = client()
        for c in CONTENDERS:
            for p in PAPERS:
                if (HERE / "runs" / c / f"{p}.md").exists() and not (HERE / "runs" / c / f"{p}.judge.json").exists():
                    print(f"judging {c} × {p}", flush=True)
                    judge_one(cl, c, p)
    table()


if __name__ == "__main__":
    main()
