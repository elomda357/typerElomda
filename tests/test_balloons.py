import unittest
from PIL import Image, ImageDraw
from src.balloons import detect_balloons, title_pair
from src.detect import settings
from src.regions import match, Region
from src.script import parse


class BalloonTests(unittest.TestCase):
    def test_body_excludes_tail_and_keeps_ink_rows(self):
        im = Image.new("RGB", (500, 800), "#777777")
        draw = ImageDraw.Draw(im)
        for y, paper, ink in [(150, "white", "black"), (550, "black", "white")]:
            draw.ellipse((120, y - 105, 380, y + 105), fill=paper)
            draw.polygon([(230, y + 80), (270, y + 80), (255, y + 170)], fill=paper)
            for x in range(200, 301, 25):
                draw.rectangle((x, y - 14, x + 7, y + 14), fill=ink)
        found = detect_balloons(im, settings())
        self.assertEqual([r.evidence for r in found], ["light", "dark"])
        for r, y in zip(found, [150, 550]):
            self.assertLess(abs(r.anchor[1] - y), 5)
            self.assertEqual(len(r.spans), 29)

    def test_partial_uses_only_invariant_assignments(self):
        entries = parse("B: one\n//: next\n:: A\n:: B\nB: two\n//: end")[1]
        regions = [
            Region((0, i, 1, i + 1), (0, i, 2, i + 1), [], 0.99, "bubble", g)
            for i, g in enumerate([1, 1, None, 2, 2])
        ]
        cfg = dict(settings(), balloons_only=1)
        self.assertFalse(match(entries, regions, cfg)[1])
        _, pairs, issues = match(entries, regions, dict(cfg, proof=1))
        self.assertEqual([p["entry"] for p in pairs], [1, 2, 5, 6])
        self.assertEqual(len(issues), 2)

    def test_title_card_requires_both_ornaments_and_rule(self):
        im = Image.new("RGB", (600, 480), "black")
        draw = ImageDraw.Draw(im)
        for y, w, h in [(50, 100, 8), (75, 90, 25), (115, 100, 8), (175, 170, 28)]:
            draw.rectangle((300 - w // 2, y, 300 + w // 2, y + h), fill="white")
        self.assertEqual(title_pair(im), [])
        draw.rectangle((150, 220, 450, 225), fill="white")
        self.assertEqual([r.text[1] for r in title_pair(im)], [75, 175])

    def test_proof_preserves_outside_entry_numbers(self):
        entries = parse("B: first\nST: note\nB: last")[1]
        regions = [
            Region((0, i, 1, i + 1), (0, i, 2, i + 1), [], 0.99, "bubble")
            for i in range(2)
        ]
        self.assertEqual(
            [p["entry"] for p in match(entries, regions, dict(settings(), proof=1))[1]],
            [1, 3],
        )

    def test_display_art_requires_a_shout_and_cannot_be_cleaned(self):
        regions = [
            Region((0, i, 1, i + 1), (0, i, 2, i + 1), [], 0.99, category)
            for i, category in enumerate(["bubble", "display", "bubble"])
        ]
        cfg = dict(settings(), balloons_only=1, proof=1)
        entries = parse("B: one\n:: shout!\nB: two")[1]
        self.assertEqual([p["region"] for p in match(entries, regions, cfg)[1]], [1, 3])
        self.assertFalse(match(entries, regions, dict(cfg, proof=0))[1])
        self.assertFalse(
            match(parse("B: one\nB: unexpected\nB: two")[1], regions, cfg)[1]
        )
