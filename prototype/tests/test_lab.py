"""Pure-Python contract tests. Does not require MLX, MLflow, or a GPU."""
import hashlib
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import desktop_snapshot
import installed_setup
import lab


class LabTests(unittest.TestCase):
    def temp_workspace(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        state = Path(directory) / "state"
        self.enterContext(patch.multiple(
            lab, STATE=state, DB=state / "research.sqlite3", DATA=state / "datasets" / "demo_v1",
            CHECKPOINTS=state / "checkpoints", RELEASES=state / "releases", LOGS=state / "logs",
        ))

    def test_generation_is_deterministic_and_correct(self):
        a = lab.make_case("arithmetic", 2, "holdout")
        b = lab.make_case("arithmetic", 2, "holdout")
        self.assertEqual(a, b)
        expr = a["prompt"].split("Calculate ")[1].split(". Answer")[0]
        self.assertEqual(int(a["answer"]), eval(expr, {"__builtins__": {}}, {}))

    def test_family_and_split_prompts_differ(self):
        for kind in ("arithmetic", "comparison", "modulo", "sequence"):
            self.assertNotEqual(lab.make_case(kind, 0, "train")["prompt"],
                                lab.make_case(kind, 0, "holdout")["prompt"])

    def test_answer_parser(self):
        self.assertEqual(lab.clean_answer("-23."), "-23")
        self.assertEqual(lab.clean_answer("9"), "9")
        self.assertIsNone(lab.clean_answer("I think 9"))

    def test_db_schema_and_data_in_temp_workspace(self):
        self.temp_workspace()
        lab.cmd_init(SimpleNamespace(seed_demo=True))
        with lab.conn() as cx:
            self.assertEqual(cx.execute("SELECT count(*) FROM proposals").fetchone()[0], 0)
        self.assertEqual(len((lab.DATA / "train.jsonl").read_text().splitlines()), 240)
        self.assertEqual(len((lab.DATA / "holdout.jsonl").read_text().splitlines()), 60)
        row = json.loads((lab.DATA / "train.jsonl").read_text().splitlines()[0])
        self.assertEqual(row["messages"][-1]["role"], "assistant")

    def test_desktop_snapshot_reflects_review_and_evaluation_records(self):
        self.temp_workspace()
        self.assertFalse(desktop_snapshot.snapshot()["initialized"])
        self.assertFalse(lab.STATE.exists())

        with lab.conn() as cx:
            cx.execute("INSERT INTO proposals(id,created,role,content) VALUES(?,?,?,?)",
                       ("p-first", lab.now(), "scientist", "A proposed experiment"))
            cx.execute("INSERT INTO experiments(id,created,status,base_model) VALUES(?,?,?,?)",
                       ("exp-first", lab.now(), "completed", lab.MODEL))
            cx.execute("INSERT INTO evaluations VALUES (?,?,?,?,?,?,?,?)",
                       ("eval-first", lab.now(), "exp-first", lab.MODEL, None,
                        '{"all": 0.75}', "eval-results.json", 1.0))
            cx.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?)",
                       ("0.1.0", lab.now(), "exp-first", "adapter", "a" * 64, "First candidate"))

        self.assertEqual(desktop_snapshot.snapshot()["proposal_counts"], {"pending": 1})
        lab.cmd_approve(SimpleNamespace(id="p-first", yes=True))
        with self.assertRaisesRegex(SystemExit, "Proposal already approved"):
            lab.cmd_approve(SimpleNamespace(id="p-first", yes=False))

        data = desktop_snapshot.snapshot()
        self.assertTrue(data["initialized"])
        self.assertEqual(data["proposal_counts"], {"approved": 1})
        self.assertEqual(data["proposals"][0]["content"], "A proposed experiment")
        self.assertEqual(data["experiment_count"], 1)
        self.assertEqual(data["experiments"][0]["id"], "exp-first")
        self.assertEqual(data["evaluations"][0]["scores"], {"all": 0.75})
        self.assertEqual(data["release_count"], 1)
        self.assertEqual(data["releases"][0]["version"], "0.1.0")

    def test_installed_setup_resumes_and_preserves_existing_workspace(self):
        self.temp_workspace()
        model_path = lab.STATE / "models" / "smollm"
        self.enterContext(patch.dict(os.environ, {"EVOCIV_LOCAL_MODEL": str(model_path)}))
        self.enterContext(patch.object(installed_setup, "MODEL_WEIGHTS_SIZE", 4))
        self.enterContext(patch.object(installed_setup, "MODEL_WEIGHTS_SHA256", hashlib.sha256(b"test").hexdigest()))

        def download(*args, **kwargs):
            self.assertEqual(os.environ["HF_HUB_DISABLE_XET"], "1")
            model_path.mkdir(parents=True)
            for filename in installed_setup.MODEL_FILES:
                (model_path / filename).write_bytes(b"test")

        download_model = Mock(side_effect=download)
        self.enterContext(patch.dict(sys.modules, {"huggingface_hub": SimpleNamespace(
            snapshot_download=download_model, hf_hub_download=Mock(),
        )}))
        installed_setup.prepare(workspace_only=True)
        self.assertTrue(desktop_snapshot.snapshot()["demo_ready"])
        self.assertFalse(desktop_snapshot.snapshot()["model_ready"])
        download_model.assert_not_called()

        train = lab.DATA / "train.jsonl"
        original = train.read_text()
        train.write_text(original + "\n")
        (lab.DATA / "valid.jsonl").unlink()
        installed_setup.prepare()
        installed_setup.prepare()
        self.assertEqual(train.read_text(), original + "\n")
        self.assertTrue(desktop_snapshot.snapshot()["model_ready"])
        download_model.assert_called_once_with(lab.MODEL, revision=installed_setup.MODEL_REVISION, token=False,
                                               local_dir=str(model_path), allow_patterns=list(installed_setup.MODEL_FILES))

    def test_installed_setup_replaces_a_corrupt_resumed_model(self):
        self.temp_workspace()
        model = lab.STATE / "models" / "smollm"
        self.enterContext(patch.dict(os.environ, {"EVOCIV_LOCAL_MODEL": str(model)}))
        self.enterContext(patch.object(installed_setup, "MODEL_WEIGHTS_SIZE", 4))
        self.enterContext(patch.object(installed_setup, "MODEL_WEIGHTS_SHA256", hashlib.sha256(b"good").hexdigest()))

        def resume():
            model.mkdir(parents=True)
            for filename in installed_setup.MODEL_FILES:
                (model / filename).write_bytes(b"oops")

        weights = model / "model.safetensors"
        retry = Mock(side_effect=lambda *args, **kwargs: weights.write_bytes(b"good"))
        self.enterContext(patch.dict(sys.modules, {"huggingface_hub": SimpleNamespace(
            snapshot_download=Mock(side_effect=lambda *args, **kwargs: resume()), hf_hub_download=retry,
        )}))
        installed_setup.prepare()
        retry.assert_called_once_with(lab.MODEL, "model.safetensors", force_download=True, token=False,
                                      revision=installed_setup.MODEL_REVISION, local_dir=str(model))
        self.assertTrue(installed_setup.model_ready())
        weights.write_bytes(b"bad")
        self.assertFalse(installed_setup.model_ready())


if __name__ == "__main__":
    unittest.main()
