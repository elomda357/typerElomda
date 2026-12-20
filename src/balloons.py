"""Geometry-only detector for enclosed light and dark balloons on webtoon strips."""

import cv2 as cv
import numpy as np
from .regions import Region


def regions_of(gray, cfg, inverted=False, rgb=None):
    height, width = gray.shape
    if inverted:
        gray = 255 - gray
    block = cfg["dark_threshold" if inverted else "paper_threshold"]
    kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (5, 5))
    white = cv.morphologyEx(np.uint8(gray > block), cv.MORPH_OPEN, kernel)
    _, labels, stats, _ = cv.connectedComponentsWithStats(white)
    for index, (x, y, w, h, area) in enumerate(stats[1:], 1):
        x, y, w, h = map(int, (x, y, w, h))
        if x == 0 or x + w == width:
            continue
        if (
            min(w, h) < cfg["min_body_fraction"] * width
            or area < width**2 * 0.023
            or area > width**2 * 0.96
        ):
            continue
        if min(w, h) < 0.33 * max(w, h) or area < 0.33 * w * h:
            continue
        local = np.uint8(labels[y : y + h, x : x + w] == index)
        contour = max(
            cv.findContours(local, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0],
            key=cv.contourArea,
        )
        body = cv.drawContours(np.zeros_like(local), [contour], 0, 1, -1)
        ink = np.uint8(
            gray[y : y + h, x : x + w]
            < cfg["dark_ink_threshold" if inverted else "ink_threshold"]
        ) & cv.erode(body, np.ones((11, 11), np.uint8), borderValue=0)
        if ink.sum() < width**2 * 0.00014:
            continue
        # Distances on a padded mask exclude edge artifacts at the crop boundary.
        distance = cv.distanceTransform(np.pad(body, 1), cv.DIST_L2, 5)[1:-1, 1:-1]
        ink[distance < max(5, 0.055 * distance.max())] = 0
        if not ink.any():
            continue
        ix, iy, iw, ih = cv.boundingRect(ink)
        if not (0.031 < ink.sum() / (iw * ih) < 0.65):
            continue
        if not (
            0.25 < (ix + iw * 0.5) / w < 0.75 and 0.25 < (iy + ih * 0.5) / h < 0.75
        ):
            continue
        if min(ix, iy, w - ix - iw, h - iy - ih) < 0.035 * min(w, h):
            continue
        if not inverted:
            light = np.min(rgb[y : y + h, x : x + w], axis=2) > 245
            if (light * body).sum() / body.sum() < 0.42:
                continue
            if ih > h * 0.52 and iw < w * 0.6:
                continue
        if iw < 0.11 * w or ih < 0.012 * h:
            continue
        # Split connected dialogue only across a substantial gap in the lettering.
        occupied = np.where(ink.any(axis=1))[0]
        gaps = np.diff(occupied)
        cut = None
        if len(gaps) and gaps.max() > max(0.067 * h, 0.038 * width):
            split = gaps.argmax()
            if min(split, len(gaps) - split) > 0.14 * len(gaps):
                cut = int((occupied[split] + occupied[split + 1]) / 2)
        pieces = [(body, ink)]
        if cut:
            above = ink.copy()
            above[cut:] = 0
            below = ink.copy()
            below[:cut] = 0
            centres = []
            for part in (above, below):
                a, b, c, d = cv.boundingRect(part)
                centres.append((a + c * 0.5, b + d * 0.5))
            (x0, y0), (x1, y1) = centres
            if (abs(x1 - x0) > 0.12 * w or (y1 - y0) > 0.36 * h) and (
                not inverted
                or y1 - y0 > 0.36 * h
                and (abs(x1 - x0) > 0.14 * w or gaps.max() > 0.18 * h)
            ):
                yy, xx = np.ogrid[:h, :w]
                upper = (xx - x0) ** 2 + (yy - y0) ** 2 < (xx - x1) ** 2 + (
                    yy - y1
                ) ** 2
                pieces = [(body * upper, above), (body * ~upper, below)]
        for shape, letters in pieces:
            outer = max(
                cv.findContours(shape, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0],
                key=cv.contourArea,
            )
            bx, by, bw, bh = cv.boundingRect(outer)
            tx, ty, tw, th = cv.boundingRect(letters)
            box = (x + bx, y + by, x + bx + bw, y + by + bh)
            text = (x + tx, y + ty, x + tx + tw, y + ty + th)
            outline = [(int(a) + x, int(b) + y) for a, b in outer[:, 0, :]]
            group = (index if not inverted else -index) if len(pieces) > 1 else None
            score = 1 - min(
                1,
                abs((tx + tw / 2 - bx) / bw - 0.5) + abs((ty + th / 2 - by) / bh - 0.5),
            )
            # Ignore the low-clearance fringe, including tails. TypeR positions
            # the rendered glyphs on this target, separately for each lobe.
            core = cv.distanceTransform(np.pad(shape, 1), cv.DIST_L2, 5)[1:-1, 1:-1]
            moments = cv.moments(np.maximum(core - 0.45 * core.max(), 0))
            anchor = (
                round(x + moments["m10"] / moments["m00"] + 0.5, 2),
                round(y + moments["m01"] / moments["m00"] + 0.5, 2),
            )
            # A rectangle around a whole paragraph can overlap a curved border.
            # Supply row extents of the ink as seeds for native mask dilation.
            background = gray[y : y + h, x : x + w][(shape > 0) & (letters == 0)]
            textured = bool(inverted and np.mean(background < 235) > 0.06)
            spans = []
            for row in np.flatnonzero(letters.any(axis=1)):
                cols = np.flatnonzero(letters[row])
                chunks = (
                    np.split(cols, np.where(np.diff(cols) > 4)[0] + 1)
                    if textured
                    else [cols]
                )
                for chunk in chunks:
                    spans.append(
                        (
                            x + int(chunk[0]),
                            y + int(row),
                            x + int(chunk[-1]) + 1,
                            y + int(row) + 1,
                        )
                    )
            yield Region(
                text,
                box,
                outline,
                round(score, 3),
                "bubble",
                group,
                "dark" if inverted else "light",
                anchor,
                spans,
                textured,
            )


def detect_balloons(image, cfg):
    gray = np.asarray(image.convert("L"))
    candidates = list(regions_of(gray, cfg, rgb=np.asarray(image))) + list(
        regions_of(gray, cfg, True)
    )
    return sorted(candidates, key=lambda r: r.text[1])


def title_pair(image):
    """Find a centered chapter number and subtitle on a black title card.

    Require two small ornaments bracketing the number and a wider rule below
    the subtitle. The original wordmark and credits never enter a mask.
    """
    gray = np.asarray(image.convert("L"))
    width = image.width
    rows = np.flatnonzero((gray > 48).any(axis=1))
    if not rows.size:
        return []
    bands = []
    for band in np.split(
        rows, np.flatnonzero(np.diff(rows) > max(2, width // 200)) + 1
    ):
        top, bottom = int(band[0]), int(band[-1]) + 1
        x, _, w, _ = cv.boundingRect(np.uint8(gray[top:bottom] > 48))
        bands.append((x, top, x + w, bottom))
    found = []
    for i in range(len(bands) - 4):
        group = bands[i : i + 5]
        if any(abs((a + c) / 2 - width / 2) > 0.04 * width for a, b, c, d in group):
            continue
        if any(
            not 0.02 * width < d - b < 0.075 * width
            or not 0.055 * width < c - a < 0.45 * width
            for a, b, c, d in group[1::2]
        ):
            continue
        if any(d - b > 0.035 * width for a, b, c, d in group[::2]):
            continue
        if (
            abs((group[0][2] - group[0][0]) - (group[2][2] - group[2][0]))
            > 0.02 * width
        ):
            continue
        if group[4][2] - group[4][0] < 0.28 * width:
            continue
        if group[-1][-1] - group[0][1] > 0.55 * width:
            continue
        if np.median(gray[group[0][1] : group[-1][3]]) > 4:
            continue
        boxes = []
        for j in [1, 3]:
            text = group[j]
            margin = min(text[1] - group[j - 1][3], group[j + 1][1] - text[3]) - 2
            if margin < 7:
                break
            left, t, r, b = (
                width // 4,
                text[1] - margin,
                width - width // 4,
                text[3] + margin,
            )
            boxes.append(
                Region(
                    text,
                    (left, t, r, b),
                    [(left, t), (r - 1, t), (r - 1, b - 1), (left, b - 1)],
                    0.9,
                    "title",
                    evidence="dark",
                    anchor=(width / 2, (t + b) / 2),
                )
            )
        if len(boxes) == 2:
            found.extend(boxes)
    return found if len(found) == 2 else []


def outlined_shouts(image, regions):
    """Locate large white display lettering with a red outline for review only."""
    width = image.width
    threshold = width * 0.065
    result = []
    for a, b in zip(regions, regions[1:]):
        if a.evidence != "dark" or b.evidence != "dark":
            continue
        top, bottom = a.text[3], b.text[1]
        if bottom - top < width * 0.75:
            continue
        pixels = np.asarray(image.crop((0, top, width, bottom)))
        red = np.uint8(
            (pixels[:, :, 0] > 165) & (pixels[:, :, 1] < 100) & (pixels[:, :, 2] < 100)
        )
        if red.sum() < width**2 * 0.01:
            continue
        white = np.uint8(pixels.min(axis=2) > 228)
        _, labels, stats, _ = cv.connectedComponentsWithStats(white)
        boxes = []
        pad = max(2, round(width * 0.011))
        for i, (x, y, w, h, area) in enumerate(stats[1:], 1):
            if min(w, h) < threshold or max(w, h) > 0.55 * width or area < w * h * 0.1:
                continue
            crop = np.s_[max(0, y - pad) : y + h + pad, max(0, x - pad) : x + w + pad]
            part = np.uint8(labels[crop] == i)
            ring = cv.dilate(part, np.ones((2 * pad + 1,) * 2, np.uint8)) - part
            if (ring * red[crop]).sum() > 0.25 * ring.sum():
                boxes.append((int(x), top + int(y), int(x + w), top + int(y + h)))
        if len(boxes) < 3:
            continue
        x, y, u, v = zip(*boxes)
        left, t, right, base = min(x), min(y), max(u), max(v)
        if base - t < 0.6 * width:
            continue
        bounds = (left, t, right, base)
        result.append(
            Region(
                bounds,
                bounds,
                [(left, t), (right, t), (right, base), (left, base)],
                0.8,
                "display",
                evidence="outlined display lettering",
            )
        )
    return result


def outlined_notes(image, entries, regions):
    """Find one isolated dark-on-white outlined note between known balloons."""
    notes = [i for i, e in enumerate(entries) if e.kind == "small"]
    if (
        len(notes) != 1
        or len(entries) != len(regions) + 1
        or not 0 < notes[0] < len(regions)
    ):
        return []
    index = notes[0]
    top, bottom = regions[index - 1].body[3], regions[index].body[1]
    width = image.width
    if bottom - top < width * 0.12:
        return []
    pixels = np.asarray(image.crop((0, top, width, bottom)))
    paper = np.uint8(pixels.min(axis=2) > 231)
    gray = cv.cvtColor(pixels, cv.COLOR_RGB2GRAY)
    found = []
    for contour in cv.findContours(paper, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv.boundingRect(contour)
        if not (
            0.11 * width < w < 0.48 * width
            and 0.03 * width < h < 0.12 * width
            and 2 < w / h < 7
        ):
            continue
        pad = round(0.55 * h)
        if min(x, width - x - w, y, bottom - top - y - h) < pad:
            continue
        local = cv.drawContours(
            np.zeros((h, w), np.uint8), [contour - np.array([x, y], np.int32)], 0, 1, -1
        )
        ink = (gray[y : y + h, x : x + w] < 100) & (local > 0)
        if not 0.16 < ink.sum() / max(1, local.sum()) < 0.6:
            continue
        if cv.connectedComponents(np.uint8(ink))[0] < 5:
            continue
        # Protect illustrations by requiring a quiet border around the lettering.
        context = gray[y - pad : y + h + pad, x - pad : x + w + pad]
        ring = cv.dilate(np.pad(local, pad), np.ones((13, 13), np.uint8)) == 0
        if (
            not ring.any()
            or np.percentile(np.abs(context[ring] - np.median(context[ring])), 95) > 28
        ):
            continue
        spans = []
        for j, row in enumerate(local):
            cols = np.flatnonzero(row)
            if cols.size:
                spans.append(
                    (
                        x + int(cols[0]),
                        y + top + j,
                        x + int(cols[-1]) + 1,
                        y + top + j + 1,
                    )
                )
        a, b, c, d = x - pad, y + top - pad, x + w + pad, y + top + h + pad
        found.append(
            Region(
                (x, top + y, x + w, top + y + h),
                (a, b, c, d),
                [(a, b), (c - 1, b), (c - 1, d - 1), (a, d - 1)],
                0.8,
                "small",
                evidence="outlined note",
                spans=spans,
                textured=True,
            )
        )
    return found if len(found) == 1 else []
