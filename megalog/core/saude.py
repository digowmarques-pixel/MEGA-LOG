"""Saúde do cartão.

Cartões SD/microSD não informam a própria saúde ao computador (não têm SMART acessível por leitor
USB). Por isso o diagnóstico junta sinais medidos de verdade:

- erros de leitura que só passaram na segunda tentativa (defeito físico);
- trechos que travaram na leitura (memória desgastada fazendo correção de erro);
- velocidade de leitura comparada com cartões iguais já descarregados;
- clipes que não decodificam (gravados corrompidos pela câmera — muitas vezes culpa do cartão);
- checagem somente-leitura do sistema de arquivos (Mac) / estado informado pelo Windows;
- SMART de CFexpress e SSDs, quando o smartctl (smartmontools) está instalado e o leitor permite.
"""
import json
import os
import platform
import plistlib
import shutil
import statistics
import subprocess

_SEM_JANELA = getattr(subprocess, "CREATE_NO_WINDOW", 0)

NIVEIS = ("ok", "atencao", "substituir")
TEXTO_NIVEL = {"ok": "Cartão saudável", "atencao": "Atenção com este cartão", "substituir": "Substitua este cartão"}

# um bloco de 8 MB que leva mais que isso para ser lido é um "travamento"
TRAVAMENTO_SEG = 2.0


def _rodar(cmd, timeout=60):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, creationflags=_SEM_JANELA)
        return r.returncode, r.stdout or "", r.stderr or ""
    except Exception as e:  # noqa: BLE001
        return -1, "", str(e)


# ------------------------------------------------------------------ identificação
def identificar(caminho):
    """Modelo, capacidade, sistema de arquivos e dispositivo do cartão (o que o sistema souber)."""
    info = {"modelo": "", "capacidade": 0, "sistema_arquivos": "", "dispositivo": "", "barramento": "",
            "estado_windows": ""}
    try:
        info["capacidade"] = shutil.disk_usage(caminho).total
    except OSError:
        pass
    so = platform.system()
    if so == "Darwin":
        rc, out, _ = _rodar(["diskutil", "info", "-plist", caminho], 20)
        if rc == 0:
            try:
                d = plistlib.loads(out.encode())
                info["modelo"] = (d.get("MediaName") or d.get("IORegistryEntryName") or "").strip()
                info["sistema_arquivos"] = d.get("FilesystemName") or d.get("FilesystemType") or ""
                info["dispositivo"] = d.get("DeviceIdentifier") or ""
                info["disco"] = d.get("ParentWholeDisk") or ""
                info["barramento"] = d.get("BusProtocol") or ""
                info["capacidade"] = d.get("TotalSize") or info["capacidade"]
            except Exception:  # noqa: BLE001
                pass
    elif so == "Windows":
        letra = os.path.splitdrive(caminho)[0].rstrip(":")
        ps = (f"$v=Get-Volume -DriveLetter {letra}; $d=Get-Partition -DriveLetter {letra} | Get-Disk;"
              "[pscustomobject]@{fs=$v.FileSystem; saude=$v.HealthStatus; op=($v.OperationalStatus -join ', ');"
              "modelo=$d.FriendlyName;"
              "bus=$d.BusType; disco=$d.HealthStatus; tam=$v.Size} | ConvertTo-Json -Compress")
        rc, out, _ = _rodar(["powershell", "-NoProfile", "-Command", ps], 30)
        if rc == 0 and out.strip():
            try:
                d = json.loads(out)
                info["modelo"] = str(d.get("modelo") or "").strip()
                info["sistema_arquivos"] = str(d.get("fs") or "")
                info["barramento"] = str(d.get("bus") or "")
                info["estado_windows"] = str(d.get("saude") or "")
                info["operacional_windows"] = str(d.get("op") or "")
                info["capacidade"] = d.get("tam") or info["capacidade"]
                info["dispositivo"] = f"{letra}:"
            except Exception:  # noqa: BLE001
                pass
    return info


# ------------------------------------------------------------------ sistema de arquivos
DICA_FORMATAR = ("Não é defeito físico: formatar o cartão NA CÂMERA resolve. "
                 "Se isso se repetir sempre com este cartão, desconfie dele.")


def checar_sistema_arquivos(info):
    """Checagem somente leitura do sistema de arquivos.
    Retorna (estado, texto) — estado: "ok", "aviso" (precisa de verificação), "erros" ou "nao_verificado"."""
    if platform.system() == "Darwin" and info.get("dispositivo"):
        rc, out, err = _rodar(["diskutil", "verifyVolume", info["dispositivo"]], 900)
        txt = (out + "\n" + err).strip()
        if rc == 0:
            return "ok", "Sistema de arquivos do cartão verificado: sem erros."
        if "unmount" in txt.lower() or "desmont" in txt.lower() or rc == -1:
            return "nao_verificado", "Não foi possível verificar o sistema de arquivos (cartão em uso)."
        ultimas = " ".join(l.strip() for l in txt.splitlines()[-2:])
        return "erros", f"O macOS encontrou erros no sistema de arquivos do cartão ({ultimas}). {DICA_FORMATAR}"
    if platform.system() == "Windows" and info.get("estado_windows"):
        estado = info["estado_windows"].lower()
        op = info.get("operacional_windows") or ""
        detalhe = f" — status do Windows: {info['estado_windows']}" + (f" / {op}" if op else "")
        if estado == "healthy" and not any(x in op.lower() for x in ("scan", "repair", "fix")):
            return "ok", "O Windows informa o sistema de arquivos do cartão como saudável."
        if estado == "unhealthy" or "repair" in op.lower() or "spot fix" in op.lower():
            return "erros", f"O Windows detectou erros no sistema de arquivos do cartão{detalhe}. {DICA_FORMATAR}"
        return "aviso", ("O Windows pede uma verificação do sistema de arquivos do cartão"
                         f"{detalhe}. Isso costuma acontecer quando o cartão é retirado sem ejetar ou a câmera "
                         f"desliga gravando. {DICA_FORMATAR}")
    return "nao_verificado", ""


# ------------------------------------------------------------------ SMART (CFexpress / SSD)
def achar_smartctl():
    achado = shutil.which("smartctl")
    if achado:
        return achado
    for c in ("/opt/homebrew/sbin/smartctl", "/usr/local/sbin/smartctl", "/usr/sbin/smartctl",
              r"C:\Program Files\smartmontools\bin\smartctl.exe"):
        if os.path.exists(c):
            return c
    return None


def ler_smart(info):
    """Lê o SMART se houver smartctl e o leitor permitir. Retorna dict ou None."""
    exe = achar_smartctl()
    alvo = f"/dev/{info['disco']}" if info.get("disco") else info.get("dispositivo")
    if not exe or not alvo:
        return None
    for extra in ([], ["-d", "sat"], ["-d", "nvme"]):
        rc, out, _ = _rodar([exe, "-a", "-j", *extra, alvo], 30)
        try:
            j = json.loads(out)
        except ValueError:
            continue
        if not j.get("smart_status") and "nvme_smart_health_information_log" not in j:
            continue
        r = {"aprovado": (j.get("smart_status") or {}).get("passed")}
        nv = j.get("nvme_smart_health_information_log")
        if nv:
            r.update(desgaste=nv.get("percentage_used"), erros_midia=nv.get("media_errors"),
                     alerta=nv.get("critical_warning"), reserva=nv.get("available_spare"))
        for a in (j.get("ata_smart_attributes") or {}).get("table", []):
            if a.get("id") in (5, 187, 197, 198):
                r.setdefault("setores_ruins", 0)
                r["setores_ruins"] += int((a.get("raw") or {}).get("value") or 0)
            if a.get("id") in (177, 231, 233) and "desgaste" not in r:
                r["vida_restante"] = a.get("value")
        return r
    return None


# ------------------------------------------------------------------ comparação com cartões iguais
def velocidade_referencia(registros, modelo, capacidade):
    """Mediana da velocidade de leitura de cartões do mesmo modelo/capacidade (mín. 3 amostras)."""
    if not capacidade:
        return None
    alvo_gb = round(capacidade / 1e9 / 8) * 8  # agrupa 119/128 GB etc.
    amostras = []
    for r in registros:
        s = (r.get("saude") or {}).get("medidas") or {}
        if not s.get("velocidade_mb_s") or s.get("bytes_lidos", 0) < 1e9:
            continue
        cap = round((s.get("capacidade") or 0) / 1e9 / 8) * 8
        if cap == alvo_gb and (s.get("modelo") or "") == (modelo or ""):
            amostras.append(s["velocidade_mb_s"])
    return statistics.median(amostras) if len(amostras) >= 3 else None


# ------------------------------------------------------------------ veredito
def _m(nivel, texto):
    return {"nivel": nivel, "texto": texto}


def classificar(m):
    """m: medidas coletadas. Retorna (nivel, motivos) — cada motivo: {nivel: ruim|atencao|ok, texto}.
    "Substitua" só com sinal FÍSICO de defeito (erro de leitura, gravação corrompida, SMART, muitos travamentos)."""
    motivos = []
    if m.get("erros_recuperados"):
        motivos.append(_m("ruim", f"{m['erros_recuperados']} erro(s) de leitura — o cartão só entregou os dados na nova "
                                  "tentativa. Sinal de defeito físico."))
    if m.get("arquivos_ilegiveis"):
        motivos.append(_m("ruim", f"{m['arquivos_ilegiveis']} arquivo(s) não puderam ser lidos do cartão."))
    if m.get("clipes_corrompidos"):
        motivos.append(_m("ruim", f"{m['clipes_corrompidos']} clipe(s) com defeito de gravação (não decodificam por "
                                  "inteiro). A cópia é idêntica ao cartão: o problema veio da gravação."))
    smart = m.get("smart") or {}
    if smart:
        if smart.get("aprovado") is False:
            motivos.append(_m("ruim", "O diagnóstico interno (SMART) do cartão/SSD reprovou."))
        if (smart.get("erros_midia") or 0) > 0:
            motivos.append(_m("ruim", f"SMART: {smart['erros_midia']} erro(s) de mídia registrados pelo próprio cartão."))
        if (smart.get("alerta") or 0) > 0:
            motivos.append(_m("ruim", "SMART: o cartão/SSD está emitindo alerta crítico."))
        if (smart.get("setores_ruins") or 0) > 0:
            motivos.append(_m("atencao", f"SMART: {smart['setores_ruins']} setor(es) remapeado(s)/pendente(s)."))
        uso = smart.get("desgaste")
        if uso is not None:
            nivel = "ruim" if uso >= 90 else "atencao" if uso >= 70 else "ok"
            motivos.append(_m(nivel, f"SMART: {uso}% da vida útil já foi usada."))
        elif smart.get("aprovado"):
            motivos.append(_m("ok", "SMART ok."))
    if m.get("travamentos"):
        lista = ", ".join(m.get("arquivos_travados", [])[:3])
        motivos.append(_m("ruim" if m["travamentos"] >= 10 else "atencao",
                          f"A leitura travou {m['travamentos']} vez(es) (blocos que levaram mais de {TRAVAMENTO_SEG:.0f}s) "
                          f"— típico de memória desgastada. Ex.: {lista}"))
    else:
        if m.get("bytes_lidos"):
            motivos.append(_m("ok", "Nenhum erro e nenhum travamento na leitura."))
    fs = m.get("sistema_arquivos")
    if fs in ("aviso", "erros"):
        motivos.append(_m("atencao", m.get("sistema_arquivos_txt") or "O sistema de arquivos do cartão precisa de verificação."))
    elif fs == "ok":
        motivos.append(_m("ok", m.get("sistema_arquivos_txt") or "Sistema de arquivos ok."))
    ref, vel = m.get("velocidade_ref"), m.get("velocidade_mb_s")
    if m.get("velocidade_cache"):
        motivos.append(_m("ok", "Velocidade de leitura não medida desta vez: os arquivos vieram da memória do computador "
                                "(o cartão tinha acabado de ser lido)."))
    elif ref and vel and vel < ref * 0.6:
        motivos.append(_m("atencao", f"Leitura a {vel:.0f} MB/s — {100 - 100 * vel / ref:.0f}% mais lenta que cartões "
                                     f"iguais (normal: ~{ref:.0f} MB/s)."))
    elif vel:
        motivos.append(_m("ok", f"Leitura média de {vel:.0f} MB/s" +
                          (f" (normal para este modelo: ~{ref:.0f} MB/s)." if ref else ".")))
    if m.get("clipes_checados") and not m.get("clipes_corrompidos"):
        motivos.append(_m("ok", f"{m['clipes_checados']} clipe(s) decodificados no início, meio e fim sem erro."))
    if (m.get("sistema_arquivos_tipo") or "").upper() in ("FAT32", "MSDOS", "FAT"):
        motivos.append(_m("atencao", "Cartão em FAT32: arquivos acima de 4 GB são divididos pela câmera. "
                                     "Prefira formatar em exFAT na câmera."))
    ordem = {"ruim": 0, "atencao": 1, "ok": 2}
    motivos.sort(key=lambda x: ordem[x["nivel"]])
    nivel = ("substituir" if any(x["nivel"] == "ruim" for x in motivos)
             else "atencao" if any(x["nivel"] == "atencao" for x in motivos) else "ok")
    return nivel, motivos


def lista_motivos(s):
    """Motivos como dicts (aceita relatórios antigos, em que eram só texto)."""
    out = []
    for x in (s or {}).get("motivos", []):
        out.append(x if isinstance(x, dict) else {"nivel": "atencao" if (s or {}).get("nivel") != "ok" else "ok", "texto": x})
    return out


def problemas(s):
    """Só os motivos que pesaram no veredito."""
    return [x for x in lista_motivos(s) if x["nivel"] != "ok"]


def avaliar(fonte, medidas, registros=(), checar_fs=True):
    """Roda as checagens finais (identificação, sistema de arquivos, SMART) e devolve o veredito."""
    info = identificar(fonte)
    m = dict(medidas)
    m.update(modelo=info.get("modelo"), capacidade=info.get("capacidade"),
             sistema_arquivos_tipo=info.get("sistema_arquivos"), barramento=info.get("barramento"))
    if checar_fs:
        m["sistema_arquivos"], m["sistema_arquivos_txt"] = checar_sistema_arquivos(info)
    m["smart"] = ler_smart(info)
    vel = m.get("velocidade_mb_s")
    bus = (info.get("barramento") or "").upper()
    limite = 1100 if any(x in bus for x in ("USB", "SD", "MMC", "SECURE DIGITAL")) else 8000
    if vel and vel > limite:  # mais rápido do que o leitor consegue: veio da memória do computador
        m["velocidade_cache"] = True
        m["velocidade_bruta"] = m.pop("velocidade_mb_s")
    m["velocidade_ref"] = velocidade_referencia(registros, info.get("modelo"), info.get("capacidade"))
    nivel, motivos = classificar(m)
    return {"nivel": nivel, "titulo": TEXTO_NIVEL[nivel], "motivos": motivos, "medidas": m}
