import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import v7_public as audit
import v7_data as data
import v7_lab as v7
import fast_research as lab

class V7PublicTests(unittest.TestCase):
    def setup_run(self,folder):
        datasets={}
        for name in ("train","valid","dev","holdout"):
            path=folder/(name+".json")
            lab.atomic(path,[{"prompt":name}]);datasets[name]=lab.sha(path)
        report={"complete":True,"command":"learn","protocol":v7.PROTOCOL,"model":"1.5B",
                "datasets":datasets,"selected":{},"candidates":{}}
        for kind in ("answer","reasoning"):
            label=kind+"-1e-05"
            path=folder/label/"adapter";path.mkdir(parents=True)
            (path/"adapters.safetensors").write_bytes(kind.encode())
            report["selected"][kind]=label
            report["candidates"][label]={"reasoning":kind=="reasoning","checkpoint":{"id":label,"adapter":str(path),"files":lab.manifest(path)}}
        lab.atomic(folder/"report.json",report)
        return report

    def test_frozen_selection_and_tamper(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);report=self.setup_run(folder)
            before=lab.sha(folder/"report.json")
            _,models=audit.frozen_models(folder,"1.5B")
            self.assertEqual(set(models),{"base","answer","reasoning"})
            self.assertIsNone(models["base"])
            for kind in ("answer","reasoning"):self.assertIsNotNone(lab.verify_version(models[kind]))
            self.assertEqual(before,lab.sha(folder/"report.json"))
            with self.assertRaises(ValueError):audit.frozen_models(folder,"0.5B")
            report["complete"]=False;lab.atomic(folder/"report.json",report)
            with self.assertRaises(ValueError):audit.frozen_models(folder,"1.5B")
            report["complete"]=True;lab.atomic(folder/"report.json",report)
            (folder/"holdout.json").write_text("tampered")
            with self.assertRaises(ValueError):audit.frozen_models(folder,"1.5B")

    def test_adapter_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);report=self.setup_run(folder)
            label=report["selected"]["answer"]
            report["candidates"][label]["checkpoint"]["adapter"]=str(folder/"other")
            lab.atomic(folder/"report.json",report)
            with self.assertRaises(ValueError):audit.frozen_models(folder,"1.5B")

    def test_download_uses_explicit_workspace(self):
        import public_benchmark as pb
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/"v7_foundation"
            legacy=Path(tmp)/"fast_v2"
            with patch.object(lab,"ROOT",legacy):
                cmd=audit.fetch_command(target)
                self.assertEqual(cmd[-3:],["_fetch","--state-root",str(target)])
                with patch.object(sys,"argv",cmd[1:]),patch.object(pb,"fetch") as fetch:
                    pb.main()
                    fetch.assert_called_once_with(target)
                self.assertEqual(pb.cached("gsm8k",target),target/"public_benchmark"/"datasets"/"gsm8k.parquet")
                self.assertNotEqual(pb.cached("gsm8k"),pb.cached("gsm8k",target))

    def test_public_inputs_and_label_override(self):
        row={"id":"g:1","family":"gsm8k","prompt":"question","answer":"42","max_tokens":192}
        self.assertEqual(audit.raw_inputs([row]),[{"id":"g:1","family":"gsm8k","prompt":"question"}])
        with self.assertRaises(ValueError):data.grade([row],[{"id":"g:1","output":"99","answer":"99"}])
        with self.assertRaises(ValueError):data.grade([row],[{"id":"g:1","output":"42","family":"other"}])

if __name__=="__main__":unittest.main()
