"""Fetch only pinned project release assets into private storage as the owner."""

import json
import os
from pathlib import Path
import hashlib
import shutil
import tempfile
import urllib.request
import argparse
import subprocess

RELEASES = {
    "TypeR-Studio-amd64.deb": (
        882341751,
        "71ee3fcaf59e9da5d12e4d9e41af233fdbc78b9018daf0965336f84c29f29160",
    ),
    "Fonts.7z": (
        884890203,
        "316fb38528c1b46a70bb8cdc04625ae1b11e1c56cab0b664e96455a7b23d5739",
    ),
    "172.docx": (
        884927072,
        "a7e0eb8538ca20e4bf3665697fab2847a411a698e7d08758329a1c27a77b40c1",
    ),
    "172.zip": (
        884943521,
        "0cfb1e46fb8073bc3869c3ebc6b524828f95a7c64141fd9916939906283c195c",
    ),
    "TypeR_Export.json": (
        884928062,
        "e43d5bf5e3be1e3ced59b87831a90e311cc156a6c51dab49b549c5f3791e9963",
    ),
}


def check(path, sha):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != sha:
            raise ValueError("Unexpected digest for " + path.name)


def fetch(folder, sample=False, token=None):
    folder.mkdir(exist_ok=True, parents=True, mode=0o700)
    for name, (ident, sha) in RELEASES.items():
        if not sample and name not in ("TypeR-Studio-amd64.deb", "Fonts.7z"):
            continue
        dest = folder / name
        if not dest.exists():
            url = f"https://api.github.com/repos/elomda357/typerElomda/releases/assets/{ident}"
            req = urllib.request.Request(
                url, headers={"Accept": "application/octet-stream"}
            )
            if token:
                req.add_unredirected_header("Authorization", "Bearer " + token)
            with tempfile.TemporaryDirectory(dir=folder) as tmp:
                part = Path(tmp) / name
                with (
                    urllib.request.urlopen(req, timeout=90) as resp,
                    part.open("xb") as f,
                ):
                    shutil.copyfileobj(resp, f)
                check(part, sha)
                part.rename(dest)
        check(dest, sha)
        print(name, "verified")
    if sample:
        ids = ["8qhbny", "om226f", "xq9rcr", "5xhc18", "vnhxes", "mvzjv1kt38beacm0"]
        doc = json.loads((folder / "TypeR_Export.json").read_text())
        doc["styles"] = [s for s in doc["styles"] if s.get("id") in ids]
        if len(doc["styles"]) != len(ids):
            raise ValueError("Unexpected sample preset")
        preset = folder / "172-profile.json"
        if not preset.exists():
            preset.write_text(json.dumps(doc))
    library = folder / "font-library"
    if not library.exists():
        with tempfile.TemporaryDirectory(dir=folder) as t:
            command = shutil.which("7zz") or shutil.which("7z")
            if not command:
                raise RuntimeError("7zip required")
            subprocess.run(
                [
                    command,
                    "e",
                    str(folder / "Fonts.7z"),
                    "-o" + t + "/faces",
                    "-aou",
                    "-ir!*.ttf",
                    "-ir!*.otf",
                    "-ir!*.ttc",
                ],
                stdout=subprocess.DEVNULL,
                check=True,
            )
            (Path(t) / "faces").rename(library)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--sample", action="store_true")
    p.add_argument("--folder", type=Path, default=Path("private"))
    opts = p.parse_args()
    fetch(opts.folder, opts.sample, os.environ.pop("TYPER_GITHUB_TOKEN", None))
