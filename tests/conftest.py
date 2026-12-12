import os
import shutil
import subprocess
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEM_FFMPEG = shutil.which("ffmpeg") is not None


def video(caminho, seg=1):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    if TEM_FFMPEG:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"testsrc=size=320x180:rate=25:duration={seg}", "-c:v", "libx264",
                        "-timecode", "10:00:00:00", caminho], check=True)
    else:
        with open(caminho, "wb") as f:
            f.write(os.urandom(80_000))


def arq(caminho, dados=b"x" * 100):
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(dados)


@pytest.fixture
def ambiente(tmp_path, monkeypatch):
    monkeypatch.setenv("MEGALOG_DADOS", str(tmp_path / "dados"))
    cartoes, nas = tmp_path / "cartoes", tmp_path / "NAS"
    nas.mkdir()
    s = cartoes / "SONY"
    for i in (1, 2):
        video(str(s / f"PRIVATE/M4ROOT/CLIP/C000{i}.MP4"))
        arq(str(s / f"PRIVATE/M4ROOT/CLIP/C000{i}M01.XML"), b"<xml/>")
    arq(str(s / "PRIVATE/M4ROOT/MEDIAPRO.XML"), b"<xml/>")
    arq(str(s / ".DS_Store"))
    arq(str(s / "._C0001.MP4"))
    l = cartoes / "LUMIX"
    video(str(l / "DCIM/100_PANA/P1000001.MOV"))
    arq(str(l / "DCIM/100_PANA/P1000002.RW2"), os.urandom(6000))
    b = cartoes / "BMPCC"
    arq(str(b / "A001_12111030_C001.braw"), os.urandom(3_000_000))
    d = cartoes / "DJI"
    video(str(d / "DCIM/100MEDIA/DJI_0001.MP4"))
    from megalog.core import config
    cfg = dict(config.PADRAO, destino_nas=str(nas), checar_clipes=True)
    return {"cartoes": cartoes, "nas": nas, "cfg": cfg}
