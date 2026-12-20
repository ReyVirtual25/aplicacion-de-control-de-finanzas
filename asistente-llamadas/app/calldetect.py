"""Detecta cuando Lightspeed (u otra app) empieza o deja de usar el microfono.

Windows anota en el registro que programa esta usando el microfono en este momento.
Es lo mismo que usa para mostrar el icono del microfono junto al reloj.
"""
import sys
import threading
import time

MIC_KEY = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore\microphone"


def mic_apps():
    """Devuelve (apps usando el microfono ahorita, todas las apps que lo han usado)."""
    if sys.platform != "win32":
        return [], []
    import winreg

    active, seen = [], []
    for path in (MIC_KEY, MIC_KEY + r"\NonPackaged"):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except OSError:
            continue
        i = 0
        while True:
            try:
                name = winreg.EnumKey(key, i)
            except OSError:
                break
            i += 1
            if name == "NonPackaged":
                continue
            try:
                sub = winreg.OpenKey(key, name)
                start, _ = winreg.QueryValueEx(sub, "LastUsedTimeStart")
                stop, _ = winreg.QueryValueEx(sub, "LastUsedTimeStop")
            except OSError:
                continue
            app = name.replace("#", "\\")
            seen.append(app)
            if start and stop == 0:
                active.append(app)
    return active, seen


class CallDetector(threading.Thread):
    def __init__(self, app_names, on_start, on_end, interval=1.5):
        super().__init__(daemon=True)
        self.names = [n.lower() for n in app_names if n.strip()]
        self.on_start = on_start
        self.on_end = on_end
        self.interval = interval
        self.running = True

    def _in_call(self):
        active, _ = mic_apps()
        return any(n in app.lower() for app in active for n in self.names)

    def run(self):
        if sys.platform != "win32" or not self.names:
            return
        in_call, misses = False, 0
        while self.running:
            try:
                now = self._in_call()
            except Exception:
                now = in_call
            if now:
                misses = 0
                if not in_call:
                    in_call = True
                    self.on_start()
            elif in_call:
                misses += 1
                if misses >= 3:  # unos 4 segundos sin microfono = colgo
                    in_call = False
                    self.on_end()
            time.sleep(self.interval)

    def stop(self):
        self.running = False
