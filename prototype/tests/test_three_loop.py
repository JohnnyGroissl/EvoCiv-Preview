import sys
import unittest
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import learning_data as d
import three_loop as engine
import fast_research as lab
from fast_data import score

class LearningTests(unittest.TestCase):
    def test_pool_and_selection(self):
        pool=d.task_pool(1,36)
        self.assertEqual(pool,d.task_pool(1,36))
        self.assertEqual(len(set(r["id"] for r in pool)),36)
        probes=[{"id":r["id"],"samples":2,"correct_count":i%3} for i,r in enumerate(pool)]
        for m in d.METHODS:
            selected=d.select_training(pool,probes,m,5)
            self.assertEqual(len(selected),24)
            self.assertEqual(set(x["family"] for x in selected),set(d.FAMILIES))
            self.assertTrue(all(x in pool for x in selected))
        with self.assertRaises(ValueError):d.select_training(pool,[],"repair",5)
    def test_method_learning(self):
        self.assertEqual(d.select_method([],0),"frontier")
        self.assertEqual(d.select_method([{"method":"frontier","reward":0}],1),"repair")
        h=[{"method":m,"reward":1 if m=="repair" else -1} for m in d.METHODS]
        self.assertEqual(d.select_method(h,4),"blend25")
        h.append({"method":"blend25","reward":-1})
        self.assertEqual(d.select_method(h,4),"repair")
    def test_external_source(self):
        raw=[{"pages":1},[{"id":f"A{chr(65+i//26)}{chr(65+i%26)}","name":f"Country {i}","capitalCity":f"Capital {i}","region":{"id":"X","value":"Region"}} for i in range(60)]]
        facts=d.source_rows(raw)
        self.assertEqual(len(facts),60)
        pack={"source":d.SOURCE,"terms":d.TERMS,"raw_json":raw,"facts":facts,"facts_sha256":d.digest(facts)}
        self.assertEqual(d.validate_pack(pack),facts)
        selected=d.fact_tasks(facts,7)
        self.assertEqual(len(selected),12)
        self.assertNotEqual(d.fact_recall(selected)[0]["prompt"],selected[0]["prompt"])
        pack["facts_sha256"]="bad"
        with self.assertRaises(ValueError):d.validate_pack(pack)
    def test_transfer_is_not_training_template(self):
        train={r["prompt"] for r in d.task_pool(5)}
        self.assertFalse(train & {r["prompt"] for r in d.eval_suite(5)})
    def test_confirmation_disjoint(self):
        a=d.eval_suite(1,48)
        b=d.eval_suite(1,72,{r["prompt"] for r in a})
        self.assertEqual(len(a),60)
        self.assertEqual(len(b),84)
        self.assertEqual(len({r["prompt"] for r in a+b}),144)
        with self.assertRaises(ValueError):d.validate_eval([],a)

    def test_transactional_report_recovery(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(lab,"ROOT",Path(tmp)):
            path=engine.root()/"runs"/"test"/"report.json"
            lab.atomic(path,{"run":"test","transactional":True,"promoted":True})
            self.assertFalse(engine.snapshot()["reports"][0]["promoted"])
            self.assertFalse(engine.snapshot()["reports"][0]["finalized"])
            state=engine.load_state();state["committed"]["test"]=True;engine.commit_state(state)
            self.assertTrue(engine.snapshot()["reports"][0]["promoted"])
            self.assertTrue(engine.snapshot()["reports"][0]["finalized"])

    def test_knowledge_prefers_failures(self):
        pool=[{"id":str(i)} for i in range(4)]
        probes=[{"id":str(i),"samples":2,"correct_count":2 if i<2 else 0} for i in range(4)]
        self.assertEqual([r["id"] for r in d.select_knowledge(pool,probes,2)],["2","3"])

    def test_two_rounds_with_mock_workers_preserve_v2(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(lab,"ROOT",Path(tmp)):
            root=Path(tmp)
            model=root/"base";model.mkdir()
            old=root/"legacy_adapter";old.mkdir();(old/"adapters.safetensors").write_bytes(b"old")
            v2={"id":"legacy","adapter":str(old),"files":lab.manifest(old),"scores":{"all":.2}}
            lab.atomic(root/"champion.json",v2)
            parent_refs=[]
            def fake_worker(mode,model,adapter,payload,folder,name,seed,deadline,samples=2):
                if mode=="probe": return [{"id":r["id"],"samples":samples,"correct_count":(i//6)%3} for i,r in enumerate(payload)]
                rows=[{**r,"correct":name.endswith("candidate") or i<len(payload)//2,
                       "strict":name.endswith("candidate") or i<len(payload)//2} for i,r in enumerate(payload)]
                return {"rows":rows,"scores":score(rows),"strict":sum(r["strict"] for r in rows)/len(rows)}
            def fake_train(model,parent,folder,rows,seed,steps,deadline):
                parent_refs.append(parent)
                adapter=folder/"adapter";adapter.mkdir()
                (adapter/"adapters.safetensors").write_bytes(b"fake")
                return adapter,{"elapsed_seconds":1,"files":lab.manifest(adapter)}
            with patch.object(engine.sys,"platform","darwin"),patch.object(engine.platform,"machine",return_value="arm64"),\
                 patch.object(lab,"setup",return_value=model),patch.object(lab,"check"),\
                 patch.object(engine,"worker",side_effect=fake_worker),patch.object(engine,"train",side_effect=fake_train):
                engine.run(SimpleNamespace(rounds=2,steps=8,minutes=5,require_knowledge=False,inherit_v2=True))
            champion=engine.record("champion.json")
            self.assertIsNotNone(champion)
            self.assertEqual(parent_refs[:2],[old,old])
            self.assertEqual(parent_refs[2],parent_refs[3])
            self.assertEqual(parent_refs[2].parents[1].name,champion["parent"])
            self.assertEqual(lab.read(root/"champion.json"),v2)
            self.assertEqual(len(engine.record("methods.json")),2)
            self.assertGreater(len(engine.record("replay.json")),0)

if __name__=="__main__":unittest.main()
