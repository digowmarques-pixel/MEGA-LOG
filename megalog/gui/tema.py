"""Visual Mega: preto com destaque amarelo."""
from PySide6.QtGui import QColor, QFont, QPalette

AMARELO = "#FFC400"
AMARELO2 = "#FFD54A"
FUNDO = "#121212"
PAINEL = "#1B1B1B"
PAINEL2 = "#232323"
BORDA = "#2E2E2E"
TEXTO = "#ECECEC"
TEXTO2 = "#9A9A9A"
VERDE = "#2ECC71"
LARANJA = "#FFB020"
VERMELHO = "#FF4D4D"
AZUL = "#4DA3FF"

COR_STATUS = {"ok": VERDE, "aviso": LARANJA, "erro": VERMELHO, "cancelado": VERMELHO, "em_andamento": VERMELHO}
TXT_STATUS = {"ok": "OK", "aviso": "AVISO", "erro": "ERRO", "cancelado": "CANCELADO", "em_andamento": "INCOMPLETO"}
COR_SAUDE = {"ok": VERDE, "atencao": LARANJA, "substituir": VERMELHO}
TXT_SAUDE = {"ok": "SAUDÁVEL", "atencao": "ATENÇÃO", "substituir": "SUBSTITUIR"}
ICONE_SAUDE = {"ok": "♥", "atencao": "▲", "substituir": "✖"}
COR_MARCA = {"Sony": "#F2F2F2", "Panasonic": "#3D8BFF", "Blackmagic": "#FF7A1A", "DJI": "#B8C0C8",
             "AVCHD": "#3D8BFF", "Genérica": "#9A9A9A", "Desconhecida": "#5A5A5A"}
NOME_MARCA = {"Sony": "SONY", "Panasonic": "LUMIX", "Blackmagic": "BLACKMAGIC", "DJI": "DJI DRONE",
              "AVCHD": "AVCHD", "Genérica": "CÂMERA (DCIM)", "Desconhecida": "NÃO RECONHECIDO"}


def rgba(cor, alfa):
    """Cor com transparência para folhas de estilo (Qt lê #RRGGBBAA como #AARRGGBB)."""
    c = QColor(cor)
    return f"rgba({c.red()}, {c.green()}, {c.blue()}, {alfa})"


def aplicar(app):
    app.setStyle("Fusion")
    p = QPalette()
    for papel, cor in ((QPalette.Window, FUNDO), (QPalette.WindowText, TEXTO), (QPalette.Base, "#161616"),
                       (QPalette.AlternateBase, PAINEL), (QPalette.ToolTipBase, PAINEL2), (QPalette.ToolTipText, TEXTO),
                       (QPalette.Text, TEXTO), (QPalette.Button, PAINEL2), (QPalette.ButtonText, TEXTO),
                       (QPalette.Highlight, AMARELO), (QPalette.HighlightedText, "#111111"), (QPalette.Link, AMARELO),
                       (QPalette.PlaceholderText, "#6E6E6E")):
        p.setColor(papel, QColor(cor))
    for papel in (QPalette.Text, QPalette.ButtonText, QPalette.WindowText):
        p.setColor(QPalette.Disabled, papel, QColor("#555555"))
    app.setPalette(p)
    f = QFont()
    f.setPointSize(13 if app.platformName() == "cocoa" else 10)
    app.setFont(f)
    app.setStyleSheet(f"""
    QWidget {{ color: {TEXTO}; }}
    QToolTip {{ color: {TEXTO}; background: {PAINEL2}; border: 1px solid {AMARELO}; padding: 4px; }}
    QFrame#lateral {{ background: #000000; border-right: 1px solid {BORDA}; }}
    QPushButton#nav {{ text-align: left; padding: 12px 18px; border: none; border-radius: 8px;
                       font-size: 15px; font-weight: 600; color: {TEXTO2}; background: transparent; }}
    QPushButton#nav:hover {{ color: {TEXTO}; background: #161616; }}
    QPushButton#nav:checked {{ color: #111; background: {AMARELO}; }}
    QLabel#titulo {{ font-size: 24px; font-weight: 800; }}
    QLabel#subtitulo {{ color: {TEXTO2}; font-size: 14px; }}
    QLabel#secao {{ font-size: 13px; font-weight: 800; color: {AMARELO}; letter-spacing: 1px; }}
    QLabel#dica {{ color: {TEXTO2}; }}
    QLabel#rotulo {{ color: {TEXTO2}; font-size: 12px; font-weight: 600; }}
    QFrame#bloco {{ background: {PAINEL}; border: 1px solid {BORDA}; border-radius: 12px; }}
    QFrame#bannerNas {{ background: #2B2100; border: 1px solid {AMARELO}; border-radius: 10px; }}
    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{ background: #101010; border: 1px solid {BORDA};
        border-radius: 8px; padding: 8px 10px; font-size: 15px; selection-background-color: {AMARELO}; selection-color: #111; }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{ border: 1px solid {AMARELO}; }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox QAbstractItemView {{ background: {PAINEL2}; border: 1px solid {BORDA}; selection-background-color: {AMARELO}; selection-color: #111; }}
    QPushButton {{ background: {PAINEL2}; border: 1px solid #3A3A3A; border-radius: 8px; padding: 8px 14px; font-weight: 600; }}
    QPushButton:hover {{ border-color: {AMARELO}; color: {AMARELO}; }}
    QPushButton:disabled {{ color: #555; border-color: #262626; background: #181818; }}
    QPushButton#principal {{ background: {AMARELO}; color: #111; border: none; font-size: 17px; font-weight: 800;
                             padding: 16px 28px; border-radius: 10px; }}
    QPushButton#principal:hover {{ background: {AMARELO2}; color: #111; }}
    QPushButton#principal:disabled {{ background: #2A2A2A; color: #5C5C5C; }}
    QPushButton#camera {{ font-size: 16px; font-weight: 800; padding: 14px 10px; border-radius: 10px; min-width: 110px; }}
    QPushButton#camera:checked {{ background: {AMARELO}; color: #111; border: 1px solid {AMARELO}; }}
    QPushButton#perigo {{ color: {VERMELHO}; border-color: #5A2222; }}
    QPushButton#perigo:hover {{ background: #3A1414; color: {VERMELHO}; border-color: {VERMELHO}; }}
    QPushButton#link {{ background: transparent; border: none; color: {AMARELO}; padding: 2px 4px; text-decoration: underline; }}
    QScrollArea {{ border: none; background: transparent; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 10px; }}
    QScrollBar::handle:vertical {{ background: #3A3A3A; border-radius: 5px; min-height: 30px; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
    QTableWidget {{ background: {PAINEL}; border: none; gridline-color: {BORDA}; font-size: 13px; }}
    QTableWidget::item {{ padding: 6px; border-bottom: 1px solid {BORDA}; }}
    QTableWidget::item:selected {{ background: #2C2500; color: {TEXTO}; }}
    QHeaderView::section {{ background: {PAINEL}; color: {TEXTO2}; border: none; border-bottom: 1px solid {BORDA};
                            padding: 6px; font-weight: 700; font-size: 12px; }}
    QCheckBox {{ spacing: 8px; font-size: 14px; }}
    QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 4px; border: 1px solid #555; background: #101010; }}
    QCheckBox::indicator:checked {{ background: {AMARELO}; border-color: {AMARELO}; }}
    QMessageBox {{ background: {PAINEL}; }}
    """)
