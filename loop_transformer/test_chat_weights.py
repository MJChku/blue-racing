import unittest
import mlx.core as mx
import numpy as np

from chat_model import ChatModel, encode
from rebuild_chat import build, walsh


class WeightTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = ChatModel("small")

    def test_matrix(self):
        params = walsh(256, 256, 3, 1.)
        w = np.array(mx.dequantize(*params, group_size=64, bits=2)).astype(float)
        self.assertEqual(len(np.unique(w)),4)
        self.assertEqual(np.linalg.matrix_rank(w),256)
        self.assertTrue(np.isfinite(w).all())

    def test_deterministic_weights(self):
        w = build("small")
        self.assertTrue(mx.array_equal(w["table"], self.model.stack.table).item())
        self.assertTrue(mx.array_equal(w["layers.1.2.codes"], self.model.stack.layers[1][2][0]).item())
        self.assertTrue(mx.array_equal(w["pointer"], self.model.stack.pointer).item())

    def test_byte_embeddings_match_backbone_layout(self):
        ids = list(range(128))
        reference = self.model.stack.embed([chr(i) for i in ids])
        self.assertTrue(mx.array_equal(reference, self.model.byte_embeddings[:128]).item())
        width = self.model.stack.cfg.width // 16
        self.assertTrue(mx.all(self.model.byte_embeddings[128:, width:] == 0).item())
        self.assertTrue(mx.array_equal(self.model.byte_embeddings[128:, :width],
                                       self.model.stack.table[128:, :width] * 4).item())

    def test_every_token_is_argmax_of_full_forward(self):
        messages = [dict(role="user", content="你好 hi")]
        ids, spans = encode(messages)
        predicted = list(self.model.generate(ids, spans, 6, 0, 7))
        expected = []
        for _ in range(6):
            hidden = self.model.step(ids + expected, {})
            scores = hidden[-1] @ self.model.head.astype(mx.float32).T
            token = int(mx.argmax(scores).item())
            if token == 256:
                break
            expected.append(token)
        self.assertEqual(predicted, expected)
