import json
import os
import tempfile
import unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v8_civilization as city

def report(**changes):
    return {"id":"learn-abc123","title":"learn","kind":"Learning","complete":True,
            "protocol":"v7-foundation-v1","attempts":0,"accepted":0,
            "metrics":[{"series":"reasoning","domain":"all","accuracy":.6}],
            "corrected":False,**changes}

class CivilizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)/"state"
    def test_founding_is_persistent_and_non_destructive(self):
        prior=self.root/"runs"/"learn-existing";prior.mkdir(parents=True)
        p=prior/"report.json";p.write_text("existing")
        self.assertIsNone(city.snapshot(self.root,[]))
        c=city.found(self.root,"Aurora","aurora",45)
        self.assertEqual(len(c["citizens"]),5)
        self.assertEqual(c["id"],city.city(self.root)["id"])
        with self.assertRaises(ValueError):city.found(self.root,"New","ember",15)
        city.update_settings(self.root,"Aurora II","ember",15)
        self.assertEqual(city.city(self.root)["name"],"Aurora II")
        self.assertEqual(p.read_text(),"existing")
    def test_consultation_inference_and_opt_in_memory(self):
        city.found(self.root,"Aurora","aurora",45)
        calls=[]
        def infer(adapter,prompt):
            calls.append((adapter,prompt))
            return {"output":"A controlled trial is needed.","seconds":.5,"possibly_truncated":False}
        city.ask(self.root,"atlas","How do we improve?",False,[report()],infer)
        c=city.citizen(city.city(self.root),"atlas")
        self.assertEqual(c["interactions"],1)
        self.assertEqual(c["history"],[])
        self.assertIn("learn-abc123",calls[0][1])
        city.ask(self.root,"atlas","Record this",True,[report()],infer)
        self.assertEqual(len(city.citizen(city.city(self.root),"atlas")["history"]),1)
        city.forget(self.root,"atlas")
        self.assertEqual(city.citizen(city.city(self.root),"atlas")["history"],[])
        self.assertEqual(city.citizen(city.city(self.root),"atlas")["interactions"],2)
    def test_checkpoint_assignment_requires_verification(self):
        city.found(self.root,"Aurora","aurora",45)
        def reject(path):raise RuntimeError("Bad manifest")
        with self.assertRaises(RuntimeError):city.configure(self.root,"lyra","Teacher","invalid",reject)
        self.assertEqual(city.citizen(city.city(self.root),"lyra")["adapter"],"")
        seen=[]
        city.configure(self.root,"lyra","Teacher","valid",seen.append)
        self.assertEqual(seen,["valid"])
        self.assertEqual(city.citizen(city.city(self.root),"lyra")["adapter"],"valid")
    def test_milestones_do_not_count_failed_runs(self):
        runs=[report(complete=False),report(id="school-ab",kind="School",title="School",attempts=6,accepted=0)]
        m={x["id"]:x for x in city.evidence(runs)}
        self.assertFalse(m["learn"]["done"])
        self.assertTrue(m["school"]["done"])
        self.assertFalse(m["heir"]["done"])
        runs.append(report(id="school-cd",kind="School",attempts=6,accepted=1))
        self.assertTrue({x["id"]:x for x in city.evidence(runs)}["heir"]["done"])
    def test_contributions_are_local_unverified_and_deduplicated(self):
        city.found(self.root,"Aurora","aurora",45)
        p=self.root/"report.json";p.write_text("report")
        out=city.contribution(self.root,report(path="/private/user/path",warning="secret"),p)
        raw=out.read_text();self.assertNotIn("/private",raw);self.assertNotIn("secret",raw)
        city.import_contribution(self.root,out)
        city.import_contribution(self.root,out)
        c=city.city(self.root)["contributions"]
        self.assertEqual(len(c),1);self.assertFalse(c[0]["verified"])
        d=json.loads(raw);d["metrics"][0]["accuracy"]=2
        with self.assertRaises(ValueError):city.validate(d)
        d=json.loads(raw);d["run"]="../escape"
        with self.assertRaises(ValueError):city.validate(d)
        with self.assertRaises(ValueError):city.contribution(self.root,report(complete=False),p)
    def test_invalid_contributions_leave_city_unchanged(self):
        city.found(self.root, "Aurora", "aurora", 45)
        before = city.path(self.root).read_bytes()
        source = self.root / "untrusted.json"
        for invalid in (b'{"run":null,"run":"learn-ab"}', b'{"invalid":"\xff"}',
                        b"[" * 3000 + b"]" * 3000, b"x" * (city.LIMIT + 1)):
            source.write_bytes(invalid)
            with self.assertRaises(ValueError):
                city.import_contribution(self.root, source)
        source.unlink()
        os.mkfifo(source)
        with self.assertRaisesRegex(ValueError, "regular JSON"):
            city.import_contribution(self.root, source)
        self.assertEqual(city.path(self.root).read_bytes(), before)

    def test_council_is_bounded_and_advisory(self):
        city.found(self.root,"Aurora","aurora",45)
        calls=[]
        def infer(adapter,prompt):
            calls.append(prompt)
            return {"output":"A test is needed.\nVOTE: learn","seconds":.2}
        result=city.council(self.root,[],infer)
        self.assertTrue(result["complete"])
        self.assertEqual(result["recommended"],"learn")
        self.assertEqual(len(calls),3)
        self.assertIn("Prior proposals for review",calls[2])
        self.assertEqual(len(city.city(self.root)["councils"]),1)
        self.assertFalse((self.root/"runs").exists())
        self.assertEqual(city.vote_from_output("VOTE: shell",["learn"]),"")
        self.assertEqual(city.vote_from_output("VOTE: learn\nVOTE: learn",["learn"]),"")
        self.assertEqual(city.vote_from_output("VOTE: learn",["learn"]),"learn")
        self.assertEqual(city.vote_from_output("**VOTE: learn**",["learn"]),"learn")
        self.assertEqual(city.vote_from_output("VOTE: qualify: compare foundation models",["qualify"]),"qualify")
        self.assertEqual(city.vote_from_output("VOTE: qualify: controlled weight training",["qualify"]),"")
        self.assertEqual(city.vote_from_output("**VOTE: shell**",["learn"]),"")
        self.assertEqual(city.vote_from_output("**VOTE: learn**\nVOTE: qualify",["learn","qualify"]),"")
    def test_council_records_partial_failure(self):
        city.found(self.root,"Aurora","aurora",45)
        def stop(adapter,prompt):raise RuntimeError("Stopped")
        result=city.council(self.root,[],stop)
        self.assertFalse(result["complete"])
        self.assertEqual(result["recommended"],"")
        self.assertEqual(city.city(self.root)["councils"][0]["error"],"Stopped")
    def test_snapshot_includes_real_milestones(self):
        city.found(self.root,"Aurora","aurora",45)
        s=city.snapshot(self.root,[report()])
        self.assertTrue(next(m for m in s["missions"] if m["id"]=="learn")["done"])

if __name__=="__main__":unittest.main()
