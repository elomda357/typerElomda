#!/usr/bin/env python3
"""Command-line entry point for the TypeR integration workbench."""

from argparse import ArgumentParser, BooleanOptionalAction
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import monotonic
from zipfile import BadZipFile
from PIL import Image
import cv2
from websockets.exceptions import WebSocketException

from src.assets import (
    IMAGES,
    FONTS,
    check,
    digest,
    files,
    font_names,
    open_page,
    package_info,
    profile_data,
)
from src.bridge import Electron
from src.detect import settings, DEFAULT_DETECTION
from src.native import run_native
from src.report import analyze, save_json
from src.script import read_script, parse, DEFAULT_MARKERS


def arguments(argv):
    parser = ArgumentParser(
        description="TypeR Studio chapter automation and Korean detection"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--doctor",
        action="store_true",
        help="check local dependencies and supplied assets",
    )
    mode.add_argument(
        "--probe",
        type=Path,
        metavar="EXECUTABLE",
        help="inspect a trusted local Electron renderer via Xvfb",
    )
    mode.add_argument(
        "--detect-only", action="store_true", help="analyze without editing"
    )
    for flag in ("input", "translation", "profile", "fonts", "output", "deb", "resume"):
        parser.add_argument("--" + flag, type=Path)
    parser.add_argument(
        "--expect-font",
        action="append",
        default=[],
        metavar="POSTSCRIPT_NAME",
        help="require an exact Fontconfig PostScript name (repeatable)",
    )
    parser.add_argument(
        "--typer", type=Path, help="trusted TypeR executable for native editing"
    )
    parser.add_argument(
        "--temizle",
        action="store_true",
        help="send pages to the external TypeR text detection service",
    )
    parser.add_argument(
        "--studio-defaults",
        action="store_true",
        help="explicitly use TypeR default typography for temporary tests",
    )
    parser.add_argument(
        "--frame-width",
        type=float,
        default=0.76,
        help="fraction of detected body width supplied to TypeR",
    )
    parser.add_argument(
        "--balloons-only",
        action="store_true",
        help="use bright and dark enclosed balloon detection",
    )
    parser.add_argument(
        "--page", type=int, help="process one page of a chapter, numbered from one"
    )
    parser.add_argument(
        "--proof",
        action="store_true",
        help="export partial proofs with unresolved non-dialogue entries and exit 3",
    )
    parser.add_argument(
        "--light-on-dark",
        action="store_true",
        help="use white text on dark balloons while retaining profile font and metrics",
    )
    parser.add_argument(
        "--preserve-textures",
        action="store_true",
        help="exclude textured dark balloons in proofs",
    )
    parser.add_argument(
        "--outlined-notes",
        action="store_true",
        help="try to locate isolated outlined ST notes on simple backgrounds",
    )
    parser.add_argument(
        "--isolate-pages",
        action="store_true",
        help="restart TypeR for each page, harmonize per page to bound memory",
    )
    parser.add_argument("--markers", type=Path, default=DEFAULT_MARKERS)
    parser.add_argument(
        "--letter-bands",
        type=int,
        metavar="WIDTH",
        help="opt-in horizontal dialogue proof detector at the given analysis width",
    )
    parser.add_argument("--config", type=Path, default=DEFAULT_DETECTION)
    parser.add_argument(
        "--debug", action="store_true", help="include full-resolution raw crops"
    )
    parser.add_argument(
        "--timeout", type=int, default=30, help="renderer startup timeout in seconds"
    )
    for option in (
        "auto-shape",
        "auto-fit",
        "style-specific-fit",
        "prefer-native-default-shape",
        "source-effects",
        "post-fit-shape",
        "final-center",
        "qa-crops",
    ):
        parser.add_argument("--" + option, action=BooleanOptionalAction, default=True)
    parser.add_argument(
        "--shape-candidate-limit", type=int, choices=(1, 2, 3), default=3
    )
    parser.add_argument(
        "--wide-dialogue",
        action="store_true",
        help="Compare first TextShapeR suggestions at multiple frame heights for isolated dialogue",
    )
    parser.add_argument("--sparse-max-scale", type=float, default=1.66)
    parser.add_argument("--normal-max-scale", type=float, default=1.24)
    parser.add_argument("--shout-max-scale", type=float, default=1.90)
    parser.add_argument("--min-scale", type=float, default=0.70)
    opts = parser.parse_args(argv)
    if not (
        0.25 <= opts.min_scale <= 1
        and 1 <= opts.sparse_max_scale <= 3
        and 1 <= opts.normal_max_scale <= 3
        and 1 <= opts.shout_max_scale <= 3
    ):
        parser.error("minimum scale must be 0.25–1 and maximum scales 1–3")
    if not 0 < opts.frame_width < 1:
        parser.error("frame width must lie between 0 and 1")
    if opts.temizle and (not opts.typer or opts.detect_only):
        parser.error("--temizle needs a native editing run with --typer")
    if opts.timeout < 1:
        parser.error("positive timeout required")
    if opts.expect_font and not opts.fonts:
        parser.error("--expect-font requires --fonts")
    if not (opts.doctor or opts.probe):
        if not opts.input or not opts.output:
            parser.error("--input and --output are required")
        if not opts.detect_only and not (
            opts.translation and (opts.studio_defaults or (opts.profile and opts.fonts))
        ):
            parser.error(
                "editing requires --translation and either --studio-defaults or --profile with --fonts"
            )
    return opts


def inspect_assets(args, stack):
    info = {}
    directory = None
    if args.deb:
        info["package"] = package_info(args.deb)
    if args.profile:
        profile_data(args.profile)
        info["profile"] = {"sha256": digest(args.profile), "schema_verified": False}
    if args.fonts:
        paths = stack.enter_context(files(args.fonts, FONTS))
        info["font_postscript_names"] = font_names(paths)
        missing = sorted(set(args.expect_font) - set(info["font_postscript_names"]))
        if missing:
            raise ValueError("missing exact font variants: " + ", ".join(missing))
        info["renderer_font_use_verified"] = False
        if args.probe or args.typer:
            directory = Path(stack.enter_context(tempfile.TemporaryDirectory()))
            for n, path in enumerate(paths):
                shutil.copyfile(path, directory / f"{n}{path.suffix}")
    return info, directory


def doctor(info, opts):
    required = ["tesseract", "fc-scan", "Xvfb", "xvfb-run", "xauth", "dpkg-deb"]
    deps = {name: bool(shutil.which(name)) for name in required}
    if deps["tesseract"]:
        langs = subprocess.run(
            ["tesseract", "--list-langs"], capture_output=True, text=True, timeout=10
        )
        deps["kor"] = langs.returncode == 0 and "kor" in langs.stdout.splitlines()
    if opts.input:
        with files(opts.input, IMAGES) as paths:
            info["pages"] = []
            for path in paths:
                with open_page(path) as im:
                    info["pages"].append({"size": im.size, "sha256": digest(path)})
    print(
        json.dumps(
            {"dependencies": deps, "assets": info, "native_editing_ready": False},
            indent=2,
        )
    )
    return 0 if all(deps.values()) else 4


def fingerprint(path, entries, cfg, debug):
    # Invalidate cached diagnostics when input, script, configuration or source changes.
    sources = sorted(Path(__file__).resolve().with_name("src").glob("*.py")) + [
        Path(__file__)
    ]
    return hashlib.sha256(
        repr((digest(path), entries, cfg, debug, [digest(p) for p in sources])).encode()
    ).hexdigest()


def restore(source, folder, key):
    if not source or not (source / "complete.json").is_file():
        return None
    try:
        previous = json.loads((source / "complete.json").read_text())
    except (ValueError, OSError):
        return None
    if (
        not isinstance(previous, dict)
        or previous.get("key") != key
        or not isinstance(previous.get("files"), dict)
    ):
        return None
    items = previous["files"]
    if not {"matching.json", "overlay.png"} <= items.keys():
        return None
    for name, value in items.items():
        if (
            Path(name).name != name
            or (source / name).is_symlink()
            or not (source / name).is_file()
            or digest(source / name) != value
        ):
            return None
    for name in items:
        shutil.copyfile(source / name, folder / name)
    return json.loads((folder / "matching.json").read_text())


def process(args, pages, cfg, info, font_dir):
    if args.input.is_dir() and args.output.resolve().is_relative_to(
        args.input.resolve()
    ):
        raise ValueError("choose an output folder outside the input directory")
    args.output.mkdir(exist_ok=True, parents=True)
    job = Path(tempfile.mkdtemp(prefix="job-", dir=args.output))
    print(f"Job {job}", flush=True)
    start = args.started
    summary = {
        "status": "running",
        "stages": {"inputs": monotonic() - start},
        "mode": "detection" if args.detect_only else "editing",
        "assets": info,
        "pages": [],
        "native_verified": False,
        "exported": False,
    }

    def log(message):
        with (job / "run.log").open("a") as f:
            print(f"{monotonic() - start:.3f}s {message}", file=f)
        print(message, flush=True)

    try:
        with files(args.input, IMAGES) as paths:
            if any(n > len(paths) for n in pages):
                raise ValueError("script includes a page beyond the input chapter")
            if args.page is not None:
                if not 1 <= args.page <= len(paths):
                    raise ValueError("page outside chapter")
                summary["source_page"] = args.page
                paths = [paths[args.page - 1]]
                pages = {1: pages.get(args.page, [])}
            review = False
            for number, path in enumerate(paths, 1):
                folder = job / f"page-{number:04}"
                folder.mkdir()
                entries = pages.get(number, [])
                key = fingerprint(
                    path, entries if args.translation else None, cfg, args.debug
                )
                report = restore(
                    args.resume / folder.name if args.resume else None, folder, key
                )
                reused = report is not None
                if not reused:
                    with open_page(path) as im:
                        report = analyze(
                            im,
                            entries if args.translation else None,
                            cfg,
                            folder,
                            args.debug,
                        )
                save_json(
                    folder / "complete.json",
                    {
                        "key": key,
                        "files": {p.name: digest(p) for p in folder.iterdir()},
                    },
                )
                if args.translation and number not in pages:
                    summary.setdefault("missing_script_pages", []).append(number)
                    review = True
                review |= bool(report["issues"])
                count = len(report["regions"])
                proposed = len(report["proposals"])
                summary["pages"].append(
                    {
                        "page": number,
                        "detected": count,
                        "proposed": proposed,
                        "entries": len(entries),
                        "reused": reused,
                        "issues": report["issues"],
                        "dimensions": report["dimensions"],
                    }
                )
                log(
                    f"Page {number}/{len(paths)} · {count} regions · {proposed}/{len(entries)} provisional matches"
                )
                save_json(job / "qa.json", summary)
            summary["stages"]["detection_matching_overlays"] = (
                monotonic() - start - summary["stages"]["inputs"]
            )
            if not args.detect_only and args.typer:
                return run_native(args, paths, pages, job, summary, log, font_dir)
        if not args.detect_only:
            summary["status"] = "native_unavailable"
            log(
                "Editing blocked. Supply --typer /path/to/typer-studio. No cleaning, typesetting or export performed."
            )
            return 5
        summary["status"] = "review" if review else "analyzed"
        log("Detection only. No edited images generated.")
        return 3 if args.translation and review else 0
    except BaseException as exc:
        summary["status"] = "failed"
        summary["error"] = type(exc).__name__
        if isinstance(exc, RuntimeError):
            summary["detail"] = str(exc)[:320]
        log(f"Stopped: {type(exc).__name__}")
        raise
    finally:
        summary["seconds"] = round(monotonic() - start, 3)
        save_json(job / "qa.json", summary)


def main(argv=None):
    args = arguments(argv)
    args.started = monotonic()
    try:
        with ExitStack() as stack:
            info, font_dir = inspect_assets(args, stack)
            pages = {}
            if args.translation:
                script = check(args.translation)
                if script.stat().st_size > 16 * 1024**2:
                    raise ValueError("script exceeds 16 MiB")
                pages = parse(read_script(script), args.markers)
                info["translation_counts"] = {
                    n: len(lines) for n, lines in pages.items()
                }
            cfg = settings(args.config)
            if args.letter_bands is not None:
                if (
                    not args.proof
                    or args.balloons_only
                    or not 400 <= args.letter_bands <= 1600
                ):
                    raise ValueError(
                        "--letter-bands requires --proof, width 400..1600, without --balloons-only"
                    )
                cfg["letter_bands"] = args.letter_bands
            if args.balloons_only:
                cfg["balloons_only"] = 1
            if args.outlined_notes:
                cfg["outlined_notes"] = 1
            if args.proof:
                cfg["proof"] = 1
                if args.preserve_textures:
                    cfg["preserve_textures"] = 1
            elif args.preserve_textures:
                raise ValueError("--preserve-textures requires --proof")
            if args.doctor:
                return doctor(info, args)
            if args.probe:
                with Electron(args.probe, args.timeout, font_dir) as app:
                    print(
                        json.dumps(
                            {
                                "assets": info,
                                "renderer": app.probe(),
                            },
                            indent=2,
                        )
                    )
                return 0
            return process(args, pages, cfg, info, font_dir)
    except (
        BadZipFile,
        ValueError,
        Image.DecompressionBombError,
        FileNotFoundError,
        SyntaxError,
    ) as error:
        print(f"Invalid input: {error}", file=sys.stderr)
        return 2
    except (
        OSError,
        RuntimeError,
        WebSocketException,
        subprocess.SubprocessError,
        MemoryError,
        cv2.error,
    ) as error:
        print(f"Processing failure: {error}", file=sys.stderr)
        return 4


if __name__ == "__main__":
    sys.exit(main())
