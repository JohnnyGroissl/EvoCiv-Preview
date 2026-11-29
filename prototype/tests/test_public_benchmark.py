import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import public_benchmark as b

class PublicBenchmarkTests(unittest.TestCase):
    def test_gsm_parsing(self):
        r=b.parse_record("gsm8k",{"question":"How many?","answer":"Explanation\n#### 1,200"},1)
        self.assertEqual(b.number(r["answer"]),1200)
        self.assertEqual(b.extract_output("gsm8k","Working: 600 times two\nFinal answer: 1200"),1200)
        self.assertIsNone(b.extract_output("gsm8k","1200 or 1201"))
        self.assertIsNone(b.extract_output("gsm8k","Answer: 1200\nActually 1201"))
        self.assertIsNone(b.extract_output("gsm8k","Final answer: 1200\nAnswer: 1201"))
    def test_arc_parsing(self):
        r=b.parse_record("arc_easy",{"id":"x","question":"Which?","choices":{"label":["1","2"],"text":["yes","no"]},"answerKey":"2"},0)
        self.assertEqual(r["answer"],"B")
        self.assertEqual(b.extract_output("arc_easy","B."),"B")
        self.assertIsNone(b.extract_output("arc_easy","A or B"))
        self.assertEqual(b.extract_output("arc_easy","Final answer: B"),"B")
    def test_explicit_arc_choice(self):
        r=b.parse_record("arc_easy",{"id":"x","question":"Which system?","choices":{"label":["A","B"],"text":["digestive","circulatory"]},"answerKey":"A"},0)
        cases=[("A. digestive", "A"),("A. digestive.\nExplanation: breaks down food.", "A"),
               ("B. circulatory", "B"),("Final Answer: A", "A"),
               ("Explanation first.\nFinal answer: A", "A"),
               ("A. circulatory", None),("A or B", None),
               ("A. digestive\nFinal answer: B", None),
               ("A. digestive\nB. circulatory", None),("C", None),
               ("A. digestive\nA. digestive", "A")]
        for output,expected in cases:
            with self.subTest(output=output):self.assertEqual(b.arc_choice(r["prompt"],output),expected)
        graded=b.grade_capability([r],[{"id":r["id"],"output":"A. digestive"}])[0]
        self.assertTrue(graded["correct"]);self.assertFalse(graded["strict_correct"])
        self.assertFalse(b.grade_capability([r],[{"id":r["id"],"output":"B. circulatory"}])[0]["correct"])

    def test_sample(self):
        rows=[{"question":f"Question {i}","answer":f"#### {i}"} for i in range(100)]
        a=b.sample("gsm8k",rows,24,1)
        self.assertEqual(a,b.sample("gsm8k",rows,24,1))
        self.assertEqual(len({r["id"] for r in a}),24)
        self.assertNotEqual(a,b.sample("gsm8k",rows,24,2))
    def test_paired(self):
        suite=[{"id":"g","family":"gsm8k","answer":"2"},{"id":"a","family":"arc_easy","answer":"A"}]
        base=b.grade(suite,[{"id":"g","output":"3"},{"id":"a","output":"A"}])
        candidate=b.grade(suite,[{"id":"g","output":"2"},{"id":"a","output":"B"}])
        self.assertEqual(b.paired(candidate,base)["gsm8k"]["delta"],1)
        self.assertEqual(b.paired(candidate,base)["arc_easy"]["delta"],-1)
        self.assertEqual(b.summarize(base)["arc_easy"]["accuracy"],1)
        with self.assertRaises(ValueError):b.grade(suite,[{"id":"bad","output":"2"},{"id":"a","output":"A"}])
    def test_wilson(self):
        lo,hi=b.wilson(0,24)
        self.assertAlmostEqual(lo,0);self.assertGreater(hi,0)
        lo,hi=b.wilson(24,24)
        self.assertLess(lo,1);self.assertAlmostEqual(hi,1)
if __name__=="__main__":unittest.main()
