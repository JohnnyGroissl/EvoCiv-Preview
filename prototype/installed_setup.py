"""Prepare the per-user workspace for the bundled macOS application."""
import argparse
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace

import lab

MODEL_REVISION = "d3a7e0594d6642dbcfb7d149bed8b0bdf49f95ce"
MODEL_FILES = (
    "chat_template.jinja", "config.json", "generation_config.json",
    "model.safetensors", "model.safetensors.index.json", "special_tokens_map.json",
    "tokenizer.json", "tokenizer_config.json",
)
MODEL_WEIGHTS_SIZE = 1_730_051_993
MODEL_WEIGHTS_SHA256 = "d501e6193d7eb84e10d3c377007d1fc4b4b2fa08799dd10fa4f6a75033334a70"
MODEL_RECEIPT = ".evociv-verified-model.json"
DEMO_FILES = ("train.jsonl", "valid.jsonl", "holdout.jsonl")


def demo_ready():
    return all((lab.DATA / name).is_file() for name in DEMO_FILES)


def model_file_identity(folder):
    try:
        if all((folder / name).is_file() for name in MODEL_FILES):
            stat = (folder / "model.safetensors").stat()
            if stat.st_size == MODEL_WEIGHTS_SIZE:
                return {"revision": MODEL_REVISION, "sha256": MODEL_WEIGHTS_SHA256,
                        "size": stat.st_size, "mtime_ns": stat.st_mtime_ns}
    except FileNotFoundError:
        pass
    return None


def model_ready():
    model_dir = os.environ.get("EVOCIV_LOCAL_MODEL")
    if not model_dir:
        return False
    folder = Path(model_dir)
    identity = model_file_identity(folder)
    if identity is None:
        return False
    try:
        return json.loads((folder / MODEL_RECEIPT).read_text()) == identity
    except (FileNotFoundError, ValueError):
        return False


def verify_model(folder):
    identity = model_file_identity(folder)
    if identity is None or lab.sha(folder / "model.safetensors") != MODEL_WEIGHTS_SHA256:
        return False
    if model_file_identity(folder) != identity:
        return False
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as output:
        staged = Path(output.name)
        try:
            json.dump(identity, output)
            output.close()
            staged.replace(folder / MODEL_RECEIPT)
        finally:
            staged.unlink(missing_ok=True)
    return True


def download_model(folder):
    # Configure the stable HTTPS route before the Hub module reads its environment.
    # Xet can leave a partial file that resumed HTTP must verify before accepting.
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")
    from huggingface_hub import hf_hub_download, snapshot_download

    options = {"revision": MODEL_REVISION, "local_dir": str(folder), "token": False}
    try:
        snapshot_download(lab.MODEL, allow_patterns=list(MODEL_FILES), **options)
        if verify_model(folder):
            return
        if (folder / "model.safetensors").is_file():
            hf_hub_download(lab.MODEL, "model.safetensors", force_download=True, **options)
            if verify_model(folder):
                return
    except Exception as error:
        # URLs in upstream transport errors can contain temporary download credentials.
        status = getattr(getattr(error, "response", None), "status_code", None)
        detail = f"HTTP {status}" if status else type(error).__name__
        raise SystemExit(f"Could not download the model ({detail}). Check your connection and available disk space, then choose Retry Setup.") from None
    raise SystemExit("The model files failed verification. Choose Retry Setup to download them again.")


def prepare(workspace_only=False):
    lab.cmd_init(SimpleNamespace(seed_demo=False))
    if not demo_ready():
        lab.seed_data(only_missing=True)
    if workspace_only or model_ready():
        return

    model_dir = os.environ.get("EVOCIV_LOCAL_MODEL")
    if not model_dir:
        raise SystemExit("The bundled model directory is missing from the app configuration.")
    folder = Path(model_dir)
    if not verify_model(folder):
        download_model(folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace-only", action="store_true")
    prepare(parser.parse_args().workspace_only)
