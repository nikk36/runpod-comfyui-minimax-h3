# MiniMax H3 · 10Eros-Max v1.0

[MP4 delivery setup](workflows/README.md#video-delivery) — inline Base64 by default, optional private signed links for larger videos, and persistent volume fallback.

This worker uses the TenStrip 8-step hybrid INT8 HQ merge, Qwen3-VL NVFP4, both Comfy-Org VAEs and the H3 latent upscaler. The default graph has no stacked LoRA. See [workflow settings and requests](workflows/README.md).

## Rollout

1. On a provisioning Pod with the target volume mounted at /workspace, check out this revision and run the commands below. Set HF_TOKEN privately if needed. Existing H3 files can remain. Allow space for the new weights, temporary downloads and video output.
2. Wait for GitHub Actions to publish ghcr.io/nikk36/runpod-comfyui-minimax-h3:sha-COMMIT using the full commit hash. Select that image on a test endpoint with this volume mounted at /runpod-volume. Startup checks that required weights exist. The image contains ComfyUI 0.50.0 and targets PyTorch 2.10 with CUDA 13.0. Use a compatible NVIDIA host driver.
3. Start testing on the original 48 GB GPU tier. 12–16 GB is an unverified offload target and needs substantial host RAM. Verify the preview, MP4, audio, peak memory and sparse kernel selection before switching traffic. Existing clients must send the new request graph.
4. To roll back, restore the previous image digest and prior request graph. Keep the old model files until validation succeeds.

```bash
python -m pip install -r requirements-provision.txt
python scripts/download_models.py --profile minimax-h3-i2v --root /workspace
python scripts/verify_volume.py --root /workspace
```

Review the [merge model card](https://huggingface.co/TenStrip/10Eros-Max) and upstream license terms before use.

## Download additional models and LoRAs from Civitai

Each repository includes `scripts/download_civitai.py`. It downloads a selected Civitai **model version** directly into the attached Network Volume's ComfyUI model directory. It supports checkpoints, LoRAs, VAEs, embeddings, ControlNets, upscalers, and other model types.

### Store the token securely

1. Create an API token in your Civitai account settings.
2. In the RunPod Pod/Serverless endpoint configuration, add `CIVITAI_API_TOKEN` as a secret environment variable.
3. For one-off provisioning from a temporary Pod, export the variable in that Pod's shell. Do not paste the real token into GitHub, a workflow JSON, a notebook, or a command-line argument.

Civitai recommends the `Authorization: Bearer` header for API authentication; avoid putting the token in a URL because URLs can appear in logs and caches.

### Download by model-version ID or version URL

```bash
# Install the provisioning dependencies first
python -m pip install -r requirements-provision.txt

# Download the primary file for a Civitai model version
python scripts/download_civitai.py 123456

# A Civitai version page URL works when it contains modelVersionId
python scripts/download_civitai.py "https://civitai.com/models/12345?modelVersionId=123456"

# Override the destination folder when the metadata type is missing or incorrect
python scripts/download_civitai.py 123456 --type lora --root /workspace

# Replace an existing file deliberately
python scripts/download_civitai.py 123456 --force
```

The downloader uses the primary file by default. Use `--file-name "exact-file-name.safetensors"` to select another file in that version. It skips an existing non-empty file unless `--force` is specified.

**Important:** Run this during Network Volume provisioning (for example, from a temporary RunPod Pod with the volume mounted at `/workspace`). The Serverless worker's volume is mounted at `/runpod-volume`; do not rely on downloading large models during every cold start. After provisioning, restart/reload ComfyUI or refresh its model list so the new assets are discovered.
