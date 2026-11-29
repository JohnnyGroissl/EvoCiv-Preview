import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import civilization as c
from fast_data import score

class CivilizationTests(unittest.TestCase):
    def test_fresh_balanced(self):
        fs=c.ROLES["reasoner"]
        a=c.pool(4,fs,24)
        b=c.pool(4,fs,24,{r["prompt"] for r in a})
        self.assertEqual(len({r["prompt"] for r in a+b}),48)
        self.assertTrue(all(sum(r["family"]==f for r in a)==8 for f in fs))
    def test_verified_answers_override_worker_claim(self):
        task={"id":"a","family":"calculation","prompt":"2+2","answer":"4"}
        res=c.verified([task],{"rows":[{**task,"output":"5","correct":True,"strict":True}]})
        self.assertFalse(res["rows"][0]["correct"])
    def test_teaching_pairs(self):
        rows=[{"id":str(i),"family":"calculation","difficulty":1,"prompt":str(i),"answer":"2"} for i in range(4)]
        s={"rows":[{**r,"correct":False} for r in rows]}
        t={"reasoner":{"rows":[{**r,"correct":i<2,"output":"2" if i<2 else "3"} for i,r in enumerate(rows)]}}
        pairs=c.teacher_examples(rows,s,t,1)
        self.assertEqual(len(pairs),2)
        self.assertEqual(len({r[k]["id"] for r in pairs for k in ("selected","control")}),4)
        self.assertTrue(all(p["verified_output"]=="2" for p in pairs))
    def test_specialist_gate(self):
        tasks=c.pool(2,c.ROLES["reasoner"],24)
        def result(flag):
            rows=[{**r,"correct":flag} for r in tasks]
            return {"rows":rows,"scores":score(rows)}
        self.assertTrue(c.specialist_gate(result(True),result(False))["passed"])
        self.assertFalse(c.specialist_gate(result(True),result(True))["passed"])
    def test_two_epochs_inherit_private_and_shared_weights(self):
        with tempfile.TemporaryDirectory() as d,patch.object(c.lab,"ROOT",Path(d)):
            root=Path(d);model=root/"base";model.mkdir()
            old=root/"legacy";old.mkdir();(old/"adapters.safetensors").write_bytes(b"legacy")
            legacy={"id":"v2","adapter":str(old),"files":c.lab.manifest(old)}
            c.lab.atomic(root/"champion.json",legacy)
            calls=[]
            def train(model,parent,folder,rows,seed,steps,deadline):
                calls.append((folder.name,parent))
                adapter=folder/"adapter";adapter.mkdir(parents=True)
                (adapter/"adapters.safetensors").write_bytes(b"mock")
                return adapter,{"elapsed_seconds":1}
            def make(suite,correct):
                rows=[{**r,"correct":bool(correct(i,r)),"strict":bool(correct(i,r)),
                       "output":r["answer"] if correct(i,r) else "WRONG"} for i,r in enumerate(suite)]
                return {"rows":rows,"scores":score(rows),"strict":sum(r["strict"] for r in rows)/len(rows)}
            def evaluate(model,adapter,suite,folder,name,seed,deadline):
                if name.startswith("teach_"):
                    counts={}
                    def alternating(i,r):
                        # Stable by index; enough correct examples to form matched pairs.
                        return i%2==0
                    return make(suite,alternating)
                return make(suite,lambda i,r:name in ("candidate","confirm_candidate"))
            def evaluate_three(model,parent,control,candidate,suite,folder,prefix,seed,deadline):
                return {name:make(suite,lambda i,r,n=name:n=="candidate") for name in ("parent","control","candidate")}
            def probe_worker(mode,model,adapter,payload,folder,name,seed,deadline,samples=2):
                return [{"id":r["id"],"outputs":[r["answer"],"WRONG"],"correct_count":1,"samples":2} for r in payload]
            with patch.object(c,"worker",side_effect=probe_worker),patch.object(c,"train",side_effect=train),patch.object(c,"evaluate",side_effect=evaluate),\
                 patch.object(c,"evaluate_three",side_effect=evaluate_three),patch.object(c.lab,"check"):
                state=c.load_state();state["initialized"]=True
                for i in range(2):
                    folder=c.root()/"epochs"/str(i);folder.mkdir(parents=True)
                    state,report=c.run_epoch(model,state,folder,100+i,8,float("inf"))
                    self.assertTrue(report["complete"])
                    self.assertTrue(report["teaching"]["accepted"])
                    self.assertTrue(all(x["accepted"] for x in report["specialists"].values()))
                self.assertEqual(len(calls),8)
                self.assertTrue(all(p is None for _,p in calls[:4]))
                self.assertTrue(all(p is not None for _,p in calls[4:]))
                self.assertEqual(calls[6][1],calls[7][1])
                self.assertEqual(state["student"]["parent"],"0-student")
                self.assertEqual(state["agents"]["reasoner"]["parent"],"0-reasoner")
                self.assertEqual(c.lab.read(root/"champion.json"),legacy)
                self.assertEqual(len(c.snapshot()["reports"]),2)
                self.assertGreater(len(state["replay"]),0)
                self.assertEqual(state["agents"]["reasoner"]["generation"],2)
                self.assertEqual(len(state["research_history"]["reasoner"]),2)
                self.assertEqual(state["research_history"]["reasoner"][1]["parent"],"0-reasoner")
    def test_uncommitted_reports(self):
        with tempfile.TemporaryDirectory() as d,patch.object(c.lab,"ROOT",Path(d)):
            p=c.root()/"epochs"/"test"/"report.json"
            c.lab.atomic(p,{"epoch":"test","complete":True,"specialists":{"reasoner":{"accepted":True}},"teaching":{"accepted":True}})
            r=c.snapshot()["reports"][0]
            self.assertFalse(r["complete"])
            self.assertFalse(r["specialists"]["reasoner"]["accepted"])
            self.assertFalse(r["teaching"]["accepted"])
if __name__=="__main__":unittest.main()
