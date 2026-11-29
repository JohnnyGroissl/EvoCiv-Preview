import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import grounded_audit as a

class GroundedAuditTests(unittest.TestCase):
    def test_suite(self):
        x=a.make_suite(19,48)
        self.assertEqual(x,a.make_suite(19,48))
        self.assertNotEqual(x,a.make_suite(20,48))
        self.assertEqual(len({r["family"] for r in x}),6)
        self.assertEqual(len(x),48)
        self.assertEqual(len({r["prompt"] for r in x}),48)
        y=a.make_suite(19,72,exclude={r["prompt"] for r in x})
        self.assertFalse({r["prompt"] for r in x}&{r["prompt"] for r in y})
    def test_scoring(self):
        self.assertTrue(a.format_tolerant("The answer is 42.","42"))
        self.assertTrue(a.format_tolerant("I computed 12 + 30.\nFinal answer: 42","42"))
        self.assertFalse(a.format_tolerant("42 or 43","42"))
        self.assertFalse(a.format_tolerant("42 is incorrect; the answer is 43","42"))
        self.assertFalse(a.format_tolerant("Answer: 42\nAnswer: 43","42"))
        self.assertTrue(a.format_tolerant("**olive**","olive"))
        self.assertFalse(a.format_tolerant("Final answer: 42\nActually 43","42"))
    def test_summary(self):
        rows=[{"family":"x","strict":False,"tolerant":True,"sample_pass":True},
              {"family":"x","strict":True,"tolerant":True,"sample_pass":False}]
        self.assertEqual(a.summarize(rows)["all"],{"n":2,"strict":0.5,"format_tolerant":1.0,"sample_pass_at_k":0.5})
if __name__=="__main__": unittest.main()
