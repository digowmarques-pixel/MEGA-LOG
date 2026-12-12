"""Ponto de entrada da interface gráfica."""
import sys


def rodar():
    from PySide6.QtGui import QIcon
    from PySide6.QtWidgets import QApplication

    from .. import APP_NAME
    from . import tema
    from .janela import Janela
    from .widgets import desenhar_logo

    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setOrganizationName("Mega")
    tema.aplicar(app)
    app.setWindowIcon(QIcon(desenhar_logo(256)))
    w = Janela()
    w.show()
    return app.exec()
