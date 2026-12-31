"""Build a RunPod request from a ComfyUI API export and a PNG first frame."""
import argparse
import base64
import json
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("workflow", type=Path, nargs="?", default=Path(__file__).resolve().parents[1]/"workflows/two-pass.api.json")
parser.add_argument("--prompt")
parser.add_argument("--seed", type=int, default=42)
parser.add_argument("--attention", choices=["vsa","sla","dense"], default="vsa")
parser.add_argument("--sampler", choices=["euler","lcm"], default="euler")
parser.add_argument("--steps", type=int, default=8)
parser.add_argument("frame", type=Path)
args = parser.parse_args()
graph = json.loads(args.workflow.read_text(encoding="utf-8"))
if not isinstance(graph, dict) or not all(
    isinstance(node, dict) and node.get("class_type") and isinstance(node.get("inputs"), dict)
    for node in graph.values()
):
    parser.error("Use a ComfyUI API export")
if graph.get("6", {}).get("class_type") == "BlockSparseAttention" and graph.get("11", {}).get("class_type") == "MiniMaxH3LatentUpscaleWithModel":
    import uuid
    if args.steps not in (range(6, 9) if args.sampler == "euler" else range(8, 13)):
        parser.error("Use 6-8 Euler or 8-12 LCM steps")
    for i in ("8", "12"):
        if args.prompt:
            graph[i]["inputs"]["prompt"] = args.prompt
        inputs = graph[str(int(i)+2)]["inputs"]
        inputs.update(seed=args.seed, steps=args.steps, sampler_name=args.sampler)
        if args.attention == "dense":
            inputs["model"] = ["1", 0]
    if args.attention == "dense":
        del graph["6"]
    elif args.attention == "sla":
        graph["6"]["inputs"].update({"selection":"sla", "selection.keep_percent":13})
    prefix = "h3/" + uuid.uuid4().hex
    graph["19"]["inputs"]["filename_prefix"] = prefix
    graph["21"]["inputs"]["filename_prefix"] = prefix
loaders = [node for node in graph.values() if node["class_type"] == "LoadImage"]
if len(loaders) != 1:
    parser.error("Expected one LoadImage node")
data = args.frame.read_bytes()
if not data.startswith(b"\x89PNG\r\n\x1a\n"):
    parser.error("Expected a PNG first frame")
loaders[0]["inputs"]["image"] = "frame.png"
image = {"name": "frame.png", "image": base64.b64encode(data).decode("ascii")}
print(json.dumps({"input": {"workflow": graph, "images": [image]}}))
