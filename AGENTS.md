# EvoCiv coding-agent instructions

## Start here

Read the [README](README.md) for setup and terminology,
[CONTRIBUTING.md](CONTRIBUTING.md) for contribution expectations, and
[SECURITY.md](SECURITY.md) for handling sensitive findings. Use the
[experiment reporting guide](docs/EXPERIMENT_REPORTING.md) when changing a
training or evaluation protocol.

## Find the right entry point

- `apps/mac/Sources/EvoCiv/` contains the SwiftUI app, workspace store, and
  subprocess bridge. The active app uses the V8 campus and V7 command center.
- `prototype/v7_desktop.py` exposes the local research operations used by the
  desktop app. The V7 Python modules implement the research protocols.
  `prototype/v8_civilization.py` manages campus roles and contributions.
- `prototype/tests/` contains Python contract tests. They run without MLX or
  model downloads. MLX training and inference require Apple Silicon.
- `script/build_and_run.sh` builds and opens the app.
  `script/package_installer.sh` builds the separate macOS installer.

## Build and verify

Use CPython 3.11 for the contract suite. On Apple Silicon with Xcode, use the
Swift build to check native changes.

```bash
python3.11 -m unittest discover -s prototype/tests -v
swift build --package-path apps/mac
```

Follow the [source setup](README.md#build-the-mac-app) to run the app with its
locked Python dependencies. Use a temporary workspace for runtime checks.

```bash
scratch="$(mktemp -d)"
EVOCIV_STATE="$scratch" .venv/bin/python prototype/v7_desktop.py snapshot
```

For UI QA, confirm the temporary workspace in **Settings** before founding
a campus or starting research. Report which checks ran, and distinguish a
mocked test, a compiled build, and a live Apple Silicon run.

## Protect workspaces and research evidence

- Keep changes focused. Preserve existing workspaces, adapters, model caches,
  reports, and optional consultation memory. Keep raw logs, weights, private
  prompts, evaluation answers, and credentials out of commits and issues.
- Preserve the allowlisted desktop operations, workspace lock, time and
  resource limits, cooperative Stop, and human confirmation at launch.
  Model output stays advisory and must never become an executable command.
- Keep held-out cases separate from development and training. Preserve original
  evidence when adding a regrade. Record the protocol, revisions, seed, and
  limits when reporting results. A successful run only demonstrates the
  behavior measured under that protocol.
- Use local checks and small, bounded workloads. Ask before using paid
  compute or publishing a release, binary, checkpoint, or dataset.
