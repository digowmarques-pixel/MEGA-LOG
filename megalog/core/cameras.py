"""Reconhece a câmera pelo jeito que o cartão é organizado e confere se a
estrutura está completa."""
import os
import re

# Todas as extensões de foto, vídeo e áudio que procuramos em todas as pastas do cartão
EXT_VIDEO = {
    ".MP4", ".MOV", ".MXF", ".BRAW", ".R3D", ".CRM", ".ARI", ".ARX", ".MTS", ".M2TS", ".M2T", ".TS", ".AVI",
    ".MKV", ".WEBM", ".M4V", ".3GP", ".3G2", ".MPG", ".MPEG", ".MPE", ".M2V", ".VOB", ".WMV", ".ASF", ".FLV",
    ".F4V", ".DV", ".DIF", ".HEVC", ".H264", ".H265", ".264", ".265", ".INSV", ".360", ".NEV", ".CINE", ".OGV",
    ".RMF", ".VRW", ".XAVC", ".MJPG", ".MJPEG", ".Y4M", ".AVCHD", ".MOD", ".TOD", ".DAV",
}
EXT_PROXY = {".LRF", ".LRV"}  # proxies de baixa resolução (DJI, GoPro, Insta360)
EXT_FOTO = {
    ".JPG", ".JPEG", ".JPE", ".HEIC", ".HEIF", ".HIF", ".PNG", ".TIF", ".TIFF", ".BMP", ".GIF", ".WEBP", ".AVIF",
    ".JXL", ".DNG", ".RW2", ".RWL", ".ARW", ".SR2", ".SRF", ".CR2", ".CR3", ".CRW", ".NEF", ".NRW", ".ORF", ".RAF",
    ".PEF", ".SRW", ".3FR", ".FFF", ".IIQ", ".ERF", ".MOS", ".MRW", ".X3F", ".GPR", ".INSP", ".DCR", ".KDC",
    ".K25", ".MEF", ".RAW", ".RWZ", ".EXR", ".PSD", ".JPS", ".MPO",
}
EXT_AUDIO = {".WAV", ".BWF", ".MP3", ".AAC", ".M4A", ".AIF", ".AIFF", ".FLAC", ".OGG", ".OPUS", ".WMA", ".AC3",
             ".CAF", ".AMR"}
EXT_MIDIA = EXT_VIDEO | EXT_PROXY | EXT_FOTO | EXT_AUDIO
# Arquivos de apoio que não são clipe (metadados, legendas de GPS, índices)
EXT_AUX = {".SRT", ".XML", ".THM", ".SIDECAR", ".BIN", ".CPI", ".BDM", ".MPL", ".INF", ".XMP", ".RMD", ".LOG"}
# Pastas de miniaturas geradas pela câmera (não são material gravado)
PASTAS_MINIATURA = {"THMBNL", "THUMBNAIL", "THUMBNAILS", ".THUMBNAILS", "AVCHDTN", "CANONMSC", "THM", "THUMB"}


def ext(rel):
    return os.path.splitext(rel)[1].upper()


def eh_miniatura(rel):
    partes = rel.upper().split("/")[:-1]
    return any(p in PASTAS_MINIATURA for p in partes) or ext(rel) == ".THM"


def tipo_arquivo(rel):
    e = ext(rel)
    up = "/" + rel.upper()
    if eh_miniatura(rel):
        return "miniatura"
    if e in EXT_PROXY or (e in EXT_VIDEO and ("/SUB/" in up or "/PROXY" in up)):
        return "proxy"
    if e in EXT_VIDEO:
        return "video"
    if e in EXT_FOTO:
        return "foto"
    if e in EXT_AUDIO:
        return "audio"
    return "outro"


RE_BMD = re.compile(r"^[A-Z]\d{3}_\d{8}_C\d{3}\.(MOV|BRAW|MXF)$")
RE_DJI_DIR = re.compile(r"^DCIM/(\d{3}MEDIA|DJI_\d+)/")
RE_PANA_DIR = re.compile(r"^DCIM/\d{3}_PANA/")


def detectar(rels):
    """rels: lista de caminhos relativos com '/'. Retorna dict com fabricante e detalhe."""
    up = [r.upper() for r in rels]
    nomes = [os.path.basename(u) for u in up]

    if any(u.startswith("PRIVATE/M4ROOT/") for u in up):
        return {"fabricante": "Sony", "detalhe": "XAVC (PRIVATE/M4ROOT)"}
    if any(u.startswith("XDROOT/") or u.startswith("PRIVATE/XDROOT/") for u in up):
        return {"fabricante": "Sony", "detalhe": "XDCAM / XAVC (XDROOT)"}
    if any(n.endswith(".BRAW") for n in nomes):
        return {"fabricante": "Blackmagic", "detalhe": "Blackmagic RAW"}
    if any(RE_BMD.match(n) for n in nomes):
        return {"fabricante": "Blackmagic", "detalhe": "ProRes / H.265 Blackmagic"}
    if any(RE_DJI_DIR.match(u) for u in up) or any(n.startswith("DJI_") for n in nomes):
        return {"fabricante": "DJI", "detalhe": "Drone / DJI"}
    if any(RE_PANA_DIR.match(u) for u in up) or any(re.match(r"^P\d{7}\.", n) for n in nomes):
        return {"fabricante": "Panasonic", "detalhe": "Lumix (DCIM/xxx_PANA)"}
    if any(u.startswith("PRIVATE/AVCHD/") for u in up):
        return {"fabricante": "AVCHD", "detalhe": "AVCHD (Panasonic/Sony antiga)"}
    if any(u.startswith("DCIM/") for u in up):
        return {"fabricante": "Genérica", "detalhe": "Cartão com pasta DCIM"}
    return {"fabricante": "Desconhecida", "detalhe": "Estrutura não reconhecida"}


def deteccao_rapida(raiz, limite=400):
    """Olha só os primeiros níveis do cartão (rápido) para mostrar na lista de volumes."""
    rels = []
    try:
        for dirpath, dirnames, filenames in os.walk(raiz):
            prof = os.path.relpath(dirpath, raiz).count(os.sep)
            if prof >= 3:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("System Volume Information", "$RECYCLE.BIN")]
            for f in filenames:
                rels.append(os.path.relpath(os.path.join(dirpath, f), raiz).replace(os.sep, "/"))
            for d in dirnames:
                rels.append(os.path.relpath(os.path.join(dirpath, d), raiz).replace(os.sep, "/") + "/")
            if len(rels) > limite:
                break
    except OSError:
        pass
    return detectar(rels)


def conferir_estrutura(fabricante, arquivos):
    """Regras específicas de cada câmera. arquivos: lista de dicts com 'rel' e 'tamanho'.
    Retorna lista de mensagens {nivel, texto}."""
    msgs = []
    rels = [a["rel"] for a in arquivos]
    up = {r.upper() for r in rels}

    if fabricante == "Sony":
        clips = [r for r in rels if r.upper().startswith("PRIVATE/M4ROOT/CLIP/") and ext(r) == ".MP4"]
        sem_xml = []
        for c in clips:
            base = os.path.splitext(c)[0].upper()
            if not any(x.startswith(base) and x.endswith(".XML") for x in up):
                sem_xml.append(os.path.basename(c))
        if sem_xml:
            msgs.append({"nivel": "aviso", "texto": f"Sony: {len(sem_xml)} clipe(s) sem o XML de metadados ao lado (ex.: {', '.join(sem_xml[:3])}). Timecode/metadados podem se perder."})
        if clips and "PRIVATE/M4ROOT/MEDIAPRO.XML" not in up:
            msgs.append({"nivel": "aviso", "texto": "Sony: arquivo MEDIAPRO.XML não encontrado (índice do cartão)."})
    elif fabricante == "Blackmagic":
        braws = [r for r in rels if ext(r) == ".BRAW"]
        if braws:
            msgs.append({"nivel": "info", "texto": "Blackmagic RAW: os metadados técnicos (duração/codec) não são lidos pelo ffprobe; a integridade é garantida pelo checksum."})
    elif fabricante == "DJI":
        videos = [r for r in rels if ext(r) in (".MP4", ".MOV")]
        lrf = [r for r in rels if ext(r) == ".LRF"]
        if videos and not lrf:
            msgs.append({"nivel": "info", "texto": "DJI: nenhum proxy .LRF encontrado (normal se estiver desligado no drone)."})
    elif fabricante == "Desconhecida":
        msgs.append({"nivel": "aviso", "texto": "Não reconheci a câmera pela estrutura do cartão. Confira se escolheu a pasta certa (a raiz do cartão)."})
    return msgs


def conferir_camera_escolhida(camera, fabricante):
    msgs = []
    cam = (camera or "").upper()
    if fabricante == "DJI" and "DRONE" not in cam:
        msgs.append({"nivel": "aviso", "texto": f"O cartão parece ser de DRONE (DJI), mas a câmera escolhida foi '{camera}'."})
    if "DRONE" in cam and fabricante in ("Sony", "Blackmagic", "Panasonic"):
        msgs.append({"nivel": "aviso", "texto": f"A câmera escolhida foi DRONE, mas o cartão parece ser {fabricante}."})
    return msgs


def selecionar(arquivos, modo="midia"):
    """Escolhe o que vai para o NAS.

    modo "midia":    procura fotos, vídeos, proxies e áudio de qualquer extensão em TODAS as pastas do cartão
                     e copia direto na pasta do cartão, sem o caminho (junto vão os arquivos de apoio que
                     estão na mesma pasta: XML da Sony, SRT do drone, sidecar da Blackmagic…).
                     Só as miniaturas geradas pela câmera (THMBNL etc.) ficam de fora.
    modo "completo": o cartão inteiro com a estrutura original.

    Cada arquivo ganha "origem" (caminho no cartão) e "rel" (caminho no NAS).
    Retorna (selecionados, info) — info: pastas usadas, quantos ficaram de fora, nomes renomeados.
    """
    for a in arquivos:
        a.setdefault("origem", a["rel"])
    if modo == "completo":
        for a in arquivos:
            a["rel"] = a["origem"]
        return arquivos, {"pastas": [], "ignorados": 0, "renomeados": []}

    def pasta(a):
        return os.path.dirname(a["origem"])

    pastas = sorted({pasta(a) for a in arquivos if a["tipo"] in ("video", "foto", "audio", "proxy")})
    if not pastas:  # nada reconhecido como mídia: copia tudo para não perder nada
        return selecionar(arquivos, "completo")[0], {"pastas": [], "ignorados": 0, "renomeados": [], "sem_midia": True}
    sel = [a for a in arquivos if pasta(a) in pastas and a["tipo"] != "miniatura"]
    # nomes repetidos em pastas diferentes (ex.: 100_PANA e 101_PANA) ganham o nome da pasta na frente
    contagem = {}
    for a in sel:
        n = os.path.basename(a["origem"]).upper()
        contagem[n] = contagem.get(n, 0) + 1
    renomeados = []
    for a in sel:
        nome = os.path.basename(a["origem"])
        if contagem[nome.upper()] > 1:
            pai = os.path.basename(pasta(a)) or "RAIZ"
            a["rel"] = f"{pai}_{nome}"
            renomeados.append(f"{a['origem']} → {a['rel']}")
        else:
            a["rel"] = nome
    tipos = {}
    for a in sel:
        if a["tipo"] in ("video", "foto", "audio", "proxy"):
            tipos[ext(a["rel"]).lstrip(".")] = tipos.get(ext(a["rel"]).lstrip("."), 0) + 1
    return sel, {"pastas": pastas, "ignorados": len(arquivos) - len(sel), "renomeados": renomeados,
                 "tipos": sorted(tipos.items(), key=lambda x: -x[1])}
