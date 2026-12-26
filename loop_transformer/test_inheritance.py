import unittest

import mlx.core as mx
import numpy as np

from concepts import ConceptHead, interpret
from inheritance import FACTS, TRAITS, resolve


class TestInheritance(unittest.TestCase):
    def test_sparse_records(self):
        names=tuple(n for n in FACTS if not n.startswith('@'))
        first=resolve(names,passes=0)
        final=resolve(names,passes=6)
        for raw,full in zip(first,final):
            self.assertLess(len(raw[0]),len(TRAITS))
            self.assertEqual(set(full[0]),set(TRAITS))
        kitten=resolve(['kitten'])[0]
        self.assertEqual(kitten[1]['tail'],'@feline')
        self.assertEqual(kitten[1]['scale'],'kitten')

    def test_unseen_name_and_direct_equivalence(self):
        a=interpret('A navo is a fox with rabbit ears and leopard spots. Two navos run left.')
        b=interpret('Two foxes with rabbit ears and leopard spots run left.')
        self.assertEqual(len(a['items']),2)
        self.assertEqual(len(b['items']),2)
        self.assertEqual(a['items'][0]['traits'],b['items'][1]['traits'])
        self.assertEqual(b['items'][0]['direction'],-1)
        self.assertEqual(b['items'][0]['motion'],'run')
        with self.assertRaises(ValueError):
            interpret('A navo runs.')

    def test_ear_ablation(self):
        a,b=[ConceptHead(text,42) for text in
             ('a fox on a beach','a fox with rabbit ears on a beach')]
        one,two=(s.plan['items'][0]['traits'] for s in (a,b))
        self.assertEqual({k for k in one if one[k]!=two[k]},{'ear','ear_size'})
        frames=[s.frame(1,mx.zeros((6,10,3)),640,360) for s in (a,b)]
        mask=np.any(frames[0]!=frames[1],axis=-1)
        self.assertTrue(mask.any())
        self.assertFalse(mask[218:].any())

    def test_scope(self):
        p=interpret('a blue cat and a spotted brown rabbit')
        a,b=p['items']
        self.assertEqual(a['traits']['coat'],'0000ff')
        self.assertEqual(b['traits']['coat'],'a52a2a')
        self.assertEqual(b['traits']['pattern'],'spotted')
        self.assertEqual(a['traits']['pattern'],'plain')

    def test_earliest_definition(self):
        p=interpret('A fox is a gold circle. A fox spins.')
        self.assertEqual(p['definitions']['fox'][0]['shape'],'circle')
        self.assertNotIn('animal',p['items'][0])


if __name__=='__main__':
    unittest.main()
