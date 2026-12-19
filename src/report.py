"""Diagnostic images only. Never modify the raw page or render dialogue."""

from dataclasses import asdict
import json
from pathlib import Path
from PIL import ImageDraw, ImageFont
from .regions import match, ordered
from .detect import detect


def save_json(path: Path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    tmp.replace(path)


def analyze(im, entries, cfg, folder, debug=False):
    from .letterbands import locate, associate

    bands = cfg.get("letter_bands")
    detected = locate(im, bands) if bands else detect(im, cfg)
    if entries and cfg.get("balloons_only") and any(e.kind == "title" for e in entries):
        from .balloons import title_pair

        detected = sorted(detected + title_pair(im), key=lambda r: r.text[1])
    if entries and cfg.get("proof") and cfg.get("balloons_only"):
        from .balloons import outlined_shouts

        enclosed = [e for e in entries if e.kind not in {"small", "effect", "outside"}]
        if len(enclosed) == len(detected) + 1 and any(
            e.kind == "shout" for e in enclosed
        ):
            markers = outlined_shouts(im, detected)
            if len(markers) == 1:
                detected = sorted(detected + markers, key=lambda r: r.text[1])
    if entries and cfg.get("outlined_notes"):
        from .balloons import outlined_notes

        detected = sorted(
            detected + outlined_notes(im, entries, detected), key=lambda r: r.text[1]
        )
    if entries is None:
        regions = (
            detected
            if cfg.get("balloons_only")
            else ordered(detected, cfg["row_overlap"])
        )
        entries, pairs, issues = [], [], []
    else:
        regions, pairs, issues = (
            associate(entries, detected, im, bands)
            if bands
            else match(entries, detected, cfg)
        )
    if (
        entries
        and not pairs
        and cfg.get("proof")
        and cfg.get("balloons_only")
        and cfg["dark_threshold"] > cfg["texture_threshold"]
        and any(r.evidence == "dark" for r in regions)
    ):
        # Retry only if connected structure and independently located display
        # lettering support the alternate segmentation. No fitting to counts.
        textured = dict(
            cfg,
            dark_threshold=cfg["texture_threshold"],
            dark_ink_threshold=cfg["texture_ink_threshold"],
        )
        alternate = detect(im, textured)
        markers = outlined_shouts(im, alternate)
        if len(markers) == 1 and any(r.group and r.textured for r in alternate):
            trial = sorted(alternate + markers, key=lambda r: r.text[1])
            test_regions, test_pairs, test_issues = match(entries, trial, cfg)
            if test_pairs:
                regions, pairs, issues = test_regions, test_pairs, test_issues
    if cfg.get("preserve_textures"):
        safe = []
        for pair in pairs:
            if regions[pair["region"] - 1].textured:
                issues.append(f"entry {pair['entry']}: preserved textured background")
            else:
                safe.append(pair)
        pairs = safe
    lookup = {p["region"]: p["entry"] for p in pairs}
    report = {
        "dimensions": im.size,
        "translations": len(entries),
        "regions": [asdict(r) for r in regions],
        "proposals": pairs,
        "issues": issues,
        "unassigned": [e.index for e in entries if e.index not in lookup.values()],
        "native_verified": False,
        "cleaned": 0,
        "typeset": 0,
        "exported": False,
    }
    overlay = im.copy()
    draw = ImageDraw.Draw(overlay)
    font = ImageFont.load_default(size=15)
    for i, r in enumerate(regions, 1):
        color = "#007651" if i in lookup else "#af3218"
        if r.outline:
            draw.line(r.outline + [r.outline[0]], fill="#0055ff", width=3)
        x, y, x2, y2 = r.text
        draw.rectangle((x, y, x2 - 1, y2 - 1), outline=color, width=2)
        label = f"R{i}  {r.confidence:.0%}  " + (
            f"-> T{lookup[i]}" if i in lookup else "review"
        )
        w = draw.textlength(label, font=font)
        tx = max(0, min(im.width - w - 6, x))
        ty = max(0, y - 23)
        draw.rectangle((tx, ty, tx + w + 6, ty + 20), fill=color)
        draw.text((tx + 3, ty + 1), label, fill="white", font=font)
        if debug:
            im.crop(r.body).save(folder / f"raw-{i:03}.png")
    overlay.save(folder / "overlay.png")
    save_json(folder / "matching.json", report)
    return report
