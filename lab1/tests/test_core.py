import unittest
from src.grabber import parse_page
from src.preprocessing import split_text, normalize
from src.generation import messages, REFUSAL

class TestCore(unittest.TestCase):
    def test_parse(self):
        data=parse_page('<main><article><h1>Title</h1><p>Hello world.</p><h2>Next</h2><p>More.</p></article></main>')
        self.assertEqual([s['section'] for s in data],['Title','Next'])
    def test_overlap(self):
        self.assertEqual(split_text('a b c d e f','overlap',4,2),['a b c d','c d e f'])
    def test_fixed(self):
        self.assertEqual(split_text('a b c d e','fixed',3,1),['a b c','d e'])
    def test_normalize(self):
        self.assertEqual(normalize('a   b\n\n c '),'a b\n\nc')
    def test_prompt(self):
        payload=messages('Question',[{'section':'A','text':'Text'}],'strict')
        self.assertIn(REFUSAL,payload[0]['content']); self.assertIn('[1]',payload[1]['content'])

if __name__=='__main__': unittest.main()
