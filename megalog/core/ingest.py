"""O coração do app: escaneia o cartão, copia para o NAS calculando o checksum,
relê a cópia para verificar, lê os metadados e grava os relatórios."""
import datetime
import hashlib
import json
import os
import platform
import re
import shutil
import threading
import time
import uuid

from . import VERSAO, cameras, config, metadados, mhl, relatorio, saude, sistema, validar
from .util import CHUNK, Cancelado, agora_iso, algoritmo_disponivel, hash_arquivo, novo_hash, sem_cache

PASTAS_LIXO = {".Spotlight-V100", ".Trashes", ".fseventsd", "System Volume Information",
               "$RECYCLE.BIN", ".TemporaryItems", ".DocumentRevisions-V100", "_RELATORIO"}
ARQ_LIXO = {".DS_Store", "Thumbs.db", "desktop.ini", ".VolumeIcon.icns", ".apdisk", "IndexerVolumeGuid", "WPSettings.dat"}
PASTA_LOG = "_LOG"


def eh_lixo(nome):
    return nome in ARQ_LIXO or nome.startswith("._")


# ---------------------------------------------------------------- escaneamento
def escanear(fonte):
    arquivos, erros = [], []
    for dirpath, dirnames, filenames in os.walk(fonte, onerror=lambda e: erros.append(str(e))):
        dirnames[:] = sorted(d for d in dirnames if d not in PASTAS_LIXO and not d.startswith("._"))
        for f in sorted(filenames):
            if eh_lixo(f) or f.lower().endswith(".mhl"):
                continue
            full = os.path.join(dirpath, f)
            rel = os.path.relpath(full, fonte).replace(os.sep, "/")
            try:
                st = os.stat(full)
            except OSError as e:
                erros.append(f"{rel}: {e}")
                continue
            arquivos.append({"rel": rel, "tamanho": st.st_size, "mtime": st.st_mtime,
                             "tipo": cameras.tipo_arquivo(rel)})
    return arquivos, erros


def impressao_digital(arquivos):
    """Identifica o conteúdo do cartão (nomes + tamanhos) para achar descargas repetidas."""
    h = hashlib.sha1()
    for a in sorted(arquivos, key=lambda x: x.get("origem", x["rel"])):
        h.update(f"{a.get('origem', a['rel'])}\t{a['tamanho']}\n".encode("utf-8"))
    return h.hexdigest()


# ---------------------------------------------------------------- índice do NAS
def listar_trabalhos(raiz):
    if not raiz or not os.path.isdir(raiz):
        return []
    try:
        return sorted(d for d in os.listdir(raiz)
                      if os.path.isdir(os.path.join(raiz, d)) and not d.startswith((".", "_", "$", "#")))
    except OSError:
        return []


def ler_registros(raiz):
    """Relatórios JSON dos cartões em RAIZ/*/_LOG/cartoes/. Se uma pasta de cartão foi
    retomada, vale só o registro mais recente dela."""
    regs = []
    for t in listar_trabalhos(raiz):
        pasta = os.path.join(raiz, t, PASTA_LOG, "cartoes")
        if not os.path.isdir(pasta):
            continue
        for f in os.listdir(pasta):
            if f.endswith(".json"):
                try:
                    with open(os.path.join(pasta, f), encoding="utf-8") as fh:
                        regs.append(json.load(fh))
                except Exception:
                    pass
    ultimos = {}
    for r in regs:
        chave = (r.get("trabalho"), r.get("camera"), r.get("pasta_cartao"))
        ordem = (r.get("inicio") or "", r.get("inicio_ts") or 0)
        atual = ultimos.get(chave)
        if atual is None or ordem > (atual.get("inicio") or "", atual.get("inicio_ts") or 0):
            ultimos[chave] = r
    return list(ultimos.values())


def aviso_fora(fora):
    lista = "; ".join(fora[:8]) + (f" e mais {len(fora) - 8}" if len(fora) > 8 else "")
    return (f"{len(fora)} arquivo(s) do cartão NÃO entram na cópia, porque não são foto, vídeo nem áudio conhecido: {lista}. "
            "Se precisar deles, copie à mão ou use Configurações → O que copiar do cartão → cartão inteiro, antes de formatar.")


def mensagens_selecao(info):
    msgs = []
    if info.get("fora"):  # so_pre: na descarga o aviso é refeito com o que estiver no cartão na hora
        msgs.append({"so_pre": True, "nivel": "aviso", "texto": aviso_fora(info["fora"])})
    if info.get("sem_midia"):
        msgs.append({"nivel": "aviso", "texto": "Não achei a pasta dos clipes neste cartão — vou copiar o cartão inteiro, com as pastas."})
    elif info.get("pastas"):
        pastas = ", ".join(p or "(raiz do cartão)" for p in info["pastas"])
        txt = f"Fotos e vídeos encontrados em: {pastas}. Vão direto na pasta do cartão, sem o caminho."
        if info["ignorados"]:
            txt += f" {info['ignorados']} arquivo(s) de sistema/miniatura da câmera ficam de fora."
        msgs.append({"nivel": "info", "texto": txt})
    if info.get("tipos"):
        msgs.append({"nivel": "info", "texto": "Encontrado no cartão: " + ", ".join(f"{n}× {e}" for e, n in info["tipos"])})
    if info.get("renomeados"):
        msgs.append({"nivel": "aviso", "texto": f"{len(info['renomeados'])} arquivo(s) com o mesmo nome em pastas diferentes "
                     f"receberam o nome da pasta na frente: {'; '.join(info['renomeados'][:3])}"})
    return msgs


def proximo_numero(pasta_camera):
    n = 0
    if os.path.isdir(pasta_camera):
        for d in os.listdir(pasta_camera):
            m = re.search(r"CARTAO(\d+)", d.upper())
            if m:
                n = max(n, int(m.group(1)))
    return n + 1


def nome_pasta_cartao(cfg, dados, pasta_camera):
    padrao = cfg.get("padrao_pasta_cartao") or "{data}_CARTAO{n:02d}"
    hoje = datetime.date.today().isoformat()
    n = proximo_numero(pasta_camera)
    nome = padrao.format(data=hoje, diaria=dados.get("diaria") or "", n=n).replace("__", "_")
    while os.path.exists(os.path.join(pasta_camera, nome)):
        n += 1
        nome = padrao.format(data=hoje, diaria=dados.get("diaria") or "", n=n).replace("__", "_")
    return nome


def _dentro(a, b):
    a, b = os.path.realpath(a), os.path.realpath(b)
    return a == b or a.startswith(b.rstrip(os.sep) + os.sep)


# ---------------------------------------------------------------- pré-checagem
def pre_checar(dados_brutos, cfg):
    """Valida tudo antes de copiar. Não grava nada."""
    msgs = []
    dests = config.destinos(cfg)
    fonte = (dados_brutos.get("fonte") or "").strip()

    if not cfg.get("destino_nas"):
        msgs.append({"nivel": "erro", "texto": "Configure a pasta do NAS em Configurações."})
    for d in dests:
        if not os.path.isdir(d):
            msgs.append({"nivel": "erro", "texto": f"Destino não encontrado/conectado: {d}"})

    trabalhos = listar_trabalhos(cfg.get("destino_nas"))
    dados, m = validar.validar(dados_brutos, cfg, trabalhos)
    msgs += m

    resumo = {"arquivos": 0, "bytes": 0, "videos": 0, "fotos": 0, "audios": 0, "outros": 0}
    deteccao = {"fabricante": "?", "detalhe": ""}
    arquivos = []
    if not fonte or not os.path.isdir(fonte):
        msgs.append({"nivel": "erro", "texto": "Escolha o cartão (pasta de origem)."})
    else:
        for d in dests:
            if os.path.isdir(d) and (_dentro(fonte, d) or _dentro(d, fonte)):
                msgs.append({"nivel": "erro", "texto": "A origem e o destino são a mesma pasta (ou uma está dentro da outra)."})
        arquivos, erros_scan = escanear(fonte)
        for e in erros_scan:
            msgs.append({"nivel": "erro", "texto": f"Não consegui ler: {e}"})
        if not arquivos:
            msgs.append({"nivel": "erro", "texto": "O cartão está vazio (nenhum arquivo encontrado)."})
        deteccao = cameras.detectar([a["rel"] for a in arquivos])
        modo = cfg.get("modo_copia", "midia")
        msgs += [m for m in cameras.conferir_estrutura(deteccao["fabricante"], arquivos)
                 if not (modo == "midia" and "MEDIAPRO" in m["texto"])]
        msgs += cameras.conferir_camera_escolhida(dados.get("camera"), deteccao["fabricante"])
        arquivos, info = cameras.selecionar(arquivos, modo)
        msgs += mensagens_selecao(info)
        for a in arquivos:
            resumo["arquivos"] += 1
            resumo["bytes"] += a["tamanho"]
            chave = {"video": "videos", "foto": "fotos", "audio": "audios", "proxy": "videos"}.get(a["tipo"], "outros")
            resumo[chave] += 1
        if arquivos and resumo["videos"] == 0 and resumo["fotos"] == 0:
            msgs.append({"nivel": "aviso", "texto": "Nenhum arquivo de vídeo ou foto encontrado nesse cartão."})
        vazios = [a["rel"] for a in arquivos if a["tamanho"] == 0 and a["tipo"] in ("video", "foto", "audio")]
        if vazios:
            msgs.append({"nivel": "erro", "texto": f"{len(vazios)} arquivo(s) de mídia com 0 bytes (clipe corrompido/interrompido): {', '.join(vazios[:5])}"})
        pequenos = [a["rel"] for a in arquivos if 0 < a["tamanho"] < 50_000 and a["tipo"] == "video"]
        if pequenos:
            msgs.append({"nivel": "aviso", "texto": f"{len(pequenos)} clipe(s) de vídeo muito pequenos (menos de 50 KB): {', '.join(pequenos[:5])}"})

        # espaço livre
        for d in dests:
            if os.path.isdir(d):
                livre = shutil.disk_usage(d).free
                if livre < resumo["bytes"] * 1.02 + 50 * 1024 * 1024:
                    msgs.append({"nivel": "erro", "texto": f"Sem espaço em {d}: precisa de {resumo['bytes']/1e9:.1f} GB, livre {livre/1e9:.1f} GB."})

    # descarga repetida
    duplicados = []
    if arquivos and cfg.get("destino_nas"):
        fp = impressao_digital(arquivos)
        for r in ler_registros(cfg["destino_nas"]):
            if r.get("impressao_digital") == fp:
                duplicados.append({"id": r.get("id"), "trabalho": r.get("trabalho"), "camera": r.get("camera"),
                                   "pasta_cartao": r.get("pasta_cartao"), "status": r.get("status"), "inicio": r.get("inicio")})
        for dup in duplicados:
            if dup["status"] in ("ok", "aviso"):
                msgs.append({"nivel": "aviso", "dup_pasta": dup["pasta_cartao"], "texto": f"Este cartão JÁ FOI descarregado e verificado em {dup['trabalho']} / {dup['camera']} / {dup['pasta_cartao']} ({(dup['inicio'] or '')[:16].replace('T', ' ')})."})
            else:
                msgs.append({"nivel": "aviso", "dup_pasta": dup["pasta_cartao"], "dup_incompleta": True,
                             "dup_trabalho": dup["trabalho"], "dup_camera": dup["camera"],
                             "texto": f"Este cartão tem uma descarga incompleta/com erro em {dup['trabalho']} / {dup['camera']} / {dup['pasta_cartao']}. Você pode retomar na mesma pasta."})

    pasta = ""
    if dados.get("trabalho") and dados.get("camera") and cfg.get("destino_nas") and not any(x["nivel"] == "erro" for x in msgs):
        pasta = nome_pasta_cartao(cfg, dados, os.path.join(cfg["destino_nas"], dados["trabalho"], dados["camera"]))

    ordem = {"erro": 0, "aviso": 1, "info": 2}
    msgs.sort(key=lambda x: ordem.get(x["nivel"], 3))
    return {
        "pode_iniciar": not any(x["nivel"] == "erro" for x in msgs),
        "dados": dados,
        "mensagens": msgs,
        "resumo": resumo,
        "camera_detectada": deteccao,
        "pasta_cartao": pasta,
        "duplicados": duplicados,
        "algoritmo": algoritmo_disponivel(cfg.get("algoritmo_hash", "auto")),
    }


# ---------------------------------------------------------------- execução
class Interrompido(Exception):
    """Cartão removido ou NAS desconectado: não adianta continuar."""


class Ingest:
    def __init__(self, dados, cfg, fonte, pasta_cartao=None, msgs_iniciais=None):
        self.id = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:6]
        self.cfg = cfg
        self.dados = dados
        self.fonte = fonte
        self.raizes = config.destinos(cfg)
        self.pasta_cartao_fixa = pasta_cartao
        self.alg = algoritmo_disponivel(cfg.get("algoritmo_hash", "auto"))
        self.fase = "preparando"
        self.status = "em_andamento"
        # avisos da conferência (câmera trocada, cartão repetido, estrutura...) entram no relatório
        self.mensagens = [{k: v for k, v in m.items() if k != "so_pre"} for m in (msgs_iniciais or [])
                          if not m.get("so_pre") and m["nivel"] in ("aviso", "info")
                          and not (pasta_cartao and m.get("dup_pasta") == pasta_cartao)]
        self.arquivos = []
        self.total_bytes = 0
        self.feito_bytes = 0
        self.fase_total = 0
        self.fase_feito = 0
        self.arquivo_atual = ""
        self.inicio_ts = time.time()
        self.fim_ts = None
        self._vel_amostras = []
        self._cancelar = False
        self._trava = threading.Lock()
        self.registro = {}
        self.fora = []             # arquivos do cartão que não entraram na cópia
        self._leu_com_cache = set()  # destinos em que a conferência não pôde evitar o cache do Windows
        self.saude = None
        # medidas da leitura do cartão (para a saúde do cartão)
        self.med = {"bytes_lidos": 0, "tempo_leitura": 0.0, "travamentos": 0, "arquivos_travados": [],
                    "erros_recuperados": 0, "arquivos_ilegiveis": 0, "clipes_checados": 0, "clipes_corrompidos": 0}
        self.thread = threading.Thread(target=self._rodar, daemon=True)

    # ---- estado para a interface
    def cancelar(self):
        self._cancelar = True

    def _cancelado(self):
        return self._cancelar

    def _avanco(self, n):
        with self._trava:
            self.fase_feito += n
            agora = time.time()
            self._vel_amostras.append((agora, self.fase_feito))
            self._vel_amostras = [s for s in self._vel_amostras if agora - s[0] <= 5]

    def estado(self):
        with self._trava:
            vel = 0
            if len(self._vel_amostras) >= 2:
                (t0, b0), (t1, b1) = self._vel_amostras[0], self._vel_amostras[-1]
                vel = (b1 - b0) / max(t1 - t0, 0.001)
            restante = max(self.fase_total - self.fase_feito, 0)
            return {
                "id": self.id, "status": self.status, "fase": self.fase,
                "trabalho": self.dados.get("trabalho"), "camera": self.dados.get("camera"),
                "diaria": self.dados.get("diaria"), "pasta_cartao": getattr(self, "pasta_cartao", ""),
                "fonte": self.fonte, "arquivo_atual": self.arquivo_atual,
                "fase_total": self.fase_total, "fase_feito": self.fase_feito,
                "velocidade": vel, "eta": (restante / vel) if vel > 0 else None,
                "total_arquivos": len(self.arquivos), "mensagens": list(self.mensagens),
                "inicio": self.registro.get("inicio"), "fim_ts": self.fim_ts, "saude": self.saude,
                "checar_clipes": bool(self.cfg.get("checar_clipes", False)),
            }

    def _msg(self, nivel, texto):
        self.mensagens.append({"nivel": nivel, "texto": texto})

    def _fase(self, nome, total):
        with self._trava:
            self.fase = nome
            self.fase_total = total
            self.fase_feito = 0
            self._vel_amostras = []

    # ---- passos
    def _rodar(self):
        try:
            if self.cfg.get("impedir_suspensao", True):
                with sistema.SEM_SUSPENSAO:
                    self._executar()
            else:
                self._executar()
        except Interrompido as e:
            self.status = "erro"
            self._msg("erro", f"{e} A descarga parou. NÃO formate o cartão — conecte de novo e use \"Retomar\".")
        except Cancelado:
            self.status = "cancelado"
            self._msg("erro", "Descarga cancelada pelo usuário. NÃO formate o cartão.")
        except Exception as e:  # erro inesperado: registra para não perder o rastro
            self.status = "erro"
            self._msg("erro", f"Erro inesperado: {e}")
        finally:
            self.fim_ts = time.time()
            self.fase = "concluido"
            try:
                self._gravar_registros(final=True)
            except Exception as e:
                self._msg("erro", f"Não consegui gravar o relatório: {e}")

    def _executar(self):
        d = self.dados
        self._fase("escaneando", 0)
        self.arquivos, erros = escanear(self.fonte)
        for e in erros:
            self._msg("erro", f"Não consegui ler: {e}")
        self.total_bytes = sum(a["tamanho"] for a in self.arquivos)
        self.deteccao = cameras.detectar([a["rel"] for a in self.arquivos])
        self.arquivos, info = cameras.selecionar(self.arquivos, self.cfg.get("modo_copia", "midia"))
        self.fora = info.get("fora") or []
        if self.fora:
            self._msg("aviso", aviso_fora(self.fora))

        pasta_cam = os.path.join(self.raizes[0], d["trabalho"], d["camera"])
        self.pasta_cartao = self.pasta_cartao_fixa or nome_pasta_cartao(self.cfg, d, pasta_cam)
        self.destinos = [os.path.join(r, d["trabalho"], d["camera"], self.pasta_cartao) for r in self.raizes]
        for p in self.destinos:
            os.makedirs(p, exist_ok=True)
        self._gravar_registros(final=False)  # marca "em andamento" no NAS

        # 1) cópia com checksum
        self._fase("copiando", self.total_bytes)
        for a in self.arquivos:
            if self._cancelar:
                raise Cancelado()
            self.arquivo_atual = a["rel"]
            src = os.path.join(self.fonte, *a["origem"].split("/"))
            alvos = [os.path.join(p, *a["rel"].split("/")) for p in self.destinos]
            try:
                ja_existe = all(os.path.isfile(x) and os.path.getsize(x) == a["tamanho"] for x in alvos)
                if ja_existe:  # retomada: só calcula o hash da origem
                    a["hash"] = hash_arquivo(src, self.alg, self._avanco, self._cancelado)
                    a["retomado"] = True
                else:
                    a["hash"] = self._copiar(src, alvos)
                a["hash_ts"] = time.time()
            except Cancelado:
                raise
            except Exception as e:
                self._checar_conexoes()
                self.med["arquivos_ilegiveis"] += 1
                a["erro"] = f"Falha na cópia: {e}"
                self._msg("erro", f"{a['rel']}: falha ao copiar ({e})")

        # 2) verificação: relê cada cópia e compara
        self._fase("verificando", self.total_bytes * len(self.destinos))
        refeitos = []
        for a in self.arquivos:
            a["verificado"] = []
            for p in self.destinos:
                if self._cancelar:
                    raise Cancelado()
                self.arquivo_atual = a["rel"]
                alvo = os.path.join(p, *a["rel"].split("/"))
                ok = False
                if a.get("hash"):
                    try:
                        ok = self._confere(alvo, a)
                        if not ok and a.get("retomado"):
                            # a cópia veio da descarga anterior e está danificada: copia de novo do cartão
                            src = os.path.join(self.fonte, *a["origem"].split("/"))
                            with self._trava:
                                self.fase_total += 2 * a["tamanho"]
                            if self._copiar(src, [alvo]) != a["hash"]:
                                raise ValueError("o cartão devolveu dados diferentes em duas leituras")
                            ok = self._confere(alvo, a)
                            if ok:
                                refeitos.append(a["rel"])
                        if not ok:
                            raise ValueError("checksum diferente")
                    except Cancelado:
                        raise
                    except Exception as e:
                        self._checar_conexoes()
                        ok = False
                        a["erro"] = f"Verificação falhou em {p}: {e}"
                        self._msg("erro", f"{a['rel']}: CÓPIA NÃO CONFERE em {p} ({e})")
                a["verificado"].append(ok)

        if refeitos:
            self._msg("info", f"{len(refeitos)} cópia(s) da descarga anterior estavam danificadas e foram refeitas: "
                              f"{'; '.join(refeitos[:5])}")
        if self._leu_com_cache:
            self._msg("info", "O Windows não permitiu ler sem o cache de memória em: " + "; ".join(sorted(self._leu_com_cache))
                      + ". A conferência foi feita pela leitura normal, que pode vir da memória do computador.")

        # 3) conferência de contagem
        for i, p in enumerate(self.destinos):
            ok = sum(1 for a in self.arquivos if a.get("verificado") and a["verificado"][i])
            if ok == len(self.arquivos):
                self._msg("ok", f"{ok} de {len(self.arquivos)} arquivos conferidos em {p}")
            else:
                self._msg("erro", f"Só {ok} de {len(self.arquivos)} arquivos conferem em {p}")

        # 4) metadados
        self.duracao_total = 0.0
        ff = metadados.achar_ffprobe(self.cfg) if self.cfg.get("usar_ffprobe", True) else None
        midias = [a for a in self.arquivos if a["tipo"] == "video" and not a.get("erro")]
        if ff and midias:
            self._fase("metadados", len(midias))
            problemas, defeitos = [], []
            checar = self.cfg.get("checar_clipes", False)
            for a in midias:
                if self._cancelar:
                    raise Cancelado()
                self.arquivo_atual = a["rel"]
                if cameras.ext(a["rel"]) not in (".BRAW", ".R3D", ".CRM"):
                    a["midia"] = metadados.ler(ff, os.path.join(self.destinos[0], *a["rel"].split("/")))
                    if a["midia"].get("erro"):
                        problemas.append(f"{os.path.basename(a['rel'])} ({a['midia']['erro']})")
                    elif checar and a["tipo"] == "video":
                        caminho = os.path.join(self.destinos[0], *a["rel"].split("/"))
                        defeito = metadados.checar_decodificacao(ff, caminho, a["midia"].get("duracao"))
                        self.med["clipes_checados"] += 1
                        if defeito:
                            a["defeito"] = defeito
                            defeitos.append(f"{os.path.basename(a['rel'])} ({defeito})")
                    self.duracao_total += a["midia"].get("duracao") or 0
                self._avanco(1)
            if problemas:
                self._msg("aviso", f"{len(problemas)} clipe(s) não abriram no leitor de vídeo, podem estar corrompidos NA ORIGEM: {'; '.join(problemas[:5])}")
            if defeitos:
                self.med["clipes_corrompidos"] = len(defeitos)
                self._msg("aviso", f"{len(defeitos)} clipe(s) com defeito de gravação (a cópia é idêntica ao cartão — o problema veio da câmera/cartão). "
                                   f"Confira antes de formatar: {'; '.join(defeitos[:5])}")
            self._resumo_tecnico(midias)
        elif midias and not ff:
            self._msg("info", "ffprobe não instalado: duração/codec dos clipes não foram lidos (o checksum foi feito normalmente).")

        # saúde do cartão
        if self.cfg.get("checar_saude", True) and os.path.isdir(self.fonte):
            self._fase("saude", 1)
            self.arquivo_atual = "checando a saúde do cartão…"
            m = dict(self.med)
            if m["bytes_lidos"] >= 50e6 and m["tempo_leitura"] > 0:
                m["velocidade_mb_s"] = round(m["bytes_lidos"] / m["tempo_leitura"] / 1e6, 1)
            try:
                regs = ler_registros(self.raizes[0])
            except Exception:  # noqa: BLE001
                regs = []
            try:
                self.saude = saude.avaliar(self.fonte, m, regs, self.cfg.get("checar_sistema_arquivos", True))
            except Exception as e:  # noqa: BLE001
                self.saude = {"nivel": "ok", "titulo": "Saúde não verificada", "motivos": [f"Não consegui checar: {e}"], "medidas": m}
            prob = saude.problemas(self.saude)
            if self.saude["nivel"] == "substituir":
                self._msg("aviso", "Saúde do cartão: SUBSTITUA ESTE CARTÃO — " + prob[0]["texto"])
            elif self.saude["nivel"] == "atencao":
                self._msg("aviso", "Saúde do cartão: atenção — " + prob[0]["texto"])
            self._avanco(1)

        # descarga anterior incompleta deste mesmo cartão: esta terminou bem, então a outra pasta sobra
        if not any(m["nivel"] == "erro" for m in self.mensagens):
            for m in self.mensagens:
                if m.get("dup_incompleta"):
                    m["nivel"] = "info"
                    m["texto"] = (f"Este cartão tinha uma descarga anterior incompleta em {m.get('dup_trabalho')} / "
                                  f"{m.get('dup_camera')} / {m['dup_pasta']}. Esta descarga terminou e conferiu tudo: "
                                  f"a pasta {m['dup_pasta']} pode ser apagada.")

        # resultado
        if any(m["nivel"] == "erro" for m in self.mensagens):
            self.status = "erro"
        elif any(m["nivel"] == "aviso" for m in self.mensagens):
            self.status = "aviso"
        else:
            self.status = "ok"

    def _confere(self, alvo, a):
        if os.path.getsize(alvo) != a["tamanho"]:
            raise ValueError("tamanho diferente")
        raiz = next((r for r in self.raizes if _dentro(alvo, r)), os.path.dirname(alvo))
        return hash_arquivo(alvo, self.alg, self._avanco, self._cancelado,
                            lambda: self._leu_com_cache.add(raiz)) == a["hash"]

    def _checar_conexoes(self):
        if not os.path.isdir(self.fonte):
            raise Interrompido("O cartão foi removido durante a descarga.")
        for r in self.raizes:
            if not os.path.isdir(r):
                raise Interrompido(f"O destino {r} foi desconectado (NAS/HD fora do ar).")

    def _resumo_tecnico(self, midias):
        combos = {}
        for a in midias:
            m = a.get("midia") or {}
            if m.get("resolucao"):
                k = f"{m.get('codec')} {m.get('resolucao')} {m.get('fps')}fps"
                combos[k] = combos.get(k, 0) + 1
        if len(combos) > 1:
            self._msg("info", "Configurações diferentes no mesmo cartão: " + "; ".join(f"{k} ({v})" for k, v in combos.items()))

    def _ler_bloco(self, fi, src, pos, tentativas=4):
        """Lê um bloco do cartão medindo o tempo; se der erro de leitura, tenta de novo (reabrindo o arquivo).
        Erros recuperados e blocos lentos alimentam a saúde do cartão."""
        for t in range(tentativas):
            try:
                t0 = time.perf_counter()
                buf = fi.read(CHUNK)
                dt = time.perf_counter() - t0
                self.med["bytes_lidos"] += len(buf)
                self.med["tempo_leitura"] += dt
                if dt > saude.TRAVAMENTO_SEG and len(buf) >= 1024 * 1024:
                    self.med["travamentos"] += 1
                    nome = os.path.basename(src)
                    if nome not in self.med["arquivos_travados"]:
                        self.med["arquivos_travados"].append(nome)
                if t:
                    self.med["erros_recuperados"] += 1
                return buf, fi
            except OSError:
                if t == tentativas - 1 or not os.path.isdir(self.fonte):
                    raise
                time.sleep(0.5 * (t + 1))
                try:
                    fi.close()
                except OSError:
                    pass
                fi = open(src, "rb")
                fi.seek(pos)
        return b"", fi

    def _copiar(self, src, alvos):
        h = novo_hash(self.alg)
        parciais = [x + ".parcial" for x in alvos]
        for p in parciais:
            os.makedirs(os.path.dirname(p), exist_ok=True)
        saidas = []
        try:
            saidas = [open(p, "wb") for p in parciais]
            fi = open(src, "rb")
            sem_cache(fi.fileno())  # mede a leitura do cartão, não da memória do computador (Mac/Linux)
            try:
                pos = 0
                while True:
                    if self._cancelar:
                        raise Cancelado()
                    buf, fi = self._ler_bloco(fi, src, pos)
                    if not buf:
                        break
                    pos += len(buf)
                    h.update(buf)
                    for o in saidas:
                        o.write(buf)
                    self._avanco(len(buf))
            finally:
                fi.close()
            for o in saidas:
                o.flush()
                os.fsync(o.fileno())
        except BaseException:
            for o in saidas:
                o.close()
            for p in parciais:
                try:
                    os.remove(p)
                except OSError:
                    pass
            raise
        for o in saidas:
            o.close()
        st = os.stat(src)
        for p, alvo in zip(parciais, alvos):
            os.replace(p, alvo)
            try:
                os.utime(alvo, (st.st_atime, st.st_mtime))
            except OSError:
                pass
        return h.hexdigest()

    # ---- relatórios
    def montar_registro(self):
        d = self.dados
        arquivos = self.arquivos
        videos = [a for a in arquivos if a["tipo"] == "video"]
        inicio = datetime.datetime.fromtimestamp(self.inicio_ts).astimezone().isoformat(timespec="seconds")
        fim = datetime.datetime.fromtimestamp(self.fim_ts).astimezone().isoformat(timespec="seconds") if self.fim_ts else None
        return {
            "versao_app": VERSAO, "id": self.id, "status": self.status,
            "trabalho": d.get("trabalho"), "camera": d.get("camera"), "diaria": d.get("diaria"),
            "responsavel": d.get("responsavel"), "cartao": d.get("cartao"), "observacoes": d.get("observacoes"),
            "pasta_cartao": getattr(self, "pasta_cartao", ""),
            "fonte": self.fonte, "maquina": platform.node(),
            "destinos": [{"caminho": p, "verificados": sum(1 for a in arquivos if a.get("verificado") and a["verificado"][i])}
                         for i, p in enumerate(getattr(self, "destinos", []))],
            "camera_detectada": getattr(self, "deteccao", {}),
            "algoritmo": self.alg, "inicio": inicio, "fim": fim, "inicio_ts": self.inicio_ts,
            "duracao_processo_seg": round((self.fim_ts or time.time()) - self.inicio_ts, 1),
            "impressao_digital": impressao_digital(arquivos) if arquivos else "",
            "totais": {
                "arquivos": len(arquivos), "bytes": sum(a["tamanho"] for a in arquivos),
                "clipes": len(videos), "fotos": sum(1 for a in arquivos if a["tipo"] == "foto"),
                "duracao_midia_seg": round(getattr(self, "duracao_total", 0.0), 2),
                "com_erro": sum(1 for a in arquivos if a.get("erro")),
            },
            "mensagens": self.mensagens,
            "fora_da_copia": self.fora,
            "saude": self.saude,
            "arquivos": [{k: v for k, v in a.items() if k != "hash_ts"} for a in arquivos],
        }

    def _gravar_registros(self, final):
        if not getattr(self, "destinos", None):
            return
        reg = self.montar_registro()
        self.registro = reg
        texto = json.dumps(reg, ensure_ascii=False, indent=1)
        # cópia local de segurança (vale mesmo se o NAS cair)
        try:
            local = os.path.join(config.pasta_dados(), "relatorios")
            os.makedirs(local, exist_ok=True)
            _gravar(os.path.join(local, f"{self.id}.json"), texto)
        except Exception:
            pass
        falhas = []
        for raiz, destino in zip(self.raizes, self.destinos):
            try:
                self._gravar_em(raiz, destino, reg, texto, final)
            except Exception as e:
                falhas.append(f"{raiz}: {e}")
        if falhas:
            raise OSError("; ".join(falhas))

    def _gravar_em(self, raiz, destino, reg, texto, final):
        pasta_rel = os.path.join(destino, "_RELATORIO")
        pasta_log = os.path.join(raiz, self.dados["trabalho"], PASTA_LOG, "cartoes")
        os.makedirs(pasta_rel, exist_ok=True)
        os.makedirs(pasta_log, exist_ok=True)
        _gravar(os.path.join(pasta_rel, "relatorio.json"), texto)
        _gravar(os.path.join(pasta_log, f"{self.id}.json"), texto)
        if final:
            _gravar(os.path.join(pasta_rel, "relatorio.html"), relatorio.html(reg))
            _gravar(os.path.join(pasta_rel, "arquivos.csv"), relatorio.csv_arquivos(reg), bom=True)
            relatorio.anexar_log_csv(os.path.join(raiz, self.dados["trabalho"], PASTA_LOG, "ingest_log.csv"), reg)
            if any(a.get("hash") for a in self.arquivos):
                carimbo = datetime.datetime.fromtimestamp(self.fim_ts).strftime("%Y-%m-%d_%H%M%S")
                mhl.escrever(os.path.join(destino, f"{self.pasta_cartao}_{carimbo}.mhl"),
                             self.arquivos, self.alg, self.inicio_ts, self.fim_ts)


def _gravar(caminho, texto, bom=False):
    tmp = caminho + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig" if bom else "utf-8", newline="") as f:
        f.write(texto)
    os.replace(tmp, caminho)


# ---------------------------------------------------------------- fila de descargas
class Gerenciador:
    def __init__(self):
        self.jobs = {}
        self._trava = threading.Lock()

    def iniciar(self, dados, cfg, fonte, pasta_cartao=None, msgs_iniciais=None):
        with self._trava:
            for j in self.jobs.values():
                if j.status == "em_andamento" and os.path.realpath(j.fonte) == os.path.realpath(fonte):
                    raise ValueError("Esse cartão já está sendo descarregado.")
            job = Ingest(dados, cfg, fonte, pasta_cartao, msgs_iniciais)
            self.jobs[job.id] = job
        job.thread.start()
        return job

    def lista(self):
        with self._trava:
            jobs = list(self.jobs.values())
        return [j.estado() for j in sorted(jobs, key=lambda j: j.inicio_ts, reverse=True)]

    def cancelar(self, id_):
        j = self.jobs.get(id_)
        if j:
            j.cancelar()
