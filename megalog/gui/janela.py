"""Janela principal: barra lateral + telas."""
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QPushButton, QStackedWidget, QVBoxLayout, QWidget)

from .. import APP_NAME, __version__
from ..core import atualizador, config, ingest, metadados, util
from . import tema
from .pagina_config import PaginaConfig
from .pagina_ingest import PaginaIngest
from .pagina_painel import PaginaPainel
from .widgets import Progresso, desenhar_logo, em_segundo_plano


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

        # aviso de atualização
        self.aviso_atual = QFrame()
        self.aviso_atual.setObjectName("bannerNas")
        av = QVBoxLayout(self.aviso_atual)
        av.setContentsMargins(12, 10, 12, 12)
        av.setSpacing(6)
        self.atual_txt = QLabel()
        self.atual_txt.setWordWrap(True)
        self.atual_txt.setStyleSheet("background: transparent; font-size: 12px;")
        self.atual_barra = Progresso()
        self.atual_barra.hide()
        self.atual_bt = QPushButton()
        self.atual_bt.setObjectName("principal")
        self.atual_bt.setStyleSheet("font-size: 13px; padding: 8px 10px;")
        self.atual_bt.clicked.connect(self._botao_atualizacao)
        self.atual_novidades = QPushButton("Ver novidades")
        self.atual_novidades.setObjectName("link")
        self.atual_novidades.clicked.connect(lambda: self.atualizacao and QDesktopServices.openUrl(QUrl(self.atualizacao["pagina"])))
        av.addWidget(self.atual_txt)
        av.addWidget(self.atual_barra)
        av.addWidget(self.atual_bt)
        av.addWidget(self.atual_novidades, 0, Qt.AlignLeft)
        self.aviso_atual.hide()
        ll.addWidget(self.aviso_atual)
        ll.addSpacing(8)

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
        self.p_config.procurar_atualizacao.connect(lambda: self.procurar_atualizacao(manual=True))
        self.atualizacao = None      # dados da versão nova
        self.instalador = None       # arquivo baixado e conferido
        self.baixando = False
        self.progresso_download = (0, 0)
        self.saindo_para_atualizar = False
        self.timer_atual = QTimer(self)
        self.timer_atual.timeout.connect(self.procurar_atualizacao)
        self.timer_atual.start(6 * 3600 * 1000)
        self.timer_barra = QTimer(self)
        self.timer_barra.timeout.connect(self._mostrar_progresso)
        QTimer.singleShot(5000, self.procurar_atualizacao)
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

    # ------------------------------------------------------------ atualização automática
    def procurar_atualizacao(self, manual=False):
        if self.baixando or self.instalador:
            if manual:
                self._mostrar_aviso()
            return

        def fim(info, err):
            if err is not None:
                if manual:
                    QMessageBox.warning(self, "Atualização", f"Não consegui consultar as atualizações agora.\n\n{err}")
                return
            if not info:
                if manual:
                    QMessageBox.information(self, "Atualização", f"Você já está na versão mais nova ({__version__}).")
                return
            self.atualizacao = info
            ok, _ = atualizador.pode_atualizar()
            if ok and (manual or config.carregar().get("atualizar_sozinho", True)):
                self._baixar()
            else:
                self._mostrar_aviso()
        em_segundo_plano(atualizador.verificar, fim)

    def _baixar(self):
        self.baixando = True
        self.progresso_download = (0, self.atualizacao.get("tamanho") or 0)
        self.timer_barra.start(400)
        self._mostrar_aviso()

        def progresso(feito, total):  # chamado na thread do download
            self.progresso_download = (feito, total)

        def fim(caminho, err):
            self.baixando = False
            self.timer_barra.stop()
            if err is not None:
                self.atual_txt.setText(f"Não consegui baixar a versão {self.atualizacao['versao']}: {err}")
                self.atual_bt.setText("Tentar de novo")
                self.atual_barra.hide()
                return
            self.instalador = caminho
            self._mostrar_aviso()
        em_segundo_plano(atualizador.baixar, fim, self.atualizacao, progresso)

    def _mostrar_progresso(self):
        feito, total = self.progresso_download
        self.atual_barra.definir(feito / total if total else 0)
        self.atual_txt.setText(f"Baixando a versão <b>{self.atualizacao['versao']}</b>… "
                               f"{feito / 1e6:.0f} de {total / 1e6:.0f} MB")

    def _mostrar_aviso(self):
        info = self.atualizacao
        if not info:
            return
        self.aviso_atual.show()
        ok, motivo = atualizador.pode_atualizar()
        self.atual_barra.setVisible(self.baixando)
        self.atual_bt.setVisible(not self.baixando)
        if self.baixando:
            self._mostrar_progresso()
        elif self.instalador:
            self.atual_txt.setText(f"<b>Versão {info['versao']} pronta.</b><br>Instala sozinha quando você fechar o Mega Log.")
            self.atual_bt.setText("Atualizar agora")
        elif ok:
            self.atual_txt.setText(f"<b>Nova versão {info['versao']}</b> disponível.")
            self.atual_bt.setText("Baixar e atualizar")
        else:
            self.atual_txt.setText(f"<b>Nova versão {info['versao']}</b> disponível.<br>{motivo}")
            self.atual_bt.setText("Baixar no site")

    def _botao_atualizacao(self):
        if not self.atualizacao:
            return
        ok, _ = atualizador.pode_atualizar()
        if not ok:
            QDesktopServices.openUrl(QUrl(self.atualizacao["pagina"]))
            return
        if not self.instalador:
            self._baixar()
            return
        if self.p_ingest.ha_descargas():
            QMessageBox.information(self, "Atualizar", "Há cartão sendo descarregado.\n\n"
                                    "A atualização fica pronta e é instalada quando você fechar o Mega Log.")
            return
        r = QMessageBox.question(self, "Atualizar agora",
                                 f"O Mega Log vai fechar, instalar a versão {self.atualizacao['versao']} e abrir de novo "
                                 "(leva uns segundos).\n\nAtualizar agora?")
        if r != QMessageBox.Yes:
            return
        try:
            atualizador.instalar(self.instalador, reabrir=True)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "Atualizar", f"Não consegui iniciar a atualização: {e}")
            return
        self.saindo_para_atualizar = True
        QApplication.quit()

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
        elif self.instalador and not self.saindo_para_atualizar:
            try:  # atualização baixada: instala depois que o app fechar
                atualizador.instalar(self.instalador, reabrir=False)
            except Exception:  # noqa: BLE001
                pass
        e.accept()
