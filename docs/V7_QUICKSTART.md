# V7 foundation research quickstart

Read [V7_RESEARCH_CHARTER.md](V7_RESEARCH_CHARTER.md) first. This is the first foundation milestone, not a validated new civilization or release. Do not run the app or another experiment concurrently. No paid compute is used. Run from your public preview checkout with its Python environment activated.

    git fetch origin
        git pull --ff-only
    source .venv/bin/activate
    python -m unittest discover -s prototype/tests -v

## Qualify foundations before choosing training

    caffeinate -i python -u prototype/v7_lab.py qualify --cases 48 --max-tokens 192 --minutes 45 --seed 1729

Default comparison: Qwen2.5-0.5B, Qwen2.5-1.5B, and SmolLM3-3B, each 4-bit. SmolLM3 uses /no_think in its system message consistently for inference and training to avoid hidden thinking consuming the generation budget. Model-specific native chat templates are used; this is not an identical token-level prompt. The optional Qwen2.5-3B (--models 3B) is a research-only comparator, not a candidate for a permissively licensed model release. See https://huggingface.co/Qwen/Qwen2.5-3B-Instruct and https://huggingface.co/HuggingFaceTB/SmolLM3-3B. Do not distribute derived weights without license review.

Scores measure a small six-family development suite. Record possible truncation, time and raw answers. A stronger base is not a training improvement. Compare cost and scores; choose a model explicitly before proceeding. Models are downloaded once at a resolved revision and hashed. Disk space and internet access are required for first use.

## Controlled learning

After reviewing qualification, select an eligible model, for example:

    caffeinate -i python -u prototype/v7_lab.py learn --model 1.5B --steps 150 --cases 48 --max-tokens 192 --minutes 90 --seed 1729

The four independently initialized LoRA arms form a reasoning vs final-answer-only by 1e-5 vs 1e-4 learning-rate sweep. All arms use the same source questions, step counts and seed, not equal token compute. Development set selects one arm per recipe family; only these and the frozen base are tested on the harder held-out transfer suite. Record paired wins/losses and exact one-sided sign test, no promotion. One seed and 48 cases are preliminary, not sufficient for broad claims. Repeat with independently predeclared seeds, add public tests and regression checks before promoting. Training/validation/test prompts are exact-disjoint; procedural skills overlap by design, not an independent general-intelligence benchmark.

Artifacts live in prototype/state/v7_foundation/ (or under EVOCIV_STATE). Reports, generated datasets, raw inference, training logs, adapter hashes and chosen revisions are preserved. Old V6 state is not reused or modified by V7. No automatic model selection, app integration, autonomous researcher evolution or peer teaching in this foundation milestone.

## Optional: recovery of old failed final evaluation

    caffeinate -i python -u prototype/compute_trial.py recover --trial trial-9fbbadeba745 --eval-minutes 15

Only for an incomplete trial containing two completed arm reports with verified committed state and base/adapter hashes. It produces a separate expanded-holdout-recovery directory with fixed suite and provenance; original report remains intact. This is an exploratory changed benchmark, not a replacement for the original preregistered evaluation. This command is optional; the owner already performed an exploratory manual recovery of this trial.

## Next gates

Require physical test results, inspect raw outputs and identify failures. Establish meaningful generalization from training before building school progression, verified external knowledge accumulation, peer transfer, multi-generation lineage and independent researcher-performance evaluation. Do not claim those future components have been validated.

## Review raw evidence without training

    python prototype/v7_review.py

Use --run qualify-... or --run learn-... to select a specific run. The reviewer recomputes reported scores and paired comparisons from saved raw inference and checks available suite digests. It reports representative errors and suspected truncation. It does not authenticate arbitrary edited local files or establish independent model execution.

## Independent public audit

Install the optional dataset reader in the existing environment:

    python -m pip install pyarrow

Audit an unchanged base model:

    caffeinate -i python -u prototype/v7_public.py --model 1.5B --count 48

After a complete learning run, compare the same base with its development-selected answer-only and reasoning adapters:

    caffeinate -i python -u prototype/v7_public.py --model 1.5B --run learn-REPLACE_WITH_ID --count 48 --minutes 90

This downloads pinned GSM8K and ARC-Easy test files, verifies dataset hashes and evaluates with a fixed seed and common 256-token cap (not the original V5 per-family cap). The worker never receives reference answers. Results include per-dataset accuracy, Wilson intervals, paired two-sided exact tests, raw outputs, model hashes and token/time estimates. These public tests may be present in model pretraining. They are independent of V7 procedural training and are not used by recipe selection or promotion. Audit results are exploratory, not official leaderboard scores. Avoid repeatedly adapting training against these public tests. No public score is a proof of RSI.

## V7.3 school: cumulative-learning controlled trial

Two physical learning runs (seeds 1729 and 8291) found gains on related unseen procedural tasks for the 150-step reasoning recipe at 1e-5. Public GSM8K improvement was inconclusive, and corrected ARC-Easy showed a small nonsignificant regression. Do not infer broad improvement or RSI.

    caffeinate -i python -u prototype/v7_school.py --founder learn-47d531348b --rounds 3 --steps 150 --cases 120 --minutes 90 --seed 41041

Use the completed second learning run as an experimental founder, not a globally promoted model. The trial compares two inheriting lineages: targeted weak-family curriculum versus balanced curriculum, both with 180 fresh verified examples and 60 replay examples, 150 steps per attempted generation. Each lineage probes its own parent; only the adaptive arm changes family weights. Screen and independent confirmation each include level-1 retention and harder problems; promotion within the trial requires at least five points overall improvement, one-sided paired p <= 0.05, no family regression worse than 15 points, and no earlier-level aggregate regression worse than five points on both tests. These thresholds are research design choices, not guarantees of safety. Rejected candidates remain saved, but their weights and training examples are not inherited. Final retention and transfer suites are frozen before training and unused for selection. Report stores separate lineage checkpoints, evidence, planned cases, timing and paired comparisons. No live registry is changed. Matching steps does not match token compute or exactly equal evaluation overhead. A single run is exploratory; independent seeds and broader benchmarks are required. No multi-agent research or genuine recursive improvement is established by this trial.
