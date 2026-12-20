"""Private, full-resolution chapter tree with optional verified solid compression."""

from argparse import ArgumentParser
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from time import monotonic
from .assets import digest
from .native import verify_psd


def archive_psds(root):
    start = monotonic()
    binary = os.getenv("TYPER_7Z") or shutil.which("7zz") or shutil.which("7z")
    if not binary:
        raise FileNotFoundError("Install 7zip for optional PSD compression")
    archive = (root / "PSD.7z").resolve()
    paths = sorted((root / "PSD").glob("*.psd"))
    if archive.exists() or not paths:
        raise ValueError("Missing PSDs or archive already exists")

    def run(*args):
        subprocess.run(
            [binary, *args],
            cwd=root / "PSD",
            check=True,
            timeout=1200,
            stdout=subprocess.DEVNULL,
        )

    run(
        "a",
        "-t7z",
        "-m0=lzma2",
        "-mx=7",
        "-md=64m",
        "-ms=on",
        "-mmt=2",
        str(archive),
        *[p.name for p in paths],
    )
    with TemporaryDirectory(dir=root) as temp:
        run("x", str(archive), "-o" + str(Path(temp).resolve()))
        if any(digest(Path(temp) / p.name) != digest(p) for p in paths):
            raise ValueError("7z verification failed")
    return {
        "source_bytes": sum(p.stat().st_size for p in paths),
        "archive_bytes": archive.stat().st_size,
        "verified_files": len(paths),
        "seconds": round(monotonic() - start, 3),
    }


def deliver(job, root, compress=True):
    qa = json.loads((job / "qa.json").read_text())
    if (
        not qa.get("native_verified")
        or qa.get("status") not in ("partial", "exported")
        or not qa.get("pages")
    ):
        raise ValueError("Studio export is not verified")
    root.mkdir(parents=True, exist_ok=False, mode=0o700)
    for sub in ["PNG", "PSD", "QA"]:
        (root / sub).mkdir()
    for n, page in enumerate(qa["pages"], 1):
        folder = job / f"page-{n:04}"
        png, psd = folder / "edited.png", folder / "editable.psd"
        if (
            not page["exported"]
            or digest(png) != page["png_sha256"]
            or page["outside_changes"]
            or page["reopened_psd_text_layers"] != page["typeset"]
        ):
            raise ValueError(f"Invalid proof page {n}")
        verify_psd(psd, *page["dimensions"])
        for f in [png, psd]:
            dest = root / f.suffix[1:].upper() / f"{n:04}{f.suffix}"
            shutil.copyfile(f, dest)
            if digest(f) != digest(dest):
                raise ValueError("Delivery copy changed")
        for name in ("native.json", "matching.json", "overlay.png"):
            if (folder / name).exists():
                shutil.copyfile(folder / name, root / "QA" / f"{n:04}-{name}")
    shutil.copyfile(job / "qa.json", root / "QA" / "qa.json")
    result = {"status": qa["status"], "pages": len(qa["pages"])}
    if compress:
        try:
            result["compression"] = archive_psds(root)
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            result["archive_error"] = type(e).__name__
            if (root / "PSD.7z").exists():
                (root / "PSD.7z").rename(root / "unverified.part")
    result["sha256"] = {
        str(p.relative_to(root)): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and p.suffix != ".part"
    }
    (root / "manifest.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    p = ArgumentParser()
    p.add_argument("job", type=Path)
    p.add_argument("destination", type=Path)
    p.add_argument("--no-compress", action="store_true")
    args = p.parse_args()
    print(
        deliver(args.job, args.destination, not args.no_compress).get(
            "compression", "no verified archive"
        )
    )
