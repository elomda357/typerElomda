import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
from PIL import Image
from src.validation import inspect_export, package_pngs


class ComparisonTests(unittest.TestCase):
    def test_report_changed_pixels_and_byte_preservation(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            a, b = root / "a.png", root / "b.png"
            sample = Image.new("RGB", (64, 128))
            sample.save(a)
            sample.putpixel((12, 12), (255, 255, 255))
            sample.putpixel((31, 31), (255, 255, 255))
            sample.save(b)
            matching = {
                "dimensions": [64, 128],
                "proposals": [{"entry": 1, "region": 1}],
                "regions": [
                    {
                        "body": [10, 10, 20, 20],
                        "outline": [[10, 10], [19, 10], [19, 19], [10, 19]],
                    }
                ],
            }
            result = inspect_export(a, b, matching, root / "qa")
            self.assertEqual(result["outside_proposed_bodies"], 1)
            self.assertEqual(result["changed_pixels"], 2)
            with Image.open(root / "qa" / "entry-0001.png") as crop:
                self.assertEqual(crop.size, (20, 10))
            fast = inspect_export(a, b, matching, root / "minimal", crops_enabled=False)
            self.assertEqual(fast, result)
            self.assertFalse(list((root / "minimal").glob("*.png")))
            package_pngs([b, a], root / "test.zip")
            with ZipFile(root / "test.zip") as archive:
                self.assertEqual(archive.read("0001.png"), b.read_bytes())
                self.assertEqual(archive.read("0002.png"), a.read_bytes())
            Image.new("RGB", (63, 128)).save(b)
            with self.assertRaises(ValueError):
                inspect_export(a, b, matching, root / "qa2")
