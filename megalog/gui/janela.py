"""Janela principal: barra lateral + telas."""
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..core import config, ingest, metadados, util
from . import tema
from .pagina_config import PaginaConfig
from .pagina_ingest import PaginaIngest
from .pagina_painel import PaginaPainel
from .widgets import desenhar_logo


class Janela(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(desenhar_logo(256)))
        self.resize(1440, 920)
        self.setMinimumSize(1100, 700)
        self.gerente = ingest.Gerenciador()

        central = QWidget()
        raiz = QHBoxLayout(central)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)

        lateral = QFrame()
        lateral.setObjectName("lateral")
        lateral.setFixedWidth(230)
        ll = QVBoxLayout(lateral)
        ll.setContentsMargins(14, 20, 14, 16)
        ll.setSpacing(6)
        topo = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(desenhar_logo(88).scaled(44, 44, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        nome = QLabel(f"<span style='font-size:19px; font-weight:900;'>MEGA</span> "
                      f"<span style='font-size:19px; font-weight:900; color:{tema.AMARELO};'>LOG</span>")
        topo.addWidget(logo)
        topo.addWidget(nome, 1)
        ll.addLayout(topo)
        ll.addSpacing(18)

        self.paginas = QStackedWidget()
        self.p_ingest = PaginaIngest(self.gerente)
        self.p_painel = PaginaPainel()
        self.p_config = PaginaConfig()
        self.grupo = QButtonGroup(self)
        for i, (txt, pag) in enumerate((("⬇   Descarregar", self.p_ingest), ("▦   Painel", self.p_painel),
                                        ("⚙   Configurações", self.p_config))):
            self.paginas.addWidget(pag)
            b = QPushButton(txt)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.grupo.addButton(b, i)
            ll.addWidget(b)
        self.grupo.idClicked.connect(self.ir)
        self.grupo.button(0).setChecked(True)
        ll.addStretch(1)

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setStyleSheet(f"color: {tema.TEXTO2}; font-size: 12px; line-height: 150%;")
        ll.addWidget(self.status)
        ver = QLabel(f"versão {__version__}")
        ver.setStyleSheet("color: #555; font-size: 11px;")
        ll.addWidget(ver)

        raiz.addWidget(lateral)
        raiz.addWidget(self.paginas, 1)
        self.setCentralWidget(central)

        self.p_config.salvo.connect(self._config_salva)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._status)
        self.timer.start(4000)
        self._status()
        if not config.carregar().get("destino_nas"):
            QTimer.singleShot(300, self._boas_vindas)

    def ir(self, i):
        self.grupo.button(i).setChecked(True)
        self.paginas.setCurrentIndex(i)
        if i == 1:
            self.p_painel.carregar(True)
        elif i == 2:
            self.p_config.carregar()

    def _config_salva(self):
        self.p_ingest.aplicar_config()
        self.p_ingest.ler_volumes()
        self._status()

    def _status(self):
        c = config.carregar()
        nas = c.get("destino_nas")
        ok = bool(nas) and os.path.isdir(nas)
        alg = {"md5": "MD5", "sha1": "SHA-1", "xxhash64be": "xxHash64"}[util.algoritmo_disponivel(c.get("algoritmo_hash", "auto"))]
        ff = metadados.achar_ffprobe(c)
        cor = tema.VERDE if ok else tema.VERMELHO
        self.status.setText(
            f"<span style='color:{cor}; font-size:14px;'>●</span> NAS {'conectado' if ok else 'desconectado'}<br>"
            f"<span style='color:{tema.VERDE if ff else tema.LARANJA};'>●</span> Leitor de clipes {'ok' if ff else 'ausente'}<br>"
            f"<span style='color:{tema.VERDE};'>●</span> Checksum {alg}")

    def _boas_vindas(self):
        r = QMessageBox(self)
        r.setWindowTitle("Bem-vindo ao Mega Log")
        r.setIconPixmap(desenhar_logo(96))
        r.setText("<h3>Bem-vindo ao Mega Log</h3>Para começar, escolha a pasta do <b>NAS</b> onde os trabalhos ficam guardados.<br><br>"
                  "Depois é só colocar o cartão no leitor.")
        b = r.addButton("Escolher pasta do NAS", QMessageBox.AcceptRole)
        r.addButton("Depois", QMessageBox.RejectRole)
        r.exec()
        if r.clickedButton() == b:
            self.p_ingest._escolher_nas()
            self._status()

    def closeEvent(self, e):
        if self.p_ingest.ha_descargas():
            r = QMessageBox.warning(self, "Descarga em andamento",
                                    "Há cartão sendo descarregado.\n\nSe fechar agora a descarga é interrompida e o cartão "
                                    "NÃO pode ser formatado.\n\nFechar mesmo assim?",
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if r != QMessageBox.Yes:
                e.ignore()
                return
            for j in self.gerente.jobs.values():
                j.cancelar()
            for j in self.gerente.jobs.values():
                j.thread.join(5)
        e.accept()
