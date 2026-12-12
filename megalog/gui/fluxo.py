"""Layout que quebra linha (os cartões conectados se ajeitam à largura da janela)."""
from PySide6.QtCore import QPoint, QRect, QSize, Qt
from PySide6.QtWidgets import QLayout


class FlowLayout(QLayout):
    def __init__(self, parent=None, espaco=10):
        super().__init__(parent)
        self._itens = []
        self._esp = espaco
        self.setContentsMargins(0, 0, 0, 0)

    def addItem(self, item):
        self._itens.append(item)

    def count(self):
        return len(self._itens)

    def itemAt(self, i):
        return self._itens[i] if 0 <= i < len(self._itens) else None

    def takeAt(self, i):
        return self._itens.pop(i) if 0 <= i < len(self._itens) else None

    def expandingDirections(self):
        return Qt.Orientations(0)

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return self._organizar(QRect(0, 0, w, 0), True)

    def setGeometry(self, r):
        super().setGeometry(r)
        self._organizar(r, False)

    def sizeHint(self):
        return self.minimumSize()

    def minimumSize(self):
        s = QSize()
        for it in self._itens:
            s = s.expandedTo(it.minimumSize())
        return s

    def _organizar(self, r, teste):
        x, y, alt = r.x(), r.y(), 0
        for it in self._itens:
            w = it.sizeHint()
            if x + w.width() > r.right() + 1 and alt > 0:
                x = r.x()
                y += alt + self._esp
                alt = 0
            if not teste:
                it.setGeometry(QRect(QPoint(x, y), w))
            x += w.width() + self._esp
            alt = max(alt, w.height())
        return y + alt - r.y()
