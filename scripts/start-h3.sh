#!/bin/bash
set -eu
base=/opt/runpod-comfyui
root=$(python "$base/scripts/prepare_h3.py")
export H3_EPHEMERAL=0
if [ "$root" = /comfyui ]; then export H3_EPHEMERAL=1; fi
echo "Using H3 models under $root/models"
export H3_MODEL_ROOT="$root/models" COMFYUI_MODEL_PATH="$root/models"
python "$base/scripts/verify_volume.py" --root "$root"
# ComfyUI checks real paths. Keep SaveVideo inside its output tree.
if [ -L /comfyui/output/h3 ]; then
    echo "Expected a real H3 output directory, found a symlink" >&2
    exit 1
fi
mkdir -p /comfyui/output/h3
unset H3_ARCHIVE_DIR
if [ "$H3_EPHEMERAL" = 0 ]; then
    export H3_ARCHIVE_DIR=/runpod-volume/outputs/h3
    mkdir -p "$H3_ARCHIVE_DIR"
fi
(cd /comfyui && python - <<'PYTHON'
import folder_paths
folder_paths.get_save_image_path("h3/startup_check", folder_paths.get_output_directory())
print("H3 SaveVideo local output check passed")
PYTHON
)
python - <<'PY'
import torch
print("PyTorch",torch.__version__,"CUDA build",torch.version.cuda,"GPU",
      torch.cuda.get_device_name() if torch.cuda.is_available() else "unavailable")
try:
    import comfy_kitchen as ck
    print("Comfy Kitchen backends", ck.list_backends())
except Exception as exc:
    print("Comfy Kitchen diagnostics unavailable",type(exc).__name__)
PY
if [ "${H3_MODAL:-0}" = 1 ]; then
    exec python /comfyui/main.py --listen 127.0.0.1 --port 8188
fi
exec /start.sh
