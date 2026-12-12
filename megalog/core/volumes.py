"""Lista os cartões/discos conectados no computador (sem os discos de rede e do sistema)."""
import getpass
import os
import platform
import re
import shutil
import string
import subprocess

from . import cameras

FS_REDE = ("smbfs", "afpfs", "nfs", "webdav", "cifs", "fuse.sshfs", "autofs")
# Unidades de nuvem/virtuais que aparecem como "disco" mas não são cartão
NOMES_NUVEM = [re.compile(x) for x in (
    r"\bGOOGLE ?DRIVE\b", r"\bONEDRIVE\b", r"\bDROPBOX\b", r"\bICLOUD\b", r"^BOX( DRIVE)?\b", r"\bPCLOUD\b",
    r"\bNEXTCLOUD\b", r"\bSYNOLOGY DRIVE\b", r"\bCREATIVE CLOUD\b", r"\bLUCIDLINK\b", r"\bFRAME\.IO\b",
    r"\bSUITE STUDIOS\b", r"^MEGA ?(DRIVE|SYNC)\b")]

# BusType do Windows (STORAGE_BUS_TYPE)
BUS_USB, BUS_SD, BUS_MMC, BUS_1394 = 7, 12, 13, 4
BUS_VIRTUAL = (14, 15, 16)  # Virtual, FileBackedVirtual, Storage Spaces


def eh_nuvem(nome):
    n = (nome or "").upper()
    return any(x.search(n) for x in NOMES_NUVEM)


def eh_fs_virtual(fs):
    f = (fs or "").lower()
    return any(x in f for x in FS_REDE) or "fuse" in f or "dfs" in f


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


def _barramento_windows(letra):
    """(bus_type, removivel) do disco físico por trás da letra; None se não for disco físico
    (Google Drive, unidades virtuais, mapeamentos)."""
    import ctypes
    from ctypes import wintypes

    class Consulta(ctypes.Structure):
        _fields_ = [("PropertyId", ctypes.c_int), ("QueryType", ctypes.c_int), ("Extra", ctypes.c_ubyte * 1)]

    class Descritor(ctypes.Structure):
        _fields_ = [("Version", wintypes.DWORD), ("Size", wintypes.DWORD), ("DeviceType", ctypes.c_ubyte),
                    ("DeviceTypeModifier", ctypes.c_ubyte), ("RemovableMedia", ctypes.c_ubyte),
                    ("CommandQueueing", ctypes.c_ubyte), ("VendorIdOffset", wintypes.DWORD),
                    ("ProductIdOffset", wintypes.DWORD), ("ProductRevisionOffset", wintypes.DWORD),
                    ("SerialNumberOffset", wintypes.DWORD), ("BusType", ctypes.c_int),
                    ("RawPropertiesLength", wintypes.DWORD)]

    k32 = ctypes.windll.kernel32
    k32.CreateFileW.restype = ctypes.c_void_p
    k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p]
    k32.DeviceIoControl.argtypes = [ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD,
                                    ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k32.CreateFileW(f"\\\\.\\{letra}:", 0, 3, None, 3, 0, None)  # acesso 0 = só consulta, sem admin
    if h is None or h == ctypes.c_void_p(-1).value:
        return None
    try:
        q = Consulta(0, 0)
        buf = ctypes.create_string_buffer(1024)
        lidos = wintypes.DWORD(0)
        ok = k32.DeviceIoControl(h, 0x2D1400, ctypes.byref(q), ctypes.sizeof(q), buf, 1024, ctypes.byref(lidos), None)
        if not ok or lidos.value < ctypes.sizeof(Descritor):
            return None
        d = Descritor.from_buffer_copy(buf.raw[:ctypes.sizeof(Descritor)])
        return d.BusType, bool(d.RemovableMedia)
    finally:
        k32.CloseHandle(h)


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
        if eh_nuvem(rotulo) or eh_nuvem(fs.value):
            continue  # Google Drive, OneDrive, Dropbox...
        try:
            bus = _barramento_windows(letra)
        except Exception:  # noqa: BLE001
            bus = ("?", tipo == 2)
        if bus is None:
            continue  # não é disco físico (unidade virtual/nuvem)
        bus_tipo, removivel = bus
        if bus_tipo in BUS_VIRTUAL:
            continue
        leitor = removivel or tipo == 2 or bus_tipo in (BUS_USB, BUS_SD, BUS_MMC, BUS_1394)
        # disco interno (SATA/NVMe) só entra se tiver estrutura de câmera na raiz (ex.: CFexpress em leitor Thunderbolt)
        res.append((raiz, f"{rotulo} ({letra}:)", leitor))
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
                if eh_fs_virtual(montagens.get(p, "")) or eh_nuvem(n) or "Time Machine" in n or n.startswith("com.apple"):
                    continue
                candidatos.append((p, n, True))
    elif so == "Windows":
        try:
            candidatos = _windows()
        except Exception:  # noqa: BLE001
            candidatos = [(f"{l}:\\", f"{l}:", False) for l in string.ascii_uppercase
                          if l != "C" and os.path.exists(f"{l}:\\")]
    else:
        try:
            usuario = getpass.getuser()
        except Exception:
            usuario = ""
        for base in (f"/media/{usuario}", f"/run/media/{usuario}", "/media", "/mnt"):
            if os.path.isdir(base):
                for n in sorted(os.listdir(base)):
                    p = os.path.join(base, n)
                    if os.path.isdir(p) and n != usuario and not eh_nuvem(n):
                        candidatos.append((p, n, True))
    saida, vistos = [], set()
    ex = [os.path.realpath(e) for e in excluir if e]
    for p, n, leitor in candidatos:
        rp = os.path.realpath(p)
        if rp in vistos:
            continue
        vistos.add(rp)
        if any(rp == e or e.startswith(rp.rstrip(os.sep) + os.sep) for e in ex):
            continue  # é o NAS / destino, não é cartão
        v = _info(p, n)
        if not leitor and v["camera"]["fabricante"] == "Desconhecida":
            continue  # disco interno sem estrutura de câmera: não é cartão
        saida.append(v)
    saida.sort(key=lambda v: v["camera"]["fabricante"] in ("Desconhecida",))
    return saida
