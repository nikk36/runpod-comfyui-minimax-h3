# RunPod ComfyUI — MiniMax H3 workflows

Only store validated workflows for this repository's model family here.

1. Start from the upstream template/documentation linked in the repository README.
2. Open it in the same ComfyUI build as the worker image.
3. Confirm every custom node is installed and every model filename matches `config/models.json`.
4. Run a small test generation.
5. Export with **Workflow → Export (API)**.
6. Save the API-format JSON in this directory with a descriptive name.

Do not add UI-format workflow JSON as if it were directly executable by the RunPod Serverless worker.

## Civitai downloads

Civitai assets are downloaded to the Network Volume using `scripts/download_civitai.py`; do not embed API tokens or downloader nodes with literal credentials in workflow JSON. Keep the API token in the `CIVITAI_API_TOKEN` environment secret.

## Build a request

Start with the MiniMax H3 first-frame image-to-video template in ComfyUI. Select the pruned INT8 FL2VA model, the NVFP4 encoder, both VAEs and the 768p four-step FL2V LoRA from config/models.json. Export in API format with one LoadImage node.

    python scripts/request.py workflows/h3.api.json frame.png > request.json

The script binds the first frame locally. Send request.json as the POST body to your endpoint's /run route using your application backend. Test a short clip and verify both video and audio delivery before scaling up. The base handler may need customization to return MP4 files. No tested H3 graph ships here yet.
