# AI Research Civilization — local-first starter

**Mission:** A persistent multi-agent research organization attempts to improve the **general** capabilities of a maximum-3B-parameter language model, with a long-term aspiration of GPT-5.5-level performance. The aspiration is not a claim of feasibility.

## What is implemented

- Four research roles (`scientist`, `engineer`, `teacher`, `critic`) generating research proposals from a *real* local model endpoint.
- SQLite-based persistent research proposal queue, experiment metadata, evaluation records, and version registry.
- Explicit manual proposal approval before any training job. No unapproved arbitrary code execution by agents.
- A real MLX-LM LoRA/QLoRA training launcher with runtime timeout and no cloud access.
- A toy, four-family, automatically verified evaluation harness with saved individual outputs and a reproducible data generator.
- MLflow experiment tracking (when installed), including run metadata, metrics, and logs.
- Checkpoint manifest with weight file SHA-256 and training-data hash, allowing testable, identifiable model versions.

**Not implemented yet:** research agent code modification, live autonomous experiment planning/execution, real-world physics, births/reproduction, private agent LoRA training, collective weight consolidation, serious general-intelligence evaluation, distributed training, or AWS jobs. No model has been downloaded or trained by packaging this repository. This is an **honest first infrastructure layer**, not the complete proposed AI civilization.

## Requirements

- macOS on Apple Silicon, with at least 24 GB unified memory recommended for this initial 3B experiment.
- Python 3.11+ and working Internet only for initial model/package downloads.
- Enough free disk for the model cache, logs, and adapters.

## Install and start

```bash
cd ai_research_civilization_starter
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python lab.py init --seed-demo
python lab.py status
```

### Start the local 3B research-agent endpoint (a separate terminal)

```bash
source .venv/bin/activate
mlx_lm.server --model mlx-community/SmolLM3-3B-4bit
```

Model: https://huggingface.co/mlx-community/SmolLM3-3B-4bit

**Important:** To simplify the prototype, the agents and trainable target currently share the same baseline model. For meaningful research, use a capable independent researcher model and keep the candidate's training/evaluations separate. All agent proposals are untrusted hypotheses until verified.

### Generate research proposals

```bash
python lab.py propose
python lab.py proposals --full
python lab.py review p-EXAMPLE --yes  # Replace with an ID printed by propose
```

Research agents only propose. Their text cannot directly invoke shell commands, read the hidden evaluation file through this interface, or train a model.

### Run REAL 3B adapter training

The **first training job is intentionally just a pipeline integration smoke test** on trivial mathematical tasks. Its goal is to verify end-to-end infrastructure; it is NOT evidence of general intelligence improvement.

```bash
python lab.py evaluate                         # Baseline, before training
python lab.py train --proposal p-EXAMPLE --iters 40 --max-seconds 1800
python lab.py status
python lab.py evaluate --experiment exp-EXAMPLE
python lab.py checkpoint --experiment exp-EXAMPLE --version 0.1.0 --notes "Initial verified pipeline smoke test"
```

Replace `p-EXAMPLE` and `exp-EXAMPLE` with printed IDs.

To load a checkpoint for testing:

```bash
mlx_lm.generate \
  --model mlx-community/SmolLM3-3B-4bit \
  --adapter-path state/checkpoints/exp-EXAMPLE \
  --prompt "What is 18 + 35?" \
  --max-tokens 64
```

The base model and adapter together constitute the checkpoint; the adapter directory **alone is not a standalone LLM**. For portable standalone weights, separately fuse/export and verify inference before distribution.

### MLflow dashboard

```bash
mlflow ui --backend-store-uri "sqlite:///$(pwd)/state/mlflow.db" --host 127.0.0.1 --port 5000
```

Open http://127.0.0.1:5000. This is localhost-only. MLflow database is created by the first logged experiment/evaluation. `python lab.py status` works even if MLflow is unavailable. Baseline and post-training evaluation metrics appear with `toy_` prefixes to prevent misleading interpretations.

## Future roadmap

1. **Baseline science:** Add frozen, external evaluation sets covering reasoning, code, science, math, general knowledge, instruction following, and long-horizon agent tasks. Use the same harness for GPT-5.5 at comparable inference settings, and document the exact GPT-5.5 variant and API conditions. Keep this held-out data entirely outside agents' writable/retrievable workspace.
2. **True researchers:** Give agents sandboxed code/data workspaces, read-only access to prior results, code review, and bounded compute. A planner should generate structured hypotheses; a reviewer should reject weak proposals; only approved, reproducible experiments execute.
3. **Learning civilization:** Each researcher identity gets persistent memory and optional LoRA adaptation; teach through verified skill transfer; inherit successful changes as tested descendants; periodically distill verified discoveries into the shared researcher model.
4. **Target improvement:** The 3B candidate receives varied, verified training data and comparison-controlled SFT/RL experiments. Large-scale training can be moved to GPU workers with a hard spend cap.
5. **Model releases:** Freeze immutable model+tokenizer+adapter artifacts, track dataset and code hashes, evaluate generalization and regressions, provide local inference instructions, and only promote a candidate when it beats fixed-budget controls.

## Scientific guardrails

- Test on **previously unseen** tasks. Hold out entire task families and distributions, not just random examples of the same synthetic generator.
- Compare at equal total compute (training, agent inference, data generation, and evaluation), not just similar inference speeds.
- Never treat training loss or model-generated judge scores as evidence of broad intelligence.
- Keep distinct **agent-system gains** (tools, memory, prompts) and **weight-level gains** (same harness, improved 3B model).
- Do not let an autonomous agent alter benchmark answers, compute caps, model registry, or validation gates.
- Do not train on benchmark test answers. Maintain separate immutable evaluation environment.
- Log failures as carefully as successes; never overwrite baselines or checkpoints.
- No unapproved remote compute, financial spending, public release, or untrusted shell execution.

## Cost and hardware

The starter performs **zero AWS activity** and uses local compute only. Do not confuse time acceleration in the simulated world with cheap inference: each real agent call and weight update has a cost. This prototype schedules agents sequentially to fit Mac memory. For more substantial 3B training, decide on cloud GPUs using measured token throughput and training VRAM, not guesses.

## Limitations

The toy evaluator uses 60 deterministic cases from four closely related synthetic task families. It does not establish novelty, broad reasoning, transfer, or GPT-5.5 parity. The holdout is locally generated and can be exposed if agents are given arbitrary filesystem access; production evaluations must live separately with access controls. MLX-LM may change its CLI flags; check `mlx_lm.lora --help` if an installed version differs. The `--max-seconds` timeout applies to the local training subprocess and cannot limit remote providers.
