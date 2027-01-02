import tempfile
from pathlib import Path
from video_handler import run, split_history

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    job = {"input":{"workflow":{"19":{"class_type":"SaveVideo","inputs":{"format":"mp4"}}}}}
    def fake(job):
        prefix = job["input"]["workflow"]["19"]["inputs"]["filename_prefix"].split("/")[1]
        name = prefix+"_00001_.mp4"
        (root/name).write_bytes(b"test")
        items = [{"filename":name},{"filename":"preview.png"}]
        history = {"abc":{"outputs":{"19":{"images":items}}}}
        images = split_history(history,"abc")["abc"]["outputs"]["19"]["images"]
        return {"images":images}
    result = run(job, fake, root, lambda path: {"has_audio":True})
    assert result["images"] == [{"filename":"preview.png"}]
    assert result["videos"][0]["size_bytes"] == 4
    assert "error" in run(job, lambda j: {"images":["preview"]}, root)
    assert "error" in run(job, fake, root)
    assert run(job, lambda j: {"error":"GPU"}, root)["error"] == "GPU"
    assert run({"input":{"workflow":{}}}, lambda j: {"images":[1]}) == {"images":[1]}
    print("MP4 separation, stale output, invalid media, error and passthrough tests passed")

    # Synthetic 32x32 black MP4 with a silent AAC stream
    from base64 import b64decode
    from video_handler import inspect_video
    path = root/"sample.mp4"
    path.write_bytes(b64decode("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"))
    info = inspect_video(path)
    assert info["has_audio"] and info["width"] == info["height"] == 32
    print("Real MP4 decoding and audio stream detection passed")

    import os
    from unittest.mock import patch
    from delivery import deliver
    def sample():
        return {"images": [], "videos": [{"filename":path.name,"size_bytes":path.stat().st_size}]}
    with patch.dict(os.environ, {}, clear=True):
        inline = deliver(sample(),root)["videos"][0]
        assert b64decode(inline["data"]) == path.read_bytes()
        large = sample()
        large["images"] = ["x"*9000]
        assert deliver(large,root,budget=10000)["videos"][0]["delivery"] == "volume"
        os.environ["H3_S3_BUCKET"] = "test"
        signed = deliver(sample(),root,lambda p,b: "https://example.org/"+p.name,budget=1)
        assert signed["videos"][0]["url"].endswith(path.name)
        def fail(*args):
            raise OSError("private details")
        fallback = deliver(sample(),root,fail,budget=1)
        assert fallback["videos"][0]["delivery"] == "volume"
        assert "private details" not in str(fallback)
    print("MP4 round trip, preview budget, simulated signed link and fallback passed")

    # Test the exact SaveVideo naming convention and both delivery modes.
    from video_handler import ROOT
    assert ROOT == Path("/comfyui/output/h3")
    local = root/"output"/"h3"
    local.mkdir(parents=True)
    archive = root/"archive"
    archive.mkdir()
    def save(job):
        prefix = job["input"]["workflow"]["19"]["inputs"]["filename_prefix"]
        target = root/"output"/(prefix+"_00001_.mp4")
        assert target.resolve().parent == local and not local.is_symlink()
        target.write_bytes(path.read_bytes())
        return {"images":[]}
    with patch.dict(os.environ,{"H3_EPHEMERAL":"1"},clear=True):
        clip = run(job,save,local)["videos"][0]
        assert b64decode(clip["data"]) == path.read_bytes()
        assert not list(local.iterdir()) and "volume_path" not in clip
    with patch.dict(os.environ,{"H3_EPHEMERAL":"0","H3_ARCHIVE_DIR":str(archive)},clear=True):
        clip = run(job,save,local)["videos"][0]
        assert (archive/clip["filename"]).read_bytes() == path.read_bytes()
        assert not list(local.iterdir()) and clip["volume_path"]=="outputs/h3/"+clip["filename"]
    print("Node 19 local SaveVideo delivery and optional volume archive passed")
