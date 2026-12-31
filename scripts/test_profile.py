"""Offline request and model wiring tests."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(__file__).resolve().parents[1]
files = json.loads((root/"config/models.json").read_text())["profiles"]["minimax-h3-i2v"]["files"]
with tempfile.TemporaryDirectory() as tmp:
    frame = Path(tmp)/"test.png"
    frame.write_bytes(b"\x89PNG\r\n\x1a\n")
    for mode, sampler, steps in [("vsa","euler","8"), ("sla","lcm","12"), ("dense","euler","6")]:
        cmd = [sys.executable, str(root/"scripts/request.py"), str(frame), "--attention", mode, "--sampler", sampler, "--steps", steps]
        graph = json.loads(subprocess.check_output(cmd))["input"]["workflow"]
        for node in graph.values():
            assert "Lora" not in node["class_type"]
            for value in node["inputs"].values():
                if isinstance(value, list):
                    assert value[0] in graph
        for item in files:
            if item["filename"].endswith(".safetensors"):
                assert Path(item["filename"]).name in json.dumps(graph)
        assert graph["14"]["inputs"]["latent_image"] == ["11",0]
        assert graph["10"]["inputs"]["steps"] == int(steps)
        if mode != "dense":
            assert graph["6"]["inputs"]["selection.keep_percent"] == (10 if mode == "vsa" else 13)
        else:
            assert "6" not in graph
print("Three request variants passed")
