"""Asistente de llamadas: arranca la ventana y conecta todas las piezas."""
import sys
import threading
import time

from .config import BASE, load_config, load_state, save_state

# Si se abre sin ventana negra (pythonw), los errores se guardan en app.log
if sys.stderr is None or sys.stdout is None:
    _log = open(BASE / "app.log", "a", encoding="utf-8", buffering=1)
    sys.stdout = sys.stderr = _log

from PySide6.QtCore import QObject, Signal  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from . import notes  # noqa: E402
from .calldetect import CallDetector  # noqa: E402
from .hotkeys import HotkeyThread  # noqa: E402
from .knowledge import Knowledge, is_question, suggestion_from_entry  # noqa: E402
from .overlay import Overlay  # noqa: E402
from .suggest import Suggester  # noqa: E402
from .transcriber import Transcriber  # noqa: E402
from .translator import Translator  # noqa: E402


class Bridge(QObject):
    """Pasa avisos de los hilos de fondo a la ventana sin que se trabe."""
    line = Signal(str, str, str)
    status = Signal(str, str)
    note_ok = Signal(str, str)
    note_err = Signal(str, bool)
    suggestion = Signal(dict)
    thinking = Signal()
    toggle = Signal()
    showhide = Signal()
    help = Signal()
    call_started = Signal()
    call_ended = Signal()


class App:
    def __init__(self):
        self.cfg = load_config()
        self.qt = QApplication(sys.argv)
        self.qt.setApplicationName("Asistente de llamadas")
        self.bridge = Bridge()
        self.win = Overlay(self.cfg, load_state())

        self.lines = []          # (hora, quien, idioma, texto) de la llamada actual, para la nota
        self.calls = {}          # numero de llamada -> sus lineas
        self.session = 0         # numero de la llamada actual
        self.note_lines = []     # lineas de la ultima nota, para "Rehacer nota"
        self.recording = False
        self.busy = False        # armando una nota
        self.capture = None
        self.auto_call = False   # la llamada la inicio la deteccion automatica
        self.last_client = ("", "en")
        self.last_topic = ("", 0.0)
        self.ai_error_shown = False

        b = self.bridge
        status = lambda text, kind="busy": b.status.emit(text, kind)  # noqa: E731
        b.line.connect(self.win.add_line)
        b.status.connect(self.win.set_status)
        b.note_ok.connect(self._note_ok)
        b.note_err.connect(self._note_err)
        b.suggestion.connect(self.win.show_suggestion)
        b.thinking.connect(self.win.show_thinking)
        b.toggle.connect(self.toggle)
        b.showhide.connect(self.win.toggle_visible)
        b.help.connect(self.help_now)
        b.call_started.connect(self._call_started)
        b.call_ended.connect(self._call_ended)
        self.win.start_stop.connect(self.toggle)
        self.win.retry_note.connect(self.retry)
        self.win.help_requested.connect(self.help_now)
        self.win.closing.connect(self.shutdown)

        self.kb = Knowledge(status)
        self.translator = Translator(status) if self.cfg.get("traducir", True) else None
        self.suggester = Suggester(self.cfg, self._ai_result, self._ai_error)
        self.transcriber = Transcriber(self.cfg, self._on_text, status)

        self.hotkeys = HotkeyThread({
            self.cfg.get("atajo_iniciar_detener", "ctrl+alt+l"): b.toggle.emit,
            self.cfg.get("atajo_mostrar_ocultar", "ctrl+alt+h"): b.showhide.emit,
            self.cfg.get("atajo_sugerir", "ctrl+alt+s"): b.help.emit,
        }, lambda msg: b.status.emit(msg, "error"))
        self.hotkeys.start()

        self.detector = None
        if self.cfg.get("auto_detectar_llamada", True):
            self.detector = CallDetector(self.cfg.get("apps_llamada", ["lightspeed"]),
                                         b.call_started.emit, b.call_ended.emit)
            self.detector.start()

    def _status(self, text, kind="ok"):
        self.bridge.status.emit(text, kind)

    # ----- lo que se va diciendo (corre en el hilo de Whisper) -----
    def _on_text(self, ts, speaker, lang, text, tag=None):
        self.calls.setdefault(tag, []).append((ts, speaker, lang, text))
        if tag != self.session or not self.recording:
            return  # resto de una llamada anterior: va a su nota, no a la pantalla
        translation = ""
        if self.translator and (speaker == "Cliente" or self.cfg.get("traducir_yo", False)):
            translation = self.translator.translate(text, lang)
        self.bridge.line.emit(speaker, text, translation)
        if speaker == "Cliente":
            self._suggest(text, lang, forced=False)

    def _suggest(self, text, lang, forced):
        prev_text, _ = self.last_client
        self.last_client = (text, lang)
        query = text if len(text.split()) >= 5 or not prev_text else f"{prev_text} {text}"
        entry = self.kb.search(query)
        if entry is not None:
            topic, when = self.last_topic
            if forced or entry.get("tema") != topic or time.time() - when > 60:
                self.last_topic = (entry.get("tema", ""), time.time())
                self.bridge.suggestion.emit(suggestion_from_entry(entry, lang))
            return
        if self.cfg.get("sugerencias_ia", True) and (forced or is_question(text, lang)):
            self.bridge.thinking.emit()
            context = [(sp, t) for _, sp, _, t in self.lines[-8:]]
            self.suggester.submit(context, text, lang)

    def help_now(self):
        text, lang = self.last_client
        if not text:
            self.win.show_thinking("Todavía no hay nada del cliente para sugerir.")
            return
        self.last_client = ("", lang)  # que use solo la ultima frase
        threading.Thread(target=self._suggest, args=(text, lang, True), daemon=True).start()

    def _ai_result(self, answer, ask, lang):
        if not self.recording:
            return  # la llamada ya termino
        s = {"tema": "", "fuente": "ia", "decir": answer, "decir_es": "",
             "preguntar": ask, "preguntar_es": ""}
        if lang == "en" and self.translator:
            s["decir_es"] = self.translator.translate(answer, "en")
            s["preguntar_es"] = self.translator.translate(ask, "en") if ask else ""
        self.bridge.suggestion.emit(s)

    def _ai_error(self, msg):
        if not self.recording:
            return
        self.bridge.suggestion.emit({"tema": "Sin sugerencia", "fuente": "ia", "decir": msg,
                                     "decir_es": "", "preguntar": "", "preguntar_es": ""})

    # ----- llamada detectada sola -----
    def _call_started(self):
        if self.recording:
            return
        self.win.showNormal()
        self.win.raise_()
        self.start()
        self.auto_call = self.recording

    def _call_ended(self):
        if self.recording and self.auto_call:
            self.stop()

    # ----- iniciar / detener -----
    def toggle(self):
        if self.recording:
            self.stop()
        else:
            self.start()
            self.auto_call = False

    def start(self):
        if self.transcriber.failed:
            self._status("El modelo de voz no cargó. Cierra y vuelve a abrir la app.", "error")
            return
        if not self.transcriber.ready.is_set():
            self._status("Todavía estoy cargando el modelo de voz, espera un momento.", "busy")
            return
        from .audio import AudioCapture

        self.session += 1
        sid = self.session
        self.lines = self.calls.setdefault(sid, [])
        self.last_client = ("", "en")
        self.last_topic = ("", 0.0)
        self.win.clear_transcript()
        self.win.show_transcript()
        self.capture = AudioCapture(
            self.cfg, lambda speaker, audio: self.transcriber.submit(speaker, audio, sid))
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
        self.auto_call = False
        self.win.set_recording(False)
        self.win.hide_suggestion()
        self.busy = True
        self._status("Terminando la transcripción...", "busy")
        threading.Thread(target=self._finish, args=(self.session,), daemon=True).start()

    def _finish(self, sid):
        self.transcriber.wait_done(sid)
        lines = self.calls.pop(sid, [])
        if not lines:
            self.bridge.note_err.emit("No se escuchó conversación, así que no hay nota.", False)
            return
        self.note_lines = lines
        self._make_note(lines)

    def retry(self):
        if self.busy or not self.note_lines:
            return
        self.busy = True
        threading.Thread(target=self._make_note, args=(self.note_lines,), daemon=True).start()

    def _make_note(self, lines):
        if not self.recording:
            self._status("Armando la nota (tarda como un minuto)...", "busy")
        try:
            text = notes.generate_note(self.cfg, list(lines))
            path = notes.save_note(self.cfg, text)
            self.bridge.note_ok.emit(text, path)
        except notes.NoteError as e:
            self.bridge.note_err.emit(str(e), True)
        except Exception as e:
            self.bridge.note_err.emit(f"Error inesperado al armar la nota: {e}", True)

    def _note_ok(self, text, path):
        self.busy = False
        if self.recording:  # ya empezo otra llamada: no le tapo la transcripcion
            self.win.show_note(text, path, switch=False)
            self._status("Escuchando... (la nota anterior ya está lista en 'Ver nota')", "rec")
            return
        self.win.show_note(text, path)
        self._status("Nota lista.", "ok")

    def _note_err(self, msg, can_retry):
        self.busy = False
        if self.recording:
            if can_retry:
                self._status("Escuchando... (no se pudo armar la nota anterior)", "rec")
            return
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
        if self.detector:
            self.detector.stop()

    def run(self):
        if "--minimizada" in sys.argv:
            self.win.showMinimized()
        else:
            self.win.show()
        return self.qt.exec()


def main():
    sys.exit(App().run())


if __name__ == "__main__":
    main()
