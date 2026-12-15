"""Bounded input handling. Treat archives and filenames as untrusted."""

from contextlib import contextmanager
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image

IMAGES = {".png", ".jpg", ".jpeg", ".webp"}
FONTS = {".otf", ".ttf", ".ttc", ".otc"}
MAX_BYTES = 1024**3
MAX_FILES = 2000
MAX_PIXELS = 60_000_000
MAX_SIDE = 100_000


def check(path):
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f"missing or empty file: {path.name}")
    with path.open("rb") as f:
        if f.read(100).startswith(b"version https://git-lfs.github.com/spec/v1"):
            raise ValueError(f"LFS pointer instead of content: {path.name}")
    return path


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def natural(name):
    return [
        int(s) if s.isdecimal() else s.casefold() for s in re.split(r"(\d+)", str(name))
    ]


@contextmanager
def files(source, extensions):
    with TemporaryDirectory(prefix="typer-input-") as temp:
        root = Path(temp)
        if source.is_symlink():
            raise ValueError("input symlinks are unsupported")
        if source.is_dir():
            paths = []
            for path in source.rglob("*"):
                if path.is_symlink():
                    raise ValueError("directory contains symlinks")
                if path.is_file() and path.suffix.lower() in extensions:
                    paths.append(path)
            paths.sort(key=lambda p: natural(p.relative_to(source)))
        elif check(source).suffix.lower() == ".zip":
            paths = []
            with ZipFile(source) as z:
                seen = set()
                total = 0
                if len(z.infolist()) > MAX_FILES:
                    raise ValueError("too many ZIP members")
                for item in sorted(z.infolist(), key=lambda i: natural(i.filename)):
                    name = PurePosixPath(item.filename)
                    if (
                        name.is_absolute()
                        or ".." in name.parts
                        or "\\" in item.filename
                        or stat.S_ISLNK(item.external_attr >> 16)
                        or item.flag_bits & 1
                    ):
                        raise ValueError("unsafe, linked or encrypted ZIP member")
                    if (
                        item.is_dir()
                        or "__MACOSX" in name.parts
                        or name.name.startswith("._")
                    ):
                        continue
                    if name.suffix.lower() not in extensions:
                        continue
                    key = str(name).casefold()
                    if key in seen:
                        raise ValueError("duplicate ZIP member")
                    seen.add(key)
                    total += item.file_size
                    if total > MAX_BYTES:
                        raise ValueError("uncompressed input exceeds 1 GiB")
                    path = root / f"{len(paths):06}{name.suffix.lower()}"
                    with z.open(item) as src, path.open("xb") as dst:
                        shutil.copyfileobj(src, dst)
                    paths.append(path)
        else:
            paths = [source] if source.suffix.lower() in extensions else []
        if (
            not paths
            or len(paths) > MAX_FILES
            or sum(check(p).stat().st_size for p in paths) > MAX_BYTES
        ):
            raise ValueError("empty, unsupported or oversized input")
        yield paths


def open_page(path):
    with Image.open(path, formats=["JPEG", "PNG", "WEBP"]) as im:
        if (
            im.width * im.height > MAX_PIXELS
            or max(im.size) > MAX_SIDE
            or getattr(im, "n_frames", 1) != 1
        ):
            raise ValueError("oversized or animated image")
        im.verify()
    with Image.open(path) as im:
        if im.getexif().get(274, 1) != 1:
            raise ValueError("nonstandard EXIF orientation needs explicit handling")
    with Image.open(path) as im:
        im.load()
        return im.convert("RGB")


def profile_data(path):
    if check(path).stat().st_size > 16 * 1024**2:
        raise ValueError("oversized profile")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, (dict, list)) or not data:
        raise ValueError("expected a nonempty JSON profile")
    return data


def font_names(paths):
    names = set()
    for path in paths:
        scanned = subprocess.run(
            ["fc-scan", "--format", "%{postscriptname}\\n", str(path.resolve())],
            timeout=10,
            text=True,
            capture_output=True,
        )
        variants = set(filter(None, scanned.stdout.splitlines()))
        if scanned.returncode or not variants:
            raise ValueError(f"unreadable font or missing PostScript name: {path.name}")
        names.update(variants)
    return sorted(names)


def package_info(path):
    check(path)

    def deb(*args):
        result = subprocess.run(
            ["dpkg-deb", *args], capture_output=True, text=True, timeout=60
        )
        if result.returncode:
            raise ValueError("invalid Debian package")
        return result.stdout

    meta = deb(
        "-f", str(path.resolve()), "Package", "Version", "Architecture", "Depends"
    )
    if "Architecture: amd64" not in meta.splitlines():
        raise ValueError("expected amd64 Debian package")
    contents = deb("-c", str(path.resolve()))
    return {
        "metadata": meta,
        "sha256": digest(path),
        "candidates": [
            line.split(maxsplit=5)[-1]
            for line in contents.splitlines()
            if line.endswith((".asar", ".desktop"))
            or (line.startswith("-") and line[3] == "x" and "typer" in line.lower())
        ][:50],
    }
