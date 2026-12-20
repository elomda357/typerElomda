"""Exercise a supplied installation. No network detector is used by these tests."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from main import main
from src.profile import resolve_styles
from .make_chapter import build
from .synthetic import page


def style():
    return {
        "name": "External font",
        "prefixes": ["B:"],
        "textType": "inherit",
        "textProps": {
            "typeUnit": "pixelsUnit",
            "layerText": {
                "textStyleRange": [
                    {
                        "from": 0,
                        "to": 100,
                        "textStyle": {
                            "fontPostScriptName": "NanumGothic",
                            "fontName": "NanumGothic",
                            "fontStyleName": "Regular",
                            "size": 28,
                            "impliedFontSize": 28,
                            "horizontalScale": 90,
                            "verticalScale": 100,
                            "autoLeading": True,
                            "color": {"red": 0, "green": 0, "blue": 0},
                        },
                    }
                ],
                "paragraphStyleRange": [
                    {
                        "from": 0,
                        "to": 100,
                        "paragraphStyle": {
                            "alignment": "center",
                            "autoLeadingPercentage": 1.1,
                        },
                    }
                ],
            },
        },
    }


class ProfileTests(unittest.TestCase):
    def test_exact_and_unique(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "profile.json"
            s = style()
            path.write_text(json.dumps({"styles": [s]}))
            self.assertEqual(resolve_styles(path, {"B:"}, ["NanumGothic"]), {"B:": s})
            with self.assertRaises(ValueError):
                resolve_styles(path, {"P:"}, ["NanumGothic"])
            with self.assertRaises(ValueError):
                resolve_styles(path, {"B:"}, ["NanumGothicBold"])
            path.write_text(json.dumps({"styles": [s, s]}))
            with self.assertRaises(ValueError):
                resolve_styles(path, {"B:"}, ["NanumGothic"])


@unittest.skipUnless(
    os.getenv("TEST_TYPER") and os.getenv("TEST_KOREAN_FONT"),
    "requires TypeR Studio and NanumGothic",
)
class NativeTests(unittest.TestCase):
    def run_job(self, root, *args):
        with redirect_stdout(io.StringIO()):
            status = main(
                [
                    "--typer",
                    os.environ["TEST_TYPER"],
                    "--translation",
                    str(root / "script.txt"),
                    "--output",
                    str(root / "output"),
                    "--timeout",
                    "60",
                    *args,
                ]
            )
        job = next((root / "output").glob("job-*"))
        qa = json.loads((job / "qa.json").read_text())
        self.assertEqual(status, 0, qa)
        self.assertTrue(qa["native_verified"])
        self.assertTrue(all(p["outside_changes"] == 0 for p in qa["pages"]))
        self.assertTrue(
            all(p["entries"] == p["reopened_psd_text_layers"] for p in qa["pages"])
        )
        return job, qa

    def test_native_chapter(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            build(root)
            job, qa = self.run_job(
                root, "--input", str(root / "raw.zip"), "--studio-defaults"
            )
            self.assertEqual([p["typeset"] for p in qa["pages"]], [4, 3, 1, 1])
            self.assertEqual(qa["pages"][0]["detected"], 5)
            with ZipFile(job / "chapter.zip") as z:
                self.assertEqual(len(z.namelist()), 4)
                self.assertIsNone(z.testzip())
            self.assertGreater(qa["stages"]["psd_check"], 0)
            self.assertGreater(qa["renderer_ms"][0]["generation"], 0)
            self.assertGreater(qa["renderer_ms"][0]["evaluation"], 0)
            fits = []
            methods = set()
            for path in job.glob("page-*/native.json"):
                for item in json.loads(path.read_text()):
                    self.assertEqual(item["font"], "WildjessNormal")
                    if fit := item.get("fit"):
                        fits.append(fit)
                        self.assertIn(item["center"]["mode"], {"opened", "placement"})
                        self.assertIn("postFit", fit)
                        if fit["postFit"]:
                            self.assertEqual(fit["rank"], 1)
                            self.assertTrue(fit["attempts"])
                        self.assertGreaterEqual(fit["finalSlack"], 0)
                        self.assertLessEqual(fit["generated"], 3)
                        self.assertAlmostEqual(
                            item["size"], fit["targetSize"], places=2
                        )
                        selected = next(
                            c for c in fit["candidates"] if c["rank"] == fit["rank"]
                        )
                        self.assertTrue(selected["safe"])
                        self.assertEqual(
                            selected["lines"], [s.strip() for s in item["lines"]]
                        )
                    methods.update(m["mode"] for m in item["masks"])
            self.assertTrue(any(f["rank"] > 0 for f in fits))
            self.assertEqual(
                methods, {"fillPlain", "fillPlain-gradient", "TypeRInpaint.inpaint"}
            )

    def test_wide_dialogue_preserves_wording_and_connected_bodies(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            page().save(root / "raw.png")
            lines = ["How could this happen so quickly?", "Ready?", "Wait.", "For me!"]
            (root / "script.txt").write_text(
                "\n".join(("B: " if i < 3 else "//: ") + s for i, s in enumerate(lines))
            )
            job, qa = self.run_job(
                root,
                "--input",
                str(root / "raw.png"),
                "--studio-defaults",
                "--wide-dialogue",
                "--min-scale",
                "0.45",
            )
            self.assertTrue(qa["settings"]["wideDialogue"])
            records = json.loads((job / "page-0001/native.json").read_text())
            self.assertEqual([" ".join(r["lines"]) for r in records], lines)
            for i, rec in enumerate(records):
                fit = rec["fit"]
                self.assertGreaterEqual(fit["finalSlack"], 0)
                self.assertAlmostEqual(rec["size"], fit["targetSize"], places=2)
                if i >= 2:
                    self.assertNotIn("wideDialogue", fit)
                    continue
                self.assertEqual(fit["rank"], 1)
                info = fit["wideDialogue"]
                self.assertGreater(info["probes"], 0)
                self.assertLessEqual(info["probes"], 28)
                self.assertGreaterEqual(rec["size"], 0.91 * info["initialSize"] - 0.001)

    def test_external_profile(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            page().save(root / "raw.png")
            (root / "script.txt").write_text(
                "B: Hello.\nB: Welcome.\nB: A new day!\n//: Let us go."
            )
            (root / "profile.json").write_text(json.dumps({"styles": [style()]}))
            with ZipFile(root / "fonts.zip", "w") as z:
                z.write(os.environ["TEST_KOREAN_FONT"], "font.ttf")
            job, qa = self.run_job(
                root,
                "--input",
                str(root / "raw.png"),
                "--fonts",
                str(root / "fonts.zip"),
                "--profile",
                str(root / "profile.json"),
            )
            self.assertEqual(qa["loaded_styles"][0]["source"], "local")
            for item in json.loads((job / "page-0001/native.json").read_text()):
                self.assertEqual(item["font"], "NanumGothic")
                self.assertEqual(item["horizontalScale"], 90)
                self.assertEqual(item["leading"], 1.1)

    def test_isolated_partial_chapter(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for number in (1, 2):
                page().save(root / f"{number}.png")
            script = root / "script.txt"
            script.write_text(
                "".join(
                    f"Page {n}\nB: Hello.\nB: Welcome.\nB: A new day!\n//: Let us go.\nSFX: Boom!\n"
                    for n in (1, 2)
                )
            )
            with TemporaryDirectory() as jobs:
                out = Path(jobs)
                with redirect_stdout(io.StringIO()):
                    status = main(
                        [
                            "--input",
                            str(root),
                            "--typer",
                            os.environ["TEST_TYPER"],
                            "--translation",
                            str(script),
                            "--output",
                            str(out),
                            "--timeout",
                            "90",
                            "--studio-defaults",
                            "--isolate-pages",
                            "--proof",
                        ]
                    )
                job = next(out.glob("job-*"))
                report = json.loads((job / "qa.json").read_text())
                self.assertEqual(status, 3, report)
                self.assertEqual(report["status"], "partial")
                self.assertEqual(len(report["page_harmonization"]), 2)
                self.assertEqual(
                    [p["reopened_psd_text_layers"] for p in report["pages"]], [4, 4]
                )
                self.assertFalse((job / "chapter.zip").exists())
                from src.pack import package

                review = out / "review"
                self.assertEqual(package(job, review), 3)
                with ZipFile(review / "proof-layers.zip") as z:
                    self.assertEqual(z.namelist(), ["0001.psd", "0002.psd"])
                with ZipFile(review / "proof-qa.zip") as z:
                    self.assertIn("0002/entry-0004.png", z.namelist())
                with ZipFile(job / "proof.zip") as z:
                    self.assertEqual(z.namelist(), ["0001.png", "0002.png"])
                for n in [1, 2]:
                    match = json.loads(
                        (job / f"page-{n:04}" / "matching.json").read_text()
                    )
                    self.assertEqual(match["unassigned"], [5])

    def test_native_fx_roundtrip(self):
        # Isolate serialization from detection. Inputs come from the separate
        # known-width, known-glow appearance fixtures, not from chapter art.
        from tests.test_appearance import art
        from src.appearance import estimate
        from unittest.mock import patch

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            page().save(root / "raw.png")
            (root / "script.txt").write_text(
                "B: Hello.\nB: Welcome.\nB: A new day!\n//: Let us go."
            )
            looks = [
                estimate(*art(2)),
                estimate(*art("glow")),
                estimate(*art(3)),
                estimate(*art(0)),
            ]
            with patch("src.native.estimate", side_effect=looks):
                job, qa = self.run_job(
                    root, "--input", str(root / "raw.png"), "--studio-defaults"
                )
            rows = json.loads((job / "page-0001/native.json").read_text())
            self.assertEqual(rows[0]["stroke"]["size"], 2)
            self.assertTrue(rows[1]["effects"]["outerGlow"]["enabled"])
            self.assertEqual(rows[2]["stroke"]["size"], 3)
