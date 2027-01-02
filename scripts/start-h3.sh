#!/bin/bash
set -eu
base=/opt/runpod-comfyui
root=$(python "$base/scripts/prepare_h3.py")
export H3_EPHEMERAL=0
if [ "$root" = /comfyui ]; then export H3_EPHEMERAL=1; fi
echo "Using H3 models under $root/models"
export H3_MODEL_ROOT="$root/models" COMFYUI_MODEL_PATH="$root/models"
python "$base/scripts/verify_volume.py" --root "$root"
mkdir -p /runpod-volume/outputs/h3 /comfyui/output
ln -sfnT /runpod-volume/outputs/h3 /comfyui/output/h3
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
