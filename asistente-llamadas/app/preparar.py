"""Baja de una vez el modelo de voz y la traduccion, para que la app abra rapido."""
import time

from .config import load_config


def main():
    cfg = load_config()
    print("\n[5/6] Bajando el modelo de voz (unos 500 MB)...")
    try:
        from faster_whisper import WhisperModel
        WhisperModel(cfg.get("modelo_whisper", "small"), device="cpu", compute_type="int8")
        print("      Modelo de voz listo.")
    except Exception as e:
        print(f"      No se pudo bajar ahorita ({e}). La app lo intenta otra vez al abrir.")

    print("\n[6/6] Bajando la traduccion (unos 400 MB)...")
    errors = []

    def status(text, kind="busy"):
        if kind == "error":
            errors.append(text)

    from .translator import Translator
    t = Translator(status)
    start = time.time()
    while not t.ready.is_set() and not errors and time.time() - start < 1800:
        time.sleep(1)
    if t.ready.is_set():
        print("      Traduccion lista.")
    else:
        print(f"      No se pudo bajar ahorita ({'; '.join(errors) or 'tardo demasiado'}). "
              "La app lo intenta otra vez al abrir.")


if __name__ == "__main__":
    main()
