"""Lista os cartões/discos conectados no computador (sem os discos de rede e do sistema)."""
import getpass
import os
import platform
import shutil
import string
import subprocess

from . import cameras

FS_REDE = ("smbfs", "afpfs", "nfs", "webdav", "cifs", "fuse.sshfs", "autofs")


def _info(caminho, nome):
    try:
        u = shutil.disk_usage(caminho)
        total, livre = u.total, u.free
    except OSError:
        total = livre = 0
    return {"nome": nome, "caminho": caminho, "total": total, "usado": total - livre,
            "camera": cameras.deteccao_rapida(caminho)}


def _montagens_mac():
    """{ponto_de_montagem: tipo_fs} a partir do comando `mount`."""
    out = {}
    try:
        r = subprocess.run(["mount"], capture_output=True, text=True, timeout=5)
        for linha in r.stdout.splitlines():
            # /dev/disk4s1 on /Volumes/UNTITLED (msdos, local, nodev, ...)
            if " on " in linha and " (" in linha:
                pt = linha.split(" on ", 1)[1].rsplit(" (", 1)
                out[pt[0]] = pt[1].split(",")[0].strip()
    except Exception:
        pass
    return out


def _windows():
    import ctypes
    k32 = ctypes.windll.kernel32
    sistema = (os.environ.get("SystemDrive") or "C:").upper()[0]
    res = []
    mascara = k32.GetLogicalDrives()
    for i, letra in enumerate(string.ascii_uppercase):
        if not mascara & (1 << i) or letra == sistema:
            continue
        raiz = f"{letra}:\\"
        tipo = k32.GetDriveTypeW(raiz)
        if tipo not in (2, 3):  # 2 removível, 3 fixo (leitores USB às vezes aparecem como fixo)
            continue
        nome = ctypes.create_unicode_buffer(261)
        fs = ctypes.create_unicode_buffer(261)
        if not k32.GetVolumeInformationW(raiz, nome, 261, None, None, None, fs, 261):
            continue  # leitor sem cartão
        rotulo = nome.value or ("Cartão" if tipo == 2 else "Disco")
        res.append((raiz, f"{rotulo} ({letra}:)"))
    return res


def listar(excluir=()):
    so = platform.system()
    candidatos = []
    if so == "Darwin":
        montagens = _montagens_mac()
        base = "/Volumes"
        if os.path.isdir(base):
            for n in sorted(os.listdir(base)):
                p = os.path.join(base, n)
                if not os.path.isdir(p) or os.path.realpath(p) == "/" or n.startswith("."):
                    continue
                if montagens.get(p, "") in FS_REDE or "Time Machine" in n or n.startswith("com.apple"):
                    continue
                candidatos.append((p, n))
    elif so == "Windows":
        try:
            candidatos = _windows()
        except Exception:
            candidatos = [(f"{l}:\\", f"{l}:") for l in string.ascii_uppercase if l != "C" and os.path.exists(f"{l}:\\")]
    else:
        try:
            usuario = getpass.getuser()
        except Exception:
            usuario = ""
        for base in (f"/media/{usuario}", f"/run/media/{usuario}", "/media", "/mnt"):
            if os.path.isdir(base):
                for n in sorted(os.listdir(base)):
                    p = os.path.join(base, n)
                    if os.path.isdir(p) and n != usuario:
                        candidatos.append((p, n))
    saida, vistos = [], set()
    ex = [os.path.realpath(e) for e in excluir if e]
    for p, n in candidatos:
        rp = os.path.realpath(p)
        if rp in vistos:
            continue
        vistos.add(rp)
        if any(rp == e or e.startswith(rp.rstrip(os.sep) + os.sep) for e in ex):
            continue  # é o NAS / destino, não é cartão
        saida.append(_info(p, n))
    saida.sort(key=lambda v: v["camera"]["fabricante"] in ("Desconhecida",))
    return saida
