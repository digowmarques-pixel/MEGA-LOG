"""Funções de apoio: hash, leitura sem cache, datas, nomes."""
import datetime
import hashlib
import os
import platform
import re
import unicodedata

from . import leitura_direta

CHUNK = 8 * 1024 * 1024  # 8 MB


def algoritmo_disponivel(preferido="auto"):
    """Usa xxHash64 se a biblioteca estiver instalada (mais rápido); se não, MD5."""
    if preferido in ("auto", "xxhash64be"):
        try:
            import xxhash  # noqa: F401
            return "xxhash64be"
        except ImportError:
            pass
    if preferido == "sha1":
        return "sha1"
    return "md5"


def novo_hash(alg):
    if alg == "xxhash64be":
        import xxhash
        return xxhash.xxh64()
    if alg == "sha1":
        return hashlib.sha1()
    return hashlib.md5()


def sem_cache(fd):
    """Pede ao sistema para não usar o cache de memória, para que a verificação
    leia de verdade o que foi gravado no disco/NAS."""
    try:
        import fcntl
        f_nocache = getattr(fcntl, "F_NOCACHE", 48 if platform.system() == "Darwin" else None)
        if f_nocache is not None and platform.system() == "Darwin":
            fcntl.fcntl(fd, f_nocache, 1)
    except Exception:
        pass
    if hasattr(os, "posix_fadvise"):
        try:
            os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        except Exception:
            pass


def _hash_direto(caminho, alg, ao_ler, cancelado):
    """Windows: hash lendo direto do disco/NAS, sem o cache de memória."""
    h, lidos = novo_hash(alg), 0
    for buf in leitura_direta.blocos(caminho, CHUNK):
        if cancelado and cancelado():
            raise Cancelado()
        h.update(buf)
        lidos += len(buf)
        if ao_ler:
            ao_ler(len(buf))
    if lidos != os.path.getsize(caminho):
        raise OSError(f"leitura incompleta ({lidos} bytes)")
    return h.hexdigest()


def hash_arquivo(caminho, alg, ao_ler=None, cancelado=None, com_cache=None):
    """com_cache: chamado se o Windows não aceitar ler esse arquivo sem o cache de memória."""
    if platform.system() == "Windows":
        try:
            return _hash_direto(caminho, alg, ao_ler, cancelado)
        except leitura_direta.SemLeituraDireta:
            if com_cache:
                com_cache()
    h = novo_hash(alg)
    with open(caminho, "rb", buffering=0) as f:
        sem_cache(f.fileno())
        while True:
            if cancelado and cancelado():
                raise Cancelado()
            buf = f.read(CHUNK)
            if not buf:
                break
            h.update(buf)
            if ao_ler:
                ao_ler(len(buf))
    return h.hexdigest()


class Cancelado(Exception):
    pass


def agora_iso():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def utc_iso(ts=None):
    d = datetime.datetime.fromtimestamp(ts, datetime.timezone.utc) if ts else datetime.datetime.now(datetime.timezone.utc)
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def chave_nome(s):
    """Forma 'comparável' de um nome: sem acento, maiúsculo, sem espaços/_/-."""
    return re.sub(r"[\s_\-]+", "", sem_acento(s).upper())


def bytes_legivel(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.0f} {u}" if u in ("B", "KB") else f"{n:.2f} {u}"
        n /= 1024


def duracao_legivel(seg):
    seg = int(round(seg or 0))
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h:d}:{m:02d}:{s:02d}"
