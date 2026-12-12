"""Tela Configurações."""
from PySide6.QtCore import Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

from .. import __version__
from ..core import config, metadados, util
from . import tema
from .widgets import bloco, rotulo

CAMPOS = {"trabalho": "Trabalho", "camera": "Câmera", "responsavel": "Responsável", "observacoes": "Observações"}


class PaginaConfig(QWidget):
    salvo = Signal()
    procurar_atualizacao = Signal()

    def __init__(self):
        super().__init__()
        conteudo = QWidget()
        col = QVBoxLayout(conteudo)
        col.setContentsMargins(28, 24, 28, 24)
        col.setSpacing(16)
        t = QLabel("Configurações")
        t.setObjectName("titulo")
        col.addWidget(t)

        b1, l1 = bloco()
        l1.addWidget(rotulo("DESTINO", "secao"))
        l1.addWidget(rotulo("Pasta do NAS onde ficam os trabalhos"))
        h = QHBoxLayout()
        self.nas = QLineEdit()
        self.nas.setPlaceholderText("Mac: /Volumes/PRODUCAO      Windows: Z:\\")
        bt = QPushButton("Procurar…")
        bt.clicked.connect(lambda: self._procurar(self.nas))
        h.addWidget(self.nas, 1)
        h.addWidget(bt)
        l1.addLayout(h)
        l1.addWidget(rotulo("Estrutura criada:  NAS › TRABALHO › CÂMERA › pasta do cartão", "dica"))
        l1.addWidget(rotulo("O que copiar do cartão"))
        self.modo = QComboBox()
        self.modo.addItem("Só os arquivos da pasta dos clipes, sem o caminho do cartão (recomendado)", "midia")
        self.modo.addItem("O cartão inteiro, com todas as pastas (PRIVATE/M4ROOT/CLIP…)", "completo")
        l1.addWidget(self.modo)
        l1.addWidget(rotulo("Ex.: Sony → C0001.MP4 + C0001M01.XML direto na pasta do cartão. "
                            "Miniaturas e arquivos de sistema da câmera ficam de fora.", "dica"))
        l1.addWidget(rotulo("Cópias extras ao mesmo tempo (opcional — uma pasta por linha, ex.: HD de backup)"))
        self.extras = QPlainTextEdit()
        self.extras.setFixedHeight(70)
        bt2 = QPushButton("Adicionar pasta…")
        bt2.clicked.connect(self._add_extra)
        l1.addWidget(self.extras)
        l1.addWidget(bt2)
        col.addWidget(b1)

        b2, l2 = bloco()
        l2.addWidget(rotulo("PADRÃO DE NOMES", "secao"))
        l2.addWidget(rotulo("Câmeras (separadas por vírgula)"))
        self.cameras = QLineEdit()
        l2.addWidget(self.cameras)
        l2.addWidget(rotulo("Nome da pasta de cada cartão  —  variáveis: {data} {n:02d}"))
        self.padrao = QLineEdit()
        self.exemplo = rotulo("", "dica")
        self.padrao.textChanged.connect(self._exemplo)
        l2.addWidget(self.padrao)
        l2.addWidget(self.exemplo)
        l2.addWidget(rotulo("Campos obrigatórios"))
        g = QGridLayout()
        self.obrig = {}
        for i, (k, n) in enumerate(CAMPOS.items()):
            c = QCheckBox(n)
            self.obrig[k] = c
            g.addWidget(c, i // 4, i % 4)
        l2.addLayout(g)
        col.addWidget(b2)

        b3, l3 = bloco()
        l3.addWidget(rotulo("VERIFICAÇÃO", "secao"))
        l3.addWidget(rotulo("Checksum"))
        self.alg = QComboBox()
        for k, n in (("auto", "Automático — xxHash64 (rápido, padrão do mercado)"), ("xxhash64be", "xxHash64"),
                     ("md5", "MD5"), ("sha1", "SHA-1")):
            self.alg.addItem(n, k)
        l3.addWidget(self.alg)
        self.usar_ff = QCheckBox("Ler duração, codec, resolução e timecode dos clipes")
        l3.addWidget(self.usar_ff)
        l3.addWidget(rotulo("Caminho do ffprobe (deixe vazio para usar o que vem com o app)"))
        self.ffpath = QLineEdit()
        l3.addWidget(self.ffpath)
        l3.addWidget(rotulo("SAÚDE DO CARTÃO", "secao"))
        self.saude = QCheckBox("Avaliar a saúde do cartão depois da cópia (erros e travamentos de leitura, velocidade, SMART)")
        self.clipes = QCheckBox("Checar clipes (opcional): decodificar início, meio e fim de cada vídeo para achar defeitos de gravação — demora mais")
        self.fs = QCheckBox("Checar o sistema de arquivos do cartão (somente leitura — Mac)")
        for c in (self.saude, self.clipes, self.fs):
            l3.addWidget(c)
        l3.addWidget(rotulo("Para ler o SMART de CFexpress e SSDs (desgaste, erros internos), instale o smartmontools "
                            "(Mac: brew install smartmontools · Windows: smartmontools.org). Cartões SD não têm SMART.", "dica"))
        self.som = QCheckBox("Tocar um som quando uma descarga terminar")
        self.susp = QCheckBox("Não deixar o computador dormir durante a descarga")
        l3.addWidget(self.som)
        l3.addWidget(self.susp)
        l3.addWidget(rotulo("ATUALIZAÇÃO", "secao"))
        self.auto = QCheckBox("Atualizar sozinho: baixa a versão nova em segundo plano e instala quando o app fechar")
        l3.addWidget(self.auto)
        bt_at = QPushButton("Procurar atualização agora")
        bt_at.clicked.connect(self.procurar_atualizacao.emit)
        l3.addWidget(bt_at)
        self.info = rotulo("", "dica")
        self.info.setWordWrap(True)
        l3.addWidget(self.info)
        col.addWidget(b3)

        h2 = QHBoxLayout()
        self.bt_salvar = QPushButton("SALVAR")
        self.bt_salvar.setObjectName("principal")
        self.bt_salvar.clicked.connect(self._salvar)
        self.msg = QLabel()
        h2.addWidget(self.bt_salvar)
        h2.addWidget(self.msg, 1)
        col.addLayout(h2)
        col.addStretch(1)

        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(conteudo)
        sa.setFrameShape(QFrame.NoFrame)
        conteudo.setMaximumWidth(900)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(sa)
        self.carregar()

    def _procurar(self, campo):
        p = QFileDialog.getExistingDirectory(self, "Escolher pasta", campo.text())
        if p:
            campo.setText(p)

    def _add_extra(self):
        p = QFileDialog.getExistingDirectory(self, "Pasta de cópia extra")
        if p:
            self.extras.appendPlainText(p)

    def _exemplo(self):
        try:
            ex = self.padrao.text().format(data="2026-12-12", diaria="D01", n=1)
            self.exemplo.setText(f"Exemplo: {ex}")
        except Exception:
            self.exemplo.setText("Padrão inválido.")

    def carregar(self):
        c = config.carregar()
        self.nas.setText(c.get("destino_nas", ""))
        self.extras.setPlainText("\n".join(c.get("destinos_extras") or []))
        self.cameras.setText(", ".join(c.get("cameras", [])))
        self.modo.setCurrentIndex(max(self.modo.findData(c.get("modo_copia", "midia")), 0))
        self.padrao.setText(c.get("padrao_pasta_cartao", ""))
        for k, cb in self.obrig.items():
            cb.setChecked(k in c.get("campos_obrigatorios", []))
        self.alg.setCurrentIndex(max(self.alg.findData(c.get("algoritmo_hash", "auto")), 0))
        self.usar_ff.setChecked(bool(c.get("usar_ffprobe", True)))
        self.ffpath.setText(c.get("caminho_ffprobe", ""))
        self.som.setChecked(bool(c.get("som_ao_concluir", True)))
        self.auto.setChecked(bool(c.get("atualizar_sozinho", True)))
        self.saude.setChecked(bool(c.get("checar_saude", True)))
        self.clipes.setChecked(bool(c.get("checar_clipes", False)))
        self.fs.setChecked(bool(c.get("checar_sistema_arquivos", True)))
        self.susp.setChecked(bool(c.get("impedir_suspensao", True)))
        ff = metadados.achar_ffprobe(c)
        alg = {"md5": "MD5", "sha1": "SHA-1", "xxhash64be": "xxHash64"}[util.algoritmo_disponivel(c.get("algoritmo_hash", "auto"))]
        from ..core import saude
        sm = saude.achar_smartctl()
        self.info.setText(f"Checksum em uso: {alg}   ·   ffprobe: {ff or 'não encontrado'}   ·   smartctl: {sm or 'não instalado'}<br>"
                          f"Mega Log {__version__}   ·   dados do app: {config.pasta_dados()}")
        self._exemplo()

    def _salvar(self):
        import re
        cams = []
        for x in self.cameras.text().split(","):
            x = re.sub(r"\s+", " ", x).strip().upper()
            if x and x not in cams:
                cams.append(x)
        padrao = self.padrao.text().strip()
        try:
            padrao.format(data="2026-01-01", diaria="D01", n=1)
            assert "{n" in padrao
        except Exception:
            self._aviso("O nome da pasta do cartão precisa ter {n:02d} (número do cartão).", False)
            return
        if not cams:
            self._aviso("Informe pelo menos uma câmera.", False)
            return
        config.salvar({
            "destino_nas": self.nas.text().strip(),
            "destinos_extras": [x.strip() for x in self.extras.toPlainText().splitlines() if x.strip()],
            "cameras": cams, "padrao_pasta_cartao": padrao, "modo_copia": self.modo.currentData(),
            "campos_obrigatorios": [k for k, cb in self.obrig.items() if cb.isChecked()],
            "algoritmo_hash": self.alg.currentData(), "usar_ffprobe": self.usar_ff.isChecked(),
            "caminho_ffprobe": self.ffpath.text().strip(), "som_ao_concluir": self.som.isChecked(),
            "impedir_suspensao": self.susp.isChecked(), "checar_saude": self.saude.isChecked(),
            "atualizar_sozinho": self.auto.isChecked(),
            "checar_clipes": self.clipes.isChecked(), "checar_sistema_arquivos": self.fs.isChecked(),
        })
        import os
        ok = os.path.isdir(self.nas.text().strip())
        self._aviso("✔  Salvo." if ok else "Salvo, mas a pasta do NAS não foi encontrada — confira se o NAS está conectado.", ok)
        self.carregar()
        self.salvo.emit()

    def _aviso(self, txt, ok):
        self.msg.setText(txt)
        self.msg.setStyleSheet(f"color: {tema.VERDE if ok else tema.LARANJA}; font-weight: 700;")
