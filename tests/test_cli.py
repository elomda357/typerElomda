from contextlib import redirect_stdout, redirect_stderr
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from PIL import Image

from main import main
from src.assets import files, IMAGES, digest
from tests.synthetic import page


class CliTests(unittest.TestCase):
    def setUp(self):
        work = TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.out = self.root / "out"
        self.raw = self.root / "raw.png"
        self.script = self.root / "en.txt"
        self.profile = self.root / "type.json"
        self.profile.write_text('{"test":true}')
        self.script.write_text("Page 1\nB: one")
        Image.new("RGB", (100, 200), "white").save(self.raw)

    def invoke(self, *args):
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            return main([str(v) for v in args])

    def jobs(self):
        return list(self.out.glob("job-*"))

    def test_invalid(self):
        for data in [b"", b"version https://git-lfs.github.com/spec/v1\n", b"broken"]:
            self.raw.write_bytes(data)
            self.assertNotEqual(
                self.invoke("--input", self.raw, "--output", self.out, "--detect-only"),
                0,
            )
        self.assertEqual(self.invoke("--doctor", "--deb", self.raw), 2)

    def test_unsafe_archives(self):
        archive = self.root / "chapter.zip"
        for name in ["../escape.png", "/abs.png", "a\\b.jpg"]:
            with ZipFile(archive, "w") as z:
                z.writestr(name, b"x")
            with self.assertRaises(ValueError), files(archive, IMAGES):
                pass
        self.assertFalse((self.root / "escape.png").exists())

    def test_natural_order(self):
        archive = self.root / "chapter.zip"
        with ZipFile(archive, "w") as z:
            z.writestr("chapter/10.png", b"ten")
            z.writestr("chapter/2.png", b"two")
        with files(archive, IMAGES) as paths:
            self.assertEqual([p.read_bytes() for p in paths], [b"two", b"ten"])
        self.assertFalse(paths[0].exists())

    @patch("src.report.detect", return_value=[])
    def test_mismatch_resume_and_isolation(self, detector):
        args = [
            "--input",
            self.raw,
            "--output",
            self.out,
            "--translation",
            self.script,
            "--detect-only",
        ]
        self.assertEqual(self.invoke(*args), 3)
        job = self.jobs()[0]
        self.assertEqual(self.invoke(*args, "--resume", job), 3)
        self.assertEqual(len(self.jobs()), 2)
        self.assertEqual(detector.call_count, 1)
        (job / "page-0001" / "overlay.png").write_bytes(b"truncated")
        self.assertEqual(self.invoke(*args, "--resume", job), 3)
        self.assertEqual(detector.call_count, 2)
        self.script.write_text("B: updated")
        self.assertEqual(self.invoke(*args, "--resume", job), 3)
        self.assertEqual(detector.call_count, 3)

    def test_no_silent_export(self):
        with (
            patch("src.report.detect", return_value=[]),
            patch("main.font_names", return_value=["fixture"]),
        ):
            font = self.root / "font.ttf"
            font.write_bytes(b"test")
            self.assertEqual(
                self.invoke(
                    "--input",
                    self.raw,
                    "--translation",
                    self.script,
                    "--profile",
                    self.profile,
                    "--fonts",
                    font,
                    "--output",
                    self.out,
                ),
                5,
            )
        summary = json.loads((self.jobs()[0] / "qa.json").read_text())
        self.assertFalse(summary["exported"])
        self.assertEqual(summary["status"], "native_unavailable")
        self.assertFalse(list(self.out.rglob("*.zip")))

    @unittest.skipUnless(os.getenv("TEST_KOREAN_FONT"), "requires Korean font and OCR")
    def test_korean_zip(self):
        archive = self.root / "chapter.zip"
        buf = BytesIO()
        page().save(buf, format="PNG")
        with ZipFile(archive, "w") as z:
            for n in (2, 1):
                z.writestr(f"{n}.png", buf.getvalue())
        sha = digest(archive)
        self.script.write_text(
            "".join(f"Page {n}\nB: a\nB: b\nB: c\n//: d\n" for n in [1, 2])
        )
        self.assertEqual(
            self.invoke(
                "--input",
                archive,
                "--translation",
                self.script,
                "--output",
                self.out,
                "--debug",
                "--detect-only",
            ),
            3,
        )
        self.assertEqual(digest(archive), sha)
        job = self.jobs()[0]
        self.assertEqual(len(list(job.rglob("raw-*.png"))), 10)
        self.assertEqual(
            [p["proposed"] for p in json.loads((job / "qa.json").read_text())["pages"]],
            [4, 4],
        )

    @unittest.skipUnless(
        os.getenv("TEST_KOREAN_FONT"), "requires an installed test font"
    )
    def test_missing_font_variant(self):
        self.assertEqual(
            self.invoke(
                "--doctor",
                "--fonts",
                os.environ["TEST_KOREAN_FONT"],
                "--expect-font",
                "MissingFont-Variant",
            ),
            2,
        )

    @patch("src.report.detect", return_value=[])
    def test_directory_order_and_report(self, detector):
        chapter = self.root / "chapter"
        chapter.mkdir()
        Image.new("RGB", (110, 300)).save(chapter / "10.png")
        Image.new("RGB", (130, 150)).save(chapter / "2.jpg")
        self.assertEqual(
            self.invoke(
                "--input", chapter, "--detect-only", "--output", chapter / "out"
            ),
            2,
        )
        self.assertEqual(
            self.invoke("--input", chapter, "--detect-only", "--output", self.out), 0
        )
        info = json.loads((self.jobs()[0] / "qa.json").read_text())
        self.assertEqual(
            [p["dimensions"] for p in info["pages"]], [[130, 150], [110, 300]]
        )
