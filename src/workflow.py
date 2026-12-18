"""The same trusted local entry point for Linux, the notebook and Discord."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from .assets import FONTS, files, check, digest, profile_data
from .script import read_script, parse, DEFAULT_MARKERS
from .delivery import deliver

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BINARY = ROOT / "private/dist/opt/TypeR-Studio/typer-studio"


def scan(paths):
    index = {}
    paths = sorted(
        p.resolve() for p in paths if p.suffix.lower() in FONTS and not p.is_symlink()
    )
    for i in range(0, len(paths), 64):
        chunk = paths[i : i + 64]
        if any(set(str(p)) & set("\n\t\r") for p in chunk):
            raise ValueError("invalid font path")
        result = subprocess.run(
            ["fc-scan", "--format", "%{postscriptname}\\t%{file}\\n", *chunk],
            timeout=60,
            capture_output=True,
            text=True,
            check=True,
        )
        hashes = {}
        for row in result.stdout.splitlines():
            face, _, name = row.partition("\t")
            if not face:
                continue
            p = Path(name)
            if p not in chunk:
                raise ValueError("unknown font resource")
            if p not in hashes:
                hashes[p] = digest(check(p))
            index.setdefault(face, {})[hashes[p]] = str(p)
    return index


def index_library(library, destination):
    index = scan(p for p in library.rglob("*") if p.is_file())
    if not index:
        raise ValueError("Empty font library")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=destination.parent, mode="w", delete=False
    ) as f:
        json.dump(index, f)
    os.replace(f.name, destination)
    return len(index)


def prepare(
    profile, translation, index, stage, extra=None, ids=(), markers=DEFAULT_MARKERS
):
    required = {
        e.prefix
        for items in parse(read_script(translation), markers).values()
        for e in items
        if e.kind != "effect"  # protected artwork in proof mode
    }
    doc = profile_data(profile)
    styles = doc["styles"]
    chosen = []
    wanted = set()
    for key in sorted(required):
        matches = [s for s in styles if key in s.get("prefixes", [])]
        if len(matches) > 1 and ids:
            matches = [s for s in matches if s.get("id") in ids]
        if len(matches) != 1:
            raise ValueError(
                f"Expected one preset for {key}. Select IDs or export only that style."
            )
        style = matches[0]
        if style not in chosen:
            chosen.append(style)
        for run in style["textProps"]["layerText"]["textStyleRange"]:
            wanted.add(run["textStyle"]["fontPostScriptName"])
    doc["styles"] = chosen
    stage.mkdir(mode=0o700)
    faces = stage / "faces"
    faces.mkdir()
    registry = json.loads(index.read_text())

    def copy(extra_index):
        missing = []
        copied = set()
        for name in sorted(wanted):
            choices = {**registry.get(name, {}), **extra_index.get(name, {})}
            if not choices:
                missing.append(name)
                continue
            if len(choices) != 1:
                raise ValueError("Conflicting font face " + name)
            sha, path = next(iter(choices.items()))
            path = Path(path)
            if sha in copied:
                continue
            if digest(path) != sha:
                raise ValueError("Rebuild the changed font library")
            shutil.copyfile(path, faces / (sha + path.suffix.lower()))
            copied.add(sha)
        if missing:
            raise ValueError("Missing fonts: " + ", ".join(missing))

    if extra:
        with files(extra, FONTS) as paths:
            copy(scan(paths))
    else:
        copy({})
    (stage / "profile.json").write_text(json.dumps(doc, ensure_ascii=False))
    return sorted(wanted)


def run(
    raw,
    translation,
    profile,
    index,
    work,
    extra=None,
    ids=(),
    binary=DEFAULT_BINARY,
    markers=DEFAULT_MARKERS,
    compress=True,
):
    work = work.resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    stage = work / "chosen"
    names = prepare(profile, translation, index, stage, extra, ids, markers)
    print("Validated faces", ", ".join(names), flush=True)
    result = subprocess.run(
        [
            ROOT / "scripts/launch.sh",
            "--typer",
            binary.resolve(),
            "--input",
            raw.resolve(),
            "--translation",
            translation.resolve(),
            "--profile",
            stage / "profile.json",
            "--fonts",
            stage / "faces",
            "--markers",
            markers.resolve(),
            "--output",
            work / "jobs",
            "--timeout",
            "200",
            "--balloons-only",
            "--isolate-pages",
            "--light-on-dark",
            "--proof",
            "--outlined-notes",
        ],
        cwd=ROOT,
    )
    if result.returncode not in (0, 3):
        raise RuntimeError(f"Renderer exit {result.returncode}")
    (job,) = list((work / "jobs").glob("job-*"))
    return deliver(job, work / "delivery", compress)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", type=Path, required=True)
    parser.add_argument("--library", type=Path)
    parser.add_argument("--extra", type=Path)
    parser.add_argument("--ids", nargs="*", default=[])
    parser.add_argument("--markers", type=Path, default=DEFAULT_MARKERS)
    parser.add_argument("--no-compress", action="store_true")
    for name in ("raw", "translation", "profile", "work"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if args.library:
        print("Indexed", index_library(args.library, args.index), "faces")
    if not args.raw and args.library:
        return 0
    if not all([args.raw, args.translation, args.profile, args.work]):
        parser.error("Provide raw, translation, profile and a new work path")
    result = run(
        args.raw,
        args.translation,
        args.profile,
        args.index,
        args.work,
        args.extra,
        args.ids,
        markers=args.markers,
        compress=not args.no_compress,
    )
    print(result["status"], args.work / "delivery")
    return 3 if result["status"] == "partial" else 0


if __name__ == "__main__":
    raise SystemExit(main())
