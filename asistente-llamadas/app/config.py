"""Carga config.json y guarda la posicion/tamano de la ventana."""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CONFIG_PATH = BASE / "config.json"
STATE_PATH = BASE / "ventana.json"

DEFAULTS = {
    "modelo_whisper": "small",
    "dispositivo": "cpu",
    "hilos_cpu": 0,
    "modelo_ollama": "qwen2.5:3b",
    "url_ollama": "http://localhost:11434",
    "idioma_nota": "en",
    "carpeta_notas": "",
    "atajo_iniciar_detener": "ctrl+alt+l",
    "atajo_mostrar_ocultar": "ctrl+alt+h",
    "microfono": "",
    "salida_audio": "",
    "sensibilidad_voz": 0.008,
    "silencio_fin_seg": 0.7,
    "max_segmento_seg": 12,
}


def load_config():
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception as e:  # archivo mal escrito: seguimos con lo de fabrica
            print(f"config.json tiene un error, uso los valores por defecto: {e}")
    return cfg


def load_state():
    try:
        return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(state):
    try:
        STATE_PATH.write_text(json.dumps(state, indent=2), encoding="utf-8")
    except Exception:
        pass
