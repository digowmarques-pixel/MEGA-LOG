"""Ações comuns: abrir relatório, abrir pasta."""
import os

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

from ..core import config, relatorio


def abrir_pasta(caminho):
    if caminho and os.path.exists(caminho):
        QDesktopServices.openUrl(QUrl.fromLocalFile(caminho))
        return True
    return False


def abrir_relatorio(reg):
    """Abre o relatório HTML no navegador (de lá dá para imprimir/salvar PDF)."""
    if not reg:
        return False
    dest = (reg.get("destinos") or [{}])[0].get("caminho")
    no_nas = os.path.join(dest, "_RELATORIO", "relatorio.html") if dest else ""
    if no_nas and os.path.exists(no_nas) and reg.get("status") != "em_andamento":
        alvo = no_nas
    else:
        pasta = os.path.join(config.pasta_dados(), "relatorios")
        os.makedirs(pasta, exist_ok=True)
        alvo = os.path.join(pasta, f"{reg.get('id', 'relatorio')}.html")
        with open(alvo, "w", encoding="utf-8") as f:
            f.write(relatorio.html(reg))
    return QDesktopServices.openUrl(QUrl.fromLocalFile(alvo))
