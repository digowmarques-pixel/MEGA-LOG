"""Painel: junta os relatórios de todos os cartões no NAS e calcula totais e alertas."""
import os
import time

from . import ingest, saude

_cache = {"t": 0, "raiz": None, "dados": None}


def montar(cfg, forcar=False):
    raiz = cfg.get("destino_nas")
    if not raiz or not os.path.isdir(raiz):
        return {"erro": "NAS não configurado ou desconectado.", "trabalhos": [], "cartoes": [], "alertas": []}
    if not forcar and _cache["raiz"] == raiz and time.time() - _cache["t"] < 10:
        return _cache["dados"]

    regs = ingest.ler_registros(raiz)
    cams_validas = set(cfg.get("cameras", []))
    cartoes, alertas, trabalhos = [], [], {}

    for r in regs:
        t = r.get("totais", {})
        cartoes.append({k: r.get(k) for k in ("id", "status", "trabalho", "camera", "pasta_cartao",
                                              "responsavel", "inicio", "fim", "maquina", "algoritmo")}
                       | {"fabricante": (r.get("camera_detectada") or {}).get("fabricante"),
                          "saude": (r.get("saude") or {}).get("nivel"),
                          "saude_motivos": [x["texto"] for x in saude.problemas(r.get("saude"))][:3],
                          "arquivos": t.get("arquivos", 0), "clipes": t.get("clipes", 0), "bytes": t.get("bytes", 0),
                          "duracao": t.get("duracao_midia_seg", 0), "com_erro": t.get("com_erro", 0),
                          "erros": [m["texto"] for m in r.get("mensagens", []) if m["nivel"] == "erro"][:3],
                          "avisos": [m["texto"] for m in r.get("mensagens", []) if m["nivel"] == "aviso"][:3]})
        tr = trabalhos.setdefault(r.get("trabalho"), {"trabalho": r.get("trabalho"), "cartoes": 0, "bytes": 0, "duracao": 0,
                                                     "clipes": 0, "status": {"ok": 0, "aviso": 0, "erro": 0, "em_andamento": 0, "cancelado": 0},
                                                     "por_camera": {}, "por_data": {}, "ultimo": ""})
        tr["cartoes"] += 1
        tr["bytes"] += t.get("bytes", 0)
        tr["duracao"] += t.get("duracao_midia_seg", 0)
        tr["clipes"] += t.get("clipes", 0)
        tr["status"][r.get("status")] = tr["status"].get(r.get("status"), 0) + 1
        dia = (r.get("inicio") or "")[:10]
        dia = f"{dia[8:10]}/{dia[5:7]}/{dia[:4]}" if len(dia) == 10 else "?"
        for chave, valor in (("por_camera", r.get("camera") or "?"), ("por_data", dia)):
            g = tr[chave].setdefault(valor, {"cartoes": 0, "bytes": 0, "duracao": 0})
            g["cartoes"] += 1
            g["bytes"] += t.get("bytes", 0)
            g["duracao"] += t.get("duracao_midia_seg", 0)
        tr["ultimo"] = max(tr["ultimo"], r.get("inicio") or "")

        rotulo = f"{r.get('trabalho')} / {r.get('camera')} / {r.get('pasta_cartao')}"
        refeita = next((x for x in regs if x is not r and x.get("impressao_digital") == r.get("impressao_digital")
                        and x.get("status") in ("ok", "aviso")
                        and (x.get("inicio") or "", x.get("inicio_ts") or 0) > (r.get("inicio") or "", r.get("inicio_ts") or 0)),
                       None)
        s = r.get("saude") or {}
        prob = saude.problemas(s)
        if s.get("nivel") == "substituir" and prob:
            alertas.append({"nivel": "erro", "texto": f"{rotulo}: SUBSTITUA O CARTÃO — {prob[0]['texto']}"})
        elif s.get("nivel") == "atencao" and prob:
            alertas.append({"nivel": "aviso", "texto": f"{rotulo}: cartão pede atenção — {prob[0]['texto']}"})
        if r.get("status") in ("erro", "cancelado", "em_andamento") and refeita:
            alertas.append({"nivel": "aviso", "texto": f"{rotulo}: descarga incompleta, já refeita com sucesso em "
                            f"{refeita.get('camera')} / {refeita.get('pasta_cartao')} — a pasta {r.get('pasta_cartao')} pode ser apagada."})
        elif r.get("status") in ("erro", "cancelado"):
            alertas.append({"nivel": "erro", "texto": f"{rotulo}: descarga com erro — não formatar o cartão e refazer."})
        elif r.get("status") == "em_andamento":
            alertas.append({"nivel": "erro", "texto": f"{rotulo}: descarga não terminou (em andamento ou interrompida)."})
        for campo in cfg.get("campos_obrigatorios", []):
            if not r.get(campo):
                alertas.append({"nivel": "aviso", "texto": f"{rotulo}: campo '{campo}' vazio no log."})

    # descargas repetidas do mesmo cartão
    por_fp = {}
    for r in regs:
        if r.get("impressao_digital") and r.get("status") in ("ok", "aviso"):
            por_fp.setdefault(r["impressao_digital"], []).append(r)
    for lista in por_fp.values():
        if len(lista) > 1:
            locais = ", ".join(f"{x.get('trabalho')}/{x.get('camera')}/{x.get('pasta_cartao')}" for x in lista)
            alertas.append({"nivel": "aviso", "texto": f"Mesmo cartão descarregado {len(lista)} vezes: {locais}"})

    # auditoria de pastas fora do padrão
    for t in ingest.listar_trabalhos(raiz):
        try:
            itens = os.listdir(os.path.join(raiz, t))
        except OSError:
            continue
        for item in itens:
            p = os.path.join(raiz, t, item)
            if item.startswith(".") or item == ingest.PASTA_LOG:
                continue
            if os.path.isdir(p) and item not in cams_validas:
                alertas.append({"nivel": "aviso", "texto": f"Pasta fora do padrão: {t}/{item} (esperado: {', '.join(sorted(cams_validas))})"})
            elif os.path.isfile(p):
                alertas.append({"nivel": "aviso", "texto": f"Arquivo solto na pasta do trabalho: {t}/{item}"})
        if t not in trabalhos:
            trabalhos[t] = {"trabalho": t, "cartoes": 0, "bytes": 0, "duracao": 0, "clipes": 0,
                            "status": {"ok": 0, "aviso": 0, "erro": 0, "em_andamento": 0, "cancelado": 0},
                            "por_camera": {}, "por_data": {}, "ultimo": "", "sem_log": True}

    cartoes.sort(key=lambda c: c.get("inicio") or "", reverse=True)
    dados = {"raiz": raiz, "atualizado": time.strftime("%H:%M:%S"),
             "trabalhos": sorted(trabalhos.values(), key=lambda x: x["ultimo"], reverse=True),
             "cartoes": cartoes, "alertas": alertas}
    _cache.update(t=time.time(), raiz=raiz, dados=dados)
    return dados


def buscar(cfg, termo, limite=200):
    """Procura um clipe pelo nome em todos os relatórios: 'onde está o C0042?'"""
    termo = (termo or "").strip().upper()
    if len(termo) < 2:
        return []
    achados = []
    for r in ingest.ler_registros(cfg.get("destino_nas")):
        for a in r.get("arquivos", []):
            if termo in a["rel"].upper():
                achados.append({"arquivo": a["rel"], "trabalho": r.get("trabalho"), "camera": r.get("camera"),
                                "pasta_cartao": r.get("pasta_cartao"), "data": (r.get("inicio") or "")[:10], "id": r.get("id"),
                                "caminho": os.path.join((r.get("destinos") or [{}])[0].get("caminho", ""), *a["rel"].split("/"))})
                if len(achados) >= limite:
                    return achados
    return achados


def registro_por_id(cfg, id_):
    import json
    from . import config
    local = os.path.join(config.pasta_dados(), "relatorios", f"{id_}.json")
    for r in ingest.ler_registros(cfg.get("destino_nas")):
        if r.get("id") == id_:
            return r
    if os.path.exists(local):
        with open(local, encoding="utf-8") as f:
            return json.load(f)
    return None
