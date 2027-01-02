from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import os
from prepare_h3 import CORE, REF, PROFILES, prepare
from delivery import deliver


def fill(root, profile):
    for entry in PROFILES[profile]["files"]:
        if entry["target"] != "workflow_references":
            f = root/"models"/entry["target"]/Path(entry["filename"]).name
            f.parent.mkdir(parents=True,exist_ok=True)
            f.write_bytes(b"fixture")


with TemporaryDirectory() as tmp, patch("prepare_h3.download",side_effect=fill) as fetch:
    local, volume = Path(tmp)/"local",Path(tmp)/"volume"
    assert prepare("auto",False,local,volume) == local
    fetch.assert_called_once_with(local,CORE)
    fetch.reset_mock()
    assert prepare("auto",False,local,volume) == local
    fetch.assert_not_called()
    prepare("local",True,local,volume)
    fetch.assert_called_once_with(local,REF)
    fetch.reset_mock()
    try:
        prepare("volume",False,local,volume)
        raise AssertionError()
    except RuntimeError:
        pass
    fill(volume,CORE)
    assert prepare("auto",False,local,volume) == volume
    fetch.assert_not_called()
    def clip():
        (local/"test.mp4").write_bytes(b"test")
        return {"images":["x"*9000],"videos":[dict(filename="test.mp4",size_bytes=4,volume_path="fake")]}
    with patch.dict(os.environ,{"H3_EPHEMERAL":"1"},clear=True):
        result = deliver(clip(),local,budget=5000)
        assert "images" not in result and "volume_path" not in result["videos"][0]
        assert result["videos"][0]["delivery"]=="base64"
        assert not (local/"test.mp4").exists()
        assert "error" in deliver(clip(),local,budget=1)
        os.environ["H3_S3_BUCKET"]="test"
        assert deliver(clip(),local,lambda *_:"https://test",budget=1)["videos"][0]["delivery"]=="signed_url"
print("Baked, empty, reference, volume and ephemeral delivery tests passed")
