"""Asistente de llamadas: arranca la ventana y conecta todas las piezas."""
import sys
import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QApplication

from . import notes
from .config import load_config, load_state, save_state
from .hotkeys import HotkeyThread
from .overlay import Overlay
from .transcriber import Transcriber


class Bridge(QObject):
    """Pasa avisos de los hilos de fondo a la ventana sin que se trabe."""
    line = Signal(str, str)
    status = Signal(str, str)
    note_ok = Signal(str, str)
    note_err = Signal(str, bool)
    toggle = Signal()
    showhide = Signal()


class App:
    def __init__(self):
        self.cfg = load_config()
        self.qt = QApplication(sys.argv)
        self.qt.setApplicationName("Asistente de llamadas")
        self.bridge = Bridge()
        self.win = Overlay(self.cfg, load_state())

        self.lines = []
        self.recording = False
        self.busy = False
        self.capture = None

        b = self.bridge
        b.line.connect(self.win.add_line)
        b.status.connect(self.win.set_status)
        b.note_ok.connect(self._note_ok)
        b.note_err.connect(self._note_err)
        b.toggle.connect(self.toggle)
        b.showhide.connect(self.win.toggle_visible)
        self.win.start_stop.connect(self.toggle)
        self.win.retry_note.connect(self.retry)
        self.win.closing.connect(self.shutdown)

        self.transcriber = Transcriber(self.cfg, self._on_text,
                                       lambda text, kind="busy": b.status.emit(text, kind))
        self.hotkeys = HotkeyThread({
            self.cfg.get("atajo_iniciar_detener", "ctrl+alt+l"): b.toggle.emit,
            self.cfg.get("atajo_mostrar_ocultar", "ctrl+alt+h"): b.showhide.emit,
        }, lambda msg: b.status.emit(msg, "error"))
        self.hotkeys.start()

    def _status(self, text, kind="ok"):
        self.bridge.status.emit(text, kind)

    def _on_text(self, ts, speaker, lang, text):
        self.lines.append((ts, speaker, lang, text))
        self.bridge.line.emit(speaker, text)

    # ----- iniciar / detener -----
    def toggle(self):
        if self.busy:
            self._status("Espera un momento, estoy armando la nota.", "busy")
        elif self.recording:
            self.stop()
        else:
            self.start()

    def start(self):
        if self.transcriber.failed:
            self._status("El modelo de voz no cargó. Cierra y vuelve a abrir la app.", "error")
            return
        if not self.transcriber.ready.is_set():
            self._status("Todavía estoy cargando el modelo de voz, espera un momento.", "busy")
            return
        from .audio import AudioCapture

        self.lines = []
        self.win.clear_transcript()
        self.win.show_transcript()
        self.capture = AudioCapture(self.cfg, self.transcriber.submit)
        try:
            problems = self.capture.start()
        except Exception as e:
            self.capture = None
            self._status(f"No pude abrir el audio: {e}", "error")
            return
        self.recording = True
        self.win.set_recording(True)
        msg = "Escuchando..."
        if problems:
            msg += f" (Aviso: {problems})"
        self._status(msg, "rec")

    def stop(self):
        if self.capture is not None:
            self.capture.stop()  # aqui se manda lo ultimo que se dijo
            self.capture = None
        self.recording = False
        self.win.set_recording(False)
        self.busy = True
        self._status("Terminando la transcripción...", "busy")
        threading.Thread(target=self._finish, daemon=True).start()

    def _finish(self):
        self.transcriber.q.join()
        if not self.lines:
            self.bridge.note_err.emit("No se escuchó conversación, así que no hay nota.", False)
            return
        self._make_note()

    def retry(self):
        if self.busy or self.recording or not self.lines:
            return
        self.busy = True
        threading.Thread(target=self._make_note, daemon=True).start()

    def _make_note(self):
        self._status("Armando la nota...", "busy")
        try:
            text = notes.generate_note(self.cfg, list(self.lines))
            path = notes.save_note(self.cfg, text)
            self.bridge.note_ok.emit(text, path)
        except notes.NoteError as e:
            self.bridge.note_err.emit(str(e), True)
        except Exception as e:
            self.bridge.note_err.emit(f"Error inesperado al armar la nota: {e}", True)

    def _note_ok(self, text, path):
        self.busy = False
        self.win.show_note(text, path)
        self._status("Nota lista.", "ok")

    def _note_err(self, msg, can_retry):
        self.busy = False
        self.win.show_note_error(msg, can_retry)
        self._status("No se pudo armar la nota." if can_retry else "Listo.",
                     "error" if can_retry else "ok")

    def shutdown(self):
        save_state(self.win.state())
        if self.capture is not None:
            try:
                self.capture.stop()
            except Exception:
                pass
        self.hotkeys.stop()

    def run(self):
        self.win.show()
        return self.qt.exec()


def main():
    sys.exit(App().run())


if __name__ == "__main__":
    main()
