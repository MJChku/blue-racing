import unittest
from concepts import interpret


class TestLayout(unittest.TestCase):
    def test_counts(self):
        p=interpret('two men and three women by four boats on a beach without birds')
        self.assertEqual(len(p['actors']),5)
        self.assertEqual(p['props'],['boat']*4)
        self.assertEqual(p['unmapped'],[])
        self.assertEqual(len(interpret('9 seagulls')['items']),9)
        with self.assertRaises(ValueError):
            interpret('8000 pine trees')

    def test_order(self):
        for first, second in [('boat','bird'),('man','woman'),('palm','sailboat')]:
            for relation,axis,sign in [('left of',0,-1), ('right of',0,1),('above',1,-1),('below',1,1)]:
                a,b=interpret(f'a {first} {relation} a {second}')['items']
                self.assertGreater((a['center'][axis]-b['center'][axis])*sign,.3)

    def test_chain(self):
        a,b,c=interpret("a woman left of a boat left of a man")['items']
        self.assertLess(a['center'][0],b['center'][0])
        self.assertLess(b['center'][0],c['center'][0])



class TestTime(unittest.TestCase):
    def test_binding(self):
        plan=interpret('a woman walks then waves and a man runs then stands on the beach')
        self.assertEqual([a['sequence'] for a in plan['actors']], [['walk','wave'],['run','stand']])
        self.assertEqual(plan['unmapped'], [])

    def test_distance(self):
        from timeline import at_time
        seq=['walk','stand','run']
        def position(t):
            return at_time(seq,6,t,{'walk':1,'stand':0,'run':2}.get).distance
        self.assertAlmostEqual(position(3),2)
        self.assertAlmostEqual(position(6),6)
        for i in range(600):
            self.assertTrue(-1e-7<=position((i+1)/100)-position(i/100)<=.0200001)


class TestSpatial(unittest.TestCase):
    def test_long_chain(self):
        from spatial import ranks
        edges=[(i,i+1,(-1,0)) for i in range(8)]
        one=ranks(9,edges,1)[:,0].tolist()
        full=ranks(9,edges)[:,0].tolist()
        self.assertEqual(one[1],one[2])
        self.assertEqual(full,list(range(-4,5)))


if __name__=='__main__':
    unittest.main()
