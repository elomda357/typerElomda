"""Conservative inference on *original* lettering. No painting or font rendering."""

import cv2 as cv
import numpy as np


def rgb(v):
    return dict(zip("rgb", np.clip(np.rint(v), 0, 255).astype(int).tolist()))


def estimate(image, region):
    if region.get("bands"):
        return band_ink(image, region) or {
            "source": "profile",
            "reason": "neutral or uncertain ink",
        }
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


def band_ink(image, region):
    """Measure the darkest ink across independent lines, filtering JPEG edge colours."""
    if region["evidence"] == "shaded":
        a = np.asarray(image.crop(region["spans"][0]), np.float32)
        inner = a.max(2) < 70
        outer = cv.distanceTransform(np.uint8(~inner), cv.DIST_L2, 5)
        edge = a[(outer > 1) & (outer < 4) & (a.min(2) > 225)]
        if len(edge) > 50:
            return {
                "source": "outlined ink",
                "stroke": {"color": rgb(np.median(edge, axis=0)), "size": 3},
            }
    if region["evidence"] == "gold note":
        a = np.asarray(image.crop(region["text"]), np.float32)
        yellow = (
            (a[:, :, 1] - a[:, :, 2] > 45) & (a[:, :, 0] > 218) & (a[:, :, 1] > 180)
        )
        edge = a[(a.max(2) < 166) & (a[:, :, 0] - a[:, :, 2] > 12)]
        low = a[len(a) // 2 :]
        if yellow.sum() and len(edge) and (low.min(2) > 218).any():
            top = rgb(np.median(a[yellow], axis=0))
            return {
                "source": "gold note",
                "fill": top,
                "gradient": {
                    "top": top,
                    "bottom": rgb(np.median(low[low.min(2) > 218], axis=0)),
                },
                "glow": {"color": rgb(np.median(edge, axis=0)), "size": 8},
            }
    if region["category"] == "small" or region["evidence"] == "dark":
        return None
    points = []
    for span in region["spans"]:
        a = np.asarray(image.crop(span), np.float32)
        values = a.mean(2)
        dark = a[values <= np.percentile(values, 8)]
        points.append(np.median(dark, axis=0))
    colors = np.stack(points)
    center = np.median(colors, axis=0)
    if np.ptp(center) < 18 or center.max() < 40:
        return None
    data = np.asarray(image.crop(region["text"]), np.float32)
    bright = data.min(2) > 223
    result = {"source": "line ink", "fill": rgb(center), "samples": len(points)}
    if (
        center.min() > 55
        and center.max() > 148
        and bright.mean() > 0.12
        and (np.ptp(data, axis=2) > 39).mean() > 0.32
    ):
        # White centres surrounded by a broad, strongly coloured halo.
        distance = cv.distanceTransform(np.uint8(~bright), cv.DIST_L2, 5)
        if np.mean(distance > 3) > 0.08:
            result.update(
                fill=rgb([255] * 3),
                glow={
                    "color": rgb(center),
                    "size": int(np.clip(np.percentile(distance, 94) * 1.55, 5, 16)),
                },
            )
            return result
    if (
        center[2] - center[0] > 110
        and (np.ptp(data, axis=2) > 40).mean() > 0.55
        and bright.mean() > 0.05
    ):
        result.update(
            fill=rgb(np.median(data[bright], axis=0)),
            stroke={"color": rgb(center), "size": 3},
        )
        return result
    if len(colors) > 1:
        x = np.linspace(0, 1, len(colors))
        basis = np.stack([1 - x, x], axis=1)
        stops = np.linalg.lstsq(basis, colors, rcond=None)[0]
        error = float(np.max(abs(basis @ stops - colors)))
        if error < 19 and max(abs(stops[0] - stops[1])) >= 17:
            result["gradient"] = {
                "top": rgb(stops[0]),
                "bottom": rgb(stops[1]),
                "error": round(error, 2),
            }
    return result
