# Fast Research V2 (development alpha)

This branch retains the legacy Mac demo and introduces a separate local research workspace under fast_v2. No existing model weights or database are migrated or deleted. The default UI is Fast Research; legacy SmolLM3 setup is opt-in.

## Hardware and operating profile

- Apple Silicon macOS; target M5 Pro with 24 GB unified memory.
- Qwen2.5-0.5B-Instruct MLX 4-bit. First download resolves and records an immutable Hub revision, then hashes local files. No cloud GPU, API credentials or remote execution.
- Default: 90 minutes, two rounds, 24 LoRA steps per candidate and matched-step control, batch 1, sequence cap 192, eight adapted layers.
- One model/training process at a time. A file lock prevents concurrent Fast Research runs. The app disables legacy controls while the fast worker is active.
- Supervisor polls stop request, time, disk and available memory; terminates the worker process group. Time limits are wall-clock limits, not throughput guarantees.
- Stop then Start resumes from the most recent promoted adapter, not from a partially completed optimizer state.

## What actually runs

Four shared-model advisors vote among fixed curriculum recipes. Outputs are data, never code. A deterministic fallback handles invalid votes. Candidate and mixed-curriculum control use the same parent, sample count, step count, LoRA configuration and seed. Actual elapsed training time is recorded; equal total compute is NOT established. Each round scores the parent, control and candidate on the same fresh 48-case synthetic screen. A candidate must beat both references with a paired one-sided exact test and minimum effect, without excessive domain regressions. A separately sampled 72-case confirmation repeats this gate before promotion. Failed or blocked rounds are retained. The selected adapter is resumed during the next round, not silently reset to base.

These are narrow mechanically scored synthetic tasks, not secure external holdouts or proof of general intelligence. Evaluators are fixed separate processes, not an OS security boundary. Repeated selection can still overfit task families. The project needs independent external benchmarks and broader verified data before capability claims. No arbitrary agent execution, evaluator modification, or unbounded autonomous spending.

The app shows status, recent worker log lines, available memory, disk, elapsed time, role histories, latest champion, results and evidence-backed outcome summaries. Test chat loads the current champion; export fuses the current champion and checks reload. Full export equivalence is unverified. Artifact hashes, logs, prompts, recipes and predictions remain inspectable in the workspace.

## Developer commands

From the repository root, with Python 3.11 and MLX-LM training dependencies installed:

    python -m unittest discover -s prototype/tests -v
    python prototype/fast_research.py run --minutes 90 --rounds 2 --steps 24
    python prototype/fast_research.py status
    python prototype/fast_research.py stop
    python prototype/fast_research.py chat "What is 12 plus 9?"
    python prototype/fast_research.py export

On Mac, build and run the SwiftUI shell with script/build_and_run.sh or build the self-contained installer using script/package_installer.sh. The published legacy package is not this alpha.

## Remaining work / release gates

1. Physical Mac test: download, generate, train, evaluate, confirm, stop/restart, and export/reload with measured time, memory and thermals.
2. Secure evaluator isolation, independently curated general benchmarks, token/FLOP matched controls and preregistered statistical methods.
3. Private agent adapters, teaching, selection and lineage must prove added value against a simpler pipeline. The current four role records are not distinct learning models.
4. Per-job telemetry, thermal management, resume from mid-run checkpoint, agent memory retrieval, configurable model profiles, disk retention, standalone export equivalence, independent final holdout and a complete signed release.
5. Only after reproducible improvements, scale to 1B/3B. Do not claim GPT-5.5 parity or guaranteed RSI.

This is a real research loop implementation, not a claim of successful training or general capability improvement.
