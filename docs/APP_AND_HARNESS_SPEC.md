# EvoCiv — Mac App and Autonomous Research Harness

**Status:** Proposed product/engineering specification. Not a completed implementation.
**Date:** 2026-11-22
**Mission:** Build and independently evaluate successive <=3B-parameter language-model releases, with the long-term aspirational goal of broad GPT-5.5-level capability. A successful product must prove weight-level improvement, not merely improve an agent wrapper. This target is unproven and may not be achievable.

## Non-negotiable product requirement

The user downloads one macOS app, launches it, completes first-run setup, chooses which models/data to download, configures a local spending/compute budget, and starts or pauses the entire research organization from a single command center. Running jobs, logs, training progress, versions, benchmarks, scientific findings, and verified research news are visible in the same interface. No Terminal is required for routine use. This is an operating shell for real computational work, not a simulated demo.

## Proposed stack

- **Native macOS UI:** SwiftUI (Apple Silicon). Sidebar-based main window, dark/light themes, live status charts and clear run/cost indicators.
- **One packaged engine:** supervised, localhost-only Python service launched and shut down by the app; versioned API and event stream; no exposed remote port by default.
- **Local model execution and fine-tuning:** MLX/MLX-LM; one active memory-intensive model/training job at a time on 24 GB unified-memory machines, with thermal/memory protection and graceful interruption. Fine-tuning may be computationally slow.
- **Durable state:** SQLite database for agents, tasks, hypotheses, experiments, revisions, generations, reviews, spending, events, news, artifact manifests, and provenance. Schema migrations and backup/recovery.
- **Experiment tracking:** MLflow with local SQLite store, exposed through the integrated app; MLflow is an implementation detail, not another window the user must manage.
- **Artifact store:** content-addressed, immutable weights/adapters/tokenizer/config/training-data manifests and run logs, with cryptographic hashes and retention controls; incremental deduplication where safe. A model checkpoint may require base weights + adapter and is not automatically a standalone model.
- **Cloud worker:** future opt-in only; credentials stored in macOS Keychain; remote jobs require explicit budget and authorization; no unattended purchases by default.

## Mac app navigation

1. **Command Center:** Start/Pause/Stop; current mission, active jobs, agent count, GPU/memory/load, budget burn, top research result, latest validated model, health indicators; clear statuses for idle / researching / training / evaluating / blocked.
2. **Company:** AI employees and departments, persistent identities, skill/memory history, mentorship, lineage and simulated generations; actual research task ownership and peer-review decisions.
3. **Research:** prioritized hypotheses, experiment proposals, dependencies, approvals, results, rejected ideas, research graphs and references.
4. **Training:** live model/adapter, steps, loss, tokens, queue, estimated disk requirement, hardware utilization, checkpoint frequency, pause and rollback; no implied benchmark improvement from loss alone.
5. **Benchmarks:** capability by domain, fixed-parameter and fixed-compute baselines, uncertainty, independent judge settings, exact eval suite versions, contamination checks and regressions.
6. **Models:** version registry, lineage, hashes, reproducibility, compare, download/export, load into local test chat, promote/revert, storage size. Separate actual model weights from adapter-only releases.
7. **News:** automatically produced *internal research reports* on validated achievements, setbacks, significant new releases and major project changes. Every numerical claim links to immutable run and evidence IDs. Failed runs do not become success articles.
8. **Activity & Logs:** chronological, filterable event feed; task queue; permission decisions; crashes and recoveries; all agent actions auditable.
9. **Settings:** download manager, models, folders, concurrency, internet permissions, cloud spending caps, approval policies, alerts, backups, telemetry opt-in, updates and safety controls.

## Core operating loop

1. Scheduler allocates a finite research budget and creates a structured task.
2. Persistent research agents propose independently testable hypotheses and record predicted outcomes.
3. Critic and planner review risks, novelty, feasibility, estimated cost and required datasets.
4. Sandbox prepares a patch or training configuration (no access to hidden eval answers or registry mutation APIs).
5. User or preauthorized cost/policy gate approves bounded execution.
6. Training/evaluation worker executes real tests; preserves logs, code commit hashes, seed/config, compute measurements and artifacts.
7. Independent evaluator compares the candidate with frozen baselines at comparable inference settings and total cost.
8. Promotion gate rejects regressions, tracks statistical uncertainty, and creates an immutable checkpoint on verified improvement.
9. Knowledge-curation service records successes **and failures** for future experiments.
10. News agent drafts a report only after a rule-based evidence trigger; editor checks citations and classifications before publication.

## News agent: exact behavior

**Triggers:** independently validated milestone; model promotion; unusually large but verified domain improvement; costly regression; major scientific result successfully reproduced; important infrastructure incident; hard budget cap reached. Routine training log updates are not news articles.

**Pipeline:** event -> deterministic trigger -> evidence bundle -> reporter LLM draft -> factual checker against manifests and metrics -> publish with links. Articles must distinguish claims as `verified`, `provisional`, `hypothesis`, or `failed/blocked`. AI-generated wording cannot invent experiments, numerical outcomes, performance claims or sources. Fail closed if evidence is absent. Optional notification only for significant results; no sensational claims.

**Article fields:** title, publication timestamp, category, significance, summary, comparison vs baseline, experimental setup, known limitations, run IDs, checkpoint IDs, links to evidence, confidence, author/verification status.

**Example (template only, not a claim):**
> *Candidate v0.4 promoted after multi-domain evaluation.* The model improved on 3 of 5 held-out suites, was unchanged on 1, and regressed on 1; weighted aggregate increased within a predetermined policy threshold. View experiment, evaluation, costs, and checkpoint. (Only publish with true recorded values.)

## True RSI and simulated-civilization progression

- **V0 (measurable company):** persistent agent identities, shared research memory, reproducible experiment queue, genuine adapter training, external evaluation, model checkpoints; no pretend lives or reproduction.
- **V1 (hybrid learning):** individual researcher memories/adapters and verified transfer/teaching; shared target-model improvement via distilled high-quality datasets and gated training.
- **V2 (civilization mechanics):** generational inheritance of *tested* modifications, peer institutions/education, population diversity, evolutionary selection based on out-of-distribution capability improvements and research productivity. Test whether these mechanisms outperform simpler automated curriculum baselines at the same total compute.
- **V3 (self-improving research):** agents can propose changes to training recipes, tools, data generators and curricula in sandbox branches. The entire research method can evolve, but approval and evaluation authority remain outside agent control.

## Scientific validity rules

- The real <=3B released model must be tested **without larger inference-time helpers** for standalone-weight claims.
- Separate model-weight gains from scaffolding/tool-use gains and changes in the evaluator.
- Use preserved, inaccessible, held-out tests with multiple task families and independent evaluation settings. Reserve a genuinely unseen final evaluation suite.
- Compare with conventional fine-tuning and adaptive-curriculum baselines using equal *total* compute (agent inference + data generation + training + evaluation).
- No leaderboard selection exclusively on one public benchmark, no training on hidden answer keys, no assumed model parity from a proprietary model’s inaccessible internals.
- Track training loss, evaluation performance, throughput, total tokens, wall-clock, power/compute proxy, storage, failures and uncertainty separately.
- Never promise unlimited recursive intelligence growth. The hypothesis may fail and the system must reveal that clearly.

## Data model: major tables / append-only events

- Agent(id, role, parent_ids, adapter_ref, skill_vector, lifetime_state, created_at)
- Task(id, owner, goal, inputs, hypothesis, priority, status, dependencies, approval_policy)
- Experiment(id, task_id, code_hash, config_hash, dataset_hash, model_parent, resource_budget, result_status)
- TrainingRun(id, experiment_id, loss_curve, elapsed, tokens, adapter_hash, logs_ref)
- Evaluation(id, experiment_id, suite_version, heldout_manifest, score, confidence, regressions, cost)
- ModelVersion(id, base_model_ref, adapter_refs, exported_weights_ref, tokenizer_hash, lineage, promotion_status)
- NewsArticle(id, trigger_event_id, evidence_refs, claim_status, draft, verification_status, published_at)
- AuditEvent(id, actor, action, target, timestamp, correlation_id, outcome)

## Download, setup, and macOS distribution

First run checks Apple Silicon and macOS compatibility, available unified memory, free disk and network; offers a model selection and explicit estimated download sizes; downloads with resume, checksum, cancel, and offline reuse. Engine dependencies ship in the app where practicable, while large models are downloaded to a user-configurable data folder. An unsigned local development app differs from a signed/notarized distributable DMG; building and testing the final Mac app must occur on macOS with suitable tooling. Never represent a Python script or browser tab as a native `.app` release.

## Safety and budget controls

Default local-only, no cloud spending, no arbitrary external network access for agents, no agent ability to modify immutable benchmarks or the monitoring/reporting rules. Sandbox execution. Require explicit approval for new spending, file deletion, model promotion/public sharing and high-risk shell/network operations. Stop and recovery controls must work even when an agent fails or hangs. All proposed automated actions should be reviewable.

## Acceptance criteria by release

**App Alpha — user experience:** Mac app opens to Command Center; Start/Pause/Stop works; persistent data survives restart; live agent/task/events; real model download management; News tab shows only substantiated articles; no Terminal for routine operation. A clean-room Mac installation is required to call it truly one-click.

**Research Alpha — scientific loop:** A complete, bounded cycle of hypothesis -> approved real training -> evaluation -> frozen metrics -> checkpoint registry -> test chat -> evidence-based news report, reproducible twice; explicit no-improvement outcomes handled correctly.

**Hybrid Beta:** private adapter learning and inheritance, collective distillation, independent comparisons to equal-cost controls, regression detection and rollback.

**Evolution Beta:** actual generational experiment, stored lineage, controlled ablation showing what the civilization adds over a simpler training pipeline.

**Scale Phase:** remote worker integration with hard budgets, independently reviewed capability evaluations, model export and reproducible builds. Multi-month or massive GPU training is not implied by an installed app.

## Proposed repository structure

```
EvoCiv/
  apps/mac/                 # SwiftUI desktop shell
  engine/api/               # Local supervisor API / events
  engine/orchestrator/      # State machine, queue, budgets, approvals
  engine/agents/            # Company organization, memory, lineage
  engine/research/          # Hypotheses, reviews, experiments
  engine/training/          # MLX workers, adapters, distillation
  engine/evaluation/        # Locked evaluation and baselines
  engine/registry/          # Immutable checkpoints/exports
  engine/newsroom/          # Evidence-gated scientific news
  engine/storage/           # SQLite migrations, backups, manifests
  tests/                    # Unit, integration, data and eval tests
  scripts/                  # Build and local dev utilities
  docs/                     # Architecture and product decisions
```

## Do not upload the prior prototype as a completed product

The previously delivered `ai_research_civilization_starter.zip` is a command-line scaffold with four simple agent proposal roles, toy benchmark data, basic SQLite/MLflow logging, a trainer launcher and a checkpoint manifest. It does **not** implement a native Mac application, autonomous research execution, simulated society, evolution, individual agent weight inheritance, News tab, trustworthy broad-general-intelligence measurement or an independently proven self-improvement loop. It can inform the new engine, but must be audited and refactored first.
