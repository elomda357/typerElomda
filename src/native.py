"""One isolated TypeR session processes a validated chapter."""

from dataclasses import asdict
import json
from pathlib import Path
import struct
from .bridge import Electron, BridgeError
from .profile import resolve_styles
from .report import save_json
from .validation import inspect_export, package_pngs


def verify_psd(path, width, height):
    with path.open("rb") as stream:
        header = stream.read(26)
    if (
        len(header) != 26
        or header[:6] != b"8BPS\x00\x01"
        or struct.unpack(">II", header[14:22]) != (height, width)
    ):
        raise BridgeError("invalid PSD signature or dimensions")


def run_native(args, paths, pages, job, summary, log, font_dir):
    work = []
    partial = False
    for n, path in enumerate(paths, 1):
        folder = job / f"page-{n:04}"
        matching = json.loads((folder / "matching.json").read_text())
        entries = pages.get(n, [])
        incomplete = bool(matching["unassigned"]) or len(matching["proposals"]) != len(
            entries
        )
        partial |= incomplete
        if not matching["proposals"] or (incomplete and not args.proof):
            log(f"Page {n} requires review. No editor operations started.")
            summary["status"] = "review"
            return 3
        tasks = [
            {
                "lightOnDark": args.light_on_dark,
                "entry": asdict(entries[p["entry"] - 1]),
                "region": matching["regions"][p["region"] - 1],
            }
            for p in matching["proposals"]
        ]
        work.append((path, folder, matching, tasks))
    if args.studio_defaults and (args.profile or args.fonts):
        raise ValueError("choose a TypeR profile with fonts or --studio-defaults")
    styles = {}
    if args.profile:
        prefixes = {
            task["entry"]["prefix"] for _, _, _, tasks in work for task in tasks
        }
        styles = resolve_styles(
            args.profile, prefixes, summary["assets"]["font_postscript_names"]
        )
        summary["assets"]["profile"]["schema_verified"] = True
    exported = []
    step = 1 if args.isolate_pages else len(work)
    for offset in range(0, len(work), step):
        exported.extend(
            render_batch(
                args,
                work[offset : offset + step],
                offset,
                summary,
                log,
                font_dir,
                styles,
            )
        )
        save_json(job / "qa.json", summary)
    package_pngs(exported, job / ("proof.zip" if partial else "chapter.zip"))
    summary.update(
        status="partial" if partial else "exported",
        native_verified=True,
        exported=True,
        typography="TypeR JSON style properties"
        if styles
        else "TypeR default font and size",
    )
    if partial:
        log("Partial proof only. Unassigned entries remain in matching.json")
        return 3
    return 0


def render_batch(args, work, offset, summary, log, font_dir, styles):
    log("Starting TypeR under Xvfb")
    with Electron(args.typer, args.timeout, font_dir) as app:
        probe = app.probe()
        if probe["scheme"] != "typer:" or not all(probe["native"].values()):
            raise BridgeError("TypeR editing interfaces unavailable")
        summary["renderer"] = probe
        app.evaluate(Path(__file__).with_name("editor.js").read_text())
        if styles:
            summary["loaded_styles"] = app.invoke("profile", styles)
            summary["assets"]["renderer_font_use_verified"] = True
        for n, (path, folder, matching, tasks) in enumerate(work, offset + 1):
            size = app.upload(path, "open", f"page-{n:04}{path.suffix.lower()}")
            if size != matching["dimensions"]:
                raise BridgeError("TypeR decoded page dimensions differ from input")
            if path.suffix.lower() in {".jpg", ".jpeg", ".webp"}:
                app.download(folder / "decoded.png", "png")
            page = summary["pages"][n - 1]
            if args.temizle:
                log(f"Page {n} · TypeR native network detection")
                page["detector"] = app.invoke("detect", max(1, args.timeout - 5) * 1000)
            else:
                page["detector"] = {
                    "source": "local balloon geometry"
                    if args.balloons_only
                    else "local OCR"
                }
            count = app.invoke("edit", tasks, args.frame_width)
            if count != len(tasks):
                raise BridgeError("missing TypeR layer")
            log(f"Page {n} · TypeR masked, cleaned and committed {count} native layers")
        result = app.invoke("harmonize")
        if args.isolate_pages:
            summary.setdefault("page_harmonization", []).append(result["harmonization"])
        else:
            summary["harmonization"] = result["harmonization"]
        log(f"Native harmonization read {result['harmonization']['read']} text layers")
        exported = []
        for index, (path, folder, matching, tasks) in enumerate(work):
            layers = result["pages"][index]
            if len(layers) != len(tasks):
                raise BridgeError("native layer count changed")
            app.invoke("select", index)
            png, psd = folder / "edited.png", folder / "editable.psd"
            app.download(png, "png")
            app.download(psd, "psd")
            verify_psd(psd, *matching["dimensions"])
            reopened = app.upload(psd, "readback", f"verification-{index}.psd")
            if reopened != len(layers):
                raise BridgeError("PSD layer verification failed")
            baseline = folder / "decoded.png"
            qa = inspect_export(
                baseline if baseline.exists() else path,
                png,
                matching,
                folder / "comparison",
            )
            save_json(folder / "native.json", layers)
            if qa["outside_proposed_bodies"] or any(
                not c["changed_pixels_in_body_box"] for c in qa["crops"]
            ):
                raise BridgeError(
                    f"Page {offset + index + 1} failed changed-pixel validation. Inspect comparison.json"
                )
            page = summary["pages"][offset + index]
            page.update(
                reopened_psd_text_layers=reopened,
                cleaned=len(layers),
                typeset=len(layers),
                exported=True,
                outside_changes=qa["outside_proposed_bodies"],
                png_sha256=qa["export_sha256"],
            )
            exported.append(png)
            log(
                f"Page {offset + index + 1} · PNG and PSD saved, dimensions and outside pixels verified"
            )
    return exported
