"""Transcripcion local con faster-whisper. Solo ingles y espanol."""
import collections
import os
import queue
import re
import threading
import time

# Frases que Whisper a veces "inventa" cuando hay ruido o silencio
HALLUCINATIONS = (
    "thanks for watching", "thank you for watching", "subtitles by", "amara.org",
    "suscribete", "suscríbete", "subtítulos realizados", "subtitulos realizados",
    "please subscribe", "like and subscribe",
)


def _is_hallucination(text):
    t = text.lower().strip()
    if not re.search(r"\w", t):
        return True
    return any(h in t for h in HALLUCINATIONS)


class Transcriber:
    def __init__(self, cfg, on_text, on_status):
        self.cfg = cfg
        self.on_text = on_text
        self.on_status = on_status
        self.q = queue.Queue()
        self.ready = threading.Event()
        self.failed = False
        self.model = None
        self.last_lang = {}
        self.pending = collections.Counter()  # frases que faltan por llamada
        self.lock = threading.Lock()
        threading.Thread(target=self._run, daemon=True).start()

    def submit(self, speaker, audio, tag=None):
        with self.lock:
            self.pending[tag] += 1
        self.q.put((time.time(), speaker, audio, tag))

    def wait_done(self, tag, timeout=120):
        """Espera a que se transcriba todo lo de una llamada."""
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                if self.pending[tag] <= 0:
                    return
            time.sleep(0.2)

    def _load(self):
        from faster_whisper import WhisperModel

        name = self.cfg.get("modelo_whisper", "small")
        device = self.cfg.get("dispositivo", "cpu")
        threads = int(self.cfg.get("hilos_cpu") or 0) or max(2, (os.cpu_count() or 4) // 2)
        if device == "cuda":
            try:
                self.model = WhisperModel(name, device="cuda", compute_type="float16")
                return
            except Exception as e:
                self.on_status(f"No pude usar la tarjeta de video ({e}). Uso el procesador.", "busy")
        self.model = WhisperModel(name, device="cpu", compute_type="int8", cpu_threads=threads)

    def _run(self):
        self.on_status("Cargando el modelo de voz (la primera vez tarda porque se descarga)...", "busy")
        try:
            self._load()
        except Exception as e:
            self.failed = True
            self.on_status(f"No pude cargar Whisper: {e}", "error")
            return
        self.ready.set()
        self.on_status("Listo. Empieza solo con la llamada, o con el botón Iniciar.", "ok")
        while True:
            ts, speaker, audio, tag = self.q.get()
            try:
                text, lang = self._transcribe(speaker, audio)
                if text:
                    self.on_text(ts, speaker, lang, text, tag)
            except Exception as e:
                self.on_status(f"Error al transcribir: {e}", "error")
            finally:
                with self.lock:
                    self.pending[tag] -= 1
                self.q.task_done()

    def _transcribe(self, speaker, audio):
        opts = dict(beam_size=1, vad_filter=True, condition_on_previous_text=False,
                    without_timestamps=True)
        segments, info = self.model.transcribe(audio, language=None, **opts)
        lang = info.language
        chosen = lang
        if lang not in ("en", "es"):
            probs = dict(info.all_language_probs or [])
            chosen = "en" if probs.get("en", 0) >= probs.get("es", 0) else "es"
        elif info.language_probability < 0.5 and speaker in self.last_lang:
            chosen = self.last_lang[speaker]  # frase muy corta: usamos el idioma anterior
        if chosen != lang:
            segments, info = self.model.transcribe(audio, language=chosen, **opts)
        parts = [s.text.strip() for s in segments if s.no_speech_prob < 0.7]
        text = " ".join(p for p in parts if p).strip()
        if not text or _is_hallucination(text):
            return "", chosen
        self.last_lang[speaker] = chosen
        return text, chosen
