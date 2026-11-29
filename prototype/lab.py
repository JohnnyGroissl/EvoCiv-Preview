#!/usr/bin/env python3
"""Local-first AI research-corporation prototype.

Requires Python 3.11+. Tracking/registry use stdlib SQLite; MLflow + MLX are optional
until training/evaluation. This scaffold never auto-launches cloud instances.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STATE = Path(os.environ.get("EVOCIV_STATE", ROOT / "state")).expanduser().resolve()
DB = STATE / "research.sqlite3"
DATA = STATE / "datasets" / "demo_v1"
CHECKPOINTS = STATE / "checkpoints"
RELEASES = STATE / "releases"
LOGS = STATE / "logs"
MODEL = "mlx-community/SmolLM3-3B-4bit"
SERVER = "http://127.0.0.1:8080/v1/chat/completions"
ROLES = {
    "scientist": "Suggest a falsifiable hypothesis that improves transfer learning and reasoning across domains.",
    "engineer": "Suggest a minimal implementation and a reproducible technical experiment.",
    "teacher": "Suggest an adaptive curriculum with verified labels and held-out generalization checks.",
    "critic": "Find confounders, leakage risks, reward hacking, and cheaper baseline comparisons.",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id(prefix):
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


def sha(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def conn():
    STATE.mkdir(parents=True, exist_ok=True)
    cx = sqlite3.connect(DB)
    cx.row_factory = sqlite3.Row
    cx.execute("PRAGMA foreign_keys=ON")
    cx.executescript("""
    CREATE TABLE IF NOT EXISTS proposals (
      id TEXT PRIMARY KEY, created TEXT NOT NULL, role TEXT NOT NULL,
      content TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'pending'
    );
    CREATE TABLE IF NOT EXISTS experiments (
      id TEXT PRIMARY KEY, created TEXT NOT NULL, finished TEXT,
      proposal_id TEXT, status TEXT NOT NULL,
      base_model TEXT NOT NULL, adapter_dir TEXT, dataset_hash TEXT,
      elapsed_s REAL, iters INTEGER, error TEXT,
      FOREIGN KEY(proposal_id) REFERENCES proposals(id)
    );
    CREATE TABLE IF NOT EXISTS evaluations (
      id TEXT PRIMARY KEY, created TEXT NOT NULL, experiment_id TEXT,
      base_model TEXT NOT NULL, adapter_dir TEXT, scores_json TEXT NOT NULL,
      results_file TEXT NOT NULL, elapsed_s REAL,
      FOREIGN KEY(experiment_id) REFERENCES experiments(id)
    );
    CREATE TABLE IF NOT EXISTS checkpoints (
      version TEXT PRIMARY KEY, created TEXT NOT NULL,
      experiment_id TEXT NOT NULL, adapter_dir TEXT NOT NULL,
      adapter_sha256 TEXT NOT NULL, notes TEXT NOT NULL,
      FOREIGN KEY(experiment_id) REFERENCES experiments(id)
    );
    """)
    cx.commit()
    return cx


def make_case(kind, index, phase):
    # All answers are mechanically computed, not language-model invented.
    # Distinct numerical ranges across train/validation/holdout mitigate exact duplication.
    rng = random.Random(f"ai-lab-demo-v1:{kind}:{phase}:{index}")
    shift = {"train": 0, "valid": 1100, "holdout": 4000}[phase]
    a = rng.randint(10, 99) + shift
    b = rng.randint(5, 97) + shift
    c = rng.randint(1, 70) + shift
    if kind == "arithmetic":
        prompt, answer = f"Calculate {a} + {b} - {c}. Answer with only the integer.", str(a + b - c)
    elif kind == "comparison":
        prompt, answer = f"Which integer is largest: {a}, {b}, {c}? Answer with only the integer.", str(max(a, b, c))
    elif kind == "modulo":
        divisor = rng.randint(2, 9)
        prompt, answer = f"Find the remainder when {a} is divided by {divisor}. Answer with only the integer.", str(a % divisor)
    elif kind == "sequence":
        delta = rng.randint(2, 11)
        prompt, answer = f"Continue the arithmetic sequence: {a}, {a+delta}, {a+2*delta}, ? Answer with only the integer.", str(a + 3 * delta)
    else:
        raise ValueError(kind)
    return {"family": kind, "prompt": prompt, "answer": answer, "id": f"{phase}-{kind}-{index:04d}"}


def write_demo_file(path, rows, only_missing):
    if only_missing and path.is_file():
        return
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as output:
        staged = Path(output.name)
        try:
            for row in rows:
                output.write(json.dumps(row) + "\n")
            output.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def seed_data(only_missing=False):
    DATA.mkdir(parents=True, exist_ok=True)
    families = ("arithmetic", "comparison", "modulo", "sequence")
    for phase, filename, n in [("train", "train.jsonl", 60), ("valid", "valid.jsonl", 12)]:
        cases = (make_case(kind, i, phase) for kind in families for i in range(n))
        rows = ({"messages": [{"role": "user", "content": case["prompt"]},
                              {"role": "assistant", "content": case["answer"]}]} for case in cases)
        write_demo_file(DATA / filename, rows, only_missing)
    # This file intentionally lives only in state/, not in agent research prompts.
    # It is NOT a secure secret holdout against agents with file system access.
    holdout = (make_case(kind, i, "holdout") for kind in families for i in range(15))
    write_demo_file(DATA / "holdout.jsonl", holdout, only_missing)
    print("Generated demonstration data (240 train / 48 validation / 60 holdout).")
    print("WARNING: Toy arithmetic tests cannot measure general intelligence.")


def log_mlflow(run_name, params, metrics, files):
    """MLflow is optional, but failing to track is explicit rather than hidden."""
    try:
        import mlflow
    except ImportError:
        print("MLflow unavailable: SQLite tracking continues. pip install mlflow for the UI.")
        return
    mlflow.set_tracking_uri(f"sqlite:///{(STATE / 'mlflow.db').as_posix()}")
    mlflow.set_experiment("AI_Civilization_Research")
    with mlflow.start_run(run_name=run_name):
        for key, val in params.items():
            if val is not None:
                mlflow.log_param(key, str(val))
        for key, val in metrics.items():
            mlflow.log_metric(key, float(val))
        for f in files:
            if Path(f).exists():
                mlflow.log_artifact(str(f))


def cmd_init(args):
    with conn():
        pass
    CHECKPOINTS.mkdir(exist_ok=True)
    RELEASES.mkdir(exist_ok=True)
    LOGS.mkdir(exist_ok=True)
    if args.seed_demo:
        seed_data()
    print(f"Initialized research workspace: {STATE}")
    print(f"Research database: {DB}")


def agent_messages(role, mission):
    instruction = (f"You are the {role} of an AI research laboratory. {ROLES[role]} "
                   "Goal: improve the broad out-of-distribution capability of a <=3B parameter model. "
                   "Be skeptical. Supply hypothesis, cheapest control, proposed training data, "
                   "independent evaluation, failure modes, and approximate compute cost. "
                   "Never claim experiments ran unless you have evidence. You may only propose research, not execute anything.")
    return [{"role": "system", "content": instruction}, {"role": "user", "content": mission}]


def ask_agent(role, endpoint, model, mission):
    payload = {"model": model, "messages": agent_messages(role, mission), "max_tokens": 700, "temperature": 0.4}
    req = urllib.request.Request(endpoint,
        json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as response:
        obj = json.load(response)
    return obj["choices"][0]["message"]["content"]


def model_source(model):
    return os.environ.get("EVOCIV_LOCAL_MODEL", model) if model == MODEL else model


def local_proposal_generator(model):
    from mlx_lm import generate, load
    from mlx_lm.sample_utils import make_sampler

    weights, tokenizer = load(model_source(model))
    sampler = make_sampler(temp=0.4)

    def ask(role, mission):
        prompt = tokenizer.apply_chat_template(agent_messages(role, mission), tokenize=False,
                                               add_generation_prompt=True, enable_thinking=False)
        return generate(weights, tokenizer, prompt=prompt, sampler=sampler, max_tokens=700).strip()

    return ask


def cmd_propose(args):
    local_ask = local_proposal_generator(args.model) if getattr(args, "local", False) else None
    with conn() as cx:
        # Institutional memory: recent proposals and measured results are visible
        # to the research roles; raw holdout answers are deliberately omitted.
        recent = cx.execute("SELECT role,content,status FROM proposals ORDER BY created DESC,id DESC LIMIT 5").fetchall()
        evaluations = cx.execute("SELECT experiment_id,scores_json FROM evaluations ORDER BY created DESC,id DESC LIMIT 3").fetchall()
        history = "\n".join(f"{r['role']} [{r['status']}]: {r['content'][:500]}" for r in recent)
        outcomes = "\n".join(f"{e['experiment_id'] or 'baseline'}: demo-only {e['scores_json']}" for e in evaluations)
        mission = ("Design one inexpensive, falsifiable experiment for generalizable reasoning gains. "
                   "Do not mistake toy scores for general capability. Prior research:\n"
                   + (history or "None") + "\nKnown evaluations:\n" + (outcomes or "None"))
        for role in args.roles:
            try:
                content = local_ask(role, mission) if local_ask else ask_agent(role, args.endpoint, args.model, mission)
                if not content:
                    raise ValueError("The model returned an empty proposal")
            except (urllib.error.URLError, KeyError, ValueError) as e:
                hint = "" if local_ask else " Start MLX server first."
                print(f"Could not consult {role}: {e}.{hint}", file=sys.stderr)
                return 1
            pid = new_id("p")
            cx.execute("INSERT INTO proposals(id,created,role,content,status) VALUES (?,?,?,?,?)",
                       (pid, now(), role, content, "pending"))
            print(f"\n[{pid}] {role.upper()} (PENDING REVIEW)\n{content}\n")
    print("Research proposals saved. They do not execute commands or edit training data.")
    return 0


def cmd_proposals(args):
    with conn() as cx:
        rows = cx.execute("SELECT * FROM proposals ORDER BY created DESC, id DESC LIMIT ?", (args.limit,)).fetchall()
    if not rows:
        print("No proposals yet. Run 'python lab.py propose' with a local model server.")
    for r in rows:
        print(f"{r['id']} | {r['role']} | {r['status']} | {r['created']}")
        if args.full:
            print(r["content"], "\n")


def cmd_approve(args):
    status = "approved" if args.yes else "rejected"
    with conn() as cx:
        decision = cx.execute("UPDATE proposals SET status=? WHERE id=? AND status='pending'", (status, args.id))
        if not decision.rowcount:
            row = cx.execute("SELECT status FROM proposals WHERE id=?", (args.id,)).fetchone()
            if not row:
                raise SystemExit("Unknown proposal ID")
            raise SystemExit(f"Proposal already {row['status']}")
    print(f"Proposal {args.id}: {status}")


def cmd_train(args):
    if not sys.platform == "darwin":
        raise SystemExit("Real MLX training requires macOS Apple Silicon. Run this on your Mac.")
    if not (DATA / "train.jsonl").exists():
        raise SystemExit("Missing data; run python lab.py init --seed-demo")
    if not (20 <= args.iters <= 300):
        raise SystemExit("Starter training steps must be between 20 and 300")
    if not (60 <= args.max_seconds <= 7200):
        raise SystemExit("Maximum runtime must be 60–7200 seconds")
    with conn() as cx:
        proposal = cx.execute("SELECT * FROM proposals WHERE id=?", (args.proposal,)).fetchone()
        if not proposal or proposal["status"] != "approved":
            raise SystemExit("Training requires an existing approved proposal. No auto-training.")
        exp_id = new_id("exp")
        adapter = CHECKPOINTS / exp_id
        adapter.mkdir(parents=True, exist_ok=False)
        dataset_hash = sha(DATA / "train.jsonl")
        cx.execute("INSERT INTO experiments(id,created,proposal_id,status,base_model,adapter_dir,dataset_hash,iters) VALUES(?,?,?,?,?,?,?,?)",
                   (exp_id, now(), args.proposal, "running", MODEL, str(adapter), dataset_hash, args.iters))
    log_file = LOGS / (exp_id + ".txt")
    cmd = [sys.executable, "-m", "mlx_lm", "lora", "--model", model_source(MODEL), "--train", "--data", str(DATA),
           "--adapter-path", str(adapter), "--iters", str(args.iters),
           "--batch-size", "1", "--max-seq-length", "256", "--learning-rate", "1e-5"]
    print(f"Starting REAL LoRA training: {exp_id}")
    print("No AWS instance or remote GPU will be launched.")
    start = time.monotonic()
    status, err = "completed", None
    with log_file.open("w") as f:
        f.write(" ".join(cmd) + "\n")
        f.flush()
        try:
            proc = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, timeout=args.max_seconds, check=False)
            if proc.returncode:
                status, err = "failed", f"mlx_lm.lora exit code {proc.returncode}"
        except subprocess.TimeoutExpired:
            status, err = "timeout", f"Hard stop after {args.max_seconds}s"
        except FileNotFoundError:
            status, err = "failed", "mlx_lm.lora not installed; pip install 'mlx-lm[train]'"
    elapsed = time.monotonic() - start
    adapter_file = adapter / "adapters.safetensors"
    if status == "completed" and not adapter_file.is_file():
        status, err = "failed", "Training exited successfully but adapter weights were not found"
    with conn() as cx:
        cx.execute("UPDATE experiments SET status=?,finished=?,elapsed_s=?,error=? WHERE id=?",
                   (status, now(), round(elapsed, 2), err, exp_id))
    log_mlflow(exp_id, {"base_model": MODEL, "dataset_sha256": dataset_hash,
                        "proposal_id": args.proposal, "status": status, "iters": args.iters,
                        "adapter_path": str(adapter)}, {"train_elapsed_s": elapsed}, [log_file])
    print(f"{exp_id}: {status}; elapsed={elapsed:.1f}s; log={log_file}")
    if err:
        print(err, file=sys.stderr)
        return 1
    print(f"Weights saved: {adapter_file}")
    print(f"Evaluate with: python lab.py evaluate --experiment {exp_id}")
    return 0


def clean_answer(value):
    # Exact integer-only response expected for this narrowly defined demo.
    v = value.strip()
    match = re.fullmatch(r"(?:[-+]?\d+)(?:\s*[.!])?", v)
    if not match:
        return None
    return str(int(re.match(r"[-+]?\d+", v).group()))


def cmd_evaluate(args):
    if sys.platform != "darwin":
        raise SystemExit("MLX inference requires macOS Apple Silicon.")
    try:
        from mlx_lm import load, generate
    except ImportError:
        raise SystemExit("pip install 'mlx-lm[train]' required")
    adapter = None
    exp_id = None
    if args.experiment:
        with conn() as cx:
            exp = cx.execute("SELECT * FROM experiments WHERE id=?", (args.experiment,)).fetchone()
        if not exp or exp["status"] != "completed":
            raise SystemExit("Experiment is missing or not completed")
        adapter = exp["adapter_dir"]
        exp_id = args.experiment
    base_model = exp["base_model"] if exp_id else MODEL
    model, tokenizer = load(model_source(base_model), adapter_path=adapter)
    results = []
    start = time.monotonic()
    # For a production system, evaluators must live outside agents' writable sandboxes.
    with (DATA / "holdout.jsonl").open() as f:
        cases = [json.loads(line) for line in f]
    for idx, case in enumerate(cases, 1):
        prompt = tokenizer.apply_chat_template([{"role": "user", "content": case["prompt"]}],
                                               tokenize=False, add_generation_prompt=True, enable_thinking=False)
        response = generate(model, tokenizer, prompt=prompt, max_tokens=24)
        output = response.text if hasattr(response, "text") else str(response)
        correct = clean_answer(output) == case["answer"]
        results.append({**case, "model_output": output, "correct": bool(correct)})
        if idx % 10 == 0:
            print(f"Evaluated {idx}/{len(cases)}")
    scores = {}
    for family in sorted(set(r["family"] for r in results)):
        group = [r for r in results if r["family"] == family]
        scores[family] = round(sum(r["correct"] for r in group) / len(group), 4)
    scores["all"] = round(sum(r["correct"] for r in results) / len(results), 4)
    eval_id = new_id("eval")
    path = LOGS / (eval_id + ".json")
    path.write_text(json.dumps({"eval_id": eval_id, "experiment": exp_id, "scores": scores,
                                "results": results}, indent=2))
    elapsed = time.monotonic() - start
    with conn() as cx:
        cx.execute("INSERT INTO evaluations VALUES (?,?,?,?,?,?,?,?)",
                   (eval_id, now(), exp_id, base_model, adapter, json.dumps(scores), str(path), elapsed))
    log_mlflow(eval_id, {"experiment_id": exp_id or "baseline", "model": base_model,
                         "suite": "DEMO_ONLY_4_TINY_TASK_FAMILIES"},
               {f"toy_{k}_accuracy": v for k, v in scores.items()} | {"eval_elapsed_s": elapsed}, [path])
    print(f"{eval_id} | {('BASELINE' if not exp_id else exp_id)} | {scores} | {elapsed:.1f}s")
    print("WARNING: This demonstration score MUST NOT be interpreted as general intelligence.")


def cmd_checkpoint(args):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,49}", args.version) or args.version.startswith("."):
        raise SystemExit("Version must be a short safe identifier (e.g. 0.1.0)")
    with conn() as cx:
        exp = cx.execute("SELECT * FROM experiments WHERE id=?", (args.experiment,)).fetchone()
        if not exp or exp["status"] != "completed":
            raise SystemExit("Only completed training runs may be archived")
        adapter = Path(exp["adapter_dir"])
        weights = adapter / "adapters.safetensors"
        if not weights.is_file():
            raise SystemExit("No trained weights found")
        existing = cx.execute("SELECT version FROM checkpoints WHERE version=?", (args.version,)).fetchone()
        if existing:
            raise SystemExit("Version exists; checkpoints are immutable")
        # Copy to a stable, versioned directory so later experiments cannot
        # accidentally overwrite this checkpoint.
        dst = RELEASES / args.version
        RELEASES.mkdir(exist_ok=True)
        if dst.exists():
            raise SystemExit("Release directory already exists")
        shutil.copytree(adapter, dst)
        dst_weights = dst / "adapters.safetensors"
        record = {"version": args.version, "created": now(), "base_model": MODEL,
                  "experiment_id": args.experiment, "adapter_dir": str(dst),
                  "adapter_sha256": sha(dst_weights), "training_data_sha256": exp["dataset_hash"],
                  "notes": args.notes, "evaluation_status": "not_verified_for_general_intelligence"}
        manifest = dst / "checkpoint.json"
        manifest.write_text(json.dumps(record, indent=2))
        cx.execute("INSERT INTO checkpoints VALUES (?,?,?,?,?,?)",
                   (args.version, record["created"], args.experiment, str(dst), record["adapter_sha256"], args.notes))
    print(f"Archived checkpoint {args.version}: {manifest}")
    print("This is a candidate snapshot, not a verified intelligence improvement.")


def cmd_verify(args):
    with conn() as cx:
        row = cx.execute("SELECT * FROM checkpoints WHERE version=?", (args.version,)).fetchone()
    if not row:
        raise SystemExit("Unknown checkpoint")
    weights = Path(row["adapter_dir"]) / "adapters.safetensors"
    if not weights.is_file():
        raise SystemExit("Missing adapter weights")
    observed = sha(weights)
    if observed != row["adapter_sha256"]:
        raise SystemExit("CHECKPOINT INTEGRITY FAILURE: weights differ from registry")
    print(f"Checkpoint {args.version}: SHA-256 verified, path={row['adapter_dir']}")


def cmd_status(args):
    with conn() as cx:
        n_proposals = cx.execute("SELECT status,count(*) n FROM proposals GROUP BY status").fetchall()
        exps = cx.execute("SELECT id,status,elapsed_s,created FROM experiments ORDER BY created DESC,id DESC LIMIT 10").fetchall()
        evals = cx.execute("SELECT id,experiment_id,scores_json FROM evaluations ORDER BY created DESC,id DESC LIMIT 10").fetchall()
        ckpts = cx.execute("SELECT version,experiment_id,created FROM checkpoints ORDER BY created DESC,version DESC LIMIT 10").fetchall()
    print("=== AI RESEARCH CORPORATION ===")
    print("Goal: 3B model with broad GPT-5.5-level capability (unproven long-term target)")
    print("Proposals:", ", ".join(f"{r['status']}={r['n']}" for r in n_proposals) or "none")
    print("Experiments:")
    for r in exps: print(f"  {r['id']} {r['status']} elapsed={r['elapsed_s']}")
    print("Toy evaluations (NOT general intelligence scores):")
    for r in evals: print(f"  {r['id']} {r['experiment_id'] or 'BASELINE'} {json.loads(r['scores_json'])}")
    print("Archived checkpoints:")
    for r in ckpts: print(f"  {r['version']} <- {r['experiment_id']}")
    print("MLflow UI: mlflow ui --backend-store-uri sqlite:///$(pwd)/state/mlflow.db --host 127.0.0.1 --port 5000")


def main():
    p = argparse.ArgumentParser(description="AI Research Corporation — local-first research scaffold")
    sub = p.add_subparsers(dest="cmd", required=True)
    init = sub.add_parser("init", help="Initialize SQLite, directories, and optional demo data")
    init.add_argument("--seed-demo", action="store_true")
    init.set_defaults(func=cmd_init)
    prop = sub.add_parser("propose", help="Ask distinct research roles for non-executable proposals")
    prop.add_argument("--endpoint", default=SERVER)
    prop.add_argument("--local", action="store_true", help="Generate directly with MLX without a server")
    prop.add_argument("--model", default=MODEL)
    prop.add_argument("--roles", nargs="+", choices=list(ROLES), default=list(ROLES))
    prop.set_defaults(func=cmd_propose)
    props = sub.add_parser("proposals", help="List and inspect research proposals")
    props.add_argument("--limit", type=int, default=20)
    props.add_argument("--full", action="store_true")
    props.set_defaults(func=cmd_proposals)
    approve = sub.add_parser("review", help="Explicitly approve/reject a proposal")
    approve.add_argument("id")
    group = approve.add_mutually_exclusive_group(required=True)
    group.add_argument("--yes", action="store_true")
    group.add_argument("--no", action="store_true")
    approve.set_defaults(func=cmd_approve)
    train = sub.add_parser("train", help="Run one approved REAL adapter training experiment")
    train.add_argument("--proposal", required=True)
    train.add_argument("--iters", type=int, default=40)
    train.add_argument("--max-seconds", type=int, default=1800)
    train.set_defaults(func=cmd_train)
    ev = sub.add_parser("evaluate", help="Compare candidate against demo baseline on local held-out tasks")
    ev.add_argument("--experiment", default=None)
    ev.set_defaults(func=cmd_evaluate)
    checkpoint = sub.add_parser("checkpoint", help="Register immutable candidate snapshot")
    checkpoint.add_argument("--experiment", required=True)
    checkpoint.add_argument("--version", required=True)
    checkpoint.add_argument("--notes", default="Unverified research candidate")
    checkpoint.set_defaults(func=cmd_checkpoint)
    verify = sub.add_parser("verify", help="Check archived adapter weights against original SHA-256")
    verify.add_argument("version")
    verify.set_defaults(func=cmd_verify)
    st = sub.add_parser("status", help="Show experiment, proposal, evaluation, and registry status")
    st.set_defaults(func=cmd_status)
    args = p.parse_args()
    result = args.func(args)
    return 0 if result is None else result


if __name__ == "__main__":
    raise SystemExit(main())
