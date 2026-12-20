"""Opt-in horizontal balloon detection. Geometry only, in a scaled working space."""

from dataclasses import dataclass
import cv2 as cv
import numpy as np
from .regions import Region


@dataclass
class Band:
    x: int
    y: int
    w: int
    h: int
    mode: str

    @property
    def cx(self):
        return self.x + self.w / 2


def rows(g):
    # Separate ordinary rows, reversed text, outlined letters and joined white rims.
    bright = cv.dilate(g, cv.getStructuringElement(cv.MORPH_ELLIPSE, (15, 15)))
    for mode, mask in [
        ("ink", g < 163),
        ("inverse", g > 174),
        ("narrow", g > 174),
        ("core", (g < 126) & (bright > 226)),
        ("rim", g > 242),
        ("contrast", (g < 184) & (bright.astype("int16") - g > 56)),
    ]:
        dx = 7 if mode in ("rim", "narrow") else 10
        if mode == "narrow":
            mode = "inverse"
        stats = cv.connectedComponentsWithStats(
            cv.dilate(np.uint8(mask), np.ones((3, 2 * dx + 1), np.uint8))
        )[2]
        for x, y, w, h, s in stats[1:]:
            if s < 0.43 * w * h:
                continue
            x, y, w, h = map(int, (x + dx, y + 1, w - 2 * dx, h - 2))
            if not (
                30 <= h <= 56 and 23 <= w <= 500 and x > 1 and x + w < g.shape[1] - 1
            ):
                continue
            a = g[y : y + h, x : x + w]
            m = mask[y : y + h, x : x + w]
            if mode == "rim":
                if m.mean() < 0.21 or np.mean(a < 143) < 0.09 or h < 41:
                    continue
            elif not 0.053 < m.mean() < 0.65:
                continue
            if mode == "inverse":
                if np.median(a) > 118:
                    continue
            elif mode != "rim" and np.percentile(a, 72) < (
                136 if mode == "core" else 181
            ):
                continue
            yield Band(x, y, w, h, mode)


def groups(g):
    bands = []
    for row in rows(g):
        if not any(
            abs(b.y - row.y) < 10
            and abs(row.cx - b.cx) < 0.4 * max(row.w, b.w)
            and row.w < b.w * 1.2
            for b in bands
        ):
            bands.append(row)
    blocks = []
    for row in sorted(bands, key=lambda b: b.y):
        for block in reversed(blocks):
            last = block[-1]
            if not 0 <= row.y - last.y - last.h <= 23 or abs(row.h - last.h) > 12:
                continue
            if abs(row.cx - last.cx) > max(26, min(59, max(row.w, last.w) * 0.2)):
                continue
            if (row.mode == "inverse") != (last.mode == "inverse"):
                continue
            if abs(row.cx - block[0].cx) > 65:
                continue
            block.append(row)
            break
        else:
            blocks.append([row])
    good = []
    for block in blocks:
        width = max(r.w for r in block)
        if len(block) < 2:
            r = block[0]
            if width < 90 or r.mode != "ink" or r.h > 46:
                continue
            # Short interjections have a wide clear paper margin.
            crop = g[
                max(0, r.y - 38) : r.y + r.h + 38, max(0, r.x - 42) : r.x + r.w + 42
            ].copy()
            crop[38 : 38 + r.h, 42 : 42 + r.w] = 255
            if (crop < 232).mean() > 0.003:
                continue
        elif width < 119 or (
            len(block) == 2 and min(r.w for r in block) < 0.12 * width
        ):
            continue
        if any(abs(a.y + a.h - b.y) > 21 for a, b in zip(block, block[1:])):
            continue
        if any(abs(block[0].h - b.h) > 12 for b in block):
            continue
        good.append(block)
    return good


def region(g, block, k):
    inverse = block[0].mode == "inverse"
    outlined = any(r.mode in ("core", "rim") for r in block)
    rim = any(r.mode == "rim" for r in block)
    shaded = (
        outlined
        and not rim
        and block[0].mode == "core"
        and block[-1].mode == "ink"
        and np.median(
            g[block[0].y - 4 : block[0].y, block[0].x : block[0].x + block[0].w]
        )
        < 170
        and np.median(
            g[
                block[-1].y : block[-1].y + block[-1].h,
                block[-1].x : block[-1].x + block[-1].w,
            ]
        )
        > 190
    )
    rows = []
    for a in block:
        if not outlined and not inverse:
            strip = g[a.y : a.y + a.h]
            cols = (strip < 173).sum(0) >= 2
            xs = np.flatnonzero(cols)
            for run in np.split(xs, np.flatnonzero(np.diff(xs) > 32) + 1):
                if (
                    len(run)
                    and run[0] < a.cx < run[-1]
                    and run[-1] - run[0] < a.w + 110
                    and abs(
                        (run[0] + run[-1]) / 2 - np.median([row.cx for row in block])
                    )
                    < 46
                ):
                    a.x = int(run[0])
                    a.w = int(run[-1] - run[0] + 1)
                    break
        pad = 7 if outlined else 3
        x, y, r, b = a.x - pad, a.y - pad, a.x + a.w + pad, a.y + a.h + pad
        if shaded and a.mode == "core":
            # Strong white keylines give a tighter upper boundary than the
            # surrounding gradient, which can merge with dark characters.
            white = g[a.y : a.y + a.h, a.x : a.x + a.w] > 229
            active = np.flatnonzero(white.mean(1) > 0.13)
            if len(active):
                y = a.y + int(active[0])
        # Separate punctuation and descenders can be vertically detached.
        if not outlined and not inverse:
            lower = g[b : b + 10, x:r]
            if len(lower) and (lower[:4] < 120).any():
                b += 7
        rows.append((x, y, r, b))
    left = min(s[0] for s in rows)
    r = max(s[2] for s in rows)
    t = rows[0][1]
    b = rows[-1][3]
    if min(left, t, g.shape[1] - r, g.shape[0] - b) < 14:
        return
    # Estimate paper texture and room separately from the ink. Stop at a
    # sustained boundary, ignoring sparse isolated rays around thought balloons.
    patch = g[t - 10 : b + 10, left - 10 : r + 10]
    ring = np.ones(patch.shape, bool)
    for x, y, u, v in rows:
        ring[max(0, y - t + 7) : v - t + 13, max(0, x - left + 7) : u - left + 13] = (
            False
        )
    samples = patch[ring]
    textured = outlined or np.mean(samples > 40 if inverse else samples < 241) > 0.045

    def extent(z):
        ink = z > 88 if inverse else z < 165
        edge = np.flatnonzero(ink.mean(axis=1) > 0.20)
        return max(15, int(edge[0]) if len(edge) else len(z))

    margin = 85 if textured else 56
    dx = min(
        extent(g[t:b, max(0, left - margin) : left].T[::-1]),
        extent(g[t:b, r : r + margin].T),
    )
    dy = min(
        extent(g[max(0, t - margin) : t, left:r][::-1]),
        extent(g[b : b + margin, left:r]),
    )
    if (
        textured
        and outlined
        and (
            rim
            or len(block) == 2
            and block[0].mode == "core"
            and block[1].mode == "ink"
        )
    ):
        dx = max(dx, min(39, left, g.shape[1] - r))
        dy = max(dy, min(38, t, g.shape[0] - b))
    x0, y0, x1, y1 = left - dx, t - dy, r + dx, b + dy

    def scale(a):
        return tuple(round(int(v) * k) for v in a)

    box = scale((x0, y0, x1, y1))
    x0, y0, x1, y1 = box
    return Region(
        scale((left, t, r, b)),
        box,
        [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
        0.82,
        "bubble",
        evidence="dark" if inverse else "shaded" if shaded else "light",
        spans=[scale(s) for s in rows],
        textured=bool(textured),
        bands=True,
    )


def locate(image, width=800):
    k = image.width / width
    g = np.array(image.convert("L"))
    if k != 1:
        g = cv.resize(g, (width, round(image.height / k)))
    found = []
    from dataclasses import replace

    for block in groups(g):
        note = (
            len(block) == 2
            and block[1].y - block[0].y - block[0].h < 8
            and all(r.mode == "core" for r in block)
        )
        if (
            len(block) == 2
            and block[0].mode == "contrast"
            and block[0].w < block[1].w * 0.25
        ):
            continue
        z = region(g, block, k)
        if z:
            found.append(replace(z, category="small") if note else z)
    return found


def associate(entries, detected, image, width):
    from dataclasses import replace

    main = [e for e in entries if e.kind not in ("small", "outside", "effect")]
    detected = [z for z in detected if z.category != "small"]
    if len(main) != len(detected):
        return (
            detected,
            [],
            [f"found {len(detected)} groups for {len(main)} primary entries"],
        )
    pairs = []

    def pair(e, i):
        pairs.append(
            dict(entry=e.index, region=i + 1, prefix=e.prefix, previous=e.previous)
        )

    for j, e in enumerate(main):
        z = detected[j]
        if e.previous and (
            not j
            or e.previous != main[j - 1].index
            or z.text[1] - detected[j - 1].text[3] > z.body[2] - z.body[0]
        ):
            return detected, [], ["unresolved continuation"]
        if e.kind == "narration":
            detected[j] = replace(z, category="rectangle")
        pair(e, j)
        if j:
            gap = entries[main[j - 1].index : e.index - 1]
            if not gap or not all(a.kind == "small" for a in gap):
                continue
            notes = outside(image, width, detected[j - 1].text[3], z.text[1])
            if len(notes) != len(gap):
                continue
            for a, note in zip(gap, notes):
                pair(a, len(detected))
                detected.append(note)
    pairs.sort(key=lambda p: p["entry"])
    return (
        detected,
        pairs,
        [
            f"entry {e.index}: no verified external lettering"
            for e in entries
            if not any(p["entry"] == e.index for p in pairs)
        ],
    )


def outside(image, width, y0, y1):
    k = image.width / width
    if (y1 - y0) / k < 60:
        return []
    crop = image.crop((0, y0, image.width, y1))
    g = np.array(crop.convert("L"))
    if k != 1:
        g = cv.resize(g, (width, round(g.shape[0] / k)))
    light = cv.dilate(
        np.uint8(g > 228), cv.getStructuringElement(cv.MORPH_ELLIPSE, (15, 15))
    )
    _, lab, stats, _ = cv.connectedComponentsWithStats(np.uint8(g < 103))
    good = (stats[:, 2] < 155) & (stats[:, 3] < 145) & (stats[:, 4] > 4)
    good &= (stats[:, 1] > 0) & (stats[:, 1] + stats[:, 3] < len(g))
    cores = (light > 0) & good[lab]
    _, labels, blobs, _ = cv.connectedComponentsWithStats(
        cv.dilate(np.uint8(cores), np.ones((17, 25), np.uint8))
    )
    found = []
    for index, (x, y, w, h, s) in enumerate(blobs[1:], 1):
        x, y, w, h = map(int, (x + 12, y + 8, w - 24, h - 16))
        if (
            not 45 <= w <= 350
            or not 24 < h < 168
            or s < 0.40 * w * h
            or min(x, width - x - w, y, len(g) - y - h) < 7
        ):
            continue
        m = cores[y : y + h, x : x + w] & (labels[y : y + h, x : x + w] == index)
        if m.sum() < 170 or not 0.08 < m.mean() < 0.40:
            continue
        d = cv.distanceTransform(np.uint8(~m), cv.DIST_L2, 5)
        a = g[y : y + h, x : x + w]
        ring = (d >= 1.5) & (d < 4)
        if not ring.any() or (a[ring] > 208).mean() < 0.965 or (a[m] < 50).mean() < 0.4:
            continue
        # Avoid swallowing thin emphasis marks beside the lettering.
        if w > 200:
            m &= stats[lab[y : y + h, x : x + w], 3] < 0.68 * h
        if m.sum() < 140:
            continue
        found.append(make_note(m, x, y, k, y0, width))
    if not found:
        # Isolated handwritten row across a balloon outline.
        small = good & (stats[:, 3] < 48) & (stats[:, 2] < 52)
        for x, y, w, h, s in cv.connectedComponentsWithStats(
            cv.dilate(np.uint8(small[lab]), np.ones((9, 21), np.uint8))
        )[2][1:]:
            x, y, w, h = map(int, (x + 10, y + 4, w - 20, h - 8))
            if (
                not 120 < w < 290
                or not 28 < h < 43
                or min(x, width - x - w, y, len(g) - y - h) < 13
            ):
                continue
            m = small[lab[y : y + h, x : x + w]]
            if (
                0.10 < m.mean() < 0.26
                and np.mean(g[y : y + h, x : x + w][~m] > 227) > 0.74
                and np.mean(g[y : y + h, x : x + w] < 175) < 0.41
            ):
                found.append(make_note(m, x, y, k, y0, width))
    if not found:
        # Dark strokes surrounded by a uniform grey keyline on near-white paper.
        for x, y, w, h, s in cv.connectedComponentsWithStats(
            cv.dilate(np.uint8(good[lab]), np.ones((13, 21), np.uint8))
        )[2][1:]:
            x, y, w, h = map(int, (x + 10, y + 6, w - 20, h - 12))
            if (
                not 31 < w < 130
                or not 45 < h < 120
                or min(x, y, width - x - w, len(g) - y - h) < 15
            ):
                continue
            a = g[y - 12 : y + h + 12, x - 12 : x + w + 12]
            m = a < 103
            d = cv.distanceTransform(np.uint8(~m), cv.DIST_L2, 5)
            ring = a[(d >= 1.6) & (d < 4.2)]
            if (
                len(ring)
                and np.mean((ring > 158) & (ring < 222)) > 0.79
                and np.mean(a[d > 8] > 232) > 0.85
            ):
                found.append(make_note(m[12:-12, 12:-12], x, y, k, y0, width))
    if not found:
        found = gold_note(crop, k, y0, width)
    if len(found) > 1:
        found.sort(key=lambda z: z.text[1])
        first = found[0].text[1]
        found.sort(key=lambda z: (int((z.text[1] - first) / (65 * k)), z.text[0]))
    return found


def make_note(m, x, y, k, y0, width):
    spans = []

    def scale(left, t, r, b):
        return (round(left * k), round(t * k) + y0, round(r * k), round(b * k) + y0)

    for j, row in enumerate(m):
        ind = np.flatnonzero(row)
        if not len(ind):
            continue
        for run in np.split(ind, np.flatnonzero(np.diff(ind) > 6) + 1):
            spans.append(scale(int(x + run[0]), y + j, int(x + run[-1] + 1), y + j + 1))
    ys, xs = np.nonzero(m)
    left, t, r, b = map(
        int, (x + xs.min(), y + ys.min(), x + xs.max() + 1, y + ys.max() + 1)
    )
    dx = min(33, left, width - r)
    body = scale(left - dx, t - 25, r + dx, b + 25)
    a, c, u, v = body
    return Region(
        scale(left, t, r, b),
        body,
        [(a, c), (u, c), (u, v), (a, v)],
        0.79,
        "small",
        evidence="light",
        spans=spans,
        textured=True,
        bands=True,
    )


def gold_note(crop, k, y0, width):
    """Coloured vertical interjection followed by three aligned outlined dots."""
    c = np.asarray(crop.resize((width, round(crop.height / k))), np.int16)
    r, g, b = c.transpose(2, 0, 1)
    yellow = (r > 219) & (g > 190) & (g - b > 50) & (r - g < 40)
    gray = cv.cvtColor(c.astype("uint8"), cv.COLOR_RGB2GRAY)
    dots = [
        (int(x + w / 2), int(y + h / 2))
        for x, y, w, h, s in cv.connectedComponentsWithStats(np.uint8(gray < 163))[2][
            1:
        ]
        if 8 <= w <= 15 and abs(w - h) <= 3 and 0.22 < s / (w * h) < 0.72
    ]
    result = []
    for x, y, w, h, s in cv.connectedComponentsWithStats(
        cv.dilate(np.uint8(yellow), np.ones((9, 9), np.uint8))
    )[2][1:]:
        x, y, w, h = map(int, (x + 4, y + 4, w - 8, h - 8))
        if (
            not 36 < w < 98
            or not 48 < h < 115
            or min(x, y, width - x - w - 95, len(gray) - y - h - 54) < 20
        ):
            continue
        row = sorted(
            (a, t) for a, t in dots if x + w < a < x + w + 85 and abs(t - y - h) < 22
        )
        if (
            len(row) != 3
            or np.ptp([t for a, t in row]) > 5
            or not all(14 <= row[i + 1][0] - row[i][0] <= 25 for i in range(2))
        ):
            continue
        left, t = x - 10, y - 10
        m = np.zeros((h + 52, row[-1][0] - left + 11), np.uint8)
        # Trace only the dark outline and coloured core of the glyph.
        patch = gray[t : t + h + 52, left : left + w + 20]
        core = yellow[t : t + h + 52, left : left + w + 20]
        near = cv.dilate(
            np.uint8(core), cv.getStructuringElement(cv.MORPH_ELLIPSE, (19, 19))
        )
        tail = np.zeros_like(near)
        tail[10 + h : h + 42, 20 : w + 7] = 1
        m[:, : w + 20] = core | ((near | tail).astype(bool) & (patch < 155))
        for a, j in row:
            cv.circle(m, (a - left, j - t), 6, 1, -1)
        from dataclasses import replace

        z = make_note(m.astype(bool), left, t, k, y0, width)
        result.append(replace(z, evidence="gold note"))
    return result
