# Two-pass image-to-video

From the repository root, supply a PNG first frame. The API graph is a native ComfyUI adaptation. The upstream UI reference is downloaded separately by the provisioner.

    python scripts/request.py frame.png --prompt "Slow camera pan over the valley" > request.json
    python scripts/request.py frame.png --sampler lcm --steps 10 --attention sla > alternate.json

The first pass uses 960×544, 124 frames and Euler/simple at 8 steps. The learned 3D latent upscaler targets 1344×768. The second sampler uses 0.35 denoise. Both passes use CFG 1. Choose 6–8 Euler or 8–12 LCM steps. Change the seed with --seed. No extra LoRA is loaded.

VSA keeps 10% of tiles from 0.2 through 1.0 with no excluded blocks. SLA keeps 13%. Use --attention dense if kernels or model gates are incompatible. Actual sparse execution depends on GPU and kernel support.

Submit the generated JSON to RunPod /run from your backend. The worker expects input.workflow and input.images. SaveVideo writes to a real directory at /comfyui/output/h3. Volume workers copy validated MP4s to /runpod-volume/outputs/h3 before delivery. Local workers deliver directly without a volume. The handler assigns each MP4 node a fresh prefix and returns output.videos alongside output.images. Each entry includes node_id, filename, optional volume_path (only on persistent storage), size_bytes, width, height, duration_seconds and has_audio. A missing file or undecodable first frame fails the job. Audio presence checks the stream, not its content. See delivery options below. Manage retention on this volume.

The [LokkenJP hybrid reference](https://huggingface.co/LokkenJP/TenEros_Max_optimized_learned/tree/main/SampleWorkFlowTwoPassOptimized/Previous%20Hybrid%20ErosMax) is for UI inspection. The provisioner stores the simple v4b JSON under models/workflow_references. Review file names and custom nodes before using it. The API graph has not been GPU-tested.

## Video delivery

On worker-local storage the MP4 takes priority over the preview. Only base64 and signed_url are available. Successful delivery removes the temporary MP4. Configure signed links for oversized outputs. For each output.videos entry, inspect delivery:

- base64 — decode data as standard Base64 MP4 bytes. In a Node backend use Buffer.from(clip.data, "base64"). The worker budgets 8,000,000 serialized bytes including previews and prior clips, reserving 4 KB for overhead. This is a conservative application setting. Very large previews alone can still exceed transport limits.
- signed_url — fetch url promptly. The default signature lasts 900 seconds or until credentials expire. Treat links as secrets and keep them out of logs.
- volume — read volume_path on the mounted volume. Check delivery_warning. This is the fallback for oversized videos without storage or when upload fails.

For large clips configure H3_S3_BUCKET and H3_S3_REGION on the RunPod endpoint. Set H3_S3_ACCESS_KEY_ID and H3_S3_SECRET_ACCESS_KEY as RunPod secrets, plus H3_S3_SESSION_TOKEN for temporary credentials. For S3-compatible storage set H3_S3_ENDPOINT to the HTTPS service endpoint. Grant upload and read access only to the private bucket's h3/ prefix. Set lifecycle expiration separately. Link expiration does not delete objects or local copies. No bucket is created by this worker.
