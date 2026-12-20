"""Parse chapter scripts without normalizing the dialogue itself."""

from dataclasses import dataclass
import json
from pathlib import Path
import re
from zipfile import ZipFile
import xml.etree.ElementTree as ET

DEFAULT_MARKERS = Path(__file__).resolve().parents[1] / "config/markers.json"
CATEGORIES = {
    "dialogue",
    "thought",
    "shout",
    "narration",
    "small",
    "outside",
    "continuation",
    "title",
    "effect",
    "stress",
}
HEADER = re.compile(r"(?:page\s+|={2,}\s*p(?:age)?\s*)(\d+)\s*(?:dn)?\s*:?=*$", re.I)


def read_script(path):
    if path.suffix.lower() != ".docx":
        return path.read_text(encoding="utf-8-sig")
    with ZipFile(path) as doc:
        try:
            info = doc.getinfo("word/document.xml")
        except KeyError as e:
            raise ValueError("missing Word document part") from e
        if info.file_size > 16 * 1024**2:
            raise ValueError("DOCX text exceeds limit")
        xml = doc.read(info)
        if b"<!DOCTYPE" in xml:
            raise ValueError("DOCTYPE forbidden in DOCX")
        root = ET.fromstring(xml)
    paragraphs = []
    for p in root.findall(".//{*}p"):
        parts = []
        for t in p.iter():
            tag = t.tag.split("}")[-1]
            if tag == "t":
                parts.append(t.text or "")
            if tag in ("br", "cr"):
                parts.append("\n")
            if tag == "tab":
                parts.append("\t")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs)


@dataclass(frozen=True)
class Entry:
    index: int
    text: str
    kind: str
    prefix: str
    previous: int | None
    line: int


def parse(source: str, mapping=DEFAULT_MARKERS) -> dict[int, list[Entry]]:
    markers = json.loads(Path(mapping).read_text(encoding="utf-8-sig"))
    if not isinstance(markers, dict) or not markers:
        raise ValueError("expected a marker dictionary")
    for name, spec in markers.items():
        if (
            not name
            or not isinstance(spec, list)
            or len(spec) != 2
            or not isinstance(spec[0], str)
            or spec[0] not in CATEGORIES
            or (
                spec[0] != "continuation"
                and (not isinstance(spec[1], str) or not spec[1].strip())
            )
        ):
            raise ValueError(f"invalid marker specification for {name!r}")
    keys = sorted(markers, key=len, reverse=True)
    pages = {}
    page = 1
    pending = None
    parts = []

    def flush():
        if pending is None:
            return
        start, kind, prefix = pending
        body = "\n".join(parts).strip()
        if not body:
            raise ValueError(f"line {start}: empty translation")
        entries = pages.setdefault(page, [])
        prev = None
        if kind == "continuation":
            if not entries:
                raise ValueError(f"line {start}: no preceding entry on page {page}")
            prev = entries[-1].index
            kind, prefix = entries[-1].kind, entries[-1].prefix
        entries.append(Entry(len(entries) + 1, body, kind, prefix, prev, start))

    for line_no, raw in enumerate(source.lstrip("\ufeff").splitlines(), 1):
        line = raw.strip()
        if line.startswith("##") or line.lower() == "[title]":
            continue
        header = HEADER.fullmatch(line)
        marker = next((m for m in keys if line.startswith(m)), None)
        if not line or header or marker:
            flush()
            pending, parts = None, []
            if header:
                number = int(header[1])
                if number < 1 or number <= max(pages, default=0):
                    raise ValueError(
                        f"line {line_no}: repeated or out-of-order page {number}"
                    )
                page = number
                pages[page] = []
            elif marker:
                pending = (line_no, *markers[marker])
                parts.append(line[len(marker) :].lstrip())
        elif pending is None or re.match(
            r"^(?:[A-Z]{1,6}|[()\[\]/\"]+):|(?i:page)\s+\d", line
        ):
            raise ValueError(f"line {line_no}: unknown marker or malformed page header")
        else:
            parts.append(line)
    flush()
    if not any(pages.values()):
        raise ValueError("no translation entries")
    return pages
