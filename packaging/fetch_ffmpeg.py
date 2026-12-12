"""Baixa o ffprobe estático para vendor/ffmpeg/ (vai embutido no app).

Uso:  python packaging/fetch_ffmpeg.py
Sem ffprobe o Mega Log continua funcionando — só não lê duração/codec/timecode.
"""
import io
import os
import platform
import shutil
import stat
import sys
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEST = ROOT / "vendor" / "ffmpeg"

WIN = ["https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-lgpl.zip",
       "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"]
MAC = "https://ffmpeg.martin-riedl.de/redirect/latest/macos/{arch}/{channel}/ffprobe.zip"


def baixar(url):
    print(f"  baixando {url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (build script)"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def extrair(dados, nome):
    with zipfile.ZipFile(io.BytesIO(dados)) as z:
        for info in z.infolist():
            if os.path.basename(info.filename) == nome and not info.is_dir():
                out = DEST / nome
                with z.open(info) as src, open(out, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                out.chmod(out.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
                return True
    return False


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        urls, nome = WIN, "ffprobe.exe"
    elif sys.platform == "darwin":
        arch = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "amd64"
        urls, nome = [MAC.format(arch=arch, channel=c) for c in ("release", "snapshot")], "ffprobe"
    else:
        achado = shutil.which("ffprobe")
        if achado:
            shutil.copy2(achado, DEST / "ffprobe")
            print("ffprobe copiado do sistema")
        return
    for url in urls:
        try:
            if extrair(baixar(url), nome):
                print(f"ffprobe pronto em {DEST / nome}")
                return
        except Exception as e:  # noqa: BLE001
            print(f"  falhou: {e}")
    print("AVISO: ffprobe indisponível — o app vai funcionar sem ler metadados dos clipes.")


if __name__ == "__main__":
    main()
