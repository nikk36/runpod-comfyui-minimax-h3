"""Select one complete model tree. Never fill a partially mounted volume implicitly."""
import json
import os
from pathlib import Path
import subprocess
import sys

BASE = Path(__file__).resolve().parents[1]
CORE = "minimax-h3-i2v"
REF = "minimax-h3-ref"
PROFILES = json.loads((BASE/"config/models.json").read_text())["profiles"]


def complete(root, profile):
    for item in PROFILES[profile]["files"]:
        if item["target"] == "workflow_references":
            continue
        path = root/"models"/item["target"]/Path(item["filename"]).name
        if not path.is_file() or not path.stat().st_size:
            return False
    return True


def download(root, profile):
    subprocess.run([sys.executable, str(BASE/"scripts/download_models.py"),
                    "--root", str(root), "--profile", profile],
                   env=dict(os.environ, H3_BAKE="1"), check=True, stdout=sys.stderr)


def prepare(mode, reference, local=Path("/comfyui"), volume=Path("/runpod-volume")):
    if mode not in ("auto","local","volume"):
        raise ValueError("H3_STORAGE must be auto, local or volume")
    use_volume = mode == "volume" or (mode == "auto" and complete(volume,CORE))
    root = volume if use_volume else local
    for profile in ([CORE,REF] if reference else [CORE]):
        if not use_volume and not complete(root,profile):
            download(root,profile)
        if not complete(root,profile):
            raise RuntimeError(f"Incomplete {profile} in {root}/models")
    return root


if __name__ == "__main__":
    print(prepare(os.getenv("H3_STORAGE","auto"),os.getenv("H3_ENABLE_REF")=="1"))
