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
# Índices e bancos de dados que a câmera cria sozinha (Sony, Canon, Nikon, Panasonic, AVCHD)
EXT_SISTEMA = EXT_AUX | {".BNP", ".INP", ".INT", ".DAT", ".IDX", ".IND", ".CTG", ".MRK", ".DSC", ".TDT", ".TID",
                         ".PMPD", ".DB", ".SMI", ".PPN", ".CLPI", ".MPLS", ".BDMV"}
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
RE_PANA_ARQ = re.compile(r"^DCIM/[^/]+/P\d{7}\.[A-Z0-9]+$")


def _raso(u, niveis=1):
    """Arquivo na raiz do cartão ou até `niveis` pastas abaixo dela."""
    return u.count("/") <= niveis


def detectar(rels):
    """Reconhece a câmera SÓ pela estrutura que ela grava na RAIZ do cartão.

    Uma pasta de backup qualquer (ex.: 'Fotos antigas/DCIM/100_PANA') não conta: na dúvida o
    resultado é "Desconhecida" — nunca um nome de câmera chutado.
    rels: caminhos relativos à raiz, com '/'. Retorna {fabricante, detalhe, prova}.
    """
    up = [r.upper().lstrip("/") for r in rels]

    def achou(fab, detalhe, prova):
        return {"fabricante": fab, "detalhe": detalhe, "prova": prova}

    for u in up:
        if u.startswith("PRIVATE/M4ROOT/"):
            return achou("Sony", "XAVC (PRIVATE/M4ROOT)", "PRIVATE/M4ROOT")
    for u in up:
        if u.startswith("XDROOT/") or u.startswith("PRIVATE/XDROOT/"):
            return achou("Sony", "XDCAM / XAVC (XDROOT)", "XDROOT")
    for u in up:
        if _raso(u) and u.endswith(".BRAW"):
            return achou("Blackmagic", "Blackmagic RAW", os.path.basename(u))
    for u in up:
        if _raso(u) and RE_BMD.match(os.path.basename(u)):
            return achou("Blackmagic", "ProRes / H.265 Blackmagic", os.path.basename(u))
    for u in up:
        if RE_DJI_DIR.match(u):
            return achou("DJI", "Drone / DJI", "/".join(u.split("/")[:2]))
    for u in up:
        if RE_PANA_DIR.match(u) or RE_PANA_ARQ.match(u):
            return achou("Panasonic", "Lumix (DCIM/xxx_PANA)", "/".join(u.split("/")[:2]))
    for u in up:
        if u.startswith("PRIVATE/AVCHD/"):
            return achou("AVCHD", "AVCHD (Panasonic/Sony antiga)", "PRIVATE/AVCHD")
    for u in up:
        if u.startswith("DCIM/"):
            return achou("Genérica", "Cartão com pasta DCIM", "DCIM")
    return {"fabricante": "Desconhecida", "detalhe": "Estrutura de câmera não encontrada na raiz", "prova": ""}


def deteccao_rapida(raiz, limite=300):
    """Olha só a raiz e as pastas de câmera (DCIM, PRIVATE, XDROOT) — rápido e sem varrer o disco inteiro."""
    rels = []
    try:
        with os.scandir(raiz) as it:
            topo = list(it)[:limite]
    except OSError:
        return detectar([])
    for e in topo:
        nome = e.name
        if nome.startswith(".") or nome in ("System Volume Information", "$RECYCLE.BIN"):
            continue
        try:
            eh_dir = e.is_dir()
        except OSError:
            continue
        if not eh_dir:
            rels.append(nome)
            continue
        rels.append(nome + "/")
        if nome.upper() in ("DCIM", "PRIVATE", "XDROOT"):
            try:
                with os.scandir(e.path) as it2:
                    for e2 in list(it2)[:50]:
                        rels.append(f"{nome}/{e2.name}/" if e2.is_dir() else f"{nome}/{e2.name}")
                        if e2.is_dir() and nome.upper() == "DCIM":
                            with os.scandir(e2.path) as it3:
                                for e3 in list(it3)[:5]:
                                    rels.append(f"{nome}/{e2.name}/{e3.name}")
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
    # arquivo que não parece ser da câmera e ficou para trás: quem formata precisa saber
    fora = [a["origem"] for a in arquivos if pasta(a) not in pastas and a["tipo"] != "miniatura"
            and ext(a["origem"]) not in EXT_SISTEMA]
    return sel, {"pastas": pastas, "ignorados": len(arquivos) - len(sel) - len(fora), "fora": fora, "renomeados": renomeados,
                 "tipos": sorted(tipos.items(), key=lambda x: -x[1])}
