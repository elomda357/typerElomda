import unittest
import numpy as np
from PIL import Image
from src.appearance import estimate


def art(kind):
    y, x = np.indices((128, 256))
    d = np.min(
        [
            np.hypot(np.maximum(abs(x - i) - 5, 0), np.maximum(abs(y - 64) - 27, 0))
            for i in range(45, 226, 30)
        ],
        axis=0,
    )
    im = np.full((128, 256, 3), [125, 140, 155], dtype=np.float32)
    if kind == "glow":
        glow = np.exp(-d / 3.5)[..., None]
        im = im * (1 - glow) + np.array([255, 20, 0]) * glow
    else:
        im[d <= kind] = [0, 0, 0]
    im[d == 0] = [255, 255, 255]
    return Image.fromarray(im.astype(np.uint8)), {"text": [36, 33, 235, 96]}


class EffectsTests(unittest.TestCase):
    def test_stroke_width(self):
        for width in [2, 3, 4]:
            look = estimate(*art(width))
            self.assertEqual(look["stroke"]["size"], width)
            self.assertEqual(look["fill"]["r"], 255)

    def test_glow(self):
        look = estimate(*art("glow"))
        self.assertIn("glow", look)
        self.assertNotIn("stroke", look)

    def test_gradient(self):
        page, region = art(0)
        data = np.array(page)
        for i, row in enumerate(data):
            row[row[:, 0] == 255] = [int(i * 1.4), 0, 0]
        g = estimate(Image.fromarray(data), region)["gradient"]
        self.assertGreater(g["bottom"]["r"] - g["top"]["r"], 60)

    def test_flat(self):
        self.assertEqual(estimate(*art(0))["source"], "profile")
