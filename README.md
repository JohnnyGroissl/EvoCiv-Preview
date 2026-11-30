# EvoCiv

<img src="docs/assets/evociv-logo.png" alt="EvoCiv logo" width="96" height="96">

**A civilization-inspired, open-source research lab for exploring language model improvement on Apple Silicon.**

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE) [![Release](https://img.shields.io/badge/preview-0.3.0-blue)](https://github.com/JohnnyGroissl/EvoCiv-Preview/releases) [![MLX](https://img.shields.io/badge/Powered_by-MLX-black)](https://github.com/ml-explore/mlx)

Can small language models become more capable through iterative training, teaching, evaluation and collaboration between AI research agents?

EvoCiv is an experimental platform for investigating that question. It combines a native SwiftUI macOS app with an MLX research engine that runs real inference, adapter training and controlled evaluations locally. The interface organizes research into a simulated campus with persistent AI research roles, an advisory council and a record of experiments and model lineage.

**V8.2 community preview · 0.3.0 · Apache-2.0**

[Quick start](#get-started) · [First experiment](#run-your-first-experiment) · [Research methodology](#how-experiments-work) · [Roadmap](ROADMAP.md) · [Contribute](#contribute) · [Agent instructions](AGENTS.md)

## Research vision

The long-term goal is to investigate whether iterative, civilization-inspired research and learning can yield meaningful, generalizable improvements in small language models on consumer hardware.

Rather than treating agent-generated claims as evidence of progress, EvoCiv aims to measure improvements against fixed baselines, preserve negative results, and make experiments inspectable and reproducible. The current preview establishes a foundation for this research; it does not demonstrate autonomous recursive self-improvement or broad capability gains.

## What you can do today

| Capability | Current preview |
| --- | --- |
| Local model research | Compare pinned 0.5B, 1.5B and 3B foundation models on a common evaluation suite. |
| Real model training | Train LoRA adapters with MLX, compare alternative training recipes and inspect saved candidates. |
| Civilization-inspired interface | Consult five persistent research roles and an advisory council; approve suggested experiments yourself. |
| Controlled evaluation | Compare candidates against untouched baselines on held-out procedural tasks and selected public benchmark subsets. |
| Reproducibility | Preserve seeds, model revisions, reports, checkpoint manifests and raw evidence. |
| Community contributions | Export aggregate experimental results and share reproductions manually. |

Training and inference run locally on your Mac after the required downloads. The preview is a source release, not a cloud service or a fully autonomous training civilization.

## Help shape EvoCiv

EvoCiv is looking for Apple Silicon testers, MLX developers and researchers interested in small-model learning, evaluation and multi-agent research systems. Independent reproductions, negative results and methodological criticism are particularly useful.

Try a bounded experiment, report the hardware and configuration, and share what worked or failed in [GitHub Issues](https://github.com/JohnnyGroissl/EvoCiv-Preview/issues).

## Get started

| Requirement | What to use |
| --- | --- |
| Hardware | An Apple Silicon Mac. The preview was tested on an Apple M5 Pro with 24 GB of unified memory. |
| macOS | The app targets macOS 14 or later. The verified runtime was macOS 27.2.1. |
| Build tools | Xcode and native CPython 3.11. Select Xcode as the active developer directory if you have more than one toolchain. |
| Storage | Allow at least 10 GB for the app, the first set of model downloads and initial experiments. Checkpoints and raw evidence accumulate in your workspace. |
| Network | Required for initial dependency and model downloads and optional public benchmark setup. Cached research and inference run locally. |

### Build the Mac app

Clone the repo, or extract the source archive from [GitHub Releases](https://github.com/JohnnyGroissl/EvoCiv-Preview/releases) and start at the Python setup commands.

```bash
git clone https://github.com/JohnnyGroissl/EvoCiv-Preview.git EvoCiv
cd EvoCiv
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --require-hashes -r prototype/installer-lock-arm64.txt
python -m unittest discover -s prototype/tests -v
./script/build_and_run.sh
```

The last command builds and opens the native app. To reopen it later, open
`dist/EvoCiv.app` from the checkout. Keep that app alongside the checkout so
it can find its Python environment and research scripts. The source build
requires neither a paid developer account nor a separately installed model.

The project also has a prebuilt macOS installer workflow. An unsigned build
30002 completed a graphical installation with manual approval on the test
Mac. The community launch is staged as a source preview. See the
[macOS packaging guide](docs/MACOS_RELEASE.md) for the binary release track.

## Run your first experiment

1. **Open Settings** and confirm that the workspace points to a directory
   where you want to keep downloads, reports and adapters. The default for a
   source checkout is `prototype/state`.
2. **Open Civilization** and name your campus. The theme and default session
   limit can be changed later.
3. **Open Research → Experiments**, choose **Teach a model**, and set the
   **Explore** 15-minute time limit. Under **Advanced parameters**, use
   **24 training steps**, **12 evaluation cases** and **64 max output tokens**
   for a small test. Keep the reported seed if you want to repeat the run.
4. **Start experiment** and confirm. Training downloads the pinned 4-bit
   SmolLM3-3B foundation if the workspace lacks it. The weight file is about
   1.73 GB. A cold download counts toward the session time limit.
5. Follow the run in **Activity**. After it completes, use **Discoveries**
   to inspect the report and verify its adapters. For a repeat, start with
   the same model revision, protocol, seed and configuration.

A 15-minute preset caps the session. A timed-out run can still have partial
evidence. To interrupt an experiment, use **Stop** and check Activity until
the engine is idle. Closing the window does not stop the worker.

| Destination | What you can do |
| --- | --- |
| **Civilization** | Explore the five campus districts, consult local research roles, and ask the council for an advisory recommendation. |
| **Research** | Choose, configure, launch or stop a protocol. Monitor worker logs and resource status. |
| **Discoveries** | Read reports, inspect benchmark results, verify checkpoints and test a compatible model or adapter. |
| **Community** | Read the research journal and lineage records. Export or import a local aggregate contribution file. |
| **Settings** | Select a workspace and see runtime information and warnings. |

Use **⌘K** for Quick Search, **⌘N** for Experiments, and **⌘R** to refresh the
workspace.

## How experiments work

The main learning protocol tests a narrow question. Given matched training
steps and a fixed set of procedural tasks, does training with worked
reasoning produce a different result from training with answer-only data?

```mermaid
flowchart LR
    A["Choose protocol and time limit"] --> B["Resolve pinned model and prepare fixed splits"]
    B --> C["Run inference or train LoRA candidates on this Mac"]
    C --> D["Select on development data"]
    D --> E["Compare selected adapters and base on held-out cases"]
    E --> F["Keep reports, manifests and raw evidence in the workspace"]
```

- **Qualification** compares pinned 4-bit Qwen2.5 0.5B, Qwen2.5 1.5B,
  and SmolLM3 3B on a common procedural suite.
- **Learning** trains four independently initialized LoRA candidates.
  The arms vary answer-only versus worked reasoning and two learning rates.
  Selection uses development results. A harder held-out procedural split
  compares the selected candidates to the untouched base.
- **School and repair** start from existing learning evidence. School
  compares descendant and control attempts. Repair tests continuation
  recipes. Their reports preserve failures and paired comparisons.
- **Public audit** evaluates saved candidates on pinned subsets of GSM8K
  and ARC-Easy. **Ordering audit** tests sensitivity to alternate orderings.
  **Review existing scores** can regrade stored ARC responses offline.

The generated tasks cover arithmetic, ordering, strings, state changes,
planning, and simple rules. The splits use distinct prompts, and they share
task families. Matched training steps can still consume different token
counts and compute. Public benchmark subsets may overlap with pretraining.
A regrade is a diagnostic of saved outputs. Treat each result as evidence
about its particular run, hardware and evaluation protocol.

The five research roles begin with the same foundation. You can give a
role a verified compatible adapter. The council runs three sequential
local consultations with a five-minute deadline and recommends one of the
available protocols when a majority agrees. The app asks you before an
experiment starts. Research output does not execute shell commands or
automatically promote a finished adapter.

For protocol details, see the [research charter](docs/V7_RESEARCH_CHARTER.md),
[benchmark guide](docs/PUBLIC_BENCHMARKS.md) and
[experiment reporting template](docs/EXPERIMENT_REPORTING.md).

## Data and privacy

| Location inside the selected workspace | Contents |
| --- | --- |
| `v7_foundation/models/` | Downloaded foundation weights and verification receipts |
| `v7_foundation/runs/` | Qualification and training evidence, including candidate adapters |
| `v7_foundation/{school_trials,repair_trials,public_audits,order_audits}/` | Evidence from specialized protocols |
| `v7_foundation/desktop_jobs/` | Worker logs shown in Activity |
| `v7_foundation/civilization_v8/` | City, local consultation and council state, and contribution exports |

The prebuilt app defaults to `~/Library/Application Support/EvoCiv`.
To use an older workspace, choose it in Settings. Back it up before upgrading
or deleting a checkout. Some earlier reports reference absolute adapter
paths, so keep a backup at the original location where practical.

Consultation memory is off when you open a profile. Turning it on saves
consultations locally. **Clear memory** removes those saved entries from the
profile. A Community export contains aggregate measurements, identifiers,
counts and a report digest. Sharing is manual and imports remain unverified.
Review every file before you share it, especially raw reports or logs that may
contain local paths, prompts or sensitive output. [Privacy details](docs/PRIVACY.md)

## Development and architecture

```text
apps/mac/     SwiftUI app, workspace store, and subprocess bridge
prototype/    Python protocols, local model workers, and report tools
script/       Build, packaging, and installed-runtime checks
docs/         Protocols, reproducibility guidance, operation, and privacy
```

The Swift app invokes allowlisted Python operations with structured arguments.
The research engine uses a workspace lock, deadline, disk and memory checks,
and cooperative stop. Local model workers use MLX on Apple Silicon. Reports
and checkpoint manifests are ordinary files you can inspect and back up.
The older research engines are preserved for reference. The current
desktop preview uses the V7 foundation backend and V8 campus.

For an explicit scratch workspace in the Python bridge:

```bash
scratch="$(mktemp -d)"
EVOCIV_STATE="$scratch" .venv/bin/python prototype/v7_desktop.py snapshot
```

[Application specification](docs/APP_AND_HARNESS_SPEC.md) ·
[Desktop guide](docs/V8_CIVILIZATION.md) ·
[CLI guide](docs/V7_QUICKSTART.md) ·
[Roadmap](ROADMAP.md)

## Preview evidence and limits

Local verification on Apple Silicon covered the native build, 76 Python tests,
a full four-candidate bounded training run, Stop, an offline regrade, model
download recovery, live consultation memory and a council. The current
preview supports experimental inference and adapter training. Broad capability
improvement and recursive self-improvement remain research questions.
Minimum-macOS runtime coverage, broader hardware testing and full visual
accessibility validation remain open.

## Contribute

- Report reproducible bugs or propose an experiment in
  [GitHub Issues](https://github.com/JohnnyGroissl/EvoCiv-Preview/issues).
- Include the EvoCiv revision, model revision, protocol, seed, OS, hardware and
  redacted evidence. Negative results and reproductions are welcome.
- Fork the repo and open a pull request against `main`. Follow the
  [contribution guide](CONTRIBUTING.md) and the [code of conduct](CODE_OF_CONDUCT.md).
- Report security issues privately through the procedure in [SECURITY.md](SECURITY.md).

EvoCiv source is licensed under [Apache-2.0](LICENSE). Model weights,
datasets and dependencies retain their upstream terms. See
[third-party notices](THIRD_PARTY_NOTICES.md),
[MLX](https://github.com/ml-explore/mlx),
[SmolLM3-3B](https://huggingface.co/HuggingFaceTB/SmolLM3-3B),
[GSM8K](https://huggingface.co/datasets/openai/gsm8k), and
[ARC](https://huggingface.co/datasets/allenai/ai2_arc).
