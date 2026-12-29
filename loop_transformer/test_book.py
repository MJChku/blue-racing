"""The parts catalogue of the C++ game (game/car/book) against the one of the garage, which is still Python (parts/). They must be the same to the last digit."""
import ctypes as C,json,unittest
import native
from parts import BOOK

class Book(unittest.TestCase):
    def test_both_catalogues_are_the_same(self):
        lib=native.car();lib.game_book.restype=C.c_void_p;got=json.loads(native.text(lib.game_book()));self.assertNotIn('error',got)
        want=json.loads(json.dumps(dict(book=BOOK.json(),parts=BOOK.parts,box=BOOK.box,stated=sorted(BOOK.stated),order=BOOK.order)))
        for part,rows in want['parts'].items():self.assertEqual(json.dumps(rows),json.dumps(got['parts'].get(part)),part)            # says which part
        for k in want:self.assertEqual(json.dumps(want[k]),json.dumps(got[k]),k)            # 1 is not 1.0 here, and the order of the fields counts
if __name__=='__main__':unittest.main()
