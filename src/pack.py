"""Package a verified Studio job for private review without re-encoding images."""

from argparse import ArgumentParser
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .assets import digest
from .native import verify_psd


def package(job: Path, destination: Path):
    summary = json.loads((job / "qa.json").read_text())
    status = summary.get("status")
    if (
        status not in {"partial", "exported"}
        or not summary.get("native_verified")
        or not summary.get("pages")
    ):
        raise ValueError("only verified Studio exports can be packaged")
    name = "proof" if status == "partial" else "chapter"
    destination.mkdir(mode=0o700, parents=True, exist_ok=False)
    with (
        ZipFile(destination / f"{name}-layers.zip", "x") as layered,
        ZipFile(
            destination / f"{name}-qa.zip", "x", ZIP_DEFLATED, compresslevel=1
        ) as diagnostics,
    ):
        for item in ["qa.json", "run.log"]:
            diagnostics.write(job / item, item)
        for index, page in enumerate(summary["pages"], 1):
            folder = job / f"page-{index:04}"
            png = folder / "edited.png"
            psd = folder / "editable.psd"
            if (
                not page.get("exported")
                or digest(png) != page.get("png_sha256")
                or page.get("outside_changes") != 0
            ):
                raise ValueError(f"unverified image on page {index}")
            verify_psd(psd, *page["dimensions"])
            crops = sorted((folder / "comparison").glob("entry-*.png"))
            if (
                not crops
                or len(crops) != page["typeset"]
                or len(crops) != page["reopened_psd_text_layers"]
            ):
                raise ValueError(f"incomplete layer or crop inventory on page {index}")
            number = summary.get("source_page", index)
            layered.write(psd, f"{number:04}.psd")
            for path in [
                folder / "native.json",
                folder / "matching.json",
                folder / "overlay.png",
                folder / "comparison/comparison.json",
                folder / "comparison/preview.png",
                *crops,
            ]:
                diagnostics.write(path, f"{number:04}/{path.name}")
    for path in destination.glob("*.zip"):
        with ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise ValueError(f"corrupt output {path.name}")
    return 3 if status == "partial" else 0


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        raise SystemExit(package(args.job, args.destination))
    except (OSError, ValueError, KeyError, RuntimeError) as exc:
        parser.error(str(exc))
