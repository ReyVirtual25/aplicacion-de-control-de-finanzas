"""Captura del microfono ("Yo") y del audio de la computadora ("Cliente").

El audio solo vive en memoria: se corta en frases, se manda a Whisper y se descarta.
Nunca se escribe al disco.
"""
import collections

import numpy as np

TARGET_SR = 16000
FRAME_SEC = 0.03


def resample(x, sr, target=TARGET_SR):
    """Convierte el audio a 16 kHz (lo que pide Whisper)."""
    x = x.astype(np.float32)
    if sr == target or len(x) == 0:
        return x
    step = sr / target
    if step > 1.5:  # filtro simple para que no se distorsione al bajar la calidad
        k = int(round(step))
        x = np.convolve(x, np.ones(k, dtype=np.float32) / k, mode="same")
    n = int(round(len(x) / step))
    old_t = np.arange(len(x), dtype=np.float64)
    new_t = np.arange(n, dtype=np.float64) * step
    return np.interp(new_t, old_t, x).astype(np.float32)


class Segmenter:
    """Junta el audio y lo corta en frases cuando la persona hace una pausa."""

    def __init__(self, speaker, sr, on_segment, sensitivity=0.008,
                 end_silence=0.7, max_len=12.0, min_speech=0.35):
        self.speaker = speaker
        self.sr = sr
        self.on_segment = on_segment
        self.sens = sensitivity
        self.frame = max(1, int(sr * FRAME_SEC))
        self.end_frames = max(1, int(end_silence / FRAME_SEC))
        self.max_frames = max(1, int(max_len / FRAME_SEC))
        self.min_speech_frames = max(1, int(min_speech / FRAME_SEC))
        self.preroll = collections.deque(maxlen=10)  # 0.3 s antes de que empiece a hablar
        self.pending = np.zeros(0, dtype=np.float32)
        self.noise = None
        self._reset(active=False)

    def _reset(self, active):
        self.buf = []
        self.active = active
        self.speech_frames = 0
        self.silence_frames = 0

    def feed(self, x):
        data = np.concatenate([self.pending, x]) if len(self.pending) else x
        n = len(data) // self.frame
        for i in range(n):
            self._frame(data[i * self.frame:(i + 1) * self.frame])
        self.pending = data[n * self.frame:]

    def _frame(self, fr):
        rms = float(np.sqrt(np.mean(fr * fr))) + 1e-9
        if self.noise is None:
            self.noise = rms
        speech = rms > max(self.sens, self.noise * 3.0)
        # el nivel de ruido de fondo se va ajustando solo
        if rms < self.noise:
            self.noise = 0.9 * self.noise + 0.1 * rms
        elif not speech:
            self.noise = 0.995 * self.noise + 0.005 * rms

        if speech:
            if not self.active:
                self._reset(active=True)
                self.buf = list(self.preroll)
            self.buf.append(fr)
            self.speech_frames += 1
            self.silence_frames = 0
        elif self.active:
            self.buf.append(fr)
            self.silence_frames += 1
            if self.silence_frames >= self.end_frames:
                self._emit(keep_active=False)
                return
        else:
            self.preroll.append(fr)

        if self.active and len(self.buf) >= self.max_frames:
            self._emit(keep_active=True)

    def _emit(self, keep_active):
        if self.speech_frames >= self.min_speech_frames:
            audio = np.concatenate(self.buf)
            self.on_segment(self.speaker, resample(audio, self.sr))
        self._reset(active=keep_active)
        self.preroll.clear()

    def flush(self):
        if self.active:
            self._emit(keep_active=False)


def _wasapi(pa, pyaudio):
    return pa.get_host_api_info_by_type(pyaudio.paWASAPI)


def find_microphone(pa, pyaudio, name=""):
    api = _wasapi(pa, pyaudio)
    if name:
        for i in range(pa.get_device_count()):
            d = pa.get_device_info_by_index(i)
            if (d["hostApi"] == api["index"] and d["maxInputChannels"] > 0
                    and not d.get("isLoopbackDevice") and name.lower() in d["name"].lower()):
                return d
    idx = api.get("defaultInputDevice", -1)
    return pa.get_device_info_by_index(idx) if idx is not None and idx >= 0 else None


def find_loopback(pa, pyaudio, name=""):
    loopbacks = list(pa.get_loopback_device_info_generator())
    if name:
        for d in loopbacks:
            if name.lower() in d["name"].lower():
                return d
    api = _wasapi(pa, pyaudio)
    idx = api.get("defaultOutputDevice", -1)
    if idx is None or idx < 0:
        return loopbacks[0] if loopbacks else None
    out = pa.get_device_info_by_index(idx)
    if out.get("isLoopbackDevice"):
        return out
    for d in loopbacks:
        if out["name"] in d["name"]:
            return d
    return loopbacks[0] if loopbacks else None


class AudioCapture:
    def __init__(self, cfg, on_segment):
        self.cfg = cfg
        self.on_segment = on_segment
        self.pa = None
        self.streams = []
        self.segmenters = []

    def start(self):
        """Abre micro y bocinas. Devuelve un texto corto con lo que se abrio."""
        import pyaudiowpatch as pyaudio

        self.pa = pyaudio.PyAudio()
        sources = [
            ("Yo", find_microphone(self.pa, pyaudio, self.cfg.get("microfono", ""))),
            ("Cliente", find_loopback(self.pa, pyaudio, self.cfg.get("salida_audio", ""))),
        ]
        opened, problems = [], []
        for speaker, dev in sources:
            if dev is None:
                problems.append(f"no encontre audio para {speaker}")
                continue
            try:
                self._open(pyaudio, speaker, dev)
                opened.append(speaker)
            except Exception as e:
                problems.append(f"{speaker}: {e}")
        if not opened:
            self.stop()
            raise RuntimeError("; ".join(problems) or "no hay dispositivos de audio")
        return ", ".join(problems)

    def _open(self, pyaudio, speaker, dev):
        channels = max(1, min(2, int(dev["maxInputChannels"])))
        sr = int(dev["defaultSampleRate"])
        seg = Segmenter(
            speaker, sr, self.on_segment,
            sensitivity=float(self.cfg.get("sensibilidad_voz", 0.008)),
            end_silence=float(self.cfg.get("silencio_fin_seg", 0.7)),
            max_len=float(self.cfg.get("max_segmento_seg", 12)),
        )

        def callback(in_data, frame_count, time_info, status):
            x = np.frombuffer(in_data, dtype=np.int16).astype(np.float32) / 32768.0
            if channels > 1:
                x = x.reshape(-1, channels).mean(axis=1)
            try:
                seg.feed(x)
            except Exception:
                pass
            return (None, pyaudio.paContinue)

        stream = self.pa.open(
            format=pyaudio.paInt16, channels=channels, rate=sr, input=True,
            input_device_index=dev["index"], frames_per_buffer=int(sr * 0.05),
            stream_callback=callback,
        )
        stream.start_stream()
        self.streams.append(stream)
        self.segmenters.append(seg)

    def stop(self):
        for st in self.streams:
            try:
                st.stop_stream()
                st.close()
            except Exception:
                pass
        self.streams = []
        for seg in self.segmenters:
            seg.flush()
        self.segmenters = []
        if self.pa is not None:
            self.pa.terminate()
            self.pa = None
