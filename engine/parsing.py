"""Document parsing + lightweight section segmentation.

Wraps `reviewer.parsers.parse_document` (reused as-is) and adds heuristic
segmentation into labeled sections, plus isolation of the reference list and tables.
No Streamlit. No LLM calls.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import engine  # noqa: F401 — sys.path bootstrap
from reviewer.parsers import parse_document  # type: ignore
from reviewer.utils import count_tokens, split_into_paragraphs  # type: ignore


# Canonical section buckets we try to map headings into.
CANONICAL = [
    "abstract", "introduction", "related_work", "background", "methods",
    "experiments", "results", "discussion", "conclusion", "references", "appendix",
]

_HEADING_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("abstract", re.compile(r"\babstracts?\b", re.I)),
    ("introduction", re.compile(r"\bintroduction\b", re.I)),
    ("related_work", re.compile(r"(related work|literature review|prior work|related studies|background and related)", re.I)),
    ("background", re.compile(r"\b(background|preliminaries|notations?)\b", re.I)),
    ("methods", re.compile(r"(methodolog|\bmethods?\b|\bapproach\b|\bmodel(s|ing|ling)?\b|\bframework\b|proposed|materials and methods|study design|data and methods)", re.I)),
    ("experiments", re.compile(r"(experiment|experimental setup|evaluation setup|study area|case study|data collection|datasets?)", re.I)),
    ("results", re.compile(r"(\bresults?\b|\bfindings?\b|\banalysis\b|empirical results)", re.I)),
    ("discussion", re.compile(r"(discussion|implications)", re.I)),
    ("conclusion", re.compile(r"(conclusion|concluding remarks|future work)", re.I)),
    ("references", re.compile(r"(references|bibliography|works cited|literature cited)", re.I)),
    ("appendix", re.compile(r"(appendix|supplementary|supplemental)", re.I)),
]

_MD_HEADING = re.compile(r"^\s{0,3}(#{1,4})\s+(.+?)\s*#*\s*$")
# numbered headings like "3. Methods" / "III. Methods" / "3 Methods"
_NUM_HEADING = re.compile(r"^\s*((?:\d{1,2}(?:\.\d{1,2})*)|(?:[IVXivx]{1,5}))[\.\)]?\s+([A-Z][A-Za-z].{0,60})$")


@dataclass
class Section:
    label: str            # canonical bucket or "other"
    heading: str          # original heading text
    text: str = ""

    @property
    def tokens(self) -> int:
        return count_tokens(self.text)


@dataclass
class ParsedPaper:
    title: str
    full_text: str
    was_ocr: bool
    parse_engine: str
    sections: list[Section] = field(default_factory=list)
    paragraphs: list[str] = field(default_factory=list)
    references_block: str = ""
    tables: list[str] = field(default_factory=list)

    @property
    def tokens(self) -> int:
        return count_tokens(self.full_text)

    def section_text(self, *labels: str) -> str:
        """Concatenated text for the given canonical labels (in document order)."""
        wanted = set(labels)
        parts = [s.text for s in self.sections if s.label in wanted]
        return "\n\n".join(p for p in parts if p.strip())

    def has(self, label: str) -> bool:
        return any(s.label == label and s.text.strip() for s in self.sections)


def _classify_heading(heading: str) -> str:
    h = heading.strip()
    for label, pat in _HEADING_PATTERNS:
        if pat.search(h):
            return label
    return "other"


def _iter_heading_lines(text: str):
    """Yield (line_index, heading_text) for markdown or numbered headings."""
    lines = text.split("\n")
    for i, line in enumerate(lines):
        m = _MD_HEADING.match(line)
        if m:
            yield i, m.group(2).strip()
            continue
        # numbered heading: short line, title-cased, not ending with a period sentence
        if len(line) < 70:
            m2 = _NUM_HEADING.match(line)
            if m2 and len(m2.group(2).split()) <= 8:
                yield i, m2.group(2).strip()


_BACKMATTER = re.compile(
    r"(acknowledg|credit|author(ship)? contribution|declaration|conflict(s)? of interest|competing interest|"
    r"funding|data availability|ethics|supplementary data)", re.I)
_NUM_PREFIX = re.compile(r"^\s*(?:(\d{1,2}(?:\.\d{1,2})*)\.?|([IVXivx]{1,5})\.|([A-H])\.)\s+\S")


def _heading_level(line: str, htext: str) -> int:
    """Nesting depth: from numbering (5 → 1, 5.1 → 2, A. → 2) or else markdown #-count."""
    m = _NUM_PREFIX.match(re.sub(r"^\s{0,3}#{1,6}\s+", "", line).strip("*_ "))
    if m:
        if m.group(1):
            return m.group(1).count(".") + 1
        return 1 if m.group(2) else 2
    md = _MD_HEADING.match(line)
    return len(md.group(1)) if md else 3


def segment_sections(text: str) -> list[Section]:
    """Split a document into labeled sections by headings.

    Subsections inherit their parent's label ("5.1 Chi-square tests" under "5 Results" is
    results), so passes that ask for results/methods see the whole section, not just the
    top-level heading's first paragraph.
    """
    lines = text.split("\n")
    heading_idx = list(_iter_heading_lines(text))
    if not heading_idx:
        return [Section(label="other", heading="(document)", text=text.strip())]

    sections: list[Section] = []
    # preamble before the first heading
    first = heading_idx[0][0]
    pre = "\n".join(lines[:first]).strip()
    if pre:
        sections.append(Section(label="abstract" if len(pre) < 4000 else "other",
                                heading="(front matter)", text=pre))

    stack: list[tuple[int, str]] = []  # (level, label) of enclosing sections
    for k, (li, htext) in enumerate(heading_idx):
        end = heading_idx[k + 1][0] if k + 1 < len(heading_idx) else len(lines)
        body = "\n".join(lines[li + 1:end]).strip()
        level = _heading_level(lines[li], htext)
        if _BACKMATTER.search(htext):
            label = "backmatter"
        elif k == 0 and li < 12 and not re.search(r"\b(abstract|introduction)\b", htext, re.I):
            label = "abstract"  # title block: title, authors, abstract
            level = 0
        else:
            label = _classify_heading(htext)
        while stack and stack[-1][0] >= level:
            stack.pop()
        if label == "other" and stack and stack[-1][1] not in ("abstract", "backmatter"):
            label = stack[-1][1]
        stack.append((level, label))
        sections.append(Section(label=label, heading=htext, text=body))
    return sections


def _extract_references(sections: list[Section]) -> str:
    refs = [s.text for s in sections if s.label == "references"]
    return "\n\n".join(refs).strip()


_TABLE_RE = re.compile(r"(?:^\|.*\|$\n?)+", re.M)


_HTML_TABLE_RE = re.compile(r"<table\b.*?</table>", re.S | re.I)


def _extract_tables(text: str) -> list[str]:
    found = [(m.start(), m.group(0).strip()) for m in _TABLE_RE.finditer(text)]
    found += [(m.start(), m.group(0).strip()) for m in _HTML_TABLE_RE.finditer(text)]
    return [t for _, t in sorted(found)][:25]


def _strip_line_marks(t: str) -> str:
    t = re.sub(r"^\s*\d{1,4}\s+", "", t or "")          # manuscript line numbers
    t = re.sub(r"<[^>]+>", "", t)
    return re.sub(r"\s+", " ", t.replace("**", "").replace("__", "").strip("#*_ \t")).strip()


def _clean_title(title: str, full_text: str) -> str:
    """Fix titles polluted by line numbers / markdown, or recover one from the first lines."""
    t = _strip_line_marks(title)
    if len(t) >= 12 and not t.lower().startswith(("abstract", "manuscript")):
        return t[:250]
    parts: list[str] = []
    for line in full_text.splitlines()[:25]:
        c = _strip_line_marks(line)
        if not c:
            if parts:
                break
            continue
        if re.match(r"(abstract|keywords|highlights)\b", c, re.I) or "@" in c:
            break
        if line.strip().startswith(("**", "#")) or re.match(r"^\s*\d{1,4}\s+\*\*", line):
            parts.append(c)          # bold / heading lines at the top form the title
        elif parts:
            break
    cand = " ".join(parts).strip()
    return (cand or t or "Untitled manuscript")[:250]


LOCAL_PDF_ENGINES = ("granite", "chandra")


def _local_parse(path: Path, ocr: str | None, on_page) -> tuple[str, str, bool, str] | None:
    """Try the local layout-aware parsers. Returns None to fall back to the default path."""
    from . import doc_parsers as DP

    suffix = path.suffix.lower()
    if suffix == ".docx":
        try:
            title, text = DP.parse_docx(path)
            return title, text, False, "docling-docx"
        except Exception:
            return None
    if suffix != ".pdf":
        return None
    avail = DP.available()
    if ocr in LOCAL_PDF_ENGINES:
        order = [ocr]
    elif ocr in (None, "auto"):
        order = ["chandra", "granite"]  # most accurate first; Granite if Chandra is unavailable
    else:
        return None  # pymupdf / mistral / ... handled by reviewer.parsers
    for eng in order:
        if not avail.get(eng):
            if ocr == eng:
                raise RuntimeError(
                    f"The {eng} PDF parser is not available here (it needs an Apple-silicon Mac "
                    "with Docling / mlx-vlm installed). Choose another PDF parsing engine.")
            continue
        try:
            fn = DP.parse_pdf_granite if eng == "granite" else DP.parse_pdf_chandra
            title, text = fn(path, on_page=on_page)
            if len(text.strip()) > 200:
                return title, text, True, eng
        except Exception:
            if ocr == eng:
                raise
    return None


def parse_paper(file_path: str | Path, ocr: str | None = None, on_page=None) -> ParsedPaper:
    """Parse a file or URL into a ParsedPaper with sections + references + tables."""
    local = None
    if not (isinstance(file_path, str) and "://" in file_path):
        local = _local_parse(Path(file_path), ocr, on_page)
    if local is not None:
        title, full_text, was_ocr, engine_used = local
    else:
        ocr_arg = None if ocr in (None, "auto", *LOCAL_PDF_ENGINES) else ocr
        if ocr in (None, "auto") and not os.environ.get("MISTRAL_API_KEY"):
            ocr_arg = "pymupdf"
        title, full_text, was_ocr = parse_document(file_path, ocr=ocr_arg)
        engine_used = getattr(parse_document, "_last_ocr_engine", "")

    title = _clean_title(title, full_text)
    sections = segment_sections(full_text)
    paragraphs = split_into_paragraphs(full_text)
    return ParsedPaper(
        title=title,
        full_text=full_text,
        was_ocr=was_ocr,
        parse_engine=engine_used or ("direct" if not was_ocr else "ocr"),
        sections=sections,
        paragraphs=paragraphs,
        references_block=_extract_references(sections),
        tables=_extract_tables(full_text),
    )
