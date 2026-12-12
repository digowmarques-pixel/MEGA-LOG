"""Componentes visuais reaproveitados pelas telas."""
import threading

from PySide6.QtCore import QObject, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QSizePolicy, QVBoxLayout, QWidget)

from . import tema


# ------------------------------------------------------------------ formatação
def gb(b):
    b = b or 0
    if b >= 1e12:
        return f"{b / 1e12:.2f} TB".replace(".", ",")
    if b >= 1e9:
        return f"{b / 1e9:.1f} GB".replace(".", ",")
    if b >= 1e6:
        return f"{b / 1e6:.0f} MB"
    return f"{b / 1e3:.0f} KB"


def hms(s):
    s = int(round(s or 0))
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}"


def horas(s):
    return hms(s) if (s or 0) < 3600 else f"{s / 3600:.1f} h".replace(".", ",")


# ------------------------------------------------------------------ tarefas em segundo plano
class _Tarefa(QObject):
    pronto = Signal(object, object)


_ativas = set()


def em_segundo_plano(fn, callback, *args):
    """Roda fn(*args) numa thread e chama callback(resultado, erro) na interface."""
    t = _Tarefa()
    _ativas.add(t)

    def fim(res, err):
        _ativas.discard(t)
        callback(res, err)
    t.pronto.connect(fim)

    def rodar():
        try:
            r = fn(*args)
            t.pronto.emit(r, None)
        except Exception as e:  # noqa: BLE001
            t.pronto.emit(None, e)
    threading.Thread(target=rodar, daemon=True).start()


# ------------------------------------------------------------------ logo
def desenhar_logo(tam=1024):
    """Ícone Mega Log: cartão de memória com um check amarelo."""
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    k = tam / 256.0
    fundo = QPainterPath()
    fundo.addRoundedRect(QRectF(8 * k, 8 * k, 240 * k, 240 * k), 54 * k, 54 * k)
    p.fillPath(fundo, QColor("#121212"))
    p.setPen(QPen(QColor(tema.AMARELO), 5 * k))
    p.drawPath(fundo)
    # cartão SD
    c = QPainterPath()
    c.moveTo(78 * k, 52 * k)
    c.lineTo(160 * k, 52 * k)
    c.lineTo(184 * k, 76 * k)
    c.lineTo(184 * k, 204 * k)
    c.lineTo(72 * k, 204 * k)
    c.lineTo(72 * k, 58 * k)
    c.closeSubpath()
    p.setPen(QPen(QColor("#FFFFFF"), 7 * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(QColor("#1E1E1E"))
    p.drawPath(c)
    p.setPen(QPen(QColor("#FFFFFF"), 6 * k, Qt.SolidLine, Qt.RoundCap))
    for i in range(4):
        x = (96 + i * 20) * k
        p.drawLine(QPointF(x, 68 * k), QPointF(x, 94 * k))
    # check
    p.setPen(QPen(QColor(tema.AMARELO), 16 * k, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.setBrush(Qt.NoBrush)
    ck = QPainterPath()
    ck.moveTo(98 * k, 148 * k)
    ck.lineTo(122 * k, 172 * k)
    ck.lineTo(162 * k, 124 * k)
    p.drawPath(ck)
    p.end()
    return pm


# ------------------------------------------------------------------ blocos simples
def bloco():
    f = QFrame()
    f.setObjectName("bloco")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(18, 16, 18, 18)
    lay.setSpacing(12)
    return f, lay


def rotulo(txt, nome="rotulo"):
    l = QLabel(txt)
    l.setObjectName(nome)
    return l


class Pill(QLabel):
    def __init__(self, status="ok", texto=None):
        super().__init__()
        self.definir(status, texto)

    def definir(self, status, texto=None):
        cor = tema.COR_STATUS.get(status, tema.TEXTO2)
        self.setText(texto or tema.TXT_STATUS.get(status, status))
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumWidth(84)
        self.setStyleSheet(f"background: {tema.rgba(cor, 40)}; color: {cor}; border: 1px solid {tema.rgba(cor, 110)};"
                           f"border-radius: 10px; padding: 2px 10px; font-weight: 800; font-size: 11px;")


class PillSaude(Pill):
    def definir(self, nivel, texto=None):
        cor = tema.COR_SAUDE.get(nivel, tema.TEXTO2)
        self.setText(texto or tema.TXT_SAUDE.get(nivel, "—"))
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumWidth(92)
        self.setStyleSheet(f"background: {tema.rgba(cor, 40)}; color: {cor}; border: 1px solid {tema.rgba(cor, 110)};"
                           f"border-radius: 10px; padding: 2px 10px; font-weight: 800; font-size: 11px;")


class BlocoSaude(QFrame):
    """Quadro 'Saúde do cartão': veredito grande + motivos + números."""

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(6)
        topo = QHBoxLayout()
        self.icone = QLabel()
        self.icone.setFixedWidth(34)
        self.icone.setAlignment(Qt.AlignCenter)
        tl = QVBoxLayout()
        tl.setSpacing(0)
        self.rot = QLabel("SAÚDE DO CARTÃO")
        self.rot.setStyleSheet(f"color: {tema.TEXTO2}; font-size: 11px; font-weight: 800; letter-spacing: 1px; background: transparent;")
        self.titulo = QLabel()
        tl.addWidget(self.rot)
        tl.addWidget(self.titulo)
        topo.addWidget(self.icone)
        topo.addLayout(tl, 1)
        lay.addLayout(topo)
        self.motivos = QLabel()
        self.motivos.setWordWrap(True)
        self.motivos.setTextFormat(Qt.RichText)
        self.motivos.setStyleSheet("background: transparent; font-size: 12px;")
        lay.addWidget(self.motivos)
        self.numeros = QLabel()
        self.numeros.setWordWrap(True)
        self.numeros.setStyleSheet(f"background: transparent; color: {tema.TEXTO2}; font-size: 11px;")
        lay.addWidget(self.numeros)

    def definir(self, s):
        nivel = s.get("nivel", "ok")
        cor = tema.COR_SAUDE.get(nivel, tema.TEXTO2)
        self.setStyleSheet(f"BlocoSaude {{ background: {tema.rgba(cor, 22)}; border: 1px solid {tema.rgba(cor, 120)}; border-radius: 10px; }}")
        self.icone.setText(tema.ICONE_SAUDE.get(nivel, "?"))
        self.icone.setStyleSheet(f"color: {cor}; font-size: 24px; font-weight: 900; background: transparent;")
        self.titulo.setText(s.get("titulo", ""))
        self.titulo.setStyleSheet(f"color: {cor}; font-size: 16px; font-weight: 900; background: transparent;")
        from ..core import saude as _saude
        cores = {"ruim": tema.VERMELHO, "atencao": tema.LARANJA, "ok": tema.VERDE}
        icones = {"ruim": "✖", "atencao": "▲", "ok": "✔"}
        self.motivos.setText("<br>".join(
            f"<span style='color:{cores[x['nivel']]}; font-weight:900;'>{icones[x['nivel']]}</span>&nbsp; {x['texto']}"
            for x in _saude.lista_motivos(s)))
        m = s.get("medidas") or {}
        partes = []
        if m.get("modelo"):
            partes.append(m["modelo"])
        if m.get("capacidade"):
            partes.append(gb(m["capacidade"]))
        if m.get("sistema_arquivos_tipo"):
            partes.append(m["sistema_arquivos_tipo"])
        if m.get("velocidade_mb_s"):
            partes.append(f"leitura {m['velocidade_mb_s']:.0f} MB/s")
        partes.append("SMART: " + ("lido" if m.get("smart") else "não disponível"))
        self.numeros.setText("   ·   ".join(partes))


class Kpi(QFrame):
    def __init__(self, titulo, icone=""):
        super().__init__()
        self.setObjectName("bloco")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(2)
        t = QLabel(f"{icone}  {titulo}" if icone else titulo)
        t.setObjectName("rotulo")
        self.valor = QLabel("—")
        self.valor.setStyleSheet("font-size: 30px; font-weight: 800;")
        lay.addWidget(t)
        lay.addWidget(self.valor)

    def definir(self, txt, cor=None):
        self.valor.setText(str(txt))
        self.valor.setStyleSheet(f"font-size: 30px; font-weight: 800; color: {cor or tema.TEXTO};")


class ListaMensagens(QWidget):
    ICONE = {"erro": "✖", "aviso": "▲", "info": "i", "ok": "✔"}
    COR = {"erro": tema.VERMELHO, "aviso": tema.LARANJA, "info": tema.AZUL, "ok": tema.VERDE}

    def __init__(self):
        super().__init__()
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(6)

    def definir(self, msgs):
        while self.lay.count():
            w = self.lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        for m in msgs:
            cor = self.COR.get(m["nivel"], tema.TEXTO2)
            linha = QFrame()
            linha.setStyleSheet(f"QFrame {{ background: {tema.rgba(cor, 30)}; border-left: 4px solid {cor}; border-radius: 6px; }}")
            h = QHBoxLayout(linha)
            h.setContentsMargins(10, 8, 10, 8)
            ic = QLabel(self.ICONE.get(m["nivel"], "•"))
            ic.setFixedWidth(18)
            ic.setStyleSheet(f"color: {cor}; font-weight: 900; background: transparent; border: none;")
            ic.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
            tx = QLabel(m["texto"])
            tx.setWordWrap(True)
            tx.setTextInteractionFlags(Qt.TextSelectableByMouse)
            tx.setStyleSheet("background: transparent; border: none; font-size: 13px;")
            h.addWidget(ic)
            h.addWidget(tx, 1)
            self.lay.addWidget(linha)
        self.lay.addStretch(1)


# ------------------------------------------------------------------ cartão conectado
class CartaoTile(QFrame):
    clicado = Signal(str)

    def __init__(self, vol):
        super().__init__()
        self.vol = vol
        self.selecionado = False
        self.destaque = 0.0
        self.setFixedSize(QSize(200, 132))
        self.setCursor(Qt.PointingHandCursor)
        prova = vol["camera"].get("prova")
        self.setToolTip(vol["caminho"] + (f"\nCâmera reconhecida pela pasta {prova}" if prova
                                          else "\nNenhuma estrutura de câmera na raiz deste disco"))

    def mousePressEvent(self, e):
        self.clicado.emit(self.vol["caminho"])

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        fab = self.vol["camera"]["fabricante"]
        cor = QColor(tema.COR_MARCA.get(fab, "#777"))
        borda = QColor(tema.AMARELO) if self.selecionado else QColor(tema.BORDA)
        p.setPen(QPen(borda, 3 if self.selecionado else 1))
        p.setBrush(QColor("#2A2300" if self.selecionado else tema.PAINEL2))
        p.drawRoundedRect(r, 12, 12)
        # ícone de cartão
        ic = QPainterPath()
        x, y = r.left() + 16, r.top() + 16
        ic.moveTo(x, y)
        ic.lineTo(x + 26, y)
        ic.lineTo(x + 34, y + 8)
        ic.lineTo(x + 34, y + 42)
        ic.lineTo(x, y + 42)
        ic.closeSubpath()
        p.setPen(Qt.NoPen)
        p.setBrush(cor)
        p.drawPath(ic)
        p.setBrush(QColor("#111"))
        for i in range(3):
            p.drawRect(QRectF(x + 5 + i * 8, y + 4, 4, 9))
        # marca
        p.setPen(cor)
        f = QFont(self.font())
        f.setBold(True)
        f.setPointSizeF(max(self.font().pointSizeF(), 9) * 0.95)
        p.setFont(f)
        p.drawText(QRectF(x + 46, y - 2, r.width() - 70, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   tema.NOME_MARCA.get(fab, fab.upper()))
        f2 = QFont(self.font())
        f2.setPointSizeF(f.pointSizeF() * 0.85)
        p.setFont(f2)
        p.setPen(QColor(tema.TEXTO2))
        p.drawText(QRectF(x + 46, y + 18, r.width() - 70, 20), Qt.AlignLeft | Qt.AlignVCenter,
                   gb(self.vol["usado"]) + " usados")
        # nome do volume
        f3 = QFont(self.font())
        f3.setBold(True)
        f3.setPointSizeF(f.pointSizeF() * 1.1)
        p.setFont(f3)
        p.setPen(QColor(tema.TEXTO))
        nome = p.fontMetrics().elidedText(self.vol["nome"], Qt.ElideMiddle, int(r.width() - 32))
        p.drawText(QRectF(r.left() + 16, r.bottom() - 52, r.width() - 32, 24), Qt.AlignLeft | Qt.AlignVCenter, nome)
        # barra de uso
        tot = max(self.vol["total"], 1)
        bar = QRectF(r.left() + 16, r.bottom() - 20, r.width() - 32, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#333"))
        p.drawRoundedRect(bar, 3, 3)
        p.setBrush(cor)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * min(self.vol["usado"] / tot, 1), 6), 3, 3)
        if self.vol.get("ocupado"):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 150))
            p.drawRoundedRect(r, 12, 12)
            p.setPen(QColor(tema.AMARELO))
            p.setFont(f)
            p.drawText(r, Qt.AlignCenter, "⏳ EM CÓPIA")
        elif self.selecionado:
            p.setBrush(QColor(tema.AMARELO))
            p.drawEllipse(QPointF(r.right() - 18, r.top() + 18), 10, 10)
            p.setPen(QPen(QColor("#111"), 2.5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            ck = QPainterPath()
            ck.moveTo(r.right() - 23, r.top() + 18)
            ck.lineTo(r.right() - 19, r.top() + 22)
            ck.lineTo(r.right() - 13, r.top() + 14)
            p.setBrush(Qt.NoBrush)
            p.drawPath(ck)
        p.end()


# ------------------------------------------------------------------ indicador de passos
class BarraEtapas(QWidget):
    """① ─── ② ─── ③ com o passo atual em amarelo e os concluídos com ✔."""

    def __init__(self, nomes):
        super().__init__()
        self.nomes = nomes
        self.atual = 0
        self.setMinimumHeight(64)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def definir(self, atual):
        self.atual = atual
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        n = len(self.nomes)
        w = self.width()
        passo = w / n
        cy = 20
        for i, nome in enumerate(self.nomes):
            cx = passo * i + passo / 2
            if i < n - 1:
                p.setPen(QPen(QColor(tema.AMARELO if i < self.atual else "#333"), 3))
                p.drawLine(QPointF(cx + 22, cy), QPointF(cx + passo - 22, cy))
            feito, ativo = i < self.atual, i == self.atual
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(tema.VERDE if feito else tema.AMARELO if ativo else "#2A2A2A"))
            p.drawEllipse(QPointF(cx, cy), 17, 17)
            f = QFont(self.font())
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#111" if (feito or ativo) else "#777"))
            p.drawText(QRectF(cx - 17, cy - 17, 34, 34), Qt.AlignCenter, "✔" if feito else str(i + 1))
            p.setPen(QColor(tema.TEXTO if ativo else tema.TEXTO2))
            p.drawText(QRectF(cx - passo / 2, cy + 22, passo, 22), Qt.AlignCenter, nome)
        p.end()


# ------------------------------------------------------------------ barra de progresso
class Progresso(QWidget):
    def __init__(self):
        super().__init__()
        self.valor = 0.0
        self.cor = QColor(tema.AMARELO)
        self.setFixedHeight(12)

    def definir(self, v, cor=None):
        self.valor = max(0.0, min(1.0, v))
        if cor:
            self.cor = QColor(cor)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2A2A2A"))
        p.drawRoundedRect(r, 6, 6)
        if self.valor > 0:
            p.setBrush(self.cor)
            p.drawRoundedRect(QRectF(0, 0, max(12, r.width() * self.valor), r.height()), 6, 6)
        p.end()


class Fases(QWidget):
    """Copiar → Verificar → Metadados → Relatório, com a fase atual destacada."""
    ETAPAS = [("copiando", "Copiar"), ("verificando", "Verificar"), ("metadados", "Checar clipes"), ("saude", "Saúde"),
              ("concluido", "Relatório")]

    def __init__(self):
        super().__init__()
        self.fase = "preparando"
        self.status = "em_andamento"
        self.setFixedHeight(26)

    def definir(self, fase, status, checar_clipes=True):
        self.fase, self.status = fase, status
        self.rotulos = {"metadados": "Checar clipes" if checar_clipes else "Ler clipes"}
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        chaves = [k for k, _ in self.ETAPAS]
        idx = chaves.index(self.fase) if self.fase in chaves else -1
        w = self.width() / len(self.ETAPAS)
        f = QFont(self.font())
        f.setPointSizeF(self.font().pointSizeF() * 0.9)
        f.setBold(True)
        p.setFont(f)
        for i, (chave, nome) in enumerate(self.ETAPAS):
            nome = getattr(self, "rotulos", {}).get(chave, nome)
            fim = self.fase == "concluido"
            if fim:
                cor = tema.COR_STATUS.get(self.status, tema.VERDE)
            elif i < idx:
                cor = tema.VERDE
            elif i == idx:
                cor = tema.AMARELO
            else:
                cor = "#4A4A4A"
            x = w * i
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(cor))
            p.drawEllipse(QPointF(x + 8, 13), 5, 5)
            p.setPen(QColor(cor if (i <= idx or fim) else "#666"))
            p.drawText(QRectF(x + 18, 0, w - 18, 26), Qt.AlignLeft | Qt.AlignVCenter, nome)
        p.end()


# ------------------------------------------------------------------ gráfico de barras
class GraficoBarras(QWidget):
    """Barras horizontais: rótulo, barra proporcional, valor."""

    def __init__(self, titulo):
        super().__init__()
        self.titulo = titulo
        self.itens = []  # (rotulo, valor, texto)
        self.setMinimumHeight(120)

    def definir(self, itens):
        self.itens = itens
        self.setMinimumHeight(40 + 30 * max(len(itens), 1))
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        f = QFont(self.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(tema.TEXTO2))
        p.drawText(QRectF(0, 0, self.width(), 24), Qt.AlignLeft | Qt.AlignVCenter, self.titulo)
        p.setFont(self.font())
        if not self.itens:
            p.drawText(QRectF(0, 30, self.width(), 24), Qt.AlignLeft, "Sem dados ainda.")
            p.end()
            return
        mx = max(v for _, v, _ in self.itens) or 1
        lw, vw = 90, 110
        bw = max(self.width() - lw - vw - 10, 20)
        for i, (rot, v, txt) in enumerate(self.itens):
            y = 32 + i * 30
            p.setPen(QColor(tema.TEXTO))
            p.drawText(QRectF(0, y, lw - 8, 22), Qt.AlignLeft | Qt.AlignVCenter,
                       p.fontMetrics().elidedText(rot, Qt.ElideRight, lw - 8))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#262626"))
            p.drawRoundedRect(QRectF(lw, y + 4, bw, 14), 4, 4)
            p.setBrush(QBrush(QColor(tema.AMARELO)))
            p.drawRoundedRect(QRectF(lw, y + 4, max(6, bw * v / mx), 14), 4, 4)
            p.setPen(QColor(tema.TEXTO2))
            p.drawText(QRectF(lw + bw + 10, y, vw, 22), Qt.AlignLeft | Qt.AlignVCenter, txt)
        p.end()


class BarraStatus(QWidget):
    """Barrinha empilhada verde/laranja/vermelho para a tabela de trabalhos."""

    def __init__(self, st):
        super().__init__()
        self.st = st
        self.setMinimumWidth(90)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        tot = max(sum(self.st.values()), 1)
        r = QRectF(4, self.height() / 2 - 4, self.width() - 8, 8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2A2A2A"))
        p.drawRoundedRect(r, 4, 4)
        x = r.left()
        for chave, cor in (("ok", tema.VERDE), ("aviso", tema.LARANJA), ("erro", tema.VERMELHO)):
            n = self.st.get(chave, 0) + (self.st.get("cancelado", 0) + self.st.get("em_andamento", 0) if chave == "erro" else 0)
            w = r.width() * n / tot
            if w:
                p.setBrush(QColor(cor))
                p.drawRect(QRectF(x, r.top(), w, r.height()))
                x += w
        p.end()
