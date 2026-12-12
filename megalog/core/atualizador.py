"""Atualização automática pelo GitHub Releases.

Fluxo: verificar() consulta a última Release → baixar() traz o instalador certo para esta máquina e confere
o SHA-256 → instalar() deixa um pequeno script rodando que espera o app fechar, instala e (opcionalmente)
abre o app de novo.

- Windows: roda o instalador em modo silencioso (/VERYSILENT). Instalação "para todos" (Program Files) pede
  a confirmação do Windows (UAC) uma vez; instalação "só para mim" não pede nada.
- Mac: monta o .dmg, troca o "Mega Log.app" pelo novo e desmonta.
"""
import hashlib
import json
import os
import platform
import re
import ssl
import subprocess
import sys
import tempfile
import urllib.request

from .. import __version__
from . import config

REPO_PADRAO = "digowmarques-pixel/MEGA-LOG"
_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _contexto_ssl():
    if os.environ.get("SSL_CERT_FILE"):  # proxy corporativo com certificado próprio
        return ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"])
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:  # noqa: BLE001
        return ssl.create_default_context()


def _abrir(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": f"MegaLog/{__version__}",
                                               "Accept": "application/vnd.github+json"})
    return urllib.request.urlopen(req, timeout=timeout, context=_contexto_ssl())


def versao_tupla(v):
    nums = re.findall(r"\d+", v or "")
    return tuple(int(x) for x in nums[:3]) + (0,) * (3 - len(nums[:3]))


def _mac_arm():
    if platform.machine().lower() in ("arm64", "aarch64"):
        return True
    try:  # app Intel rodando no Rosetta em um Mac M1–M4
        r = subprocess.run(["sysctl", "-n", "sysctl.proc_translated"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() == "1"
    except Exception:  # noqa: BLE001
        return False


def escolher_arquivo(assets, so=None, arm=None):
    """Escolhe o instalador desta máquina entre os arquivos da Release."""
    so = so or platform.system()
    nomes = {a["name"]: a for a in assets}
    if so == "Darwin":
        arm = _mac_arm() if arm is None else arm
        return nomes.get("MegaLog-macOS-arm64.dmg" if arm else "MegaLog-macOS-x86_64.dmg")
    if so == "Windows":
        for n, a in nomes.items():
            if re.fullmatch(r"MegaLog-Setup-[\d.]+\.exe", n):
                return a
    return None


def verificar(versao_atual=__version__, repo=None):
    """Retorna dados da versão nova se houver uma para esta máquina; senão None."""
    repo = repo or config.carregar().get("repositorio_atualizacao") or REPO_PADRAO
    with _abrir(f"https://api.github.com/repos/{repo}/releases/latest") as r:
        d = json.load(r)
    nova = (d.get("tag_name") or "").lstrip("v")
    if versao_tupla(nova) <= versao_tupla(versao_atual):
        return None
    a = escolher_arquivo(d.get("assets", []))
    if not a:
        return None
    return {"versao": nova, "notas": d.get("body") or "", "pagina": d.get("html_url"),
            "url": a["browser_download_url"], "nome": a["name"], "tamanho": a.get("size") or 0,
            "sha256": (a.get("digest") or "").replace("sha256:", "")}


# ------------------------------------------------------------------ onde o app está instalado
def caminho_app():
    """Mac: pasta 'Mega Log.app'. Windows: pasta do MegaLog.exe. None se não for o app instalado."""
    if not getattr(sys, "frozen", False):
        return None
    exe = os.path.abspath(sys.executable)
    if platform.system() == "Darwin":
        i = exe.find(".app/")
        return exe[:i + 4] if i > 0 else None
    return os.path.dirname(exe)


def pode_atualizar():
    """(True, "") ou (False, motivo para mostrar ao usuário)."""
    app = caminho_app()
    if not app:
        return False, "Rodando pelo código-fonte: atualize com git pull."
    if platform.system() == "Darwin":
        if "AppTranslocation" in app or app.startswith("/Volumes/"):
            return False, "Arraste o Mega Log para a pasta Aplicativos para ativar a atualização automática."
        if not os.access(os.path.dirname(app), os.W_OK):
            return False, "Sem permissão para trocar o app na pasta Aplicativos (peça a um administrador)."
        return True, ""
    if platform.system() == "Windows":
        if not any(f.lower().startswith("unins") and f.lower().endswith(".exe") for f in os.listdir(app)):
            return False, "Versão portátil (zip): baixe a nova versão manualmente ou use o instalador."
        return True, ""
    return False, "Atualização automática disponível só no Mac e no Windows."


# ------------------------------------------------------------------ download
def pasta_atualizacao():
    p = os.path.join(config.pasta_dados(), "atualizacao")
    os.makedirs(p, exist_ok=True)
    return p


def baixar(info, progresso=None):
    """Baixa o instalador e confere tamanho e SHA-256. Retorna o caminho do arquivo."""
    destino = os.path.join(pasta_atualizacao(), info["nome"])
    if os.path.exists(destino) and _confere(destino, info):
        return destino  # já baixado antes
    for f in os.listdir(pasta_atualizacao()):  # limpa versões antigas
        try:
            os.remove(os.path.join(pasta_atualizacao(), f))
        except OSError:
            pass
    parcial = destino + ".parcial"
    h = hashlib.sha256()
    feito = 0
    with _abrir(info["url"], timeout=60) as r, open(parcial, "wb") as f:
        total = int(r.headers.get("Content-Length") or info.get("tamanho") or 0)
        while True:
            buf = r.read(1024 * 1024)
            if not buf:
                break
            f.write(buf)
            h.update(buf)
            feito += len(buf)
            if progresso:
                progresso(feito, total)
    if info.get("tamanho") and feito != info["tamanho"]:
        os.remove(parcial)
        raise ValueError("download incompleto")
    if info.get("sha256") and h.hexdigest() != info["sha256"]:
        os.remove(parcial)
        raise ValueError("o arquivo baixado não confere (SHA-256 diferente)")
    os.replace(parcial, destino)
    return destino


def _confere(caminho, info):
    if info.get("tamanho") and os.path.getsize(caminho) != info["tamanho"]:
        return False
    if info.get("sha256"):
        h = hashlib.sha256()
        with open(caminho, "rb") as f:
            for buf in iter(lambda: f.read(1024 * 1024), b""):
                h.update(buf)
        return h.hexdigest() == info["sha256"]
    return True


# ------------------------------------------------------------------ instalação
def script_windows(setup, app_dir, pid, reabrir):
    para_todos = app_dir.lower().startswith((os.environ.get("ProgramFiles", r"C:\Program Files").lower(),
                                             os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)").lower()))
    escopo = "/ALLUSERS" if para_todos else "/CURRENTUSER"
    elevar = " -Verb RunAs" if para_todos else ""
    exe = os.path.join(app_dir, "MegaLog.exe")
    q = lambda s: s.replace("'", "''")  # noqa: E731
    linhas = [
        f"Wait-Process -Id {pid} -ErrorAction SilentlyContinue",
        "Start-Sleep -Seconds 1",
        f"$p = Start-Process -FilePath '{q(setup)}' -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',"
        f"'{escopo}' -Wait -PassThru{elevar}",
    ]
    if reabrir:
        linhas.append(f"Start-Process -FilePath '{q(exe)}'")
    return "\n".join(linhas) + "\n"


def script_mac(dmg, app, pid, reabrir):
    q = lambda s: "'" + s.replace("'", "'\\''") + "'"  # noqa: E731
    return f"""#!/bin/bash
while kill -0 {pid} 2>/dev/null; do sleep 1; done
MNT=$(mktemp -d)
hdiutil attach -nobrowse -readonly -noautoopen -mountpoint "$MNT" {q(dmg)} >/dev/null || exit 1
NOVO="$MNT/Mega Log.app"
APP={q(app)}
if [ -d "$NOVO" ]; then
  TMP="$APP.novo"; VELHO="$APP.antigo"
  rm -rf "$TMP" "$VELHO"
  if ditto "$NOVO" "$TMP"; then
    # troca segura: o app antigo só é apagado depois que o novo está no lugar
    if mv "$APP" "$VELHO" && mv "$TMP" "$APP"; then
      rm -rf "$VELHO"
    else
      [ -d "$VELHO" ] && [ ! -d "$APP" ] && mv "$VELHO" "$APP"
      rm -rf "$TMP"
    fi
  fi
fi
hdiutil detach "$MNT" -quiet || hdiutil detach "$MNT" -force -quiet
xattr -dr com.apple.quarantine {q(app)} 2>/dev/null
{"open " + q(app) if reabrir else ""}
rm -f "$0"
"""


def instalar(instalador, reabrir=True):
    """Deixa o script de atualização rodando; o app deve fechar logo em seguida."""
    app = caminho_app()
    pid = os.getpid()
    if platform.system() == "Windows":
        caminho = os.path.join(tempfile.gettempdir(), "megalog_atualizar.ps1")
        with open(caminho, "w", encoding="utf-8-sig") as f:
            f.write(script_windows(instalador, app, pid, reabrir))
        flags = 0x00000008 | 0x00000200 | _SEM_JANELA  # DETACHED_PROCESS | NEW_PROCESS_GROUP | NO_WINDOW
        subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden",
                          "-File", caminho], creationflags=flags, close_fds=True)
    elif platform.system() == "Darwin":
        caminho = os.path.join(tempfile.gettempdir(), "megalog_atualizar.sh")
        with open(caminho, "w") as f:
            f.write(script_mac(instalador, app, pid, reabrir))
        os.chmod(caminho, 0o755)
        subprocess.Popen(["/bin/bash", caminho], start_new_session=True, close_fds=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    else:
        raise RuntimeError("Atualização automática só no Mac e no Windows.")
