import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_review as review
import fast_research as lab
from fast_data import score
from v7_data import grade

class V7ReviewTests(unittest.TestCase):
    def test_qualification_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            suite=[{"id":0,"family":"math","prompt":"2+2?","answer":"4"},
                   {"id":1,"family":"math","prompt":"3+3?","answer":"6"}]
            raw=[{"id":0,"output":"Final answer: 4","seconds":1},{"id":1,"output":"Working","possibly_truncated":True,"seconds":2}]
            lab.atomic(folder/"suite.json",suite)
            lab.atomic(folder/"0.5B.raw.json",raw)
            report={"command":"qualify","protocol":"v7-foundation-v1","complete":True,"seed":1,
                    "suite_sha256":lab.sha(folder/"suite.json"),"models":{"0.5B":{"n":2,"scores":score(grade(suite,raw))}}}
            lab.atomic(folder/"report.json",report)
            before=lab.sha(folder/"report.json")
            out=review.review(folder)
            self.assertEqual(out["models"]["0.5B"]["scores"]["all"],0.5)
            self.assertEqual(out["models"]["0.5B"]["mistakes"],{"possibly_truncated":1})
            self.assertEqual(before,lab.sha(folder/"report.json"))
            raw[1]["output"]="6";lab.atomic(folder/"0.5B.raw.json",raw)
            with self.assertRaises(ValueError):review.review(folder)

    def test_partial_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)
            lab.atomic(folder/"report.json",{"command":"learn","protocol":"v7-foundation-v1","complete":False,"seed":1,"error":"timeout"})
            self.assertEqual(review.review(folder)["error"],"timeout")

if __name__=="__main__":unittest.main()
