# MiniMax H3 · 10Eros-Max v1.0

[MP4 delivery setup](workflows/README.md#video-delivery) — inline Base64 by default, optional private signed links for larger videos, and persistent volume fallback.

This worker uses the TenStrip 8-step hybrid INT8 HQ merge, Qwen3-VL NVFP4, both Comfy-Org VAEs and the H3 latent upscaler. The default graph has no stacked LoRA. See [workflow settings and requests](workflows/README.md).

## Direct RunPod GitHub deployment without a volume

Choose main and enter **Dockerfile** at the repository root for a private build. Use the repository root as build context. The default root build downloads the five I2V weights from config/models.json into /comfyui/models. Do not publish this image or its build cache. Verify license rights and keep the build private. No model files or credentials are committed here.

- Select all data centers, no network volume, one GPU per worker, zero active workers and one maximum worker. Choose available 48 GB or larger Flex categories within your budget. Allow 120 GB container disk for the fallback and optional models.
- Set H3_STORAGE=local to force worker-local storage. The default auto mode uses a complete mounted core profile when present, otherwise local files. H3_STORAGE=volume requires a provisioned volume.
- RunPod GitHub builds have an 80 GB image cap and 30 minute Docker step timeout. If the root build exceeds either limit or a model needs authentication, use **docker/Dockerfile** instead. This is also the slim image published by GitHub Actions. It downloads missing weights at startup without a volume. Allow for billed downloads on each fresh worker. Supply HF_TOKEN as an endpoint secret when needed. Runtime secrets cannot authenticate the earlier Docker build.
- For reference video set H3_ENABLE_REF=1. This downloads the additional ref2va checkpoint on local startup when absent. Leave unset for I2V. Local adapters and outputs are transient.
- Test with a short draft first. Configure [signed links](workflows/README.md#video-delivery) before generating large clips. The worker can omit previews to fit the MP4. Oversized results without working object storage return an error and cannot be recovered from a volume.
- To update the build definitions together, keep both Dockerfiles identical except their comments and BAKE_MODELS default. Never enable weight baking in the public publishing workflow.

## Optional network volume rollout

1. On a provisioning Pod with the target volume mounted at /workspace, check out this revision and run the commands below. Set HF_TOKEN privately if needed. Existing H3 files can remain. Allow space for the new weights, temporary downloads and video output.
2. Wait for GitHub Actions to publish ghcr.io/nikk36/runpod-comfyui-minimax-h3:sha-COMMIT using the full commit hash. Select that image on a test endpoint with this volume mounted at /runpod-volume. Startup checks that required weights exist. The image contains ComfyUI 0.50.0 and targets PyTorch 2.10 with CUDA 13.0. Use a compatible NVIDIA host driver.
3. Start testing on the original 48 GB GPU tier. 12–16 GB is an unverified offload target and needs substantial host RAM. Verify the preview, MP4, audio, peak memory and sparse kernel selection before switching traffic. Existing workflow requests remain supported.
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

## Compact API for Cobalt Pear

Keep the endpoint and its RunPod key behind your trusted application server. Legacy input.workflow accepts arbitrary ComfyUI graphs. Forward only validated compact requests from untrusted users. Use this body with the RunPod /run endpoint, replacing the image with Base64 PNG, JPEG or WebP (data URLs work too).

```json
{"input":{"mode":"image_to_video","image":"BASE64","prompt":"Slow push toward the shoreline","quality":"draft","resolution":"landscape","duration":5,"seed":42,"attention":"dense"}}
```

| quality | landscape | portrait | square | passes |
|---|---|---|---|---|
| draft | 960×544 | 544×960 | 704×704 | 1 |
| standard | 1344×768 | 768×1344 | 992×992 | 1 |
| high (default) | 1344×768 | 768×1344 | 992×992 | draft then latent upscale and refinement |

Landscape and image_to_video are defaults. Duration accepts whole seconds 5–10 rounded to the nearest supported frame count at 24 fps. The generation object reports actual frames and seed. Use sampler euler (6–8 steps, default 8) or lcm (8–12), simple scheduler. shift_video and shift_audio default to 12 and 3. Choose dense for baseline testing, vsa (10% keep, default for I2V) or sla (13% keep). Sparse attention starts at 0.2. Check PyTorch, GPU and Comfy Kitchen backend logs at startup and confirm kernel use during inference.

### Reference mode

In addition to the normal profile, run on the provisioning Pod

```bash
python scripts/download_models.py --profile minimax-h3-ref --root /workspace
python scripts/verify_volume.py --profile minimax-h3-ref --root /workspace
```

Set mode to reference_to_video and optionally include references as an array of up to two more Base64 stills. The main image becomes `<Picture 1>` and the extras become `<Picture 2>` and `<Picture 3>`. Use those labels in your prompt. This switches to the Comfy-Org ref2va model and defaults to dense attention. It guides a new video without fixing the first frame. Test on 48 GB or larger GPUs before production.

### Runtime LoRAs

Set H3_LORA_CATALOG to a JSON object on the endpoint or edit config/loras.json and rebuild. Replace placeholders with trusted IDs and actual SHA-256 digests.

```json
{
  "light":{"local":"light.safetensors"},
  "style":{"version":123456,"sha256":"64_HEX_DIGITS"},
  "motion":{"repo":"owner/repo","file":"motion.safetensors","sha256":"64_HEX_DIGITS","mode":"reference_to_video"}
}
```

Local names are relative to models/loras. Remote files up to 2 GiB are cached by digest there on first use. Use RunPod secrets CIVITAI_API_TOKEN for Civitai version IDs and HF_TOKEN for gated Hugging Face downloads. Never include credentials in jobs or image arguments. Set input.loras to [{"id":"light","strength":0.6}] to select an approved adapter. Only use adapters trained for the selected model. Entries default to image_to_video. Up to three are accepted, but start with none and avoid stacking high-rank adapters on the merge.

## Optional private image with weights

GitHub Actions builds docker/Dockerfile without model weights. The root Dockerfile already enables BAKE_MODELS. On a builder with sufficient disk and authorized access, export HF_TOKEN privately and run

```bash
docker buildx build --platform linux/amd64 --secret id=HF_TOKEN,env=HF_TOKEN --build-arg BAKE_MODELS=1 --build-arg BAKE_REF=1 -f docker/Dockerfile -t h3:private --load .
```

Omit BAKE_REF for I2V only. Keep the image and build cache private and check redistribution rights. Baked workers use /comfyui/models. Runtime adapters there are ephemeral. Without a volume at /runpod-volume, output paths are also ephemeral. Configure signed links for large videos before running without persistent storage.

## Optional private Modal run

Install modal locally and authenticate. Create a Modal volume named h3-models with the same models/ tree as RunPod. Configure h3-ghcr with REGISTRY_USERNAME and REGISTRY_PASSWORD for read access, and h3-runtime with H3_LORA_CATALOG set to {} plus needed runtime secrets. Pin H3_IMAGE locally to a published SHA tag. Run the following only when ready for GPU charges.

```bash
modal run modal_app.py --request request.json --output result.json
```

Use the compact body above. The private function starts a local ComfyUI process per invocation on an L40S, commits volume outputs and returns the same response structure. No public web endpoint is created. Validate on GPU before routing traffic.
