"""Local, non-editing Korean detection assistance. No pixels are exported as edits."""

import csv
from io import StringIO
import json
import math
import os
from pathlib import Path
import re
import subprocess
import cv2 as cv
import numpy as np

from .regions import Region, overlap, area

DEFAULT_DETECTION = Path(__file__).resolve().parents[1] / "config/detection.json"
HANGUL = re.compile("[가-힣ㄱ-ㅎㅏ-ㅣ]")
cv.setNumThreads(1)


def settings(path=DEFAULT_DETECTION):
    defaults = json.loads(DEFAULT_DETECTION.read_text())
    custom = json.loads(Path(path).read_text())
    if not isinstance(custom, dict) or custom.keys() - defaults.keys():
        raise ValueError("unknown detector configuration")
    cfg = defaults | custom
    for key, value in cfg.items():
        if type(value) not in (float, int) or not math.isfinite(value) or value <= 0:
            raise ValueError(f"invalid {key}")
        if type(defaults[key]) is int and type(value) is not int:
            raise ValueError(f"{key} must be an integer")
    if cfg["overlap"] >= cfg["tile_height"] or cfg["edge_low"] >= cfg["edge_high"]:
        raise ValueError("invalid tile overlap or edge thresholds")
    if any(
        cfg[k] > 1
        for k in [
            "min_confidence",
            "row_overlap",
            "neck_ratio",
            "min_core_ratio",
            "min_solidity",
        ]
    ):
        raise ValueError("ratios cannot exceed one")
    return cfg


def ocr(image, mode, cfg):
    scale = cfg["ocr_scale"]
    resized = cv.resize(image, None, fx=scale, fy=scale, interpolation=cv.INTER_CUBIC)
    result = subprocess.run(
        [
            "tesseract",
            "stdin",
            "stdout",
            "-l",
            "kor",
            "--psm",
            str(mode),
            "-c",
            "tessedit_create_tsv=1",
        ],
        input=cv.imencode(".png", resized)[1].tobytes(),
        capture_output=True,
        timeout=cfg["ocr_timeout"],
        env={**os.environ, "OMP_THREAD_LIMIT": "1"},
    )
    if result.returncode:
        raise RuntimeError("Korean OCR failed. Check tesseract --list-langs for kor")
    lines = {}
    for word in csv.DictReader(
        StringIO(result.stdout.decode()), delimiter="\t", quoting=csv.QUOTE_NONE
    ):
        if word["level"] != "5" or not word["text"]:
            continue
        x, y, w, h = (int(word[k]) for k in ("left", "top", "width", "height"))
        box = (
            int(x / scale),
            int(y / scale),
            min(image.shape[1], math.ceil((x + w) / scale)),
            min(image.shape[0], math.ceil((y + h) / scale)),
        )
        key = tuple(word[k] for k in ("block_num", "par_num", "line_num"))
        lines.setdefault(key, []).append((box, word["text"], float(word["conf"]) / 100))
    for words in lines.values():
        chars = "".join(w[1] for w in words)
        if not HANGUL.search(chars):
            continue
        yield (
            union([w[0] for w in words]),
            chars,
            round(sum(w[2] for w in words) / len(words), 3),
        )


def union(boxes):
    return tuple(op(values) for op, values in zip((min, min, max, max), zip(*boxes)))


def offset(b, x, y):
    return b[0] + x, b[1] + y, b[2] + x, b[3] + y


def bodies(mask, cfg):
    # A narrow neck can separate two distinct interior distance peaks.
    dist = cv.distanceTransform(mask, cv.DIST_L2, 5)
    core = np.uint8(dist > dist.max() * cfg["neck_ratio"])
    count, labels, stats, centers = cv.connectedComponentsWithStats(core)
    if count < 3:
        return [mask]
    keep = [
        i
        for i in range(1, count)
        if stats[i, -1] >= stats[1:, -1].max() * cfg["min_core_ratio"]
    ]
    if len(keep) not in (2, 3):
        return [mask]
    # Assign pixels to nearest interior core, preserving non-rectangular contours.
    _, nearest = cv.distanceTransformWithLabels(
        np.uint8(~np.isin(labels, keep)), cv.DIST_L2, 5, labelType=cv.DIST_LABEL_CCOMP
    )
    return [np.where(nearest == i, mask, 0).astype("uint8") for i in np.unique(nearest)]


def enclosed(gray, cfg):
    edges = cv.Canny(
        cv.GaussianBlur(gray, (3, 3), 0), cfg["edge_low"], cfg["edge_high"]
    )
    edges = cv.morphologyEx(edges, cv.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv.findContours(edges, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)
    seen = []
    for c in sorted(contours, key=cv.contourArea):
        x, y, w, h = cv.boundingRect(c)
        if (
            min(w, h) < gray.shape[1] * cfg["min_body_fraction"]
            or max(w, h) > min(w, h) * cfg["max_body_aspect"]
        ):
            continue
        a = cv.contourArea(c)
        if a < cfg["min_solidity"] * cv.contourArea(cv.convexHull(c)):
            continue
        box = x, y, x + w, y + h
        if any(overlap(prev, box) / max(area(prev), area(box)) > 0.85 for prev in seen):
            continue
        seen.append(box)
        if len(seen) > cfg["max_candidates"]:
            raise ValueError("too many candidate contours in tile")
        mask = np.zeros((h, w), np.uint8)
        cv.drawContours(mask, [c - (x, y)], -1, 255, -1)
        yield x, y, mask


def detect(image, cfg):
    if cfg.get("balloons_only", 0):
        from .balloons import detect_balloons

        return detect_balloons(image, cfg)
    width, height = image.size
    regions = []
    possible_outside = []
    group = 0
    for top in range(0, height, cfg["tile_height"] - cfg["overlap"]):
        bottom = min(top + cfg["tile_height"], height)
        gray = np.array(image.crop((0, top, width, bottom)).convert("L"))
        for x, y, mask in enclosed(gray, cfg):
            h, w = mask.shape
            if any(
                overlap((x, y + top, x + w, y + h + top), r.body) / area(r.body) > 0.9
                for r in regions
            ):
                continue
            parts = bodies(mask, cfg)
            group += 1
            for part in parts:
                inner = cv.erode(
                    part,
                    np.ones((7, 7), np.uint8),
                    borderType=cv.BORDER_CONSTANT,
                    borderValue=0,
                )
                patch = gray[y : y + h, x : x + w].copy()
                values = patch[inner > 0]
                if not values.size or np.ptp(values) < cfg["edge_low"]:
                    continue
                patch[inner == 0] = np.median(values)
                words = list(ocr(patch, 6, cfg))
                if not words:
                    continue
                text = offset(union([a[0] for a in words]), x, y + top)
                contour = max(
                    cv.findContours(part, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0],
                    key=cv.contourArea,
                )
                bx, by, bw, bh = cv.boundingRect(contour)
                body = offset((bx, by, bx + bw, by + bh), x, y + top)
                poly = cv.approxPolyDP(contour, 1.5, True)
                outline = [(int(px) + x, int(py) + y + top) for px, py in poly[:, 0, :]]
                category = (
                    "rectangle"
                    if cv.contourArea(contour) > 0.91 * bw * bh
                    else "bubble"
                )
                if len(words) == 1 and len(HANGUL.findall(words[0][1])) < 2:
                    category = "unknown"
                regions.append(
                    Region(
                        text,
                        body,
                        outline,
                        min(a[2] for a in words),
                        category,
                        group if len(parts) > 1 else None,
                        " ".join(a[1] for a in words),
                    )
                )
        high_contrast = cv.adaptiveThreshold(
            gray, 255, cv.ADAPTIVE_THRESH_GAUSSIAN_C, cv.THRESH_BINARY, 41, 11
        )
        for view in (gray, high_contrast):
            for b, chars, conf in ocr(view, 11, cfg):
                possible_outside.append((offset(b, 0, top), chars, conf))
        if bottom == height:
            break
    for b, chars, conf in possible_outside:
        if any(overlap(r.body, b) > 0.5 * area(b) for r in regions):
            continue
        # OCR can split a single Hangul line at the character baseline.
        for i, existing in enumerate(regions):
            if existing.category != "outside":
                continue
            a = existing.body
            common = min(a[2], b[2]) - max(a[0], b[0])
            gap = max(b[1] - a[3], a[1] - b[3])
            if common > 0.65 * min(a[2] - a[0], b[2] - b[0]) and gap <= 0.2 * min(
                a[3] - a[1], b[3] - b[1]
            ):
                box = union([a, b])
                regions[i] = Region(
                    box,
                    box,
                    [],
                    min(existing.confidence, conf),
                    "outside",
                    None,
                    existing.evidence + " " + chars,
                )
                break
        else:
            regions.append(Region(b, b, [], conf, "outside", None, chars))
    return regions
