"""Private Phase 2 comparisons. This module reads finished, verified exports only."""

import argparse
from collections import Counter
from pathlib import Path
import json
from zipfile import ZipFile, ZIP_DEFLATED
from PIL import Image
from .assets import digest
from .native import verify_psd
from .report import save_json


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def compare(previous, job, output):
    qa = read(job / "qa.json")
    if not qa["native_verified"] or qa["status"] not in {"partial", "exported"}:
        raise ValueError("requires native proof or complete export")
    output.mkdir(parents=True, exist_ok=False, mode=0o700)
    totals = Counter()
    records = []
    for n, page in enumerate(qa["pages"], 1):
        current = job / f"page-{n:04}"
        earlier = previous / f"page-{n:04}"
        matching = read(current / "matching.json")
        prior = read(earlier / "matching.json")
        if any(
            matching[k] != prior[k]
            for k in ("dimensions", "regions", "proposals", "unassigned")
        ):
            raise ValueError(f"page {n} requires manual matching review")
        if digest(current / "decoded.png") != digest(earlier / "decoded.png"):
            raise ValueError(f"page {n} decoded raw mismatch")
        if (
            page["outside_changes"]
            or page["reused"]
            or digest(current / "edited.png") != page["png_sha256"]
        ):
            raise ValueError("fresh, verified exports required")
        verify_psd(current / "editable.psd", *matching["dimensions"])
        new = read(current / "native.json")
        old = read(earlier / "native.json")
        if (
            len(new) != page["reopened_psd_text_layers"]
            or len(new) != len(old)
            or len(new) != len(matching["proposals"])
        ):
            raise ValueError("different layer count")
        crops = output / f"{n:02}"
        crops.mkdir()
        with (
            Image.open(earlier / "edited.png") as before,
            Image.open(current / "edited.png") as after,
        ):
            for a, b, p in zip(old, new, matching["proposals"], strict=True):
                idx = p["entry"]
                for k in (
                    "entry",
                    "prefix",
                    "font",
                    "horizontalScale",
                    "verticalScale",
                    "leading",
                    "color",
                ):
                    if a.get(k) != b.get(k):
                        raise ValueError(f"page {n} entry {idx} changed {k}")
                if idx != a["entry"] or " ".join(
                    " ".join(a["lines"]).split()
                ) != " ".join(" ".join(b["lines"]).split()):
                    raise ValueError(f"page {n} entry {idx} wording changed")
                body = matching["regions"][p["region"] - 1]
                x, y, r, s = body["body"]
                pair = Image.new("RGB", ((r - x) * 2, s - y))
                pair.paste(before.crop((x, y, r, s)))
                pair.paste(after.crop((x, y, r, s)), (r - x, 0))
                pair.save(crops / f"{idx:02}.png")
                fit = b.get("fit") or {}
                if fit and (
                    fit["finalSlack"] < 0 or abs(b["size"] - fit["targetSize"]) > 0.05
                ):
                    raise ValueError("post-harmonization fit changed")
                change = (
                    "larger"
                    if b["size"] > a["size"] + 0.01
                    else "smaller"
                    if b["size"] < a["size"] - 0.01
                    else "same"
                )
                totals[change] += 1
                totals["changed_lines"] += a["lines"] != b["lines"]
                totals["mask_changes"] += a["masks"] != b["masks"]
                totals["restored"] += bool(fit.get("restored"))
                totals["selection_profile"] += bool(fit.get("selectionProfile"))
                totals["rank_" + str(fit.get("rank", "excluded"))] += 1
                totals["evaluated"] += len(fit.get("candidates", []))
                totals["generated"] += fit.get("generated", 0)
                records.append(
                    dict(
                        page=n,
                        entry=idx,
                        old=a["lines"],
                        new=b["lines"],
                        before=a["size"],
                        after=b["size"],
                        font=b["font"],
                        prefix=b["prefix"],
                        fit=fit,
                        group=body["group"],
                        evidence=body["evidence"],
                    )
                )
    report = {"totals": dict(totals), "entries": records}
    save_json(output / "comparison.json", report)
    return report


def bundles(job, output, label):
    qa = read(job / "qa.json")
    if not qa["native_verified"] or qa["status"] not in {"partial", "exported"}:
        raise ValueError("unverified export")
    output.mkdir(exist_ok=False, mode=0o700)
    with (
        ZipFile(
            output / f"{label}-Layered-PSD.zip", "x", ZIP_DEFLATED, compresslevel=6
        ) as psds,
        ZipFile(
            output / f"{label}-QA.zip", "x", ZIP_DEFLATED, compresslevel=6
        ) as checks,
    ):
        for name in ("qa.json", "run.log"):
            checks.write(job / name, name)
        for n, page in enumerate(qa["pages"], 1):
            directory = job / f"page-{n:04}"
            psd = directory / "editable.psd"
            verify_psd(psd, *page["dimensions"])
            crops = sorted((directory / "comparison").glob("entry-*.png"))
            if (
                len(crops) != page["typeset"]
                or len(crops) != page["reopened_psd_text_layers"]
            ):
                raise ValueError("missing full resolution comparisons or layers")
            psds.write(psd, f"{n:04}.psd")
            for p in [
                directory / "overlay.png",
                directory / "native.json",
                directory / "matching.json",
                directory / "comparison/comparison.json",
                *crops,
            ]:
                checks.write(p, f"{n:04}/{p.name}")
    source = job / ("proof.zip" if qa["status"] == "partial" else "chapter.zip")
    import shutil

    shutil.copyfile(source, output / f"{label}-Edited-PNG.zip")
    for path in output.glob("*.zip"):
        with ZipFile(path) as z:
            if z.testzip() is not None:
                raise ValueError(f"corrupt ZIP {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("job", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--label", default="Chapter")
    args = parser.parse_args()
    if Path(args.label).name != args.label:
        parser.error("use a filename label")
    print(compare(args.previous, args.job, args.output)["totals"], flush=True)
    bundles(args.job, args.output / "archives", args.label)
