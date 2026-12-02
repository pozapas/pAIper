"""Local, layout-aware document parsers (Apple-silicon friendly).

  * ``granite``  — Docling + Granite-Docling (258M VLM, MLX on Apple silicon).
                   Equations as LaTeX, tables as Markdown. MIT / Apache-2.0.
  * ``chandra``  — Chandra OCR 2 (MLX build via mlx-vlm), page by page. Most
                   accurate on equations and complex tables in our tests.
                   Modified OpenRAIL-M license (free for research, personal use
                   and organisations under $2M revenue).
  * ``docx``     — Docling's Word backend: keeps tables and equations, which a
                   plain python-docx text dump drops.

Every function returns (title, markdown). They raise ``ParserUnavailable`` when
the optional dependency is missing so callers can fall back. No Streamlit here.
"""

from __future__ import annotations

import importlib.util
import re
import sys
import threading
from pathlib import Path
from typing import Callable

PageCB = Callable[[int, int], None]  # (pages_done, pages_total)

CHANDRA_REPO = "jwindle47/chandra-ocr-2-8bit-mlx"
CHANDRA_PROMPT = (
    "Convert this page to markdown. Use LaTeX for math and markdown or HTML tables for tables."
)

_LOCK = threading.Lock()          # one heavy model run at a time
_CACHE: dict[str, object] = {}    # loaded converters / models


class ParserUnavailable(RuntimeError):
    pass


def _has(mod: str) -> bool:
    return importlib.util.find_spec(mod) is not None


def is_apple_silicon() -> bool:
    import platform

    return sys.platform == "darwin" and platform.machine() == "arm64"


def available() -> dict[str, bool]:
    docling = _has("docling")
    mlx = is_apple_silicon() and _has("mlx_vlm")
    return {"granite": docling and mlx, "chandra": mlx and _has("pymupdf"), "docx": docling}


# ─────────────────────────────────────────────────────────────────────────────
# helpers
# ─────────────────────────────────────────────────────────────────────────────


def _title_from_markdown(md: str, fallback: str) -> str:
    for line in md.splitlines():
        s = line.strip()
        m = re.match(r"^#{1,2}\s+(.+)$", s)
        if m and len(m.group(1)) > 8:
            return m.group(1).strip()[:200]
    for line in md.splitlines():
        s = line.strip().strip("#*_ ")
        if len(s) > 15 and not s.startswith(("|", "$", "<", "!")):
            return s[:200]
    return fallback


def _clean_docling_md(md: str) -> str:
    md = md.replace("<!-- image -->", "")
    md = re.sub(r"\$\$\\_\{[^$]{0,4}\}\$\$", "", md)       # stray one-glyph formulas
    md = re.sub(r"\n{3,}", "\n\n", md)
    return md.strip()


# ─────────────────────────────────────────────────────────────────────────────
# Granite-Docling (Docling VLM pipeline, MLX)
# ─────────────────────────────────────────────────────────────────────────────


def _granite_converter():
    if "granite" in _CACHE:
        return _CACHE["granite"]
    if not available()["granite"]:
        raise ParserUnavailable("Granite-Docling needs Docling + mlx-vlm on an Apple-silicon Mac.")
    from docling.datamodel import vlm_model_specs
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import VlmPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption
    from docling.pipeline.vlm_pipeline import VlmPipeline

    opts = VlmPipelineOptions(vlm_options=vlm_model_specs.GRANITEDOCLING_MLX)
    conv = DocumentConverter(format_options={
        InputFormat.PDF: PdfFormatOption(pipeline_cls=VlmPipeline, pipeline_options=opts)})
    _CACHE["granite"] = conv
    return conv


def parse_pdf_granite(path: Path, on_page: PageCB | None = None) -> tuple[str, str]:
    with _LOCK:
        conv = _granite_converter()
        result = conv.convert(str(path))
    doc = result.document
    md = _clean_docling_md(doc.export_to_markdown())
    if on_page:
        n = len(getattr(doc, "pages", {}) or {})
        on_page(n, n)
    title = getattr(doc, "name", "") or ""
    return _title_from_markdown(md, title or path.stem), md


# ─────────────────────────────────────────────────────────────────────────────
# Chandra OCR 2 (mlx-vlm, page images)
# ─────────────────────────────────────────────────────────────────────────────


def _chandra_model():
    if "chandra" in _CACHE:
        return _CACHE["chandra"]
    if not available()["chandra"]:
        raise ParserUnavailable("Chandra OCR 2 needs mlx-vlm on an Apple-silicon Mac.")
    from mlx_vlm import load
    from mlx_vlm.utils import load_config

    model, processor = load(CHANDRA_REPO)
    _CACHE["chandra"] = (model, processor, load_config(CHANDRA_REPO))
    return _CACHE["chandra"]


def chandra_html_to_markdown(html: str) -> str:
    """Chandra emits layout <div>s with HTML text; turn it into Markdown + LaTeX.

    Tables stay as HTML (models read them well and merged cells survive).
    """
    from bs4 import BeautifulSoup, NavigableString

    if "<" not in html:
        return html.strip()
    soup = BeautifulSoup(html, "html.parser")
    for m in soup.find_all("math"):
        tex = m.get_text().strip()
        block = m.get("display") == "block"
        m.replace_with(NavigableString(f"\n\n$$\n{tex}\n$$\n\n" if block else f"${tex}$"))
    for br in soup.find_all("br"):
        if br.find_parent("table") is None:
            br.replace_with(NavigableString("\n"))
    for tag in soup.find_all(["b", "strong"]):
        if tag.find_parent("table") is None:
            tag.replace_with(NavigableString(f"**{tag.get_text()}**"))
    for tag in soup.find_all(["i", "em"]):
        if tag.find_parent("table") is None:
            tag.replace_with(NavigableString(f"*{tag.get_text()}*"))

    def _inline(node) -> str:
        # Keep inline math and text on one line; <p>/<br> boundaries become newlines.
        paras = node.find_all("p") or [node]
        parts = [re.sub(r"[ \t]*\n[ \t]*(?!\n)", " ", p.get_text("")).strip() for p in paras]
        return "\n\n".join(x for x in parts if x)

    out: list[str] = []
    blocks = soup.find_all("div", attrs={"data-label": True}) or [soup]
    for div in blocks:
        label = (div.get("data-label") or "").lower()
        if label in {"page-header", "page-footer", "line-number", "watermark"}:
            continue
        table = div.find("table")
        if table is not None:
            for attr_tag in table.find_all(True):
                attr_tag.attrs = {k: v for k, v in attr_tag.attrs.items() if k in ("colspan", "rowspan")}
            out.append(re.sub(r">\s+<", "><", str(table)).replace(' border="1"', ""))
            continue
        h = div.find(re.compile(r"^h[1-6]$"))
        if h is not None or label in {"section-header", "title"}:
            level = int(h.name[1]) if h is not None else (1 if label == "title" else 2)
            text = re.sub(r"\s+", " ", (h or div).get_text(" ", strip=True)).replace("*", "")
            if label == "title" or (not out and level <= 2):
                text = re.sub(r"^\d{1,3}\s+(?=[A-Za-z])", "", text)  # drop manuscript line number
            out.append("#" * level + " " + text)
            continue
        items = div.find_all("li")
        if items:
            out.append("\n".join(f"- {li.get_text('', strip=True)}" for li in items))
            continue
        text = re.sub(r"[ \t]+", " ", _inline(div))
        if text:
            out.append(text)
    md = "\n\n".join(out)
    return re.sub(r"\n{3,}", "\n\n", md).strip()


def parse_pdf_chandra(path: Path, on_page: PageCB | None = None, dpi: int = 144) -> tuple[str, str]:
    import tempfile

    import pymupdf
    from mlx_vlm import generate
    from mlx_vlm.prompt_utils import apply_chat_template

    with _LOCK:
        model, processor, config = _chandra_model()
        doc = pymupdf.open(str(path))
        pages: list[str] = []
        with tempfile.TemporaryDirectory() as td:
            prompt = apply_chat_template(processor, config, CHANDRA_PROMPT, num_images=1)
            for i, page in enumerate(doc):
                img = Path(td) / f"p{i}.png"
                page.get_pixmap(dpi=dpi).save(img)
                r = generate(model, processor, prompt, [str(img)], max_tokens=6000,
                             temperature=0.0, verbose=False)
                pages.append(chandra_html_to_markdown(getattr(r, "text", str(r))))
                if on_page:
                    on_page(i + 1, len(doc))
    md = "\n\n".join(p for p in pages if p)
    return _title_from_markdown(md, path.stem), md


# ─────────────────────────────────────────────────────────────────────────────
# Word (.docx) via Docling
# ─────────────────────────────────────────────────────────────────────────────


def parse_docx(path: Path) -> tuple[str, str]:
    if not available()["docx"]:
        raise ParserUnavailable("Docling is not installed.")
    if "docx" not in _CACHE:
        from docling.document_converter import DocumentConverter

        _CACHE["docx"] = DocumentConverter()
    result = _CACHE["docx"].convert(str(path))
    md = _clean_docling_md(result.document.export_to_markdown())
    return _title_from_markdown(md, path.stem), md
