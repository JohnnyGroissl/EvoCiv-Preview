import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import compute_trial as t
import civilization as c
from fast_data import score

class ComputeTrialTests(unittest.TestCase):
    def test_registry_isolation_and_partial_epoch(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(t.lab,"ROOT",Path(tmp)):
            root=Path(tmp)
            live={"sentinel":"do not change"}
            t.lab.atomic(c.root()/"state.json",live)
            def fake(model,state,folder,seed,steps,deadline,commit):
                if folder.name=="epoch-2":raise TimeoutError("budget")
                new={**state,"epochs":{folder.name:{"student":True}}}
                commit(new)
                return new,{}
            with patch.object(c,"run_epoch",side_effect=fake),patch.object(t.lab,"check"):
                result=t.run_arm(root/"base",None,root/"trial","civilization",1,8,60)
            self.assertEqual(result["completed_epochs"],1)
            self.assertEqual(result["accepted_student_updates"],1)
            self.assertTrue(result["deadline_reached"])
            self.assertEqual(t.lab.read(c.root()/"state.json"),live)
    def test_exclusion_collects_incomplete_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            t.lab.atomic(root/"probe.json",{"rows":[{"prompt":"first"}]})
            (root/"train.jsonl").write_text('{"messages":[{"role":"user","content":"second"}]}\n')
            self.assertEqual(t.all_prompts(root),{"first","second"})
    def test_paired_final(self):
        suite=t.eval_suite(13,24)
        def result(flag):
            rows=[{**r,"correct":flag,"strict":flag} for r in suite]
            return {"rows":rows,"scores":score(rows),"strict":float(flag)}
        out=t.compare({"initial":result(False),"baseline":result(False),"civilization":result(True)})
        self.assertEqual(out["civilization_vs_baseline"]["delta"],1)
        self.assertEqual(out["baseline_vs_initial"]["delta"],0)
    def test_baseline_retains_verified_candidate(self):
        with tempfile.TemporaryDirectory() as tmp,patch.object(t.lab,"ROOT",Path(tmp)):
            root=Path(tmp);folder=root/"epoch";folder.mkdir()
            def evaluate(model,adapter,suite,folder,name,seed,deadline):
                good=name in ("candidate","confirm_candidate")
                rows=[{**r,"correct":good,"strict":good} for r in suite]
                return {"rows":rows,"scores":score(rows),"strict":float(good)}
            def train(model,parent,folder,rows,seed,steps,deadline):
                p=folder/"adapter";p.mkdir()
                (p/"adapters.safetensors").write_bytes(b"test")
                return p,{"elapsed_seconds":1}
            with patch.object(c,"evaluate",side_effect=evaluate),patch.object(t,"train",side_effect=train):
                state,report=t.baseline_epoch(root/"base",t.initial_state(None),folder,9,8,float("inf"),
                                               lambda s:t.lab.atomic(root/"isolated.json",s))
            self.assertTrue(report["accepted"])
            self.assertIsNotNone(state["student"])
            self.assertEqual(t.lab.read(root/"isolated.json")["student"]["id"],"epoch-student")
            self.assertFalse((c.root()/"state.json").exists())
if __name__=="__main__":unittest.main()
