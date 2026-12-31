"""Only the operator can define download sources."""
import hashlib
import json
import os
import re
import tempfile
from pathlib import Path
import requests
from safetensors import safe_open

CATALOG = Path(__file__).resolve().parents[1]/"config/loras.json"


def resolve(key, mode):
    catalog = json.loads(os.getenv("H3_LORA_CATALOG") or CATALOG.read_text())
    item = catalog.get(key)
    if not item or item.get("mode","image_to_video") != mode:
        raise ValueError("Adapter unavailable for selected mode")
    root = Path(os.getenv("H3_MODEL_ROOT","/runpod-volume/models"))/"loras"
    if "local" in item:
        name = item["local"]
        if not re.fullmatch(r"[\w.-]+\.safetensors",name) or not (root/name).is_file():
            raise ValueError("Missing local adapter")
        return name
    digest = item["sha256"].lower()
    if not re.fullmatch("[a-f0-9]{64}",digest):
        raise ValueError("Invalid adapter checksum")
    root.mkdir(parents=True, exist_ok=True)
    target = root/(digest+".safetensors")
    if target.is_file():
        with target.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()==digest:
                return target.name
    if "version" in item:
        url = "https://civitai.com/api/download/models/"+str(int(item["version"]))
        token = os.environ["CIVITAI_API_TOKEN"]
    else:
        url = f"https://huggingface.co/{item['repo']}/resolve/main/{item['file']}"
        token = os.getenv("HF_TOKEN")
    headers = {"Authorization":"Bearer "+token} if token else {}
    tmp = None
    try:
        with requests.get(url, headers=headers, stream=True, timeout=(10,120)) as response:
            response.raise_for_status()
            h = hashlib.sha256()
            with tempfile.NamedTemporaryFile(dir=root, delete=False) as stream:
                tmp = Path(stream.name)
                for chunk in response.iter_content(1024**2):
                    if stream.tell()+len(chunk)>2**31:
                        raise ValueError("Adapter exceeds 2 GiB")
                    h.update(chunk)
                    stream.write(chunk)
        if h.hexdigest()!=digest:
            raise ValueError("Adapter checksum mismatch")
        with safe_open(str(tmp),framework="pt") as weights:
            if not weights.keys():
                raise ValueError("Empty adapter")
        tmp.replace(target)
    finally:
        if tmp:
            tmp.unlink(missing_ok=True)
    return target.name
