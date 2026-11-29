#!/usr/bin/env bash
set -euo pipefail

RESOURCES="${1:?Pass the EvoCiv.app path}/Contents/Resources"
PYTHON="$RESOURCES/python/bin/python3.11"
SCRATCH="$(mktemp -d)"
trap 'rm -rf "$SCRATCH"' EXIT

export EVOCIV_STATE="$SCRATCH/workspace"
export EVOCIV_LOCAL_MODEL="$EVOCIV_STATE/models/smollm3-3b-4bit"
export EVOCIV_BUNDLED=1
export HF_HUB_OFFLINE=1
export HF_HUB_DISABLE_TELEMETRY=1
export MLFLOW_DISABLE_TELEMETRY=true
export DO_NOT_TRACK=1
export PYTHONNOUSERSITE=1
export PYTHONDONTWRITEBYTECODE=1

"$PYTHON" -c 'import importlib.util, psutil; from importlib.metadata import version; print({p: version(p) for p in ("mlx", "mlx-lm", "mlflow", "psutil")}); assert psutil.virtual_memory().available > 0; assert importlib.util.find_spec("pip") is None and importlib.util.find_spec("setuptools") is None'
"$PYTHON" "$RESOURCES/prototype/installed_setup.py" --workspace-only
"$PYTHON" "$RESOURCES/prototype/desktop_snapshot.py" | "$PYTHON" -c \
  'import json,sys; data=json.load(sys.stdin); assert data["initialized"] and data["demo_ready"] and not data["model_ready"], data'

"$PYTHON" "$RESOURCES/prototype/fast_research.py" status | "$PYTHON" -c \
  'import json,sys; d=json.load(sys.stdin); assert d["status"]["state"] == "idle" and "grounded" in d and "reports" in d["grounded"] and not d["public_benchmark"]["prepared"] and "agents" in d["civilization"] and "reports" in d["compute_trials"], d'

"$PYTHON" -c 'import mlx.core as mx, mlflow, pyarrow; print("Public benchmark runtime:", pyarrow.__version__); print("MLflow runtime:", mlflow.__version__); assert mx.sum(mx.array([1, 2, 3])).item() == 6'
"$PYTHON" "$RESOURCES/prototype/v7_desktop.py" snapshot | "$PYTHON" -c \
  'import json,sys; d=json.load(sys.stdin); assert not d["active"] and d["runs"] == [] and d["checkpoints"] == [] and d["memory_available"] > 0 and d["disk_free"] > 0, d'
"$PYTHON" "$RESOURCES/prototype/v7_desktop.py" run --help >/dev/null

# Exercise the packaged V8 lifecycle without downloading models or running inference.
printf '%s' '{"name":"CI Research City","theme":"aurora","budget":15}' | \
  "$PYTHON" "$RESOURCES/prototype/v7_desktop.py" city found
"$PYTHON" "$RESOURCES/prototype/v7_desktop.py" snapshot | "$PYTHON" -c \
  'import json,sys; c=json.load(sys.stdin)["civilization"]; assert c["name"] == "CI Research City" and len(c["citizens"]) == 5 and len(c["missions"]) == 6 and c["councils"] == [], c'
printf '%s' '{"name":"CI Research City II","theme":"verdant","budget":45}' | \
  "$PYTHON" "$RESOURCES/prototype/v7_desktop.py" city settings
"$PYTHON" "$RESOURCES/prototype/v7_desktop.py" snapshot | "$PYTHON" -c \
  'import json,sys; c=json.load(sys.stdin)["civilization"]; assert c["name"] == "CI Research City II" and c["budget"] == 45, c'
