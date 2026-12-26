import unittest

import numpy as np
from direct import Direct, GRID, mx
from tokenizer import tokenize, MAX_TOKENS, BYTES_PER_PIECE


class TokenizerTests(unittest.TestCase):
    def test_roundtrip(self):
        for text in ("  Zürich\t☔️\n一支铅笔在桌上旋转。", "x"*2049, "🪐𐐷?", "e\u0301—é",
                     "长"*21, "abc"*5+"𐐷", "foo\x00bar", "عربيّة"):
            pieces = tokenize(text)
            self.assertEqual(text, "".join(pieces))
            self.assertTrue(all(1 <= len(piece.encode()) <= BYTES_PER_PIECE for piece in pieces))

    def test_limits(self):
        self.assertEqual(len(tokenize("!" * MAX_TOKENS)), MAX_TOKENS)
        for prompt in ("", "   ", "!"*(MAX_TOKENS+1)):
            with self.assertRaises(ValueError):
                tokenize(prompt)


class DirectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = Direct("small")

    def pair(self, prompt):
        return list(self.m.frames(self.m.predict(prompt), 2, 96, 64))

    def test_prompt_and_seed(self):
        a = self.pair("a beautiful girl on the beach")[0]
        b = self.pair("a passenger jet in the clouds")[0]
        np.testing.assert_array_equal(a, self.pair("a beautiful girl on the beach")[0])
        self.assertGreater(np.abs(a.astype(float) - b).mean(), 1)

    def test_every_word_reaches_visual_features(self):
        text = "a pencil spin on the table"
        pieces = tokenize(text)
        self.assertEqual(pieces, ["a"," ","pencil"," ","spin"," ","on"," ","the"," ","table"])
        base = np.array(self.m.predict(text))
        self.assertEqual(base.shape, (*GRID, 64))
        for i, piece in enumerate(pieces):
            if not piece.isspace():
                alternate = pieces.copy()
                alternate[i] = "z" * len(piece)
                self.assertFalse(np.array_equal(base, np.array(self.m.predict("".join(alternate)))))

    def test_spelling_and_order(self):
        pieces = ["qzuv", "quzv", "Qzuv", "qzuv\x00", "鉛筆", "鉛筝"]
        codes = np.array(self.m.embed(pieces))
        self.assertEqual(len(np.unique(codes, axis=0)), len(pieces))
        a = self.pair("qzuv 鉛筆")[0]
        b = self.pair("鉛筆 qzuv")[0]
        self.assertFalse(np.array_equal(a, b))

    def test_rgb_only_depends_on_features(self):
        a = self.m.predict("red moving right on blue background")
        self.assertEqual(a.shape, (*GRID, 64))
        # A zero visual grid has no prompt-dependent color or motion overlay.
        frames = self.m.frames(mx.zeros_like(a), 2, 96, 64)
        for frame in frames:
            np.testing.assert_array_equal(frame, np.full_like(frame, 128))

    def test_loop(self):
        a = self.m.predict("motion", loops=1)
        b = self.m.predict("motion", loops=2)
        self.assertGreater(mx.mean(mx.abs(a-b)).item(), .01)


if __name__ == "__main__":
    unittest.main(verbosity=2)
