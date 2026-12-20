import unittest
from pathlib import Path
from PIL import Image, ImageDraw
from src.appearance import band_ink
from src.letterbands import associate, locate
from src.script import parse
from src.stage import folder_styles


class BandsTests(unittest.TestCase):
    def setUp(self):
        self.image = Image.new("RGB", (800, 600), "white")
        draw = ImageDraw.Draw(self.image)
        for y in (160, 210):
            for x in range(310, 500, 19):
                draw.rectangle((x, y, x + 6, y + 34), fill="black")

    def test_geometry_and_scale(self):
        a = locate(self.image)
        b = locate(self.image.resize((1600, 1200)))
        self.assertEqual(len(a), 1)
        self.assertEqual(len(b), 1)
        self.assertTrue(all(abs(x * 2 - y) < 4 for x, y in zip(a[0].text, b[0].text)))
        self.assertTrue(a[0].bands)
        self.assertEqual(len(a[0].spans), 2)

    def test_no_forced_count_and_no_unverified_notes(self):
        regions = locate(self.image)
        self.assertTrue(regions)
        entries = parse('"": First\n"": Second')[1]
        _, pairs, issues = associate(entries, regions, self.image, 800)
        self.assertEqual(pairs, [])
        self.assertTrue(issues)
        entries = parse('"": First\nST: Missing')[1]
        _, pairs, issues = associate(entries, regions, self.image, 800)
        self.assertEqual([p["entry"] for p in pairs], [1])
        self.assertIn("entry 2", issues[0])

    def test_profile_markers_and_connected(self):
        result = parse(
            "=== PAGE 1 ===\n<>: Mission\n$$: Stop\n//: now",
            Path(__file__).parents[1] / "config/teacher.json",
        )[1]
        self.assertEqual([e.prefix for e in result], ["<>:", "$$:", "$$:"])
        self.assertEqual(result[-1].previous, 2)

    def test_folder_ambiguity(self):
        d = dict(
            folders=[dict(name="abc", id="a")],
            styles=[dict(id="s", folder="a", prefixes=["B:", "C:"])],
        )
        self.assertEqual(folder_styles(d, "abc", ["B:", "C:"]), ["s"])
        d["styles"].append(dict(id="t", folder="a", prefixes=["C:"]))
        with self.assertRaises(ValueError):
            folder_styles(d, "abc", ["C:"])

    def test_gradient_and_reversed_ink(self):
        im = Image.new("RGB", (120, 60), "white")
        draw = ImageDraw.Draw(im)
        for y in (0, 20, 40):
            draw.rectangle((5, y, 27, y + 17), fill=(26, 30, 65 + y))
        r = dict(
            text=(0, 0, 120, 60),
            spans=[(0, y, 120, y + 20) for y in (0, 20, 40)],
            category="bubble",
            evidence="light",
        )
        self.assertEqual(band_ink(im, r)["gradient"]["bottom"]["b"], 105)
        r["evidence"] = "dark"
        self.assertIsNone(band_ink(im, r))
