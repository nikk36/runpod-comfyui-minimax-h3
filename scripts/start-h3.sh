#!/bin/bash
set -eu
python /opt/runpod-comfyui/scripts/verify_volume.py --root /runpod-volume
mkdir -p /runpod-volume/outputs/h3
mkdir -p /comfyui/output
ln -sfnT /runpod-volume/outputs/h3 /comfyui/output/h3
exec /start.sh
