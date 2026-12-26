"""Legacy palette tests. Neither transformer launcher uses this module."""
import unittest

import mlx.core as mx
import numpy as np
from color_head import palette
from direct import GRID, interpolate


class LegacyPaletteTests(unittest.TestCase):
    def pair(self, prompt):
        logits = interpolate(palette(prompt, GRID), 0, 2)
        logits = interpolate(interpolate(logits, 1, 64), 2, 96)
        return np.array(mx.sigmoid(logits) * 255)

    def test_rgb(self):
        for c, name in enumerate(("red", "lime", "#0000ff")):
            a = self.pair(name)[0].mean((0,1))
            self.assertEqual(a.argmax(), c)
            self.assertGreater(a[c], 210)

    def test_location(self):
        for prompt, ch in (("red left blue right", 0), ("blue left red right", 2)):
            im = self.pair(prompt)[0]
            self.assertEqual(im[:, :24].mean((0,1)).argmax(), ch)
            self.assertEqual(im[:, -24:].mean((0,1)).argmax(), 2-ch)

    def test_motion(self):
        for word, sign in (("right", 1), ("left", -1)):
            frames = self.pair("red moving " + word + " on blue background")
            def center(frame):
                mass = np.maximum(frame[..., 0].astype(float) - frame[..., 2], 0).sum(0)
                return np.average(np.arange(frame.shape[1]), weights=mass)
            self.assertGreater(sign * (center(frames[1]) - center(frames[0])), 30)
