"""Casella per un numero intero fra due limiti.

Al posto di QSpinBox: su Linux, senza le sue frecce, disegna il numero fuori dalla casella.
"""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QIntValidator
from PySide6.QtWidgets import QLineEdit


class CasellaNumero(QLineEdit):
    valueChanged = Signal(int)

    def __init__(self, minimo, massimo):
        super().__init__(str(minimo))
        self._min, self._max, self._n = minimo, massimo, minimo
        self.setValidator(QIntValidator(minimo, massimo, self))
        self.textEdited.connect(self._scritto)
        self.editingFinished.connect(lambda: self.setValue(self._n))   # testo a metà: torna l'ultimo numero buono

    def value(self):
        return self._n

    def setValue(self, n):
        n = max(self._min, min(self._max, int(n)))
        if self.text() != str(n):
            self.setText(str(n))
        if n != self._n:
            self._n = n
            self.valueChanged.emit(n)

    def stepBy(self, passi):
        self.setValue(self._n + passi)

    def _scritto(self, testo):
        if self.hasAcceptableInput():
            self.setValue(int(testo))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self.stepBy(1 if e.key() == Qt.Key.Key_Up else -1)
        else:
            super().keyPressEvent(e)
