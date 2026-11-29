import sys
from types import SimpleNamespace
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import fast_data as d
import fast_research as r

class FastResearchTests(unittest.TestCase):
    def test_reproducible_balanced_suite(self):
        rows=d.cases(17,48,evaluation=True)
        self.assertEqual(rows,d.cases(17,48,evaluation=True))
        self.assertEqual(set(x["family"] for x in rows),set(d.FAMILIES))
        self.assertEqual(len(rows),48)
        self.assertNotEqual(rows,d.cases(18,48,evaluation=True))

    def test_recipes_change_data_not_count(self):
        self.assertNotEqual(d.cases(1,120,"mixed"),d.cases(1,120,"reasoning"))
        self.assertEqual(len(d.cases(1,120,"reasoning")),120)
        self.assertEqual(r.choose([{"output":"reasoning"},{"output":"reasoning"}],0),"reasoning")
        self.assertEqual(r.choose([{"output":"not valid"}],1),"language")

    def test_gate(self):
        rows=d.cases(1,48)
        def make(n):
            out=[{**x,"correct":i<n} for i,x in enumerate(rows)]
            return {"rows":out,"scores":d.score(out)}
        self.assertTrue(r.gate(make(48),make(24),make(24))["screen_passed"])
        self.assertFalse(r.gate(make(24),make(24),make(24))["screen_passed"])
        self.assertFalse(r.gate(make(24),make(48),make(24))["screen_passed"])
        with self.assertRaises(ValueError): r.paired(make(48),{"rows":[]})

    def test_atomic_and_stop(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(r,"ROOT",Path(tmp)):
            r.atomic(r.ROOT/"test.json",{"x":1})
            self.assertEqual(r.read(r.ROOT/"test.json"),{"x":1})
            (r.ROOT/"stop").touch()
            with self.assertRaises(InterruptedError): r.check(float("inf"))

    def test_version_integrity(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp); (p/"adapters.safetensors").write_bytes(b"original")
            rec={"adapter":str(p),"files":r.manifest(p)}
            self.assertEqual(r.verify_version(rec),p)
            (p/"adapters.safetensors").write_bytes(b"changed")
            with self.assertRaises(RuntimeError): r.verify_version(rec)

    def test_two_generations_inherit_promoted_adapter(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(r,"ROOT",Path(tmp)):
            root=Path(tmp); model=root/"base"; model.mkdir()
            r.atomic(root/"base.json",{"repo":"fake","revision":"fake","files":{}})
            parents=[]
            def train(model,parent,folder,recipe,seed,steps,deadline):
                parents.append(parent)
                adapter=folder/"adapter"; adapter.mkdir()
                (adapter/"adapters.safetensors").write_bytes(b"fake")
                return adapter
            def worker(mode,model,adapter,payload,folder,name,deadline):
                if mode=="advise":
                    return [{"agent":a,"output":"reasoning"} for a in r.AGENTS]
                rows=[{**x,"correct":name.startswith("candidate") or i<len(payload)//2}
                      for i,x in enumerate(payload)]
                return {"rows":rows,"scores":d.score(rows)}
            with patch.object(r.sys,"platform","darwin"), patch.object(r.platform,"machine",return_value="arm64"), \
                 patch.object(r,"setup",return_value=model), patch.object(r,"check"), \
                 patch.object(r,"train",side_effect=train), patch.object(r,"worker",side_effect=worker):
                r.run(SimpleNamespace(rounds=2,steps=8,minutes=5))
            rec=r.read(root/"champion.json")
            self.assertIsNotNone(rec["parent"])
            self.assertEqual(parents[:2],[None,None])
            self.assertEqual(parents[2],parents[3])
            self.assertEqual(parents[2].parents[1].name,rec["parent"])
            self.assertEqual(r.read(root/"status.json")["state"],"completed")
            self.assertEqual(len(r.snapshot()["reports"]),2)

if __name__=="__main__": unittest.main()
