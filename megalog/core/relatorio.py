"""Relatório do cartão (HTML para imprimir/salvar em PDF) e planilhas CSV."""
import csv
import io
import os
from html import escape

from . import NOME_APP, VERSAO
from .util import bytes_legivel, duracao_legivel

STATUS_TXT = {
    "ok": ("✅ VERIFICADO — tudo confere", "ok"),
    "aviso": ("⚠️ VERIFICADO COM AVISOS — cópias conferem, leia os avisos", "aviso"),
    "erro": ("❌ ERRO — NÃO FORMATE O CARTÃO", "erro"),
    "em_andamento": ("⏳ EM ANDAMENTO / INTERROMPIDO — NÃO FORMATE O CARTÃO", "erro"),
    "cancelado": ("⛔ CANCELADO — NÃO FORMATE O CARTÃO", "erro"),
}
ALG_TXT = {"md5": "MD5", "sha1": "SHA-1", "xxhash64be": "xxHash64"}


def _num(v):
    return f"{v:.2f}".replace(".", ",")


COR_SAUDE = {"ok": ("#e3f6e8", "#11632d"), "atencao": ("#fff4d6", "#7a5200"), "substituir": ("#fde4e2", "#9b1c13")}


def _porque(r):
    """Os motivos do status (os avisos e erros), logo abaixo da faixa colorida."""
    if r.get("status") == "ok":
        return ""
    itens = [m for m in r.get("mensagens", []) if m["nivel"] in ("erro", "aviso")]
    if not itens:
        return ""
    lis = "".join(f'<li class="m-{escape(m["nivel"])}">{escape(m["texto"])}</li>' for m in itens)
    return f'<div class="porque"><b>Por quê:</b><ul>{lis}</ul></div>'


def _bloco_saude(s):
    if not s:
        return ""
    fundo, cor = COR_SAUDE.get(s.get("nivel"), ("#eee", "#333"))
    m = s.get("medidas") or {}
    nums = [x for x in (m.get("modelo"), bytes_legivel(m["capacidade"]) if m.get("capacidade") else "",
                        m.get("sistema_arquivos_tipo"),
                        f"leitura {m['velocidade_mb_s']:.0f} MB/s" if m.get("velocidade_mb_s") else "") if x]
    from .saude import lista_motivos
    estilo = {"ruim": ("✖", "#9b1c13"), "atencao": ("▲", "#7a5200"), "ok": ("✔", "#11632d")}
    itens = "".join(f'<li style="list-style:none;color:{estilo[x["nivel"]][1]}"><b>{estilo[x["nivel"]][0]}</b>&nbsp; '
                    f'{escape(x["texto"])}</li>' for x in lista_motivos(s))
    return (f'<div style="border:1px solid {cor};border-radius:8px;margin:10px 0;padding:10px 14px">'
            f'<b style="color:{cor}">Saúde do cartão: {escape(s.get("titulo", ""))}</b>'
            f'<ul style="margin:6px 0;padding-left:4px">{itens}</ul>'
            f'<small style="color:#666">{escape(" · ".join(nums))}</small></div>')


def html(r):
    t = r.get("totais", {})
    st_txt, st_cls = STATUS_TXT.get(r.get("status"), (r.get("status"), "erro"))
    msgs = "".join(f'<li class="m-{escape(m["nivel"])}">{escape(m["texto"])}</li>' for m in r.get("mensagens", [])
                   if not (r.get("saude") and m["texto"].lower().startswith("saúde do cartão"))) or "<li>Nenhuma observação.</li>"
    linhas = []
    for a in r.get("arquivos", []):
        m = a.get("midia") or {}
        ver = a.get("verificado") or []
        ok = bool(ver) and all(ver) and not a.get("erro")
        if a.get("defeito"):
            ok = False
            a = dict(a, erro="cópia ok, mas o clipe tem defeito de gravação: " + a["defeito"])
        linhas.append(
            "<tr class='{}'><td>{}</td><td class='n'>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td>{}</td><td class='h'>{}</td><td>{}</td></tr>".format(
                "" if ok else "ruim", escape(a["rel"]), bytes_legivel(a["tamanho"]),
                duracao_legivel(m["duracao"]) if m.get("duracao") else "",
                escape(str(m.get("codec") or "")), escape(str(m.get("resolucao") or "")),
                escape(str(m.get("fps") or "")), escape(str(m.get("timecode") or "")),
                escape(a.get("hash") or ""), "✔" if ok else ("⚠ " if a.get("defeito") else "✖ ") + escape(a.get("erro") or "não verificado"),
            ))
    destinos = "".join(f"<li>{escape(d['caminho'])} — {d['verificados']} de {t.get('arquivos', 0)} arquivos conferidos</li>" for d in r.get("destinos", []))
    cam = r.get("camera_detectada") or {}
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>Relatório {escape(r.get('trabalho') or '')} {escape(r.get('camera') or '')} {escape(r.get('pasta_cartao') or '')}</title>
<style>
body{{font-family:-apple-system,Segoe UI,Roboto,Arial,sans-serif;color:#1d1d1f;margin:32px;font-size:13px}}
h1{{font-size:20px;margin:0 0 4px}} .sub{{color:#666;margin-bottom:16px}}
.status{{padding:12px 16px;border-radius:8px;font-weight:700;font-size:16px;margin:12px 0}}
.status.ok{{background:#e3f6e8;color:#11632d}} .status.aviso{{background:#fff4d6;color:#7a5200}} .status.erro{{background:#fde4e2;color:#9b1c13}}
.grid{{display:grid;grid-template-columns:repeat(4,1fr);gap:8px 24px;margin:12px 0}}
.grid div span{{display:block;color:#777;font-size:11px;text-transform:uppercase;letter-spacing:.04em}}
.grid div b{{font-size:14px}}
ul{{padding-left:18px}} li{{margin:3px 0}} .m-erro{{color:#9b1c13;font-weight:600}} .m-aviso{{color:#7a5200}} .m-ok{{color:#11632d}}
table{{border-collapse:collapse;width:100%;font-size:11px;margin-top:8px}}
th,td{{border-bottom:1px solid #e5e5e5;padding:4px 6px;text-align:left;vertical-align:top}} th{{background:#f5f5f7}}
td.n{{text-align:right;white-space:nowrap}} td.h{{font-family:Menlo,Consolas,monospace;font-size:10px;color:#555}}
tr.ruim td{{background:#fde4e2}}
.porque{{border-left:4px solid #e0a000;background:#fffaf0;padding:8px 14px;margin:-4px 0 12px;border-radius:0 8px 8px 0}}
.porque ul{{margin:4px 0}}
.ass{{margin-top:40px;display:flex;gap:60px}} .ass div{{border-top:1px solid #999;padding-top:4px;width:240px;color:#666}}
@media print{{body{{margin:12mm}} .noprint{{display:none}}}}
</style></head><body>
<button class="noprint" onclick="window.print()" style="float:right;padding:8px 14px">Imprimir / Salvar PDF</button>
<h1>Relatório de descarga — {escape(r.get('trabalho') or '')}</h1>
<div class="sub">{escape(r.get('camera') or '')} · pasta {escape(r.get('pasta_cartao') or '')}</div>
<div class="status {st_cls}">{st_txt}</div>
{_porque(r)}
<div class="grid">
<div><span>Trabalho</span><b>{escape(r.get('trabalho') or '')}</b></div>
<div><span>Câmera</span><b>{escape(r.get('camera') or '')}</b></div>
<div><span>Responsável</span><b>{escape(r.get('responsavel') or '')}</b></div>
<div><span>Câmera detectada</span><b>{escape(cam.get('fabricante', ''))}</b><br><small>{escape(cam.get('detalhe', ''))}</small></div>
<div><span>Arquivos</span><b>{t.get('arquivos', 0)}</b> ({t.get('clipes', 0)} clipes, {t.get('fotos', 0)} fotos)</div>
<div><span>Tamanho</span><b>{bytes_legivel(t.get('bytes', 0))}</b></div>
<div><span>Duração de material</span><b>{duracao_legivel(t.get('duracao_midia_seg', 0))}</b></div>
<div><span>Checksum</span><b>{ALG_TXT.get(r.get('algoritmo'), r.get('algoritmo'))}</b></div>
<div><span>Início</span><b>{escape((r.get('inicio') or '')[:19].replace('T', ' '))}</b></div>
<div><span>Fim</span><b>{escape((r.get('fim') or '')[:19].replace('T', ' '))}</b></div>
</div>
{_bloco_saude(r.get('saude'))}
<p><b>Origem:</b> {escape(r.get('fonte') or '')} &nbsp; <b>Máquina:</b> {escape(r.get('maquina') or '')}</p>
<p><b>Destinos:</b></p><ul>{destinos}</ul>
{('<p><b>Observações:</b> ' + escape(r['observacoes']) + '</p>') if r.get('observacoes') else ''}
<h3>Verificações</h3><ul>{msgs}</ul>
<h3>Arquivos</h3>
<table><tr><th>Arquivo</th><th>Tamanho</th><th>Duração</th><th>Codec</th><th>Resolução</th><th>FPS</th><th>Timecode</th><th>Checksum</th><th>Cópia</th></tr>
{''.join(linhas)}</table>
<div class="ass"><div>Responsável pela descarga</div><div>Conferido por</div></div>
<p style="color:#999;margin-top:24px;font-size:10px">{NOME_APP} {VERSAO} · id {escape(r.get('id') or '')}</p>
</body></html>"""


def csv_arquivos(r):
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["arquivo", "origem_no_cartao", "tipo", "bytes", "duracao_seg", "codec", "resolucao", "fps", "timecode", "checksum", "algoritmo", "verificado", "erro"])
    for a in r.get("arquivos", []):
        m = a.get("midia") or {}
        ver = a.get("verificado") or []
        w.writerow([a["rel"], a.get("origem", a["rel"]), a.get("tipo"), a["tamanho"], _num(m["duracao"]) if m.get("duracao") else "",
                    m.get("codec", ""), m.get("resolucao", ""), m.get("fps", ""), m.get("timecode", ""),
                    a.get("hash", ""), r.get("algoritmo"), "sim" if ver and all(ver) and not a.get("erro") else "NAO",
                    a.get("erro", "")])
    return buf.getvalue()


CAB_LOG = ["inicio", "fim", "status", "trabalho", "camera", "pasta_cartao", "responsavel",
           "camera_detectada", "arquivos", "clipes", "gb", "duracao_material", "algoritmo", "maquina", "observacoes", "id"]


def anexar_log_csv(caminho, r):
    """Uma linha por cartão no log geral do trabalho (abre no Excel)."""
    t = r.get("totais", {})
    novo = not os.path.exists(caminho)
    with open(caminho, "a", encoding="utf-8-sig" if novo else "utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";")
        if novo:
            w.writerow(CAB_LOG)
        w.writerow([(r.get("inicio") or "")[:19].replace("T", " "), (r.get("fim") or "")[:19].replace("T", " "),
                    r.get("status"), r.get("trabalho"), r.get("camera"), r.get("pasta_cartao"),
                    r.get("responsavel"), (r.get("camera_detectada") or {}).get("fabricante", ""),
                    t.get("arquivos"), t.get("clipes"), _num(t.get("bytes", 0) / 1e9),
                    duracao_legivel(t.get("duracao_midia_seg", 0)), r.get("algoritmo"), r.get("maquina"),
                    r.get("observacoes"), r.get("id")])
