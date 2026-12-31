"""Run inside the worker venv with a separate ComfyUI process."""
import json
import sys
import time
import uuid
from pathlib import Path
import requests
from video_handler import make_handler

if __name__ == "__main__":
    data = json.load(sys.stdin)
    for _ in range(180):
        try:
            if requests.get("http://127.0.0.1:8188/system_stats",timeout=2).ok:
                break
        except requests.ConnectionError:
            pass
        time.sleep(1)
    else:
        raise RuntimeError("ComfyUI startup timeout")
    result = make_handler()({"id":uuid.uuid4().hex,"input":data})
    Path(sys.argv[1]).write_text(json.dumps(result))
