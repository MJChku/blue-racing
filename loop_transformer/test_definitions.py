import unittest

import mlx.core as mx
import numpy as np

from concepts import ConceptHead, interpret


class TestDefinitions(unittest.TestCase):
    def test_reuse_and_counts(self):
        p=interpret('A dalo is a violet triangle above a yellow circle. Three dalos move right.')
        self.assertEqual(len(p['items']),3)
        self.assertEqual(p['unmapped'],[])
        parts=p['definitions']['dalo']
        self.assertLess(parts[0]['y'],parts[1]['y'])
        self.assertEqual(p['items'][1]['trajectory']['dx'],1)

    def test_nested(self):
        p=interpret('A zor is a blue square inside a gold circle. A niv is a zor left of a zor. A niv spins.')
        self.assertEqual(len(p['definitions']['niv']),4)
        self.assertTrue(p['items'][0]['trajectory']['spin'])
        with self.assertRaises(ValueError):
            interpret('A niv spins.')

    def test_name_invariance(self):
        def frames(noun):
            text=f'A {noun} is a gold star inside a teal circle. Two {noun}s spin above a boat on a lake.'
            renderer=ConceptHead(text,42)
            return [renderer.frame(t,mx.zeros((6,10,3)),320,180) for t in (0,.4)]
        a,b=frames('flaro'),frames('wex')
        for first,second in zip(a,b):
            np.testing.assert_array_equal(first,second)
        self.assertFalse(np.array_equal(*a))

    def test_bad_definitions(self):
        for p in ['A cat is a cat. A cat moves.', 'A man is a star. A man.',
                  'A vax is a pyramid. A vax.', 'A vax is a star above. A vax.']:
            with self.assertRaises(ValueError):
                interpret(p)


if __name__=='__main__':
    unittest.main()
