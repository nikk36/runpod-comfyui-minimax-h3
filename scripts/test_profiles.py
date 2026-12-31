import base64
import io
import json
import os
import tempfile
from itertools import product
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from profiles import build, dispatch, SIZES, REF
from adapters import resolve

buf = io.BytesIO()
Image.new("RGB",(32,32)).save(buf,format="PNG")
image = base64.b64encode(buf.getvalue()).decode()
data = dict(image=image,prompt="Slow pan",seed=42)
for mode, quality, shape, attention in product(
        ["image_to_video","reference_to_video"],["draft","standard","high"],
        SIZES,["dense","sla","vsa"]):
    ref = mode=="reference_to_video"
    payload, meta = build(dict(data,mode=mode,quality=quality,resolution=shape,
        attention=attention,references=[image] if ref else [],
        loras=[dict(id="test")]),lambda *_:"test.safetensors",True)
    graph = payload["workflow"]
    assert all(v[0] in graph for n in graph.values() for v in n["inputs"].values() if isinstance(v,list))
    assert ("14" in graph)==(quality=="high")
    assert graph["15"]["inputs"]["av_latent"]==["14" if quality=="high" else "10",0]
    assert graph["10"]["inputs"]["model"]==["25",0]
    assert graph["25"]["inputs"]["model"]==["30" if attention=="dense" else "6",0]
    assert graph["8"]["inputs"]["width"]==SIZES[shape][quality=="standard"][0]
    assert meta["frames"]==124
    if ref:
        assert graph["1"]["inputs"]["unet_name"]==REF
        assert graph["8"]["inputs"]["ref_images.ref_image_1"]==["51",0]
job = {"input":{"workflow":{}}}
assert dispatch(job,lambda j:j) is job
for bad in [dict(seed=True),dict(steps=99),dict(loras=[dict(id="https://example.org")]),dict(duration=-1)]:
    assert "error" in dispatch({"input":dict(data,**bad)},lambda j: {})
with tempfile.TemporaryDirectory() as directory, patch.dict(os.environ, {
        "H3_MODEL_ROOT":directory,"H3_LORA_CATALOG":json.dumps({"x":{"version":123,"sha256":"0"*64}}),
        "CIVITAI_API_TOKEN":"fake"}),patch("adapters.requests.get") as get:
    get.return_value.__enter__.return_value.iter_content.return_value=[b"invalid"]
    try:
        resolve("x","image_to_video")
        raise AssertionError()
    except ValueError:
        assert not list((Path(directory)/"loras").iterdir())
    assert get.call_args.kwargs["headers"]["Authorization"]=="Bearer fake"
print("54 graph combinations, compatibility and validation passed")
