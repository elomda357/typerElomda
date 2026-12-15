"""All boxes are half-open x0,y0,x1,y1 in original page pixels."""

from dataclasses import dataclass
from typing import Literal
from .script import Entry

Box = tuple[int, int, int, int]


@dataclass(frozen=True)
class Region:
    text: Box
    body: Box
    outline: list[tuple[int, int]]
    confidence: float
    category: Literal["bubble", "rectangle", "outside", "sfx", "unknown"]
    group: int | None = None
    evidence: str = ""


def overlap(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(
        0, min(a[3], b[3]) - max(a[1], b[1])
    )


def area(a):
    return (a[2] - a[0]) * (a[3] - a[1])


def ordered(regions, row_overlap):
    # Anchor each row to its first body to avoid chaining a tall column across rows.
    rest = sorted(regions, key=lambda r: (r.body[1], r.body[0]))
    result = []
    while rest:
        a = rest[0].body
        row, later = [], []
        for r in rest:
            b = r.body
            common = min(a[3], b[3]) - b[1]
            same = common >= row_overlap * min(a[3] - a[1], b[3] - b[1])
            (row if same else later).append(r)
        result.extend(sorted(row, key=lambda r: r.body[0]))
        rest = later
    return result


def match(entries: list[Entry], regions: list[Region], cfg: dict):
    """Propose a complete page only when the order-preserving assignment is unambiguous."""
    if not cfg.get("balloons_only"):
        regions = ordered(regions, cfg["row_overlap"])
    issues = []
    candidates = []
    review = []
    for i, r in enumerate(regions, 1):
        if r.category == "sfx":
            continue
        if r.category in {"outside", "unknown"}:
            target = review if r.category == "outside" else issues
            target.append(f"region {i}: unclassified Korean text, preserve for review")
            continue
        candidates.append((i, r))
        if r.confidence < cfg["min_confidence"]:
            issues.append(f"region {i}: low detection confidence")
        if any(
            overlap(other.text, r.text) or other.body == r.body
            for _, other in candidates[:-1]
        ):
            issues.append(f"region {i}: overlapping text or repeated body")
    if len(candidates) != len(entries):
        issues.append(
            f"{len(entries)} translations vs {len(candidates)} enclosed text regions"
        )
    pairs = []
    if len(entries) == len(candidates):
        for j, (e, (i, r)) in enumerate(zip(entries, candidates)):
            if e.kind in {"small", "outside", "effect", "title"} or (
                e.kind == "narration"
            ) != (r.category == "rectangle"):
                issues.append(f"entry {e.index}: incompatible category for region {i}")
            linked = (
                j > 0 and r.group is not None and candidates[j - 1][1].group == r.group
            )
            if linked != (e.previous is not None):
                issues.append(f"entry {e.index}: connected dialogue needs review")
            pairs.append(
                {
                    "entry": e.index,
                    "region": i,
                    "prefix": e.prefix,
                    "previous": e.previous,
                }
            )
    return regions, ([] if issues else pairs), issues + review
