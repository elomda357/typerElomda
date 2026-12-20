from dataclasses import replace
import os
import unittest
from src.script import parse
from src.regions import match, Region
from src.detect import settings, detect
from tests.synthetic import page, mixed_page

CFG = settings()


def bubble(x, y, **kwargs):
    return replace(
        Region(
            (x + 10, y + 10, x + 30, y + 30), (x, y, x + 60, y + 60), [], 0.9, "bubble"
        ),
        **kwargs,
    )


class MatchTests(unittest.TestCase):
    def test_row_order_and_sfx(self):
        regions = [bubble(90, 0), bubble(0, 20), bubble(0, 120, category="sfx")]
        order, pairs, errors = match(parse("B: first\nP: second")[1], regions, CFG)
        self.assertEqual(order, [regions[1], regions[0], regions[2]])
        self.assertEqual([p["region"] for p in pairs], [1, 2])
        self.assertFalse(errors)

    def test_ambiguity(self):
        for regions in [
            [bubble(0, 0, confidence=0.3)],
            [bubble(0, 0, category="rectangle")],
            [bubble(0, 0), bubble(100, 100)],
            [],
            [bubble(0, 0, category="sfx")],
        ]:
            _, pairs, errors = match(parse("B: hello")[1], regions, CFG)
            self.assertFalse(pairs)
            self.assertTrue(errors)

    def test_connected(self):
        entries = parse("P: first\n//: second")[1]
        for group, expected in [(None, 0), (3, 2)]:
            _, pairs, _ = match(
                entries, [bubble(0, 0, group=3), bubble(0, 60, group=group)], CFG
            )
            self.assertEqual(len(pairs), expected)

    @unittest.skipUnless(
        os.getenv("TEST_KOREAN_FONT"), "set TEST_KOREAN_FONT with Korean OCR installed"
    )
    def test_real_ocr_on_synthetic_strip(self):
        im = page()
        entries = parse("B: one\nB: two\nB: three\n//: four")[1]
        order, pairs, errors = match(entries, detect(im, CFG), CFG)
        self.assertEqual(
            [i.category for i in order],
            ["bubble", "bubble", "outside", "bubble", "bubble"],
        )
        self.assertEqual([p["region"] for p in pairs], [1, 2, 4, 5])
        self.assertEqual(len(errors), 1)
        self.assertLess(order[0].text[0], order[1].text[0])
        self.assertTrue(order[-1].group)
        self.assertEqual(order[-1].group, order[-2].group)
        self.assertGreater(order[-1].text[1], 2048)

    @unittest.skipUnless(os.getenv("TEST_KOREAN_FONT"), "requires Korean font and OCR")
    def test_vertical_and_colored(self):
        entries = parse("[]: a\nB: b\nB: c")[1]
        order, pairs, errors = match(entries, detect(mixed_page(), CFG), CFG)
        self.assertFalse(errors)
        self.assertEqual(len(pairs), 3)
        self.assertEqual(order[0].category, "rectangle")
        box = order[1].text
        self.assertGreater(box[3] - box[1], 3 * (box[2] - box[0]))
        self.assertEqual(order[1].evidence.replace(" ", ""), "안녕하세요")
