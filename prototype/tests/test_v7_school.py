import argparse
from collections import Counter
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_school as school
import v7_lab as v7
import fast_research as lab
from v7_data import FAMILIES,generate
from fast_data import score

class SchoolTests(unittest.TestCase):
    def test_plan_disjoint(self):
        old=generate(5,240)
        final,stages=school.plan(41041,3,120,v7.prompts(old))
        seen=v7.prompts(old)
        for rows in list(final.values())+[rows for stage in stages for rows in stage.values()]:
            self.assertEqual(len(rows),len(v7.prompts(rows)))
            self.assertFalse(seen&v7.prompts(rows))
            seen.update(v7.prompts(rows))
        for stage in stages:
            for name in ("screen","confirm"):
                rows=stage[name]
                self.assertEqual(len({r["id"] for r in rows}),120)
                self.assertEqual(sum(r["school_level"]==1 for r in rows),60)

    def test_curriculum(self):
        history=generate(3,240)
        pool=generate(4,360,level=2,exclude=v7.prompts(history))
        scores={f:i/6 for i,f in enumerate(FAMILIES)}
        for adaptive in (True,False):
            rows,info=school.curriculum(pool,history,scores,12,adaptive)
            self.assertEqual(len(rows),240)
            self.assertEqual(len(v7.prompts(rows)&v7.prompts(history)),60)
            self.assertEqual(info["weak_families"],list(FAMILIES[:3]))
            counts=Counter(r["family"] for r in rows)
            self.assertEqual(dict(counts),{f:(58 if i<3 else 22) if adaptive else 40 for i,f in enumerate(FAMILIES)})
            self.assertEqual(rows,school.curriculum(pool,history,scores,12,adaptive)[0])

    def test_gate_rejects_forgetting(self):
        suite=generate(99,120,level=2)
        def result(correct):
            rows=[{**r,"school_level":1 if i<60 else 2,"correct":correct(i)} for i,r in enumerate(suite)]
            return {"rows":rows,"scores":score(rows)}
        parent=result(lambda i:i<60)
        good=result(lambda i:True)
        bad=result(lambda i:10<=i)
        self.assertTrue(school.gate(good,parent)["passed"])
        self.assertFalse(school.gate(bad,parent)["passed"])

    def test_resume_adapter_argument(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);parent=root/"parent";parent.mkdir()
            (parent/"adapters.safetensors").write_bytes(b"parent")
            rec={"id":"parent","adapter":str(parent),"files":lab.manifest(parent)}
            args=argparse.Namespace(steps=150,seed=42)
            rows=generate(1,24);valid=generate(2,24,exclude=v7.prompts(rows))
            def fake(cmd,log,deadline):
                self.assertEqual(cmd[cmd.index("--resume-adapter-file")+1],str(parent/"adapters.safetensors"))
                adapter=Path(cmd[cmd.index("--adapter-path")+1])
                (adapter/"adapters.safetensors").write_bytes(b"child")
            with patch.object(lab,"child",side_effect=fake):
                child,_=v7.train(root/"smol3B"/"weights",root/"candidate",rows,valid,True,1e-5,args,float("inf"),parent=rec)
            self.assertNotEqual(child["files"],rec["files"])
            self.assertEqual(lab.manifest(parent),rec["files"])
            self.assertEqual(lab.read(root/"candidate"/"recipe.json")["parent"],rec)

if __name__=="__main__":unittest.main()
