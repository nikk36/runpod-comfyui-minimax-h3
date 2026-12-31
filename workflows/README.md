# Two-pass image-to-video

From the repository root, supply a PNG first frame. The API graph is a native ComfyUI adaptation. The upstream UI reference is downloaded separately by the provisioner.

    python scripts/request.py frame.png --prompt "Slow camera pan over the valley" > request.json
    python scripts/request.py frame.png --sampler lcm --steps 10 --attention sla > alternate.json

The first pass uses 960×544, 124 frames and Euler/simple at 8 steps. The learned 3D latent upscaler targets 1344×768. The second sampler uses 0.35 denoise. Both passes use CFG 1. Choose 6–8 Euler or 8–12 LCM steps. Change the seed with --seed. No extra LoRA is loaded.

VSA keeps 10% of tiles from 0.2 through 1.0 with no excluded blocks. SLA keeps 13%. Use --attention dense if kernels or model gates are incompatible. Actual sparse execution depends on GPU and kernel support.

Submit the generated JSON to RunPod /run from your backend. The worker expects input.workflow and input.images. The graph saves an MP4 with audio and a preview under /runpod-volume/outputs/h3 using a unique prefix. Retrieve the video from the mounted volume. The handler assigns each MP4 node a fresh prefix and returns output.videos alongside output.images. Each entry includes node_id, filename, volume_path (relative to /runpod-volume), size_bytes, width, height, duration_seconds and has_audio. A missing file or undecodable first frame fails the job. Audio presence checks the stream, not its content. No MP4 bytes or URLs are returned. Manage retention on this volume.

The [LokkenJP hybrid reference](https://huggingface.co/LokkenJP/TenEros_Max_optimized_learned/tree/main/SampleWorkFlowTwoPassOptimized/Previous%20Hybrid%20ErosMax) is for UI inspection. The provisioner stores the simple v4b JSON under models/workflow_references. Review file names and custom nodes before using it. The API graph has not been GPU-tested.
