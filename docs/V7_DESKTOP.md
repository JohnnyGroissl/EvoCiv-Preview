# EvoCiv Research OS — V7 desktop preview

Native SwiftUI application for Apple Silicon Macs (macOS 14+). The V7 command center is now the default entry point. Legacy V2 code is retained but is not presented as an active V7 experiment.

## Launch from source

Follow the [source build instructions](../README.md#build-the-mac-app).
Stop active experiments before rebuilding.

The source application is built at dist/EvoCiv.app. Its default workspace is prototype/state, so a source launch from the same checkout sees previous V7 experiments immediately. It prefers the checkout's .venv/bin/python, then prototype/.venv/bin/python. A fresh installation instead uses Application Support/EvoCiv and the bundled runtime. To view existing results from an installed app, open Settings > Choose workspace and select the existing prototype/state folder. Do not relocate previous checkpoints: their recorded paths are absolute. Selecting a folder does not copy, move, or delete any model files.

## Working features

- Overview: counts of actual recorded experiments, completed runs, adapter artifacts, school promotions, available memory and disk.
- Research: launch qualification, controlled learning, school, continuation repair, public benchmarks, ordering diagnostics and offline regrading. Explicit local budgets and source-run selection. No shell execution or cloud jobs.
- Civilization: recorded school generations, accepted/rejected attempts and paired score deltas; no synthetic population or fake employee activity.
- Benchmarks: per-run score comparisons, selectable domains, original evidence, corrected ARC results when the regrade references the original report digest.
- Models: local receipt records, deduplicated adapter registry, manifest verification, Finder reveal and a bounded local SmolLM3 test console. Model test prompts are sent over stdin and temporary inference files are removed after completion; they are not included in desktop job logs. Temporary files are not a secure erase guarantee.
- Research journal: deterministic summaries drawn from real reports; not an autonomous LLM newsroom.
- Activity: active worker logs and persistent desktop job logs, cooperative Stop. Closing the window is not the same as stopping an experiment. Reopen the app to inspect its lock/status.
- Settings: workspace selection, runtime details and evidence warnings.

The bridge uses the existing V7 file lock. Other engine versions have separate locks: do not run legacy research simultaneously. V7 jobs have bounded runtime, and a Stop request is cooperative. A completed process is not proof of model improvement. There is no automatic global promotion, public upload or model fusion.

## Package the app

See the [macOS packaging guide](MACOS_RELEASE.md) and the
[release checklist](PUBLIC_RELEASE_CHECKLIST.md).
