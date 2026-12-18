"""Conservative inference on *original* lettering. No painting or font rendering."""

import cv2 as cv
import numpy as np


def rgb(v):
    return dict(zip("rgb", np.clip(np.rint(v), 0, 255).astype(int).tolist()))


def estimate(image, region):
    left, t, r, b = region["text"]
    x, y = max(0, left - 10), max(0, t - 10)
    a = np.asarray(
        image.crop((x, y, min(image.width, r + 10), min(image.height, b + 10))),
        np.float32,
    )
    support = np.zeros(a.shape[:2], np.uint8)
    for u, v, w, h in region.get("spans") or [(left, t, r, b)]:
        support[max(0, v - y) : h - y, max(0, u - x) : w - x] = 1
    ring = np.ones_like(support, bool)
    ring[max(0, t - y - 2) : b - y + 2, max(0, left - x - 2) : r - x + 2] = False

    def uncertain(reason):
        return {"source": "profile", "reason": reason}

    if ring.sum() < 32:
        return uncertain("insufficient margin")
    bg = np.median(a[ring], axis=0)
    dist = np.max(np.abs(a - bg), axis=2)
    if np.percentile(dist[ring], 75) > 24:
        return uncertain("variable background")
    # Collect only opaque interiors, avoiding outlines that touch the crop.
    near = cv.dilate(support, np.ones((7, 7), np.uint8)).astype(bool)
    peak = np.percentile(dist[support > 0], 97) if support.any() else 0
    if peak < 70:
        return uncertain("weak contrast")
    ink = near & (dist >= max(46, peak * 0.50))
    if ink.sum() < 50 or ink.mean() > 0.65:
        return uncertain("weak segmentation")
    depth = cv.distanceTransform(ink.astype(np.uint8), cv.DIST_L2, 5)
    # Reject anti-aliased edge pixels and require enough stable core samples.
    core = ink & (depth >= max(1.4, np.percentile(depth[ink], 90) * 0.74))
    if core.sum() < 45:
        core = ink & (dist >= peak * 0.90)
    if core.sum() < 40:
        return uncertain("thin lettering")
    yy = np.where(core)[0]
    colors = a[core]
    center = np.median(colors, axis=0)
    result = {"source": "estimated", "samples": int(len(yy)), "fill": rgb(center)}
    spread = np.max(abs(colors - center), axis=1)
    if np.percentile(spread, 75) > 14:
        u = (yy - yy.min()) / max(1, np.ptp(yy))
        X = np.stack([1 - u, u], axis=1)
        stops = np.linalg.lstsq(X, colors, rcond=None)[0]
        error = np.percentile(np.max(abs(X @ stops - colors), axis=1), 80)
        if error > 15 or max(abs(stops[1] - stops[0])) < 40 or np.ptp(yy) < 15:
            return uncertain("mixed ink or unsupported gradient")
        result["gradient"] = {
            "top": rgb(stops[0]),
            "bottom": rgb(stops[1]),
            "error": round(float(error), 2),
        }
    # Require a coherent third colour outside the core. Ordinary antialiasing
    # lies on the fill-to-background segment and must not be read as an FX.
    if "gradient" not in result and max(abs(center - bg)) > 60:
        vector = center - bg
        alpha = np.clip(((a - bg) @ vector) / (vector @ vector), 0, 1)
        residual = np.max(abs(a - bg - alpha[..., None] * vector), axis=2)
        fill = near & (np.max(abs(a - center), axis=2) < 28)
        edge = cv.distanceTransform((~fill).astype(np.uint8), cv.DIST_L2, 5)
        outer = (edge > 0) & (edge <= 8) & (residual > 28) & (dist > 22)
        shell = outer & (edge <= 2)
        if shell.sum() > 50 and shell.sum() > 0.55 * ((edge > 0) & (edge <= 2)).sum():
            col = np.median(a[shell], axis=0)
            stable = np.max(abs(a - col), axis=2) < 22
            bands = [(edge > i) & (edge <= i + 1) for i in range(8)]
            widths = [float((m & stable).sum() / max(1, m.sum())) for m in bands]
            width = next((i for i, f in enumerate(widths) if f < 0.55), 8)
            levels = [float(np.median(dist[m])) if m.any() else 0 for m in bands]
            decay = sum(p - q > 4 for p, q in zip(levels, levels[1:]))
            if 1 <= width <= 6 and decay < 3:
                result["stroke"] = {"color": rgb(col), "size": width}
            elif decay >= 3:
                if (
                    levels[0] > 55
                    and levels[3] > 12
                    and levels[0] > levels[3] * 1.5
                    and all(p + 3 >= q for p, q in zip(levels, levels[1:]))
                ):
                    result["glow"] = {
                        "color": rgb(col),
                        "size": sum(v > 10 for v in levels),
                    }
    # Leave ordinary black/white dialogue under the selected profile.
    if len(result) == 3 and (center.max() < 26 or center.min() > 229):
        return uncertain("neutral ink")
    return result
