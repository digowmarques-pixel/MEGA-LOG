"""Gera o arquivo .mhl (Media Hash List, formato 1.1) — lido por Silverstack,
ShotPut, Hedge, DaVinci e pela maioria das finalizadoras."""
import getpass
import os
import platform
from xml.sax.saxutils import escape

from . import NOME_APP, VERSAO
from .util import utc_iso

TAG = {"md5": "md5", "sha1": "sha1", "xxhash64be": "xxhash64be"}


def escrever(caminho_mhl, arquivos, alg, inicio_ts, fim_ts):
    try:
        usuario = getpass.getuser()
    except Exception:
        usuario = ""
    linhas = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<hashlist version="1.1">',
        "  <creatorinfo>",
        f"    <username>{escape(usuario)}</username>",
        f"    <hostname>{escape(platform.node())}</hostname>",
        f"    <tool>{escape(NOME_APP)} {VERSAO}</tool>",
        f"    <startdate>{utc_iso(inicio_ts)}</startdate>",
        f"    <finishdate>{utc_iso(fim_ts)}</finishdate>",
        "  </creatorinfo>",
    ]
    tag = TAG[alg]
    for a in arquivos:
        if not a.get("hash"):
            continue
        linhas += [
            "  <hash>",
            f"    <file>{escape(a['rel'])}</file>",
            f"    <size>{a['tamanho']}</size>",
            f"    <lastmodificationdate>{utc_iso(a.get('mtime'))}</lastmodificationdate>",
            f"    <{tag}>{a['hash']}</{tag}>",
            f"    <hashdate>{utc_iso(a.get('hash_ts') or fim_ts)}</hashdate>",
            "  </hash>",
        ]
    linhas.append("</hashlist>")
    tmp = caminho_mhl + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(linhas) + "\n")
    os.replace(tmp, caminho_mhl)
