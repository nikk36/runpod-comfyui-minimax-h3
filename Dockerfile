# Model-specific RunPod ComfyUI worker.
# Set RUNPOD_COMFYUI_TAG to a currently supported, tested worker-comfyui base tag.
ARG RUNPOD_COMFYUI_TAG=5.1.0-base
FROM runpod/worker-comfyui:${RUNPOD_COMFYUI_TAG}

LABEL org.opencontainers.image.title="RunPod ComfyUI — MiniMax H3"
LABEL org.opencontainers.image.description="10Eros-Max hybrid INT8 HQ two-pass I2V"

# Private RunPod build with core weights. Keep in sync with docker/Dockerfile.
# Keep the RunPod entrypoint and volume mapping, replace the bundled ComfyUI.
WORKDIR /
RUN git clone --depth 1 --branch v0.50.0 https://github.com/Comfy-Org/ComfyUI.git /tmp/comfy-release \
 && test "$(git -C /tmp/comfy-release rev-parse HEAD)" = 908b255d84823bcd8449ce149bdd1ef3706a6490 \
 && cp /comfyui/extra_model_paths.yaml /tmp/comfy-release/ \
 && rm -rf /tmp/comfy-release/.git /comfyui \
 && mv /tmp/comfy-release /comfyui
RUN /opt/venv/bin/python -m pip install --no-cache-dir --upgrade torch==2.10.0 torchvision==0.25.0 torchaudio==2.10.0 --index-url https://download.pytorch.org/whl/cu130 \
 && /opt/venv/bin/python -m pip install --no-cache-dir -r /comfyui/requirements.txt huggingface_hub requests \
 && cd /comfyui \
 && python -c "import comfyui_version as v, torch, runpod; print('ComfyUI', v.__version__); assert v.__version__ == '0.50.0' and torch.version.cuda == '13.0'" \
 && python main.py --help > /dev/null
LABEL org.opencontainers.image.version="0.50.0"

COPY config/ /opt/runpod-comfyui/config/
COPY scripts/ /opt/runpod-comfyui/scripts/
RUN chmod +x /opt/runpod-comfyui/scripts/*.py

ENV COMFYUI_MODEL_PATH=/runpod-volume/models

COPY workflows/ /opt/runpod-comfyui/workflows/
COPY config/extra_model_paths.yaml /comfyui/extra_model_paths.yaml
RUN python /opt/runpod-comfyui/scripts/test_profile.py
RUN python -m pip install --no-cache-dir 'boto3>=1.35,<2' \
 && cp /opt/runpod-comfyui/scripts/delivery.py /delivery.py \
 && mv /handler.py /stock_handler.py \
 && cp /opt/runpod-comfyui/scripts/video_handler.py /handler.py \
 && python -c "import av, boto3, stock_handler; assert callable(stock_handler.get_history) and callable(stock_handler.handler)" \
 && python /opt/runpod-comfyui/scripts/test_video.py
ENV PYTHONPATH=/opt/runpod-comfyui/scripts:/
RUN python /opt/runpod-comfyui/scripts/test_profiles.py && python /opt/runpod-comfyui/scripts/test_storage.py
ARG BAKE_MODELS=1
ARG BAKE_REF=0
RUN --mount=type=secret,id=HF_TOKEN set -eu; \
    if [ "$BAKE_MODELS" = 1 ]; then \
      export H3_BAKE=1 HF_HOME=/tmp/h3hf; \
      if [ -f /run/secrets/HF_TOKEN ]; then export HF_TOKEN="$(cat /run/secrets/HF_TOKEN)"; fi; \
      python /opt/runpod-comfyui/scripts/download_models.py --profile minimax-h3-i2v --root /comfyui; \
      if [ "$BAKE_REF" = 1 ]; then python /opt/runpod-comfyui/scripts/download_models.py --profile minimax-h3-ref --root /comfyui; fi; \
      python /opt/runpod-comfyui/scripts/verify_volume.py --root /comfyui; rm -rf /tmp/h3hf; \
    else test "$BAKE_REF" = 0; fi
CMD ["bash", "/opt/runpod-comfyui/scripts/start-h3.sh"]
