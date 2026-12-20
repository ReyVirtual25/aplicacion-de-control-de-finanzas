"""Atajos de teclado globales de Windows (funcionan aunque la ventana no este activa)."""
import sys
import threading

MODS = {"ctrl": 0x2, "control": 0x2, "alt": 0x1, "shift": 0x4, "win": 0x8}
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012


def parse(combo):
    mods, vk = 0, None
    for part in combo.lower().replace(" ", "").split("+"):
        if part in MODS:
            mods |= MODS[part]
        elif len(part) == 1 and part.isalnum():
            vk = ord(part.upper())
        elif part.startswith("f") and part[1:].isdigit() and 1 <= int(part[1:]) <= 12:
            vk = 0x70 + int(part[1:]) - 1
        else:
            raise ValueError(combo)
    if vk is None:
        raise ValueError(combo)
    return mods | MOD_NOREPEAT, vk


def pretty(combo):
    return "+".join(p.capitalize() if len(p) > 1 else p.upper()
                    for p in combo.replace(" ", "").split("+"))


class HotkeyThread(threading.Thread):
    def __init__(self, bindings, on_error):
        super().__init__(daemon=True)
        self.bindings = bindings
        self.on_error = on_error
        self.tid = None

    def run(self):
        if sys.platform != "win32":
            return
        import ctypes
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        self.tid = ctypes.windll.kernel32.GetCurrentThreadId()
        ids = {}
        for i, (combo, fn) in enumerate(self.bindings.items(), start=1):
            try:
                mods, vk = parse(combo)
            except ValueError:
                self.on_error(f"El atajo '{combo}' no es valido. Revisa config.json.")
                continue
            if not user32.RegisterHotKey(None, i, mods, vk):
                self.on_error(f"El atajo {pretty(combo)} ya lo usa otro programa. Cambialo en config.json.")
                continue
            ids[i] = fn
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam in ids:
                try:
                    ids[msg.wParam]()
                except Exception:
                    pass
        for i in ids:
            user32.UnregisterHotKey(None, i)

    def stop(self):
        if self.tid and sys.platform == "win32":
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.tid, WM_QUIT, 0, 0)
