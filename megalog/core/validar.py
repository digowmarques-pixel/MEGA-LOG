"""Validação dos campos do log e do padrão de nomes."""
import difflib
import re

from .util import chave_nome, sem_acento

PROIBIDOS = set('\\/:*?"<>|')
NOMES_CAMPOS = {
    "trabalho": "Nome do trabalho",
    "camera": "Câmera",
    "diaria": "Diária",
    "responsavel": "Responsável",
    "cartao": "Etiqueta do cartão",
    "observacoes": "Observações",
}


def normalizar_trabalho(nome):
    return re.sub(r"\s+", " ", (nome or "").strip()).upper()


def normalizar_diaria(d):
    d = (d or "").strip().upper()
    m = re.fullmatch(r"D?\s*0*(\d{1,3})", d)
    if m:
        return f"D{int(m.group(1)):02d}"
    return d


def validar(dados, cfg, trabalhos_existentes):
    """Retorna (dados_normalizados, mensagens). Mensagem: {nivel: erro|aviso|info, texto}."""
    d = {k: (dados.get(k) or "").strip() for k in NOMES_CAMPOS}
    msgs = []

    for campo in cfg.get("campos_obrigatorios", []):
        if campo in ("diaria", "cartao"):  # campos que não existem mais na tela
            continue
        if not d.get(campo):
            msgs.append({"nivel": "erro", "texto": f"Preencha o campo obrigatório: {NOMES_CAMPOS.get(campo, campo)}."})

    # Trabalho
    t = normalizar_trabalho(d["trabalho"])
    if t:
        ruins = sorted({c for c in t if c in PROIBIDOS})
        if ruins:
            msgs.append({"nivel": "erro", "texto": f"O nome do trabalho tem caracteres proibidos em pastas: {' '.join(ruins)}"})
        if t.endswith(".") or t.startswith("."):
            msgs.append({"nivel": "erro", "texto": "O nome do trabalho não pode começar nem terminar com ponto."})
        if t.startswith("_"):
            msgs.append({"nivel": "erro", "texto": "O nome do trabalho não pode começar com _ (reservado para pastas do sistema)."})
        if sem_acento(t) != t:
            msgs.append({"so_pre": True, "nivel": "aviso", "texto": f"O nome '{t}' tem acento/cedilha. Funciona, mas alguns programas e NAS têm problema com isso. Sugestão: '{sem_acento(t)}'."})
        if len(t) > 60:
            msgs.append({"so_pre": True, "nivel": "aviso", "texto": "Nome do trabalho muito longo (mais de 60 caracteres)."})

        existentes = list(trabalhos_existentes or [])
        if t not in existentes:
            igual = [e for e in existentes if chave_nome(e) == chave_nome(t)]
            if igual:
                msgs.append({"so_pre": True, "nivel": "aviso", "texto": f"Já existe a pasta '{igual[0]}' no NAS. Vou usar ela em vez de criar '{t}'."})
                t = igual[0]
            else:
                parecidos = difflib.get_close_matches(chave_nome(t), [chave_nome(e) for e in existentes], n=1, cutoff=0.8)
                if parecidos:
                    orig = next(e for e in existentes if chave_nome(e) == parecidos[0])
                    msgs.append({"nivel": "aviso", "texto": f"'{t}' é parecido com o trabalho já existente '{orig}'. É o mesmo? Se for, corrija o nome para não criar pasta duplicada."})
                else:
                    msgs.append({"so_pre": True, "nivel": "info", "texto": f"Trabalho novo: a pasta '{t}' será criada no NAS."})
    d["trabalho"] = t

    # Câmera
    cams = cfg.get("cameras", [])
    if d["camera"] and d["camera"] not in cams:
        msgs.append({"nivel": "erro", "texto": f"Câmera '{d['camera']}' não está na lista do padrão ({', '.join(cams)})."})

    # Diária
    if d["diaria"]:
        d["diaria"] = normalizar_diaria(d["diaria"])
        if not re.fullmatch(r"D\d{2,3}", d["diaria"]):
            msgs.append({"nivel": "aviso", "texto": f"Diária '{d['diaria']}' fora do padrão (use D01, D02...)."})

    d["responsavel"] = re.sub(r"\s+", " ", d["responsavel"]).strip()
    return d, msgs
