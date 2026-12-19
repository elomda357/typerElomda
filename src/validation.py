"""Check existing PNG exports without altering their contents or asserting provenance."""

from pathlib import Path
from zipfile import ZipFile, ZIP_STORED
import numpy as np
from PIL import Image, ImageDraw
from .assets import open_page, check, digest
from .report import save_json


def inspect_export(
    original: Path, exported: Path, matching: dict, folder: Path, *, crops_enabled=True
):
    """Report changes outside proposals and untouched regions for human review."""
    folder.mkdir(parents=True, exist_ok=False)
    with Image.open(check(exported)) as probe:
        if (
            probe.format != "PNG"
            or (
                "A" in probe.getbands()
                and probe.getchannel("A").getextrema() != (255, 255)
            )
            or "transparency" in probe.info
        ):
            raise ValueError("expected opaque PNG export")
        with Image.open(check(original)) as raw:
            same_icc = raw.info.get("icc_profile") == probe.info.get("icc_profile")
    with open_page(original) as before, open_page(exported) as after:
        if before.size != after.size or tuple(matching["dimensions"]) != before.size:
            raise ValueError("export and raw dimensions must match detection")
        allowed = Image.new("1", before.size)
        mask = ImageDraw.Draw(allowed)
        regions = matching["regions"]
        crops = []
        for prop in matching["proposals"]:
            record = regions[prop["region"] - 1]
            box = tuple(record["body"])
            outline = [tuple(point) for point in record["outline"]]
            if not outline:
                raise ValueError("missing body boundary")
            mask.polygon(outline, fill=1)
            entry = prop["entry"]
            if crops_enabled:
                pair = Image.new("RGB", (2 * (box[2] - box[0]), box[3] - box[1]))
                pair.paste(before.crop(box), (0, 0))
                pair.paste(after.crop(box), (pair.width // 2, 0))
                pair.save(folder / f"entry-{entry:04}.png")
            changed = int(
                np.any(
                    np.asarray(before.crop(box)) != np.asarray(after.crop(box)), axis=2
                ).sum()
            )
            crops.append({"entry": entry, "changed_pixels_in_body_box": changed})
        outside = total = 0
        for top in range(0, before.height, 512):
            tile = (0, top, before.width, min(top + 512, before.height))
            changed = np.any(
                np.asarray(before.crop(tile)) != np.asarray(after.crop(tile)), axis=2
            )
            total += int(changed.sum())
            outside += int((changed & ~np.asarray(allowed.crop(tile))).sum())
        if crops_enabled:
            for im in (before, after):
                im.thumbnail((640, 4096))
            pair = Image.new("RGB", (before.width * 2, before.height))
            pair.paste(before, (0, 0))
            pair.paste(after, (before.width, 0))
            pair.save(folder / "preview.png")
    result = {
        "dimensions": matching["dimensions"],
        "export_sha256": digest(exported),
        "changed_pixels": total,
        "outside_proposed_bodies": outside,
        "identical_icc": same_icc,
        "crops": crops,
        "visual_inspection_required": True,
    }
    save_json(folder / "comparison.json", result)
    return result


def package_pngs(exports: list[Path], destination: Path):
    """Preserve bytes and supplied page order. Caller must verify native execution separately."""
    if not exports:
        raise ValueError("no exported pages")
    for page in exports:
        with Image.open(check(page)) as im:
            if im.format != "PNG" or getattr(im, "n_frames", 1) != 1:
                raise ValueError("expected a single PNG per page")
            im.verify()
    with ZipFile(destination, "x", compression=ZIP_STORED) as archive:
        for number, path in enumerate(exports, 1):
            archive.write(path, f"{number:04}.png")
