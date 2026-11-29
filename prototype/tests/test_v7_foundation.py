import argparse
import itertools
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_data as d
import compute_trial as ct
from learning_data import eval_suite
from fast_data import score

class V7DataTests(unittest.TestCase):
    def test_long_trial_exclusion(self):
        # Include every original string, deduction and code prompt plus all eight legacy string cases.
        old=["ivory","violet","olive","silver","copper","black","orange","white"]
        seen={f"Take the first three letters of {x}, then append the last two letters of {y}. What string results? Give only the final answer." for x,y in itertools.permutations(old,2)}
        for n,m,k in itertools.permutations(["Ari","Bo","Cy","Dee","Eli"],3):
            seen.add(f"{n} is older than {m}. {k} is younger than {m}. Who is oldest? Give only the final answer.")
            seen.add(f"{m} is older than {n}. {k} is younger than {n}. Who is youngest? Give only the final answer.")
        seen.update(f"In Python, s = 0. Then for i in range(1, 4): s += {a} * i. Finally s -= {b}. What is s? Give only the final answer." for a,b in itertools.product(range(3,30),repeat=2))
        seen.update(f"Spell {w} backwards, with no spaces. Give only the answer." for w in ["amber","birch","coral","delta","elm","fern","gold","hazel"])
        for seed in range(100):
            suite=eval_suite(seed,96,seen)
            self.assertEqual(len(suite),108)
            prompts={r["prompt"] for r in suite}
            self.assertEqual(len(prompts),108)
            self.assertFalse(seen&prompts);seen.update(prompts)

    def test_v7_splits_and_answer_blind_inputs(self):
        train=d.generate(1,240)
        self.assertEqual(train,d.generate(1,240))
        valid=d.generate(2,48,exclude={r["prompt"] for r in train})
        dev=d.generate(3,48,transfer=True,exclude={r["prompt"] for r in train+valid})
        final=d.generate(4,48,transfer=True,level=2,exclude={r["prompt"] for r in train+valid+dev})
        rows=train+valid+dev+final
        self.assertEqual(len({r["prompt"] for r in rows}),len(rows))
        self.assertEqual(set(Counter(r["family"] for r in final).values()),{8})
        self.assertTrue(all(set(r)=={"id","family","prompt"} for r in d.public_inputs(final)))
        self.assertTrue(all(r["reasoning"] for r in train))
        for a,b,row in zip(d.training_messages(train,True),d.training_messages(train,False),train):
            self.assertEqual(a["messages"][0],b["messages"][0])
            self.assertEqual(b["messages"][1]["content"],"Final answer: "+row["answer"])
            self.assertTrue(a["messages"][1]["content"].endswith(b["messages"][1]["content"]))

    def test_grade(self):
        r={"id":0,"family":"math","prompt":"test","answer":"42"}
        def correct(s):return d.grade([r],[{"id":0,"output":s}])[0]["correct"]
        self.assertTrue(correct("42"))
        self.assertTrue(correct("Compute the sum.\nFinal answer: 42"))
        self.assertFalse(correct("42 or 43"))
        self.assertFalse(correct("Final answer: 42\nActually 43"))
        with self.assertRaises(ValueError):d.grade([r],[{"id":1,"output":"42"}])
        with self.assertRaises(ValueError):d.grade([r],[])

    def test_recovery_preserves_original(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(ct.lab,"ROOT",Path(tmp)):
            root=Path(tmp);model=root/"base";model.mkdir()
            receipt={"repo":"test","files":ct.lab.manifest(model)}
            ct.lab.atomic(root/"base.json",receipt)
            folder=ct.root()/"trial-example"
            arms={}
            for name in ("baseline","civilization"):
                arm={"student":None,"completed_epochs":1,"accepted_student_updates":0}
                ct.lab.atomic(folder/name/"arm.json",arm)
                ct.lab.atomic(folder/name/"state.json",{"student":None,"initial_parent":None,"epochs":{"one":{}}})
                arms[name]=arm
            original={"protocol":"old","complete":False,"arms":arms,"base_receipt":receipt,"initial":None,"seed":1}
            ct.lab.atomic(folder/"report.json",original)
            before=ct.lab.sha(folder/"report.json")
            def fake(model,adapter,suite,folder,name,seed,deadline):
                rows=[{**r,"correct":False,"strict":False} for r in suite]
                return {"rows":rows,"scores":score(rows),"strict":0.0}
            args=argparse.Namespace(trial="trial-example",eval_minutes=5)
            with patch.object(ct.sys,"platform","darwin"),patch.object(ct.platform,"machine",return_value="arm64"),patch.object(ct.civ,"evaluate",side_effect=fake),patch("builtins.print"):
                ct.recover(args)
                ct.recover(args)
            self.assertEqual(ct.lab.sha(folder/"report.json"),before)
            report=ct.lab.read(folder/"expanded-holdout-recovery"/"report.json")
            self.assertTrue(report["complete"])
            self.assertEqual(report["comparison"]["civilization_vs_baseline"]["delta"],0)

if __name__=="__main__":unittest.main()
