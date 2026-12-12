import copy
import json
import os
import threading

import platform


def pasta_dados():
    """Pasta de dados do usuário (o app instalado é somente leitura)."""
    if os.environ.get("MEGALOG_DADOS"):
        p = os.environ["MEGALOG_DADOS"]
    elif platform.system() == "Darwin":
        p = os.path.expanduser("~/Library/Application Support/Mega Log")
    elif platform.system() == "Windows":
        p = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"), "Mega Log")
    else:
        p = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "mega-log")
    os.makedirs(p, exist_ok=True)
    return p


def _caminho():
    return os.path.join(pasta_dados(), "config.json")

PADRAO = {
    # Pasta do NAS montada no computador. Ex.: Mac "/Volumes/PRODUCAO"  Windows "Z:\\" ou "\\\\NAS\\PRODUCAO"
    "destino_nas": "",
    # Destinos extras opcionais (ex.: um HD de backup). Copiados ao mesmo tempo que o NAS.
    "destinos_extras": [],
    "cameras": ["CAM 01", "CAM 02", "DRONE"],
    # "midia": só os arquivos da pasta dos clipes, sem o caminho do cartão; "completo": cartão inteiro
    "modo_copia": "midia",
    # Pasta de cada cartão dentro de TRABALHO/CAMERA. Variáveis: {data} {n}
    "padrao_pasta_cartao": "{data}_CARTAO{n:02d}",
    "campos_obrigatorios": ["trabalho", "camera", "responsavel"],
    "algoritmo_hash": "auto",
    "usar_ffprobe": True,
    "caminho_ffprobe": "",
    "som_ao_concluir": True,
    # Atualização automática pelo GitHub Releases
    "atualizar_sozinho": True,
    "repositorio_atualizacao": "digowmarques-pixel/MEGA-LOG",
    # Saúde do cartão: decodifica trechos dos clipes e checa o sistema de arquivos depois da cópia
    "checar_saude": True,
    "checar_clipes": False,  # opcional: decodifica início, meio e fim de cada vídeo (mais lento)
    "checar_sistema_arquivos": True,
    "impedir_suspensao": True,
}

_trava = threading.Lock()


def carregar():
    with _trava:
        cfg = copy.deepcopy(PADRAO)
        if os.path.exists(_caminho()):
            try:
                with open(_caminho(), encoding="utf-8") as f:
                    cfg.update(json.load(f))
            except Exception:
                pass
        return cfg


def salvar(novo):
    with _trava:
        cfg = copy.deepcopy(PADRAO)
        if os.path.exists(_caminho()):
            try:
                with open(_caminho(), encoding="utf-8") as f:
                    cfg.update(json.load(f))
            except Exception:
                pass
        for k in PADRAO:
            if k in novo:
                cfg[k] = novo[k]
        cfg["destino_nas"] = normalizar(cfg.get("destino_nas"))
        cfg["destinos_extras"] = [normalizar(x) for x in cfg.get("destinos_extras") or []]
        tmp = _caminho() + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        os.replace(tmp, _caminho())
        return cfg


def normalizar(caminho):
    """No Windows, 'Z:/TESTE' vira 'Z:\\TESTE' (o seletor de pastas devolve barras invertidas misturadas)."""
    caminho = (caminho or "").strip()
    return os.path.normpath(caminho) if caminho and os.name == "nt" else caminho


def destinos(cfg):
    return [normalizar(d) for d in [cfg.get("destino_nas", "")] + list(cfg.get("destinos_extras") or []) if d]
