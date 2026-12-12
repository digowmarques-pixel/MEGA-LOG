"""Tela Descarregar: 1) cartão  2) informações  3) copiar e verificar."""
import os

from PySide6.QtCore import QSettings, Qt, QTimer, Signal
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QCompleter, QFileDialog, QFrame, QGridLayout,
                               QHBoxLayout, QLabel, QLineEdit, QComboBox, QMessageBox, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ..core import config, ingest, painel, sistema, volumes
from . import acoes, tema
from .fluxo import FlowLayout
from .tema import rgba
from .widgets import (BarraEtapas, BlocoSaude, CartaoTile, Fases, ListaMensagens, Pill, Progresso, bloco, em_segundo_plano,
                      gb, hms, rotulo)


def _scroll(widget):
    sa = QScrollArea()
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidgetResizable(True)
    sa.setWidget(widget)
    sa.setFrameShape(QFrame.NoFrame)
    return sa


# ======================================================================= cartão da descarga (direita)
class JobCard(QFrame):
    pedir_ejetar = Signal(str)

    def __init__(self, gerente, job_id):
        super().__init__()
        self.gerente, self.id = gerente, job_id
        self.final_mostrado = False
        self.setObjectName("bloco")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 16)
        lay.setSpacing(8)
        topo = QHBoxLayout()
        self.titulo = QLabel()
        self.titulo.setStyleSheet("font-size: 15px; font-weight: 800;")
        self.titulo.setMinimumWidth(10)
        self.titulo.setWordWrap(True)
        self.pill = Pill("em_andamento", "COPIANDO")
        self.pill.setStyleSheet(f"background: {rgba(tema.AMARELO, 40)}; color: {tema.AMARELO}; border: 1px solid {rgba(tema.AMARELO, 110)};"
                                "border-radius: 10px; padding: 2px 10px; font-weight: 800; font-size: 11px;")
        topo.addWidget(self.titulo, 1)
        topo.addWidget(self.pill, 0, Qt.AlignTop)
        lay.addLayout(topo)
        self.origem = rotulo("")
        lay.addWidget(self.origem)
        self.fases = Fases()
        lay.addWidget(self.fases)
        linha = QHBoxLayout()
        self.pct = QLabel("0%")
        self.pct.setStyleSheet("font-size: 28px; font-weight: 800;")
        self.det = QLabel("")
        self.det.setObjectName("dica")
        linha.addWidget(self.pct)
        linha.addSpacing(10)
        linha.addWidget(self.det, 1)
        lay.addLayout(linha)
        self.barra = Progresso()
        lay.addWidget(self.barra)
        self.atual = rotulo("")
        self.atual.setMinimumWidth(10)
        self.origem.setWordWrap(True)
        lay.addWidget(self.atual)
        self.banner = QLabel()
        self.banner.setWordWrap(True)
        self.banner.hide()
        lay.addWidget(self.banner)
        self.porque = QLabel("POR QUÊ:")
        self.porque.setStyleSheet(f"color: {tema.TEXTO2}; font-size: 11px; font-weight: 800; letter-spacing: 1px;")
        self.porque.hide()
        lay.addWidget(self.porque)
        self.saude = BlocoSaude()
        self.saude.hide()
        lay.addWidget(self.saude)
        self.msgs = ListaMensagens()
        lay.addWidget(self.msgs)
        self.bt_cancelar = QPushButton("Cancelar")
        self.bt_cancelar.setObjectName("perigo")
        self.bt_cancelar.clicked.connect(self._cancelar)
        self.bt_rel = QPushButton("📄  Relatório")
        self.bt_pasta = QPushButton("📁  Abrir pasta")
        self.bt_ejetar = QPushButton("⏏  Ejetar cartão")
        self.bt_detalhes = QPushButton()
        self.bt_detalhes.setObjectName("link")
        for b in (self.bt_rel, self.bt_pasta, self.bt_ejetar):
            b.hide()
        self.bt_rel.clicked.connect(self._relatorio)
        self.bt_pasta.clicked.connect(self._pasta)
        self.bt_ejetar.clicked.connect(lambda: self.pedir_ejetar.emit(self.fonte))
        self.bt_detalhes.clicked.connect(self._alternar)
        self.bt_detalhes.hide()
        self.detalhes_abertos = False
        lay.addWidget(self.bt_detalhes, 0, Qt.AlignLeft)
        caixa = QWidget()
        bts = FlowLayout(caixa, 8)
        for b in (self.bt_cancelar, self.bt_rel, self.bt_pasta, self.bt_ejetar):
            bts.addWidget(b)
        lay.addWidget(caixa)
        self.estado = {}
        self.fonte = ""

    def _job(self):
        return self.gerente.jobs.get(self.id)

    def _cancelar(self):
        if QMessageBox.question(self, "Cancelar descarga", "Cancelar esta descarga?\n\nO cartão NÃO deve ser formatado.") == QMessageBox.Yes:
            self.gerente.cancelar(self.id)

    def _relatorio(self):
        j = self._job()
        if j:
            acoes.abrir_relatorio(j.registro or j.montar_registro())

    def _pasta(self):
        j = self._job()
        if j and getattr(j, "destinos", None):
            acoes.abrir_pasta(j.destinos[0])

    def _alternar(self):
        self.detalhes_abertos = not self.detalhes_abertos
        self._mostrar_msgs()

    def _mostrar_msgs(self):
        e = self.estado
        fim = e.get("fase") == "concluido"
        todas = [m for m in e.get("mensagens", [])
                 if not (e.get("saude") and m["texto"].lower().startswith("saúde do cartão"))]  # já está no quadro
        importantes = [m for m in todas if m["nivel"] in ("erro", "aviso")]
        if fim:
            visiveis = (importantes + [m for m in todas if m not in importantes]) if self.detalhes_abertos else importantes[:4]
            resto = len(todas) - len(visiveis)
            self.bt_detalhes.setVisible(resto > 0 or self.detalhes_abertos)
            self.bt_detalhes.setText("Ocultar detalhes" if self.detalhes_abertos else f"Ver todos os detalhes ({len(todas)})")
        else:
            visiveis = [m for m in importantes if m["nivel"] == "erro"]
            self.bt_detalhes.hide()
        self.msgs.definir(visiveis)

    def atualizar(self, e):
        """Retorna True quando a descarga acabou de terminar (para tocar o som)."""
        mudou_msgs = len(e.get("mensagens", [])) != len(self.estado.get("mensagens", []))
        self.estado = e
        self.fonte = e.get("fonte", "")
        self.titulo.setText(f"{e.get('trabalho')}  ›  {e.get('camera')}  ›  {e.get('pasta_cartao') or '…'}")
        self.origem.setText(f"Cartão: {e.get('fonte')}   ·   {e.get('total_arquivos', 0)} arquivos")
        self.fases.definir(e["fase"], e["status"], e.get("checar_clipes", False))
        fim = e["fase"] == "concluido"
        if not fim:
            pct = e["fase_feito"] / e["fase_total"] if e.get("fase_total") else 0
            self.pct.setText(f"{pct * 100:.0f}%")
            nome_fase = {"preparando": "Preparando", "escaneando": "Lendo o cartão", "copiando": "Copiando",
                         "verificando": "Conferindo as cópias",
                         "metadados": "Checando os clipes" if e.get("checar_clipes") else "Lendo os clipes",
                         "saude": "Checando a saúde do cartão"}.get(e["fase"], e["fase"])
            partes = [nome_fase]
            if e["fase"] in ("copiando", "verificando") and e.get("velocidade"):
                partes.append(f"{gb(e['velocidade'])}/s")
            if e.get("eta"):
                partes.append(f"falta {hms(e['eta'])}")
            self.det.setText("   ·   ".join(partes))
            self.barra.definir(pct)
            self.atual.setText(e.get("arquivo_atual") or "")
            if mudou_msgs:
                self._mostrar_msgs()
            return False
        if self.final_mostrado:
            if mudou_msgs:
                self._mostrar_msgs()
            return False
        # ---- terminou
        self.final_mostrado = True
        st = e["status"]
        cor = tema.COR_STATUS.get(st, tema.VERMELHO)
        texto = {"ok": "✔  TUDO CONFERE — PODE FORMATAR O CARTÃO",
                 "aviso": "▲  CÓPIAS CONFEREM — LEIA OS AVISOS ANTES DE FORMATAR",
                 "erro": "✖  ERRO — NÃO FORMATE O CARTÃO",
                 "cancelado": "■  CANCELADO — NÃO FORMATE O CARTÃO"}.get(st, st)
        self.banner.setText(texto)
        self.banner.setStyleSheet(f"background: {rgba(cor, 45)}; color: {cor}; border: 2px solid {cor}; border-radius: 10px;"
                                  "padding: 14px; font-size: 16px; font-weight: 900;")
        self.banner.show()
        self.porque.setVisible(st != "ok")
        if e.get("saude"):
            self.saude.definir(e["saude"])
            self.saude.show()
        self.pill.definir(st)
        for w in (self.pct, self.det, self.barra, self.atual, self.bt_cancelar):
            w.hide()
        self.bt_rel.show()
        self.bt_pasta.show()
        self.bt_ejetar.setVisible(st in ("ok", "aviso"))
        self._mostrar_msgs()
        return True


# ======================================================================= página
class PaginaIngest(QWidget):
    ir_config = Signal()

    def __init__(self, gerente):
        super().__init__()
        self.gerente = gerente
        self.cfg = config.carregar()
        self.settings = QSettings("Mega", "Mega Log")
        self.vols = []
        self.fonte = ""
        self.fonte_manual = None
        self.primeira_leitura = True
        self.pre = None
        self.seq = 0
        self.lendo_vols = False
        self.cards = {}

        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(28, 24, 28, 24)
        raiz.setSpacing(24)

        # ---------------- coluna esquerda
        esq = QWidget()
        col = QVBoxLayout(esq)
        col.setContentsMargins(0, 0, 8, 0)
        col.setSpacing(16)
        t = QLabel("Descarregar cartão")
        t.setObjectName("titulo")
        st = QLabel("Coloque o cartão no leitor: o Mega Log reconhece a câmera, copia para o NAS e confere arquivo por arquivo.")
        st.setObjectName("subtitulo")
        st.setWordWrap(True)
        col.addWidget(t)
        col.addWidget(st)

        self.banner_nas = QFrame()
        self.banner_nas.setObjectName("bannerNas")
        bl = QHBoxLayout(self.banner_nas)
        bl.setContentsMargins(16, 12, 16, 12)
        lb = QLabel("<b>Primeiro passo:</b> escolha a pasta do NAS onde os trabalhos ficam guardados.")
        lb.setWordWrap(True)
        bt_nas = QPushButton("Escolher pasta do NAS…")
        bt_nas.clicked.connect(self._escolher_nas)
        bl.addWidget(lb, 1)
        bl.addWidget(bt_nas)
        col.addWidget(self.banner_nas)

        self.etapas = BarraEtapas(["Escolha o cartão", "Preencha o log", "Copiar e verificar"])
        col.addWidget(self.etapas)

        # passo 1
        b1, l1 = bloco()
        h = QHBoxLayout()
        h.addWidget(rotulo("1   CARTÃO", "secao"))
        h.addStretch(1)
        bt_manual = QPushButton("Escolher pasta manualmente…")
        bt_manual.clicked.connect(self._escolher_manual)
        h.addWidget(bt_manual)
        l1.addLayout(h)
        self.area_tiles = QWidget()
        self.fluxo = FlowLayout(self.area_tiles, 12)
        l1.addWidget(self.area_tiles)
        self.vazio = QLabel("💾   Insira um cartão no leitor.\nEle aparece aqui sozinho, já com a câmera reconhecida.")
        self.vazio.setAlignment(Qt.AlignCenter)
        self.vazio.setStyleSheet(f"border: 2px dashed #3A3A3A; border-radius: 12px; padding: 26px; color: {tema.TEXTO2}; font-size: 15px;")
        l1.addWidget(self.vazio)
        col.addWidget(b1)

        # passo 2
        b2, l2 = bloco()
        l2.addWidget(rotulo("2   INFORMAÇÕES DO LOG", "secao"))
        g = QGridLayout()
        g.setHorizontalSpacing(14)
        g.setVerticalSpacing(6)
        self.trabalho = QComboBox()
        self.trabalho.setEditable(True)
        self.trabalho.setInsertPolicy(QComboBox.NoInsert)
        self.trabalho.lineEdit().setPlaceholderText("Nome do trabalho — ex.: COMERCIAL CAFÉ")
        comp = QCompleter([])
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        self.trabalho.setCompleter(comp)
        g.addWidget(rotulo("Trabalho"), 0, 0, 1, 3)
        g.addWidget(self.trabalho, 1, 0, 1, 3)
        g.addWidget(rotulo("Câmera"), 2, 0, 1, 3)
        self.linha_cams = QHBoxLayout()
        self.grupo_cam = QButtonGroup(self)
        self.grupo_cam.setExclusive(True)
        g.addLayout(self.linha_cams, 3, 0, 1, 3)
        self.responsavel = QLineEdit()
        self.responsavel.setPlaceholderText("Quem está descarregando")
        g.addWidget(rotulo("Responsável"), 4, 0, 1, 3)
        g.addWidget(self.responsavel, 5, 0, 1, 3)
        self.obs = QLineEdit()
        self.obs.setPlaceholderText("Observações (opcional) — ex.: cartão com aviso de erro na câmera")
        g.addWidget(rotulo("Observações"), 6, 0, 1, 3)
        g.addWidget(self.obs, 7, 0, 1, 3)
        l2.addLayout(g)
        col.addWidget(b2)

        # passo 3
        b3, l3 = bloco()
        h3 = QHBoxLayout()
        h3.addWidget(rotulo("3   CONFERÊNCIA", "secao"))
        h3.addStretch(1)
        self.lbl_conferindo = rotulo("")
        h3.addWidget(self.lbl_conferindo)
        l3.addLayout(h3)
        self.destino = QLabel()
        self.destino.setWordWrap(True)
        self.destino.setTextFormat(Qt.RichText)
        l3.addWidget(self.destino)
        self.resumo = QHBoxLayout()
        self.tiles_resumo = {}
        for chave, nome in (("camera", "Câmera detectada"), ("arquivos", "Arquivos"), ("clipes", "Clipes / fotos"), ("tamanho", "Tamanho")):
            f = QFrame()
            f.setStyleSheet(f"QFrame {{ background: #111; border-radius: 8px; }}")
            v = QVBoxLayout(f)
            v.setContentsMargins(12, 8, 12, 8)
            r = QLabel(nome)
            r.setObjectName("rotulo")
            r.setStyleSheet("background: transparent;")
            val = QLabel("—")
            val.setStyleSheet("font-size: 18px; font-weight: 800; background: transparent;")
            v.addWidget(r)
            v.addWidget(val)
            self.tiles_resumo[chave] = val
            self.resumo.addWidget(f)
        l3.addLayout(self.resumo)
        self.lista_msgs = ListaMensagens()
        l3.addWidget(self.lista_msgs)
        self.linha_retomar = QHBoxLayout()
        l3.addLayout(self.linha_retomar)
        self.chk_clipes = QCheckBox("Checar clipes com defeito (opcional, demora mais)")
        self.chk_clipes.setToolTip("Decodifica o início, o meio e o fim de cada vídeo para achar clipes que a câmera "
                                   "gravou corrompidos. Leva mais tempo em cartões grandes.")
        self.chk_clipes.setChecked(bool(config.carregar().get("checar_clipes", False)))
        self.chk_clipes.toggled.connect(lambda v: config.salvar({"checar_clipes": bool(v)}))
        l3.addWidget(self.chk_clipes)
        self.bt_iniciar = QPushButton("COPIAR E VERIFICAR")
        self.bt_iniciar.setObjectName("principal")
        self.bt_iniciar.setCursor(Qt.PointingHandCursor)
        self.bt_iniciar.clicked.connect(lambda: self._iniciar(None))
        self.motivo = QLabel()
        self.motivo.setObjectName("dica")
        self.motivo.setAlignment(Qt.AlignCenter)
        l3.addWidget(self.bt_iniciar)
        l3.addWidget(self.motivo)
        col.addStretch(1)

        # ---------------- coluna direita: conferência + descargas
        direita = QWidget()
        cd = QVBoxLayout(direita)
        cd.setContentsMargins(0, 0, 8, 0)
        cd.setSpacing(16)
        cd.addWidget(b3)
        dir_ = QFrame()
        dir_.setObjectName("bloco")
        cd.addWidget(dir_)
        cd.addStretch(1)
        dl = QVBoxLayout(dir_)
        dl.setContentsMargins(16, 16, 16, 16)
        hd = QHBoxLayout()
        hd.addWidget(rotulo("DESCARGAS", "secao"))
        hd.addStretch(1)
        self.lbl_contagem = rotulo("")
        hd.addWidget(self.lbl_contagem)
        dl.addLayout(hd)
        self.lista_jobs = QWidget()
        self.lay_jobs = QVBoxLayout(self.lista_jobs)
        self.lay_jobs.setContentsMargins(0, 0, 0, 0)
        self.lay_jobs.setSpacing(12)
        self.sem_jobs = QLabel("Nenhuma descarga ainda.\n\nAs descargas aparecem aqui com o progresso.\nDá para descarregar vários cartões ao mesmo tempo.")
        self.sem_jobs.setAlignment(Qt.AlignCenter)
        self.sem_jobs.setObjectName("dica")
        self.sem_jobs.setWordWrap(True)
        self.lay_jobs.addWidget(self.sem_jobs)
        dl.addWidget(self.lista_jobs)

        raiz.addWidget(_scroll(esq), 1)
        raiz.addWidget(_scroll(direita), 1)

        # ---------------- eventos
        self.debounce = QTimer(self)
        self.debounce.setSingleShot(True)
        self.debounce.setInterval(450)
        self.debounce.timeout.connect(self._prechecar)
        self.trabalho.editTextChanged.connect(self._mudou)
        self.responsavel.textChanged.connect(self._mudou)
        self.timer_vol = QTimer(self)
        self.timer_vol.timeout.connect(self.ler_volumes)
        self.timer_vol.start(2500)
        self.timer_jobs = QTimer(self)
        self.timer_jobs.timeout.connect(self._atualizar_jobs)
        self.timer_jobs.start(400)

        self.responsavel.setText(self.settings.value("responsavel", ""))
        self.aplicar_config()
        self.ler_volumes()
        self._atualizar_tela()

    # ------------------------------------------------------------ configuração
    def aplicar_config(self):
        self.cfg = config.carregar()
        nas_ok = bool(self.cfg.get("destino_nas")) and os.path.isdir(self.cfg["destino_nas"])
        self.banner_nas.setVisible(not nas_ok)
        atual = self.camera()
        for b in self.grupo_cam.buttons():
            self.grupo_cam.removeButton(b)
            b.deleteLater()
        while self.linha_cams.count():
            it = self.linha_cams.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for c in self.cfg.get("cameras", []):
            b = QPushButton(("🚁  " if "DRONE" in c.upper() else "🎥  ") + c)
            b.setObjectName("camera")
            b.setCheckable(True)
            b.setProperty("cam", c)
            b.setCursor(Qt.PointingHandCursor)
            b.setChecked(c == atual)
            self.grupo_cam.addButton(b)
            self.linha_cams.addWidget(b)
            b.clicked.connect(self._mudou)
        self.linha_cams.addStretch(1)
        self._carregar_trabalhos()

    def _carregar_trabalhos(self):
        def fim(lista, err):
            texto = self.trabalho.currentText()
            self.trabalho.blockSignals(True)
            self.trabalho.clear()
            self.trabalho.addItems(lista or [])
            self.trabalho.setEditText(texto or self.settings.value("trabalho", ""))
            self.trabalho.completer().setModel(self.trabalho.model())
            self.trabalho.blockSignals(False)
            self._mudou()
        em_segundo_plano(ingest.listar_trabalhos, fim, self.cfg.get("destino_nas"))

    def _escolher_nas(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta do NAS onde ficam os trabalhos", self.cfg.get("destino_nas") or "")
        if p:
            config.salvar({"destino_nas": p})
            self.aplicar_config()
            self.ler_volumes()

    def camera(self):
        b = self.grupo_cam.checkedButton()
        return b.property("cam") if b else ""

    # ------------------------------------------------------------ cartões conectados
    def ler_volumes(self):
        if self.lendo_vols:
            return
        self.lendo_vols = True
        em_segundo_plano(volumes.listar, self._volumes_lidos, config.destinos(self.cfg))

    def _volumes_lidos(self, vols, err):
        self.lendo_vols = False
        if err is not None:
            return
        antes = {v["caminho"] for v in self.vols}
        if self.fonte_manual and os.path.isdir(self.fonte_manual) and self.fonte_manual not in {v["caminho"] for v in vols}:
            from ..core import cameras
            vols.append({"nome": os.path.basename(self.fonte_manual.rstrip("/\\")) or self.fonte_manual,
                         "caminho": self.fonte_manual, "total": 0, "usado": 0,
                         "camera": cameras.deteccao_rapida(self.fonte_manual)})
        ocupados = {os.path.realpath(j.fonte) for j in self.gerente.jobs.values() if j.status == "em_andamento"}
        for v in vols:
            v["ocupado"] = os.path.realpath(v["caminho"]) in ocupados
        agora = {v["caminho"] for v in vols}
        mudou = agora != antes or any(v["ocupado"] != o.get("ocupado") for v, o in zip(vols, self.vols))
        self.vols = vols
        if self.fonte and self.fonte not in agora:
            self.fonte = ""
            self._mudou()
        novos = [v for v in vols if v["caminho"] not in antes and not v["ocupado"]
                 and v["camera"]["fabricante"] != "Desconhecida"]
        if novos and (not self.primeira_leitura or len(novos) == 1) and not self.fonte:
            self.selecionar(novos[0]["caminho"])
            mudou = True
        self.primeira_leitura = False
        if mudou:
            self._desenhar_tiles()

    def _desenhar_tiles(self):
        while self.fluxo.count():
            w = self.fluxo.takeAt(0).widget()
            if w:
                w.deleteLater()
        for v in self.vols:
            t = CartaoTile(v)
            t.selecionado = v["caminho"] == self.fonte
            t.clicado.connect(self.selecionar)
            self.fluxo.addWidget(t)
        self.vazio.setVisible(not self.vols)
        self.area_tiles.setVisible(bool(self.vols))
        self.area_tiles.updateGeometry()

    def selecionar(self, caminho):
        v = next((x for x in self.vols if x["caminho"] == caminho), None)
        if v and v.get("ocupado"):
            QMessageBox.information(self, "Cartão em cópia", "Este cartão já está sendo descarregado.")
            return
        self.fonte = caminho
        self._desenhar_tiles()
        self._mudou()

    def _escolher_manual(self):
        p = QFileDialog.getExistingDirectory(self, "Escolha a pasta RAIZ do cartão")
        if p:
            self.fonte_manual = p
            self.vols = [v for v in self.vols if v["caminho"] != p]
            self.lendo_vols = False
            em_segundo_plano(volumes.listar, lambda v, e: (self._volumes_lidos(v, e), self.selecionar(p)), config.destinos(self.cfg))

    # ------------------------------------------------------------ conferência automática
    def _dados(self):
        return {"fonte": self.fonte, "trabalho": self.trabalho.currentText(), "camera": self.camera(),
                "responsavel": self.responsavel.text(), "observacoes": self.obs.text()}

    def _mudou(self, *a):
        self.pre = None
        self._atualizar_tela()
        if self.fonte:
            self.lbl_conferindo.setText("conferindo…")
            self.debounce.start()

    def _prechecar(self):
        if not self.fonte:
            return
        self.seq += 1
        seq = self.seq
        dados, cfg = self._dados(), config.carregar()

        def fim(pre, err):
            if seq != self.seq:
                return  # resultado velho
            self.lbl_conferindo.setText("")
            if err is not None:
                self.pre = None
                self.lista_msgs.definir([{"nivel": "erro", "texto": f"Não consegui conferir: {err}"}])
                return
            self.pre = pre
            # sugere DRONE quando o cartão é de drone
            if not self.camera() and pre["camera_detectada"]["fabricante"] == "DJI":
                for b in self.grupo_cam.buttons():
                    if "DRONE" in b.property("cam").upper():
                        b.setChecked(True)
                        self._mudou()
                        return
            self._atualizar_tela()
        em_segundo_plano(ingest.pre_checar, fim, dados, cfg)

    def _atualizar_tela(self):
        d = self._dados()
        faltando = [n for k, n in (("trabalho", "trabalho"), ("camera", "câmera"), ("responsavel", "responsável"))
                    if not d[k].strip()]
        etapa = 0 if not self.fonte else (1 if faltando else 2)
        self.etapas.definir(etapa)
        p = self.pre
        while self.linha_retomar.count():
            it = self.linha_retomar.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        if not p:
            for v in self.tiles_resumo.values():
                v.setText("—")
            self.destino.setText("")
            self.lista_msgs.definir([])
            self.bt_iniciar.setEnabled(False)
            if not self.fonte:
                self.motivo.setText("Escolha o cartão no passo 1.")
            elif faltando:
                self.motivo.setText("Preencha: " + ", ".join(faltando) + ".")
            else:
                self.motivo.setText("Conferindo o cartão…")
            return
        r = p["resumo"]
        fab = p["camera_detectada"]["fabricante"]
        self.tiles_resumo["camera"].setText(tema.NOME_MARCA.get(fab, fab))
        self.tiles_resumo["camera"].setStyleSheet(f"font-size: 18px; font-weight: 800; background: transparent; color: {tema.COR_MARCA.get(fab, tema.TEXTO)};")
        self.tiles_resumo["arquivos"].setText(str(r["arquivos"]))
        self.tiles_resumo["clipes"].setText(f"{r['videos']} / {r['fotos']}")
        self.tiles_resumo["tamanho"].setText(gb(r["bytes"]))
        if p["pasta_cartao"]:
            partes = ["NAS", p["dados"]["trabalho"], p["dados"]["camera"], p["pasta_cartao"]]
            html = " <span style='color:#FFC400; font-weight:900;'>›</span> ".join(
                f"<b>{x}</b>" if i else f"<span style='color:{tema.TEXTO2}'>{x}</span>" for i, x in enumerate(partes))
            self.destino.setText(f"<span style='color:{tema.TEXTO2}'>Vai para:</span>&nbsp; {html}")
        else:
            self.destino.setText("")
        self.lista_msgs.definir(p["mensagens"])
        d2 = p["dados"]
        if p["pode_iniciar"]:
            for x in p["duplicados"]:
                if x["trabalho"] == d2["trabalho"] and x["camera"] == d2["camera"] and x["status"] not in ("ok", "aviso"):
                    b = QPushButton(f"↻  Retomar na pasta {x['pasta_cartao']}")
                    b.clicked.connect(lambda _=False, pasta=x["pasta_cartao"]: self._iniciar(pasta))
                    self.linha_retomar.addWidget(b)
            self.linha_retomar.addStretch(1)
        erros = sum(1 for m in p["mensagens"] if m["nivel"] == "erro")
        self.bt_iniciar.setEnabled(p["pode_iniciar"])
        if erros:
            self.motivo.setText(f"Corrija {'o erro' if erros == 1 else f'os {erros} erros'} em vermelho para liberar a cópia.")
            self.motivo.setStyleSheet(f"color: {tema.VERMELHO};")
        else:
            self.motivo.setText(f"{r['arquivos']} arquivos · {gb(r['bytes'])} → NAS. O cartão não é alterado.")
            self.motivo.setStyleSheet(f"color: {tema.TEXTO2};")

    # ------------------------------------------------------------ iniciar
    def _iniciar(self, pasta):
        p = self.pre
        if not p or not p["pode_iniciar"]:
            return
        if not pasta and any(x["status"] in ("ok", "aviso") for x in p["duplicados"]):
            r = QMessageBox.question(self, "Cartão já descarregado",
                                     "Este cartão já foi descarregado e verificado antes.\n\nCopiar de novo mesmo assim?")
            if r != QMessageBox.Yes:
                return
        cfg = config.carregar()
        dados = self._dados()
        pre = ingest.pre_checar(dados, cfg)  # confere de novo na hora (estado pode ter mudado)
        if not pre["pode_iniciar"]:
            self.pre = pre
            self._atualizar_tela()
            return
        try:
            job = self.gerente.iniciar(pre["dados"], cfg, self.fonte, pasta, pre["mensagens"])
        except ValueError as e:
            QMessageBox.warning(self, "Não foi possível iniciar", str(e))
            return
        self.settings.setValue("responsavel", self.responsavel.text())
        self.settings.setValue("trabalho", pre["dados"]["trabalho"])
        self._adicionar_card(job.id)
        # prepara para o próximo cartão (mantém trabalho e responsável)
        self.fonte = ""
        self.fonte_manual = None
        self.obs.clear()
        self.grupo_cam.setExclusive(False)
        for b in self.grupo_cam.buttons():
            b.setChecked(False)
        self.grupo_cam.setExclusive(True)
        self.pre = None
        self._carregar_trabalhos()
        for v in self.vols:
            if os.path.realpath(v["caminho"]) == os.path.realpath(job.fonte):
                v["ocupado"] = True
        self._desenhar_tiles()
        self._atualizar_tela()

    # ------------------------------------------------------------ descargas
    def _adicionar_card(self, job_id):
        c = JobCard(self.gerente, job_id)
        c.pedir_ejetar.connect(self._ejetar)
        self.cards[job_id] = c
        self.sem_jobs.hide()
        self.lay_jobs.insertWidget(0, c)

    def _atualizar_jobs(self):
        ativos = 0
        for e in self.gerente.lista():
            if e["id"] not in self.cards:
                self._adicionar_card(e["id"])
            if e["fase"] != "concluido":
                ativos += 1
            if self.cards[e["id"]].atualizar(e):
                self._terminou(e)
        self.lbl_contagem.setText(f"{ativos} em andamento" if ativos else "")

    def _terminou(self, e):
        cfg = config.carregar()
        if cfg.get("som_ao_concluir", True):
            sistema.som(e["status"] in ("ok", "aviso"))
        QApplication.alert(self.window(), 0)
        painel.montar(cfg, forcar=False)  # aquece o cache do painel
        self.ler_volumes()
        for v in self.vols:
            v["ocupado"] = False
        self._desenhar_tiles()

    def _ejetar(self, caminho):
        def fim(res, err):
            ok, msg = res if res else (False, str(err))
            if ok:
                QMessageBox.information(self, "Cartão ejetado", "Pode retirar o cartão do leitor.")
            else:
                QMessageBox.warning(self, "Não consegui ejetar", f"Feche os programas que estão usando o cartão e tente de novo.\n\n{msg}")
            self.ler_volumes()
        em_segundo_plano(sistema.ejetar, fim, caminho)

    def ha_descargas(self):
        return any(j.status == "em_andamento" for j in self.gerente.jobs.values())
