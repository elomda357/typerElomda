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
    category: Literal[
        "bubble", "rectangle", "outside", "sfx", "unknown", "title", "display", "small"
    ]
    group: int | None = None
    evidence: str = ""
    anchor: tuple[float, float] | None = None
    spans: list[Box] | None = None
    textured: bool = False
    bands: bool = False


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
    skip = {"small", "outside", "effect"}
    if any(r.category == "small" for r in regions):
        skip.remove("small")
    if not any(r.category == "title" for r in regions):
        skip.add("title")
    if cfg.get("proof"):
        enclosed = []
        for entry in entries:
            if entry.kind in skip:
                review.append(f"entry {entry.index}: preserve {entry.kind} for review")
            else:
                enclosed.append(entry)
        entries = enclosed
    if (
        cfg.get("proof")
        and not issues
        and len(entries) == len(candidates) + 1
        and any(r.group for _, r in candidates)
    ):
        # Keep only assignments invariant across every single omission consistent
        # with the connected pairs. Never detach a continuation from its parent.
        alternatives = []
        for j, entry in enumerate(entries):
            if entry.previous is not None or (
                j + 1 < len(entries) and entries[j + 1].previous == entry.index
            ):
                continue
            _, alternative, _ = match(
                entries[:j] + entries[j + 1 :], regions, dict(cfg, proof=False)
            )
            if alternative:
                alternatives.append(alternative)
        if alternatives:
            pairs = [
                p
                for column in zip(*alternatives)
                if all(p == column[0] for p in column)
                for p in column[:1]
            ]
            assigned = {p["entry"] for p in pairs}
            review.extend(
                f"entry {e.index}: ambiguous or missing body"
                for e in entries
                if e.index not in assigned
            )
            return regions, pairs, review
    if len(candidates) != len(entries):
        issues.append(
            f"{len(entries)} translations vs {len(candidates)} enclosed text regions"
        )
    pairs = []
    if len(entries) == len(candidates):
        for j, (e, (i, r)) in enumerate(zip(entries, candidates)):
            if (
                e.kind in skip
                or (e.kind == "title") != (r.category == "title")
                or (e.kind == "narration") != (r.category == "rectangle")
            ):
                issues.append(f"entry {e.index}: incompatible category for region {i}")
            if (r.category == "small") != (e.kind == "small"):
                issues.append(f"entry {e.index}: expected a small note")
            if r.category == "display":
                if not cfg.get("proof") or e.kind != "shout" or e.previous:
                    issues.append(
                        f"entry {e.index}: incompatible with display lettering"
                    )
                review.append(
                    f"entry {e.index}: display lettering across artwork preserved"
                )
                continue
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
