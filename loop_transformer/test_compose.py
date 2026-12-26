import unittest

import mlx.core as mx
import numpy as np

from concepts import ConceptHead, interpret
from implicit import compile_profile
from compose import lighting, Direct


class TestComposition(unittest.TestCase):
    def test_relu(self):
        knots = [(-4, 0, 0), (0, -2, 2), (4, -1, 3), (7, 1, 1)]
        weights = np.array(compile_profile(knots))
        u = np.linspace(-4, 7, 200)
        v = np.maximum(u[:, None] - weights[:, 0], 0) @ weights[:, 1:]
        for i in (0, 1):
            np.testing.assert_allclose(v[:, i], np.interp(u, np.array(knots)[:, 0],
                                                           np.array(knots)[:, i+1]), atol=1e-6)

    def test_bindings(self):
        p = interpret('a beautiful girl on the beaches')
        self.assertEqual(p['place'], 'beach')
        self.assertEqual(p['actors'][0]['kind'], 'woman')
        self.assertIn('beautiful', p['unmapped'])
        self.assertEqual(interpret('a woman walking in the desert')['actors'], p['actors'])
        self.assertEqual(interpret('a woman in a red dress waving')['actors'][0]['verb'], 'wave')
        self.assertEqual(interpret('a man with a red shirt')['actors'][0]['clothing'], 'ff0000')
        with self.assertRaises(ValueError):
            interpret('a sleeping dragon')

    def test_pixel_controls(self):
        mx.set_default_device(mx.gpu)
        zero = mx.zeros((6,10,3))
        def frame(text, light=zero, t=0):
            return ConceptHead(text,42).frame(t,light,640,360).astype(float)
        land = frame('beach')
        full = frame('woman on beach')
        rgb = frame('woman on beach', lighting(Direct('small'),'woman on beach',42,2,4)[0])
        # Removing transformer tint preserves the body geometry, while removing
        # the manually bound actor erases the silhouette.
        self.assertGreater(np.abs(full - rgb).mean(), .05)
        self.assertGreater(np.abs(full - land).max(), 80)
        self.assertLess(np.abs(full - rgb).max(), 16)
        red = frame('woman standing in red dress on beach')
        blue = frame('woman standing in blue dress on beach')
        self.assertGreater((red[...,0] - blue[...,0]).max(), 150)
        self.assertGreater((blue[...,2] - red[...,2]).max(), 150)
        self.assertGreater(np.abs(full-frame('woman on beach', t=.4)).mean(), 1.)
        for prompt in ['birds above a boat at night','a man running left in the mountains',
                       'a woman waving in a meadow with a pine tree','palms on a beach at dawn']:
            self.assertGreater(frame(prompt).std(), 8.)


if __name__ == '__main__':
    unittest.main(verbosity=2)
