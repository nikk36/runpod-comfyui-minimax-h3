"""Translate the compact application contract to the stock RunPod contract."""
import base64
import io
import json
import os
import secrets
import uuid
from pathlib import Path
from PIL import Image, ImageOps

HOME = Path(__file__).resolve().parents[1]
REF = "minimax_h3_ref2va_pruned_int8_convrot.safetensors"
SIZES = {"landscape": ((960,544),(1344,768)), "portrait": ((544,960),(768,1344)),
         "square": ((704,704),(992,992))}
FIELDS = set("mode quality prompt image references resolution duration seed sampler steps attention loras shift_video shift_audio".split())


def number(value, low, high, integer=False):
    if type(value) not in ((int,) if integer else (float,int)) or not low <= value <= high:
        raise ValueError("Numeric parameter outside supported range")
    return value


def picture(value):
    raw = base64.b64decode(value.split(",",1)[-1], validate=True)
    with Image.open(io.BytesIO(raw), formats=["PNG","JPEG","WEBP"]) as im:
        if im.width * im.height > 16000000 or getattr(im,"is_animated",False):
            raise ValueError("Expected a still image up to 16 MP")
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((1536,1536))
        buf = io.BytesIO()
        im.save(buf, format="PNG")
    return {"name":uuid.uuid4().hex+".png","image":base64.b64encode(buf.getvalue()).decode()}


def build(data, resolve, has_ref):
    if set(data)-FIELDS:
        raise ValueError("Unknown compact input field")
    mode = data.get("mode","image_to_video")
    ref = mode == "reference_to_video"
    quality = data.get("quality","high")
    resolution = data.get("resolution","landscape")
    if mode not in ("image_to_video","reference_to_video") or quality not in ("draft","standard","high") or resolution not in SIZES:
        raise ValueError("Unsupported mode, quality or resolution")
    if ref and not has_ref:
        raise ValueError("Provision the optional minimax-h3-ref profile")
    prompt = data["prompt"].strip()
    refs = data.get("references",[])
    if not isinstance(refs,list) or len(refs)>2 or (refs and not ref) or not 0<len(prompt)<=3000:
        raise ValueError("Supply a prompt and up to two additional images in reference mode only")
    images = [picture(v) for v in [data["image"],*refs]]
    seed = number(data.get("seed",secrets.randbits(53)),0,2**53-1,True)
    seconds = number(data.get("duration",5),5,10,True)
    length = 5+17*round((24*seconds-5)/17)
    sampler = data.get("sampler","euler")
    attention = data.get("attention","dense" if ref else "vsa")
    if sampler not in ("euler","lcm") or attention not in ("vsa","sla","dense"):
        raise ValueError("Unsupported sampler or attention")
    steps = number(data.get("steps",8),*( (6,8) if sampler=="euler" else (8,12) ),integer=True)
    graph = json.loads((HOME/"workflows/two-pass.api.json").read_text())
    def put(key,kind,**inputs):
        graph[key] = {"class_type":kind,"inputs":inputs}
    def inputs(key):
        return graph[key]["inputs"]
    if ref:
        inputs("1")["unet_name"] = REF
    links = {}
    for i,image in enumerate(images):
        key = "5" if not i else str(50+i)
        put(key,"LoadImage",image=image["name"])
        links["ref_images.ref_image_"+str(i)] = [key,0]
    adapters = data.get("loras",[])
    if not isinstance(adapters,list) or len(adapters)>3:
        raise ValueError("At most three adapters")
    model = ["1",0]
    for i,item in enumerate(adapters):
        strength = number(item.get("strength",0.6),0,1.5)
        name = resolve(item["id"],mode)
        key = str(30+i)
        put(key,"LoraLoaderModelOnly",model=model,lora_name=name,strength_model=strength)
        model = [key,0]
    if attention=="dense":
        del graph["6"]
    else:
        inputs("6").update({"model":model,"selection":attention,"selection.keep_percent":10 if attention=="vsa" else 13})
        model = ["6",0]
    put("25","MiniMaxH3SigmaShift",model=model,
        shift_video=number(data.get("shift_video",12),0.01,100),
        shift_audio=number(data.get("shift_audio",3),0.01,100))
    small,full = SIZES[resolution]
    if quality!="high":
        for key in ("7","11","12","13","14"):
            del graph[key]
        inputs("15")["av_latent"]=["10",0]
    else:
        inputs("11").update(width=full[0],height=full[1])
    for key,size in [("8",full if quality=="standard" else small),("12",full)]:
        if key not in graph:
            continue
        node = inputs(key)
        node.update(width=size[0],height=size[1],length=length,prompt=prompt)
        if ref:
            graph[key]["class_type"]="MiniMaxH3ReferenceToVideo"
            node.pop("first_frame")
            node.update(links,audio_vae=["4",0],ref_image_size="match")
            node["prompt"]="Use "+" and ".join(f"<Picture {i+1}>" for i in range(len(images)))+" as visual references. "+prompt
        inputs(str(int(key)+2)).update(model=["25",0],seed=seed,steps=steps,sampler_name=sampler)
    inputs("21")["filename_prefix"]="preview/"+uuid.uuid4().hex
    return {"workflow":graph,"images":images},dict(seed=seed,frames=length,mode=mode,quality=quality,resolution=resolution)


def dispatch(job, execute):
    data = job.get("input")
    if not isinstance(data,dict):
        return {"error":"Expected input object"}
    if "workflow" in data:
        return execute(job)
    from adapters import resolve
    root = Path(os.environ.get("H3_MODEL_ROOT","/runpod-volume/models"))
    try:
        payload, meta = build(data,resolve,(root/"diffusion_models"/REF).is_file())
    except ValueError as exc:
        return {"error":str(exc)[:160]}
    except Exception:
        return {"error":"Invalid compact input or adapter unavailable"}
    result = execute(dict(job,input=payload))
    result["generation"]=meta
    return result
