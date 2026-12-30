# Model-specific RunPod ComfyUI worker.
# Set RUNPOD_COMFYUI_TAG to a currently supported, tested worker-comfyui base tag.
ARG RUNPOD_COMFYUI_TAG=5.11.0-base
FROM runpod/worker-comfyui:${RUNPOD_COMFYUI_TAG}

LABEL org.opencontainers.image.title="RunPod ComfyUI — MiniMax H3"
LABEL org.opencontainers.image.description="MiniMax H3 video generation with its dedicated diffusion model, Qwen3VL encoder, VAEs, and H3 Turbo LoRA."

# Keep model weights on the RunPod Network Volume, not in this image.
RUN python -m pip install --no-cache-dir huggingface_hub requests

COPY config/ /opt/runpod-comfyui/config/
COPY scripts/ /opt/runpod-comfyui/scripts/
RUN chmod +x /opt/runpod-comfyui/scripts/*.py

ENV COMFYUI_MODEL_PATH=/runpod-volume/models
