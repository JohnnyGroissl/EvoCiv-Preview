import argparse
import json
from pathlib import Path
import tempfile
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_desktop as desktop
import fast_research as lab

class DesktopTests(unittest.TestCase):
    def test_empty_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"v7_foundation"
            result=desktop.snapshot(root)
            self.assertFalse(result["active"])
            self.assertEqual(result["runs"],[])
            self.assertEqual(result["checkpoints"],[])
            self.assertFalse(root.exists())

    def test_reports_and_corrected_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            folder=root/"runs"/"learn-test";folder.mkdir(parents=True)
            adapter=folder/"adapter";adapter.mkdir()
            (adapter/"adapters.safetensors").write_bytes(b"weights")
            rec={"adapter":str(adapter),"files":lab.manifest(adapter)}
            lab.atomic(folder/"report.json",{"command":"learn","complete":True,"holdout":{"base":{"scores":{"all":.3}},"reasoning":{"scores":{"all":.6}}},"candidates":{"test":{"checkpoint":rec}}})
            qualification=root/"runs"/"qualify-test"
            lab.atomic(qualification/"report.json",{"command":"qualify","complete":True})
            audit=root/"public_audits"/"audit-test";audit.mkdir(parents=True)
            lab.atomic(audit/"report.json",{"complete":True,"models":{"base":{"checkpoint":rec,"scores":{"arc_easy":{"accuracy":0}}}}})
            lab.atomic(audit/"regrade-v2"/"report.json",{"original_report_sha256":lab.sha(audit/"report.json"),"warning":"Post-hoc diagnostic correction.","models":{"base":{"explicit_choice":{"arc_easy":{"accuracy":.83}}}}})
            school=root/"school_trials"/"school-test";school.mkdir(parents=True)
            lab.atomic(school/"report.json",{"protocol":"v7-school-cumulative-v1","complete":True,"generations":[{"arms":{"adaptive":{"accepted":True},"balanced":{"accepted":False}}}]})
            d=desktop.snapshot(root);runs={r["id"]:r for r in d["runs"]}
            self.assertEqual(len(d["checkpoints"]),1)
            self.assertEqual(runs["learn-test"]["metrics"][1]["accuracy"],.6)
            self.assertEqual(runs["qualify-test"]["kind"],"Qualification")
            self.assertTrue(runs["audit-test"]["corrected"])
            self.assertEqual(runs["audit-test"]["warning"],"Post-hoc diagnostic correction.")
            self.assertEqual(runs["audit-test"]["metrics"][0]["accuracy"],.83)
            self.assertEqual(runs["school-test"]["accepted"],1)
            self.assertEqual(runs["school-test"]["attempts"],2)
            self.assertEqual(d["warnings"],[])

    def test_lock_and_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with (root/"session.lock").open("w") as f:
                desktop.fcntl.flock(f,desktop.fcntl.LOCK_EX)
                self.assertTrue(desktop.locked(root))
                desktop.fcntl.flock(f,desktop.fcntl.LOCK_UN)
            self.assertFalse(desktop.locked(root))
            (root/"a.log").write_text("0123456789")
            self.assertEqual(desktop.tail(root/"a.log",4),"6789")

    def test_checkpoint_lookup_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/"workspace"
            folder=root/"runs"/"learn-test";folder.mkdir(parents=True)
            adapter=folder/"adapter";adapter.mkdir()
            weights=adapter/"adapters.safetensors";weights.write_bytes(b"weights")
            rec={"adapter":str(adapter),"files":lab.manifest(adapter)}
            receipt={"repo":"test","revision":"fixed"}
            lab.atomic(folder/"report.json",{"receipt":receipt,"candidates":{"x":{"checkpoint":rec}}})
            self.assertEqual(desktop.lookup_checkpoint(adapter,root),(rec,receipt))
            weights.write_bytes(b"tampered")
            with self.assertRaises(RuntimeError):desktop.lookup_checkpoint(adapter,root)
            with self.assertRaises(ValueError):desktop.lookup_checkpoint(Path(tmp),root)

    def test_command_allowlist(self):
        args=argparse.Namespace(job="school",source="learn-abc123",secondary="",seed=7,minutes=90,tokens=192,cases=120,steps=150,rounds=3,count=60)
        cmd=desktop.command(args)
        self.assertEqual(cmd[:3],["v7_school.py","--founder","learn-abc123"])
        args.source="../learn-abc123"
        with self.assertRaises(ValueError):desktop.command(args)
        args.job="arbitrary-shell"
        with self.assertRaises(ValueError):desktop.command(args)

if __name__=="__main__":unittest.main()
