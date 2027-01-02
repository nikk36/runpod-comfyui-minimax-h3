from delivery import deliver
"""RunPod adapter for H3. Keep the upstream transport and image handling."""
import os
import shutil
import tempfile
from contextvars import ContextVar
from pathlib import Path
from uuid import uuid4

ROOT = Path("/comfyui/output/h3")
active = ContextVar("active", default=None)


def inspect_video(path):
    import av
    with av.open(str(path)) as media:
        if not media.streams.video:
            raise ValueError("No video stream")
        stream = media.streams.video[0]
        if next(media.decode(video=0), None) is None:
            raise ValueError("No decodable video frame")
        return dict(width=stream.width, height=stream.height,
                    has_audio=bool(media.streams.audio),
                    duration_seconds=media.duration / av.time_base if media.duration else None)


def split_history(history, prompt_id):
    """Exclude MP4s from the stock image serializer, including when listed as images."""
    state = active.get()
    if state is None:
        return history
    record = history.get(prompt_id, {})
    state["failed"] = record.get("status", {}).get("status_str") == "error"
    for output in record.get("outputs", {}).values():
        for key in ("images", "videos", "gifs"):
            items = output.get(key)
            if isinstance(items, list):
                output[key] = [item for item in items if not (
                    isinstance(item, dict) and str(item.get("filename")).lower().endswith(".mp4"))]
    return history


def run(job, upstream, root=ROOT, probe=inspect_video):
    data = job.get("input")
    graph = data.get("workflow") if isinstance(data, dict) else None
    if not isinstance(graph, dict):
        return upstream(job)
    targets = {}
    for node_id, node in graph.items():
        if node.get("class_type") == "SaveVideo" and node["inputs"].get("format") == "mp4":
            prefix = uuid4().hex
            targets[str(node_id)] = prefix
            node["inputs"]["filename_prefix"] = "h3/" + prefix
    if not targets:
        return upstream(job)
    state = {}
    token = active.set(state)
    try:
        result = upstream(job)
    finally:
        active.reset(token)
    if "error" in result:
        return result
    if state.get("failed"):
        return {"error":"ComfyUI reported an execution failure", "details":result.get("errors", [])}
    videos = []
    for node_id, prefix in targets.items():
        files = sorted(root.glob(prefix + "_*.mp4"))
        if not files:
            return {"error":"Missing MP4 in ComfyUI output/h3", "node_id":node_id}
        for path in files:
            try:
                if path.is_symlink() or not path.is_file() or not path.stat().st_size:
                    raise ValueError("Invalid output file")
                info = probe(path)
                videos.append(dict(node_id=node_id, filename=path.name,
                                   volume_path="outputs/h3/"+path.name,
                                   size_bytes=path.stat().st_size, **info))
            except (OSError, ValueError, EOFError) as exc:
                return {"error":"Invalid MP4", "node_id":node_id, "reason":type(exc).__name__}
    result["videos"] = videos
    if result.get("status") == "success_no_images":
        result.pop("status")
    archive = os.getenv("H3_ARCHIVE_DIR")
    if archive:
        destination = Path(archive)
        for clip in videos:
            source = root / clip["filename"]
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(dir=destination, delete=False) as stream:
                    tmp = Path(stream.name)
                    with source.open("rb") as src:
                        shutil.copyfileobj(src, stream)
                tmp.replace(destination / source.name)
            except OSError as exc:
                return {"error":"Could not archive validated video", "reason":type(exc).__name__}
            finally:
                if tmp is not None:
                    tmp.unlink(missing_ok=True)
            source.unlink()
        root = destination
    return deliver(result, root)


def make_handler():
    import stock_handler
    from profiles import dispatch
    original = stock_handler.get_history
    stock_handler.get_history = lambda prompt_id: split_history(original(prompt_id), prompt_id)
    return lambda job: dispatch(job, lambda item: run(item, stock_handler.handler))


if __name__ == "__main__":
    import runpod
    runpod.serverless.start({"handler": make_handler()})
