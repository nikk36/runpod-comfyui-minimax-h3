"""Optional private Modal function. No public HTTP endpoint."""
import json
import os
import subprocess
import tempfile
from pathlib import Path
import modal

app = modal.App("minimax-h3")
volume = modal.Volume.from_name("h3-models")
image = modal.Image.from_registry(
    os.getenv("H3_IMAGE","ghcr.io/nikk36/runpod-comfyui-minimax-h3:latest"),
    secret=modal.Secret.from_name("h3-ghcr"), add_python="3.12"
).entrypoint([])


@app.function(image=image, gpu="L40S", timeout=3600, volumes={"/runpod-volume":volume},
              secrets=[modal.Secret.from_name("h3-runtime")])
def generate(data: dict):
    if "workflow" in data:
        raise ValueError("Compact requests only")
    scripts = "/opt/runpod-comfyui/scripts/"
    env = dict(os.environ,H3_MODAL="1",PYTHONPATH=scripts+":/",
               PATH="/opt/venv/bin:"+os.environ["PATH"])
    with tempfile.TemporaryDirectory() as directory:
        result = Path(directory)/"response.json"
        server = subprocess.Popen(["bash",scripts+"start-h3.sh"],env=env,cwd="/")
        try:
            subprocess.run(["/opt/venv/bin/python",scripts+"modal_job.py",str(result)],
                           input=json.dumps(data),text=True,check=True,env=env,cwd="/")
            volume.commit()
            return json.loads(result.read_text())
        finally:
            server.terminate()
            try:
                server.wait(timeout=15)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()


@app.local_entrypoint()
def main(request: str, output: str="result.json"):
    result = generate.remote(json.loads(Path(request).read_text())["input"])
    Path(output).write_text(json.dumps(result))
