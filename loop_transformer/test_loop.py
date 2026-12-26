import unittest
import numpy as np
from language import continue_text, poem
from loop import LoopTransformer, build_weights, mx
from visual import Renderer


class Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = LoopTransformer()

    def test_weight_identity(self):
        expected = build_weights()
        self.assertEqual(set(self.model.w), set(expected))
        for key, value in expected.items():
            self.assertTrue(mx.array_equal(value, self.model.w[key]).item())

    def test_recurrence(self):
        plan, _, trace = self.model.encode("aurora")
        self.assertEqual(trace[0]["hour"], "dusk")
        self.assertEqual(trace[1]["hour"], "night")
        self.assertEqual(trace[2]["orb"], "moon")
        self.assertEqual(plan["sky"], "aurora")

    def test_override_and_miss(self):
        plan, _, _ = self.model.encode("desert lake")
        self.assertEqual(plan["water"], "lake")
        with self.assertRaises(ValueError):
            self.model.encode("unrecognized")

    def test_text(self):
        plan, _, _ = self.model.encode("fox")
        self.assertEqual(len(poem(plan, 7).splitlines()), 4)
        self.assertEqual(continue_text("Sand turns to glass.", "Sand", 4, 42), "Sand turns to glass.")

    def test_frames(self):
        for prompt in ("cartoon balloon lake", "ocean dawn", "snow aurora", "planet dunes"):
            plan, _, _ = self.model.encode(prompt)
            r = Renderer(plan, 3)
            first = r.frame(320, 180, 0)
            self.assertGreater(first.std(), 8)
            np.testing.assert_array_equal(first, r.frame(320, 180, 0))
            self.assertFalse(np.array_equal(first, r.frame(320, 180, 1)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
