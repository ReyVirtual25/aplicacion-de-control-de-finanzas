"""La ventanita transparente que queda siempre encima."""
import html

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QSizeGrip, QSlider,
    QStackedWidget, QTextBrowser, QTextEdit, QVBoxLayout, QWidget,
)

from .hotkeys import pretty

SPEAKER_COLORS = {"Yo": "#7cc4ff", "Cliente": "#ffb86b"}
STATUS_COLORS = {"ok": "#4cd182", "busy": "#f2c94c", "rec": "#ff5c5c", "error": "#ff5c5c"}

STYLE = """
QLabel { color: #e8eef5; }
QLabel#status { color: #c9d3de; }
QLabel#small { color: #c3ccd6; font-size: 11px; }
QPushButton {
    color: #f2f6fa; background: rgba(22,27,35,0.85);
    border: 1px solid rgba(255,255,255,0.22); border-radius: 6px; padding: 3px 10px;
}
QPushButton:hover { background: rgba(60,70,85,0.95); }
QPushButton:disabled { color: #7b8794; }
QPushButton#start { background: #23764a; border-color: #34a065; font-weight: 600; }
QPushButton#start[rec="true"] { background: #a63232; border-color: #d04848; }
QPushButton#icon { padding: 2px 7px; min-width: 14px; }
QTextBrowser { background: transparent; border: none; color: #ffffff; }
QTextEdit { background: rgba(0,0,0,0.35); border: 1px solid rgba(255,255,255,0.15);
            border-radius: 6px; color: #ffffff; padding: 4px; }
QSlider::groove:horizontal { height: 4px; background: rgba(255,255,255,0.25); border-radius: 2px; }
QSlider::handle:horizontal { width: 12px; margin: -5px 0; border-radius: 6px; background: #e8eef5; }
QScrollBar:vertical { background: transparent; width: 8px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,0.25); border-radius: 4px; min-height: 20px; }
QScrollBar::add-line, QScrollBar::sub-line { height: 0; }
"""


def _shadow(widget):
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(6)
    eff.setOffset(1, 1)
    eff.setColor(QColor(0, 0, 0, 240))
    widget.setGraphicsEffect(eff)


class Overlay(QWidget):
    start_stop = Signal()
    retry_note = Signal()
    closing = Signal()

    def __init__(self, cfg, state):
        super().__init__(None, Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowTitle("Asistente de llamadas")
        self.setMinimumSize(320, 200)
        self.setStyleSheet(STYLE)

        self.alpha = float(state.get("opacidad", 0.70))
        self.font_px = int(state.get("letra", 14))
        self.note_path = None
        self.has_note = False

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 8, 10, 6)
        root.setSpacing(6)

        # Fila de arriba: estado y botones chicos
        top = QHBoxLayout()
        self.dot = QLabel("●")
        self.status = QLabel("Iniciando...")
        self.status.setObjectName("status")
        self.status.setWordWrap(True)
        _shadow(self.status)
        top.addWidget(self.dot)
        top.addWidget(self.status, 1)
        for text, tip, fn in (("A-", "Letra mas chica", lambda: self._font(-1)),
                              ("A+", "Letra mas grande", lambda: self._font(+1)),
                              ("—", "Minimizar", self.showMinimized),
                              ("×", "Cerrar", self.close)):
            b = QPushButton(text)
            b.setObjectName("icon")
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(fn)
            top.addWidget(b)
        root.addLayout(top)

        # Centro: transcripcion o nota
        self.stack = QStackedWidget()
        self.transcript = QTextBrowser()
        self.transcript.setOpenLinks(False)
        shadow = QGraphicsDropShadowEffect(self.transcript)
        shadow.setBlurRadius(6)
        shadow.setOffset(1, 1)
        shadow.setColor(QColor(0, 0, 0, 240))
        self.transcript.setGraphicsEffect(shadow)  # sombra para leer sobre cualquier fondo
        self.stack.addWidget(self.transcript)

        note_page = QWidget()
        nl = QVBoxLayout(note_page)
        nl.setContentsMargins(0, 0, 0, 0)
        nl.setSpacing(5)
        self.note_edit = QTextEdit()
        self.note_edit.setAcceptRichText(False)
        nl.addWidget(self.note_edit, 1)
        self.note_info = QLabel("")
        self.note_info.setObjectName("small")
        self.note_info.setWordWrap(True)
        _shadow(self.note_info)
        nl.addWidget(self.note_info)
        nb = QHBoxLayout()
        self.btn_copy = QPushButton("Copiar")
        self.btn_copy.clicked.connect(self._copy)
        self.btn_save = QPushButton("Guardar cambios")
        self.btn_save.clicked.connect(self._save_edits)
        self.btn_retry = QPushButton("Reintentar")
        self.btn_retry.clicked.connect(self.retry_note.emit)
        self.btn_back = QPushButton("Ver transcripción")
        self.btn_back.clicked.connect(self.show_transcript)
        for b in (self.btn_copy, self.btn_save, self.btn_retry):
            nb.addWidget(b)
        nb.addStretch(1)
        nb.addWidget(self.btn_back)
        nl.addLayout(nb)
        self.stack.addWidget(note_page)
        root.addWidget(self.stack, 1)

        # Fila de abajo: iniciar/detener, ver nota, transparencia
        bottom = QHBoxLayout()
        self.hotkey_label = pretty(cfg.get("atajo_iniciar_detener", "ctrl+alt+l"))
        self.btn_start = QPushButton()
        self.btn_start.setObjectName("start")
        self.btn_start.setCursor(Qt.PointingHandCursor)
        self.btn_start.clicked.connect(self.start_stop.emit)
        bottom.addWidget(self.btn_start)
        self.btn_note = QPushButton("Ver nota")
        self.btn_note.clicked.connect(self.show_note_page)
        self.btn_note.setVisible(False)
        bottom.addWidget(self.btn_note)
        bottom.addStretch(1)
        lbl = QLabel("Transparencia")
        lbl.setObjectName("small")
        _shadow(lbl)
        bottom.addWidget(lbl)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(15, 100)
        self.slider.setFixedWidth(90)
        self.slider.setValue(int(self.alpha * 100))
        self.slider.valueChanged.connect(self._alpha_changed)
        bottom.addWidget(self.slider)
        bottom.addWidget(QSizeGrip(self), 0, Qt.AlignBottom | Qt.AlignRight)
        root.addLayout(bottom)

        self._apply_font()
        self.set_recording(False)
        self.set_status("Iniciando...", "busy")
        self._place(state)

    # ----- posicion y apariencia -----
    def _place(self, state):
        if all(k in state for k in ("x", "y", "w", "h")):
            self.setGeometry(state["x"], state["y"], state["w"], state["h"])
            screen = QGuiApplication.screenAt(self.geometry().center())
            if screen is not None:
                return
        area = QGuiApplication.primaryScreen().availableGeometry()
        w, h = 440, 340
        self.setGeometry(area.right() - w - 20, area.top() + 40, w, h)

    def state(self):
        g = self.geometry()
        return {"x": g.x(), "y": g.y(), "w": g.width(), "h": g.height(),
                "opacidad": round(self.alpha, 2), "letra": self.font_px}

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(QPen(QColor(255, 255, 255, 45), 1))
        p.setBrush(QColor(16, 20, 27, int(255 * self.alpha)))
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.drawRoundedRect(rect, 10, 10)
        # Barras de arriba y abajo mas oscuras para que los controles siempre se lean
        if self.alpha < 0.8:
            extra = 1 - 0.2 / (1 - self.alpha)
            path = QPainterPath()
            path.addRoundedRect(rect, 10, 10)
            p.setClipPath(path)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(16, 20, 27, int(255 * extra)))
            g = self.stack.geometry()
            p.drawRect(QRectF(0, 0, self.width(), g.top() - 3))
            p.drawRect(QRectF(0, g.bottom() + 4, self.width(), self.height()))

    def _alpha_changed(self, v):
        self.alpha = v / 100.0
        self.update()

    def _font(self, delta):
        self.font_px = max(10, min(26, self.font_px + delta))
        self._apply_font()

    def _apply_font(self):
        f = QFont("Segoe UI")
        f.setPixelSize(self.font_px)
        self.transcript.setFont(f)
        self.note_edit.setFont(f)

    # Mover la ventana arrastrando desde cualquier parte vacia
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.windowHandle() is not None:
            self.windowHandle().startSystemMove()

    # ----- lo que usa el programa -----
    def set_status(self, text, kind="ok"):
        self.status.setText(text)
        self.dot.setStyleSheet(f"color: {STATUS_COLORS.get(kind, '#c9d3de')};")

    def set_recording(self, rec):
        self.btn_start.setText(f"Detener ({self.hotkey_label})" if rec
                               else f"Iniciar ({self.hotkey_label})")
        self.btn_start.setProperty("rec", "true" if rec else "false")
        self.btn_start.style().unpolish(self.btn_start)
        self.btn_start.style().polish(self.btn_start)

    def clear_transcript(self):
        self.transcript.clear()
        self.has_note = False
        self.btn_note.setVisible(False)

    def add_line(self, speaker, text):
        bar = self.transcript.verticalScrollBar()
        at_bottom = bar.value() >= bar.maximum() - 4
        color = SPEAKER_COLORS.get(speaker, "#ffffff")
        self.transcript.append(
            f'<p style="margin:0 0 6px 0"><span style="color:{color}; font-weight:600">'
            f'{html.escape(speaker)}:</span> {html.escape(text)}</p>')
        if at_bottom:
            bar.setValue(bar.maximum())

    def show_transcript(self):
        self.stack.setCurrentIndex(0)

    def show_note_page(self):
        self.stack.setCurrentIndex(1)

    def show_note(self, text, path):
        self.note_path = path
        self.has_note = True
        self.note_edit.setReadOnly(False)
        self.note_edit.setPlainText(text)
        self.note_info.setText(f"Guardada en: {path}")
        self.btn_copy.setEnabled(True)
        self.btn_save.setEnabled(True)
        self.btn_retry.setText("Rehacer nota")
        self.btn_retry.setVisible(True)
        self.btn_note.setVisible(True)
        self.show_note_page()

    def show_note_error(self, msg, can_retry=True):
        self.note_path = None
        self.note_edit.setReadOnly(True)
        self.note_edit.setPlainText(msg)
        self.note_info.setText("")
        self.btn_copy.setEnabled(False)
        self.btn_save.setEnabled(False)
        self.btn_retry.setText("Reintentar")
        self.btn_retry.setVisible(can_retry)
        self.show_note_page()

    def _copy(self):
        QGuiApplication.clipboard().setText(self.note_edit.toPlainText().strip())
        self.btn_copy.setText("Copiada")
        QTimer.singleShot(1500, lambda: self.btn_copy.setText("Copiar"))

    def _save_edits(self):
        from . import notes
        if self.note_path:
            notes.save_note({}, self.note_edit.toPlainText(), self.note_path)
            self.btn_save.setText("Guardado")
            QTimer.singleShot(1500, lambda: self.btn_save.setText("Guardar cambios"))

    def toggle_visible(self):
        if self.isVisible() and not self.isMinimized():
            self.showMinimized()
        else:
            self.showNormal()
            self.raise_()
            self.activateWindow()

    def closeEvent(self, e):
        self.closing.emit()
        super().closeEvent(e)
