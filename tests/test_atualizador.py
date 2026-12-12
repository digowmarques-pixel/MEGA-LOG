import hashlib
import io
import json

import pytest

from megalog.core import atualizador as at

ASSETS = [{"name": n, "browser_download_url": f"https://x/{n}", "size": 10, "digest": "sha256:" + "0" * 64}
          for n in ("MegaLog-macOS-arm64.dmg", "MegaLog-macOS-x86_64.dmg", "MegaLog-Setup-1.3.0.exe",
                    "MegaLog-Windows-x64-portable.zip")]


def test_compara_versoes():
    assert at.versao_tupla("v1.10.0") > at.versao_tupla("1.9.9") > at.versao_tupla("1.9")
    assert at.versao_tupla("1.2.1") == (1, 2, 1)


def test_escolhe_o_instalador_certo():
    assert at.escolher_arquivo(ASSETS, "Darwin", arm=True)["name"] == "MegaLog-macOS-arm64.dmg"
    assert at.escolher_arquivo(ASSETS, "Darwin", arm=False)["name"] == "MegaLog-macOS-x86_64.dmg"
    assert at.escolher_arquivo(ASSETS, "Windows")["name"] == "MegaLog-Setup-1.3.0.exe"
    assert at.escolher_arquivo(ASSETS, "Linux") is None


class _Resp(io.BytesIO):
    def __init__(self, dados, headers=None):
        super().__init__(dados)
        self.headers = headers or {}

    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()


def test_verificar(monkeypatch):
    rel = {"tag_name": "v1.3.0", "html_url": "https://pagina", "body": "novidades", "assets": ASSETS}
    monkeypatch.setattr(at, "_abrir", lambda url, timeout=30: _Resp(json.dumps(rel).encode()))
    monkeypatch.setattr(at.platform, "system", lambda: "Windows")
    info = at.verificar("1.2.1", repo="x/y")
    assert info["versao"] == "1.3.0" and info["nome"] == "MegaLog-Setup-1.3.0.exe" and info["sha256"] == "0" * 64
    assert at.verificar("1.3.0", repo="x/y") is None
    assert at.verificar("2.0.0", repo="x/y") is None


def test_baixar_confere_sha256(monkeypatch, tmp_path):
    monkeypatch.setenv("MEGALOG_DADOS", str(tmp_path))
    dados = b"instalador" * 1000
    bom = {"url": "u", "nome": "MegaLog-Setup-1.3.0.exe", "tamanho": len(dados), "sha256": hashlib.sha256(dados).hexdigest()}
    monkeypatch.setattr(at, "_abrir", lambda url, timeout=30: _Resp(dados, {"Content-Length": str(len(dados))}))
    vistos = []
    p = at.baixar(bom, lambda f, t: vistos.append(f))
    assert open(p, "rb").read() == dados and vistos[-1] == len(dados)
    assert at.baixar(bom) == p  # já baixado: reaproveita
    ruim = dict(bom, sha256="1" * 64, nome="MegaLog-Setup-1.3.1.exe")
    with pytest.raises(ValueError):
        at.baixar(ruim)
    incompleto = dict(bom, tamanho=len(dados) + 1, nome="MegaLog-Setup-1.3.2.exe")
    with pytest.raises(ValueError):
        at.baixar(incompleto)


def test_rodando_pelo_codigo_nao_se_atualiza():
    ok, motivo = at.pode_atualizar()
    assert not ok and motivo


def test_scripts_de_instalacao():
    mac = at.script_mac("/tmp/a b.dmg", "/Applications/Mega Log.app", 99, True)
    assert "hdiutil attach" in mac and 'mv "$APP" "$VELHO"' in mac and "open '/Applications/Mega Log.app'" in mac
    win = at.script_windows(r"C:\t\Setup.exe", r"C:\Program Files\Mega Log", 99, False, )
    assert "/VERYSILENT" in win and "/ALLUSERS" in win and "RunAs" in win and "MegaLog.exe" not in win
    win2 = at.script_windows(r"C:\t\Setup.exe", r"C:\Users\x\AppData\Local\Programs\Mega Log", 99, True)
    assert "/CURRENTUSER" in win2 and "RunAs" not in win2 and "MegaLog.exe" in win2
