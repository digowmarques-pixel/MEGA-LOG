"""Lê dados técnicos dos clipes com o ffprobe (opcional)."""
import json
import os
import shutil
import subprocess
import sys


def _embutido():
    """ffprobe que vai dentro do app instalado (PyInstaller)."""
    nome = "ffprobe.exe" if os.name == "nt" else "ffprobe"
    bases = [getattr(sys, "_MEIPASS", ""), os.path.dirname(sys.executable)]
    raiz = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    bases.append(os.path.join(raiz, "vendor"))
    for b in bases:
        for c in (os.path.join(b, "ffmpeg", nome), os.path.join(b, nome)):
            if b and os.path.isfile(c):
                return c
    return None


def achar_ffprobe(cfg):
    p = (cfg.get("caminho_ffprobe") or "").strip()
    if p and os.path.exists(p):
        return p
    emb = _embutido()
    if emb:
        return emb
    achado = shutil.which("ffprobe")
    if achado:
        return achado
    for c in ("/opt/homebrew/bin/ffprobe", "/usr/local/bin/ffprobe", r"C:\ffmpeg\bin\ffprobe.exe"):
        if os.path.exists(c):
            return c
    return None


def _fps(txt):
    try:
        a, b = txt.split("/")
        v = float(a) / float(b)
        return round(v, 3) if b != "0" else None
    except Exception:
        return None


def ler(ffprobe, caminho):
    """Retorna dict com duracao, codec, resolucao, fps, timecode — ou {'erro': ...}."""
    try:
        r = subprocess.run(
            [ffprobe, "-v", "error", "-print_format", "json", "-show_format", "-show_streams", caminho],
            capture_output=True, text=True, timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return {"erro": "ffprobe demorou demais"}
    except Exception as e:
        return {"erro": str(e)}
    if r.returncode != 0:
        return {"erro": (r.stderr or "falha ao ler").strip().splitlines()[-1][:200] if r.stderr else "falha ao ler"}
    try:
        j = json.loads(r.stdout or "{}")
    except ValueError:
        return {"erro": "resposta inválida do ffprobe"}
    fmt = j.get("format", {})
    streams = j.get("streams", [])
    v = next((s for s in streams if s.get("codec_type") == "video" and s.get("disposition", {}).get("attached_pic") != 1), None)
    a = next((s for s in streams if s.get("codec_type") == "audio"), None)
    tc = (fmt.get("tags") or {}).get("timecode")
    for s in streams:
        tc = tc or (s.get("tags") or {}).get("timecode")
    out = {}
    try:
        out["duracao"] = round(float(fmt.get("duration") or (v or {}).get("duration") or 0), 3)
    except ValueError:
        out["duracao"] = 0
    if v:
        out["codec"] = v.get("codec_name")
        if v.get("profile"):
            out["perfil"] = v.get("profile")
        out["resolucao"] = f"{v.get('width')}x{v.get('height')}"
        out["fps"] = _fps(v.get("avg_frame_rate") or v.get("r_frame_rate") or "")
        if v.get("pix_fmt"):
            out["pix_fmt"] = v.get("pix_fmt")
    if a:
        out["audio"] = f"{a.get('codec_name')} {a.get('channels')}ch {a.get('sample_rate')}Hz"
    if tc:
        out["timecode"] = tc
    if not v and not a:
        out["erro"] = "nenhuma faixa de vídeo/áudio encontrada"
    return out
