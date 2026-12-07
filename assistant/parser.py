"""Parse the Markdown HR handbook into structured numbered sections and tables."""
from __future__ import annotations

from dataclasses import dataclass, field
import re


_CHAPTER_RE = re.compile(r"^##\s+(?:(\d+)\.\s+(.+)|Appendix\s+([A-Z]):\s*(.+))$")
_SECTION_RE = re.compile(r"^###\s+([A-Z]\.\d+|\d+\.\d+)\s+(.+)$")
_SUPERSEDED_RE = re.compile(r"\(superseded\s+by\s+(\d+\.\d+)\)", re.IGNORECASE)
_TABLE_SEP_RE = re.compile(r"^\|(?:\s*:?-+:?\s*\|)+\s*$")
_ABBR_LINE_RE = re.compile(r"^-\s+([A-Za-z0-9&/]+):\s+(.+?)(?:\s*\(\d+\.\d+\))?\.?$")


@dataclass
class MarkdownTable:
    """A Markdown table extracted from a section."""

    headers: list[str]
    rows: list[list[str]]


@dataclass
class Section:
    """One numbered section (or appendix entry) from the handbook."""

    section_id: str
    title: str
    heading: str
    chapter_num: str
    chapter_title: str
    content: str
    tables: list[MarkdownTable] = field(default_factory=list)
    is_superseded: bool = False
    is_appendix_b: bool = False
    superseded_by: str | None = None


def normalize_numbers(text: str) -> str:
    """Normalize currency symbols and Indian-grouped numbers (e.g. '₹2,00,000' -> '200000')."""
    cleaned = text.replace("₹", " ")
    return re.sub(r"(?<=\d),(?=\d)", "", cleaned)


def normalize_text(text: str) -> str:
    """Lowercase text, strip currency formatting, and collapse whitespace."""
    cleaned = normalize_numbers(text.lower())
    return " ".join(cleaned.split())


def extract_tables(text: str) -> list[MarkdownTable]:
    """Extract all Markdown pipe tables from a block of text."""
    lines = [line.strip() for line in text.splitlines()]
    tables: list[MarkdownTable] = []
    i = 0

    while i < len(lines) - 1:
        if lines[i].startswith("|") and _TABLE_SEP_RE.match(lines[i + 1]):
            headers = [cell.strip() for cell in lines[i].strip("|").split("|")]
            i += 2
            rows: list[list[str]] = []
            while i < len(lines) and lines[i].startswith("|") and "|" in lines[i][1:]:
                cells = [cell.strip() for cell in lines[i].strip("|").split("|")]
                if len(cells) == len(headers):
                    rows.append(cells)
                i += 1
            if headers and rows:
                tables.append(MarkdownTable(headers=headers, rows=rows))
        else:
            i += 1

    return tables


def parse_handbook(markdown_text: str) -> list[Section]:
    """Split handbook Markdown into numbered Section objects, preserving structure."""
    sections: list[Section] = []
    chapter_num = ""
    chapter_title = ""

    current_id: str | None = None
    current_title = ""
    current_lines: list[str] = []

    def flush_section() -> None:
        if current_id is None:
            return
        body = "\n".join(current_lines).strip()
        superseded_match = _SUPERSEDED_RE.search(current_title)
        is_superseded = chapter_num == "A" or current_id.startswith("A.")
        is_appendix_b = chapter_num == "B" or current_id.startswith("B.")
        sections.append(
            Section(
                section_id=current_id,
                title=current_title,
                heading=f"{current_id} {current_title}",
                chapter_num=chapter_num,
                chapter_title=chapter_title,
                content=body,
                tables=extract_tables(body),
                is_superseded=is_superseded,
                is_appendix_b=is_appendix_b,
                superseded_by=superseded_match.group(1) if superseded_match else None,
            )
        )

    for raw_line in markdown_text.splitlines():
        line = raw_line.rstrip()

        chapter_match = _CHAPTER_RE.match(line.strip())
        if chapter_match:
            flush_section()
            current_id = None
            current_title = ""
            current_lines = []
            if chapter_match.group(1):
                chapter_num = chapter_match.group(1)
                chapter_title = chapter_match.group(2).strip()
            else:
                chapter_num = chapter_match.group(3)
                chapter_title = f"Appendix {chapter_num}: {chapter_match.group(4).strip()}"
            continue

        section_match = _SECTION_RE.match(line.strip())
        if section_match:
            flush_section()
            current_id = section_match.group(1)
            current_title = section_match.group(2).strip()
            current_lines = []
            continue

        if current_id is not None:
            current_lines.append(line)

    flush_section()
    return sections


def parse_abbreviations(sections: list[Section]) -> dict[str, str]:
    """Read abbreviation expansions dynamically from Appendix B, if present."""
    abbreviations: dict[str, str] = {}
    for sec in sections:
        if not sec.is_appendix_b:
            continue
        for line in sec.content.splitlines():
            match = _ABBR_LINE_RE.match(line.strip())
            if not match:
                continue
            abbr = match.group(1).strip().lower()
            meaning = match.group(2).split(",")[0].strip().lower()
            abbreviations[abbr] = meaning
    return abbreviations
