"""Build a RunPod request from a ComfyUI API export and a PNG first frame."""
import argparse
import base64
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("workflow", type=Path)
parser.add_argument("frame", type=Path)
args = parser.parse_args()
graph = json.loads(args.workflow.read_text(encoding="utf-8"))
if not isinstance(graph, dict) or not all(
    isinstance(node, dict) and node.get("class_type") and isinstance(node.get("inputs"), dict)
    for node in graph.values()
):
    parser.error("Use a ComfyUI API export")
loaders = [node for node in graph.values() if node["class_type"] == "LoadImage"]
if len(loaders) != 1:
    parser.error("Expected one LoadImage node")
data = args.frame.read_bytes()
if not data.startswith(b"\x89PNG\r\n\x1a\n"):
    parser.error("Expected a PNG first frame")
loaders[0]["inputs"]["image"] = "frame.png"
image = {"name": "frame.png", "image": base64.b64encode(data).decode("ascii")}
print(json.dumps({"input": {"workflow": graph, "images": [image]}}))
