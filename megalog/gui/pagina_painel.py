"""Tela Painel: status de todos os trabalhos e cartões gravados no NAS."""
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFrame, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout,
                               QWidget)

from ..core import config, painel
from . import acoes, tema
from .widgets import (BarraStatus, GraficoBarras, Kpi, ListaMensagens, Pill, PillSaude, bloco, em_segundo_plano, gb, hms,
                      horas, rotulo)


def _item(txt, alinhar=None, dado=None):
    it = QTableWidgetItem(str(txt if txt is not None else ""))
    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
    if alinhar:
        it.setTextAlignment(alinhar)
    if dado is not None:
        it.setData(Qt.UserRole, dado)
    return it


def _tabela(colunas):
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.setShowGrid(False)
    t.setWordWrap(False)
    t.horizontalHeader().setHighlightSections(False)
    t.verticalHeader().setDefaultSectionSize(36)
    return t


class PaginaPainel(QWidget):
    def __init__(self):
        super().__init__()
        self.dados = None
        self.carregando = False
        conteudo = QWidget()
        col = QVBoxLayout(conteudo)
        col.setContentsMargins(28, 24, 28, 24)
        col.setSpacing(16)

        topo = QHBoxLayout()
        tl = QVBoxLayout()
        t = QLabel("Painel")
        t.setObjectName("titulo")
        self.sub = QLabel("Carregando…")
        self.sub.setObjectName("subtitulo")
        tl.addWidget(t)
        tl.addWidget(self.sub)
        topo.addLayout(tl, 1)
        self.busca = QLineEdit()
        self.busca.setPlaceholderText("🔍  Onde está o clipe?  ex.: C0042, DJI_0123")
        self.busca.setMinimumWidth(320)
        self.busca.returnPressed.connect(self._buscar)
        bt_b = QPushButton("Buscar")
        bt_b.clicked.connect(self._buscar)
        bt_at = QPushButton("↻  Atualizar")
        bt_at.clicked.connect(lambda: self.carregar(True))
        topo.addWidget(self.busca)
        topo.addWidget(bt_b)
        topo.addWidget(bt_at)
        col.addLayout(topo)

        kp = QHBoxLayout()
        kp.setSpacing(12)
        self.k_trab = Kpi("Trabalhos", "🎬")
        self.k_cart = Kpi("Cartões descarregados", "💾")
        self.k_vol = Kpi("Volume no NAS", "🗄")
        self.k_hor = Kpi("Horas de material", "⏱")
        self.k_prob = Kpi("Problemas", "⚠")
        for k in (self.k_trab, self.k_cart, self.k_vol, self.k_hor, self.k_prob):
            kp.addWidget(k)
        col.addLayout(kp)

        meio = QHBoxLayout()
        meio.setSpacing(16)
        bt, lt = bloco()
        lt.addWidget(rotulo("TRABALHOS", "secao"))
        lt.addWidget(rotulo("Clique em um trabalho para ver os gráficos e filtrar os cartões."))
        self.tab_trab = _tabela(["Trabalho", "Cartões", "Volume", "Material", "Status", "Última descarga"])
        self.tab_trab.setMinimumHeight(220)
        h = self.tab_trab.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.Stretch)
        for i in (1, 2, 3, 5):
            h.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.Fixed)
        self.tab_trab.setColumnWidth(4, 130)
        self.tab_trab.itemSelectionChanged.connect(self._trabalho_escolhido)
        lt.addWidget(self.tab_trab)
        graf = QHBoxLayout()
        self.g_cam = GraficoBarras("Volume por câmera")
        self.g_dia = GraficoBarras("Volume por data")
        graf.addWidget(self.g_cam)
        graf.addSpacing(20)
        graf.addWidget(self.g_dia)
        lt.addLayout(graf)
        meio.addWidget(bt, 3)

        ba, la = bloco()
        la.addWidget(rotulo("ALERTAS", "secao"))
        self.alertas = ListaMensagens()
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(self.alertas)
        sa.setMinimumHeight(220)
        la.addWidget(sa, 1)
        meio.addWidget(ba, 2)
        col.addLayout(meio)

        bc, lc = bloco()
        hc = QHBoxLayout()
        hc.addWidget(rotulo("CARTÕES", "secao"))
        hc.addStretch(1)
        self.f_trab = QComboBox()
        self.f_trab.setMinimumWidth(220)
        self.f_status = QComboBox()
        self.f_status.addItem("Todos os status", "")
        for k in ("ok", "aviso", "erro", "em_andamento", "cancelado"):
            self.f_status.addItem(tema.TXT_STATUS[k].capitalize(), k)
        self.f_trab.currentIndexChanged.connect(self._desenhar_cartoes)
        self.f_status.currentIndexChanged.connect(self._desenhar_cartoes)
        hc.addWidget(self.f_trab)
        hc.addWidget(self.f_status)
        lc.addLayout(hc)
        lc.addWidget(rotulo("Dois cliques num cartão abrem o relatório."))
        self.tab_cart = _tabela(["Data", "Trabalho", "Câmera", "Pasta", "Clipes", "Volume", "Material", "Responsável", "Cópia", "Saúde do cartão"])
        self.tab_cart.setMinimumHeight(320)
        self.tab_cart.verticalHeader().setDefaultSectionSize(40)
        hh = self.tab_cart.horizontalHeader()
        for i in range(10):
            hh.setSectionResizeMode(i, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.tab_cart.cellDoubleClicked.connect(self._abrir_cartao)
        lc.addWidget(self.tab_cart)
        col.addWidget(bc)

        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(conteudo)
        sa.setFrameShape(QFrame.NoFrame)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(sa)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.carregar)
        self.timer.start(30000)

    # ------------------------------------------------------------
    def carregar(self, forcar=False):
        if self.carregando:
            return
        self.carregando = True
        self.sub.setText("Lendo os registros no NAS…")
        em_segundo_plano(painel.montar, self._carregado, config.carregar(), bool(forcar))

    def _carregado(self, p, err):
        self.carregando = False
        if err is not None or not p:
            self.sub.setText(f"Erro ao ler o NAS: {err}")
            return
        if p.get("erro"):
            self.sub.setText(p["erro"] + " Configure em Configurações.")
            self.dados = None
            return
        self.dados = p
        self.sub.setText(f"{p['raiz']}   ·   atualizado às {p['atualizado']}")
        cart = p["cartoes"]
        nerr = sum(1 for a in p["alertas"] if a["nivel"] == "erro")
        self.k_trab.definir(len(p["trabalhos"]))
        self.k_cart.definir(len(cart))
        self.k_vol.definir(gb(sum(c["bytes"] for c in cart)))
        self.k_hor.definir(horas(sum(c["duracao"] for c in cart)))
        self.k_prob.definir(nerr, tema.VERMELHO if nerr else tema.VERDE)

        sel = self._trabalho_sel()
        self.tab_trab.blockSignals(True)
        self.tab_trab.setRowCount(len(p["trabalhos"]))
        for i, t in enumerate(p["trabalhos"]):
            nome = t["trabalho"] + ("   (sem log)" if t.get("sem_log") else "")
            self.tab_trab.setItem(i, 0, _item(nome, dado=t["trabalho"]))
            self.tab_trab.setItem(i, 1, _item(t["cartoes"], Qt.AlignRight | Qt.AlignVCenter))
            self.tab_trab.setItem(i, 2, _item(gb(t["bytes"]), Qt.AlignRight | Qt.AlignVCenter))
            self.tab_trab.setItem(i, 3, _item(horas(t["duracao"]), Qt.AlignRight | Qt.AlignVCenter))
            self.tab_trab.setCellWidget(i, 4, BarraStatus(t["status"]))
            self.tab_trab.setItem(i, 5, _item((t.get("ultimo") or "")[:16].replace("T", " ")))
            if t["trabalho"] == sel:
                self.tab_trab.selectRow(i)
        self.tab_trab.blockSignals(False)

        self.alertas.definir(p["alertas"] or [{"nivel": "ok", "texto": "Nenhum alerta. Tudo em ordem."}])
        atual = self.f_trab.currentData()
        self.f_trab.blockSignals(True)
        self.f_trab.clear()
        self.f_trab.addItem("Todos os trabalhos", "")
        for t in p["trabalhos"]:
            self.f_trab.addItem(t["trabalho"], t["trabalho"])
        i = self.f_trab.findData(atual)
        self.f_trab.setCurrentIndex(max(i, 0))
        self.f_trab.blockSignals(False)
        self._graficos()
        self._desenhar_cartoes()

    def _trabalho_sel(self):
        it = self.tab_trab.item(self.tab_trab.currentRow(), 0) if self.tab_trab.currentRow() >= 0 else None
        return it.data(Qt.UserRole) if it else ""

    def _trabalho_escolhido(self):
        t = self._trabalho_sel()
        i = self.f_trab.findData(t)
        if i >= 0:
            self.f_trab.setCurrentIndex(i)
        self._graficos()

    def _graficos(self):
        if not self.dados:
            return
        t = self._trabalho_sel()
        tr = [x for x in self.dados["trabalhos"] if not t or x["trabalho"] == t]
        por_cam, por_dia = {}, {}
        for x in tr:
            for dst, src in ((por_cam, x["por_camera"]), (por_dia, x["por_data"])):
                for k, v in src.items():
                    a = dst.setdefault(k, {"bytes": 0, "duracao": 0, "cartoes": 0})
                    for c in a:
                        a[c] += v[c]
        fmt = lambda d: [(k, v["bytes"], f"{gb(v['bytes'])} · {v['cartoes']} cart.") for k, v in sorted(d.items())]
        self.g_cam.titulo = f"Volume por câmera — {t or 'todos os trabalhos'}"
        self.g_dia.titulo = f"Volume por data — {t or 'todos os trabalhos'}"
        self.g_cam.definir(fmt(por_cam))
        self.g_dia.definir(fmt(por_dia))

    def _desenhar_cartoes(self):
        if not self.dados:
            return
        ft, fs = self.f_trab.currentData(), self.f_status.currentData()
        lista = [c for c in self.dados["cartoes"] if (not ft or c["trabalho"] == ft) and (not fs or c["status"] == fs)][:500]
        self.tab_cart.setRowCount(len(lista))
        for i, c in enumerate(lista):
            vals = [(c.get("inicio") or "")[:16].replace("T", " "), c["trabalho"], c["camera"],
                    c["pasta_cartao"], c["clipes"], gb(c["bytes"]), hms(c["duracao"]), c["responsavel"]]
            for j, v in enumerate(vals):
                al = Qt.AlignRight | Qt.AlignVCenter if j in (4, 5, 6) else None
                it = _item(v, al, c["id"] if j == 0 else None)
                dica = "\n".join(c.get("erros", []) + c.get("avisos", []))
                if dica:
                    it.setToolTip(dica)
                self.tab_cart.setItem(i, j, it)
            w = QWidget()
            h = QHBoxLayout(w)
            h.setContentsMargins(4, 0, 4, 0)
            h.addWidget(Pill(c["status"]))
            h.addStretch(1)
            self.tab_cart.setCellWidget(i, 8, w)
            w2 = QWidget()
            h2 = QHBoxLayout(w2)
            h2.setContentsMargins(4, 0, 4, 0)
            ps = PillSaude(c.get("saude") or "", None if c.get("saude") else "—")
            ps.setToolTip("\n".join(c.get("saude_motivos") or []))
            h2.addWidget(ps)
            h2.addStretch(1)
            self.tab_cart.setCellWidget(i, 9, w2)

    def _abrir_cartao(self, linha, _col):
        it = self.tab_cart.item(linha, 0)
        if it:
            reg = painel.registro_por_id(config.carregar(), it.data(Qt.UserRole))
            acoes.abrir_relatorio(reg)

    # ------------------------------------------------------------ busca
    def _buscar(self):
        termo = self.busca.text().strip()
        if len(termo) < 2:
            return
        em_segundo_plano(painel.buscar, lambda r, e: self._mostrar_busca(termo, r or []), config.carregar(), termo)

    def _mostrar_busca(self, termo, res):
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Busca: {termo}")
        dlg.resize(1000, 520)
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel(f"<b>{len(res)}</b> arquivo(s) encontrados para “{termo}”. Dois cliques abrem a pasta no NAS."))
        t = _tabela(["Arquivo", "Trabalho", "Câmera", "Data", "Pasta do cartão"])
        t.setRowCount(len(res))
        for i, r in enumerate(res):
            for j, v in enumerate((r["arquivo"], r["trabalho"], r["camera"], r["data"], r["pasta_cartao"])):
                t.setItem(i, j, _item(v, dado=r["caminho"] if j == 0 else None))
        t.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        t.cellDoubleClicked.connect(lambda l, c: acoes.abrir_pasta(os.path.dirname(t.item(l, 0).data(Qt.UserRole))))
        lay.addWidget(t)
        dlg.exec()
