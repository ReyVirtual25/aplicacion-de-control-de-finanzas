"""Busca respuestas en conocimiento.json (el archivo que tu puedes editar)."""
import json
import re
import unicodedata

from .config import BASE

KB_PATH = BASE / "conocimiento.json"

QUESTION_START = {
    "en": ("what", "how", "why", "when", "where", "which", "who", "can", "could", "does",
           "should", "will", "would", "is there", "is it", "do i", "do you", "am i"),
    "es": ("cuanto", "cuanta", "cuantos", "cuantas", "cuando", "donde", "por que", "cual",
           "quien", "me cubre", "se puede"),
}


def norm(text):
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9ñ]+", " ", text).split())


def is_question(text, lang):
    if "?" in text or "¿" in text:
        return True
    t = norm(text)
    return any(t == w or t.startswith(w + " ") for w in QUESTION_START.get(lang, ()))


class Knowledge:
    def __init__(self, on_status=None):
        self.on_status = on_status
        self.entries = []
        self.mtime = None
        self._reload()

    def _reload(self):
        try:
            mtime = KB_PATH.stat().st_mtime
        except OSError:
            self.entries, self.mtime = [], None
            return
        if mtime == self.mtime:
            return
        self.mtime = mtime
        try:
            data = json.loads(KB_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            if self.on_status:
                self.on_status(f"conocimiento.json tiene un error de formato: {e}", "error")
            return
        entries = []
        for e in data.get("entradas", []):
            keys = [norm(k) for k in e.get("claves", []) if norm(k)]
            if keys:
                entries.append((keys, e))
        self.entries = entries

    def search(self, text):
        """Devuelve la entrada que mejor coincide con lo que se dijo, o None."""
        self._reload()  # si editaste el archivo, se usa la version nueva sin reiniciar
        t = f" {norm(text)} "
        best, best_score = None, 0
        for keys, entry in self.entries:
            score = 0
            for k in keys:
                if f" {k} " in t or f" {k}s " in t or f" {k}es " in t:
                    score += 1 + 0.5 * (len(k.split()) - 1)
            score *= float(entry.get("peso", 1))
            if score > best_score:
                best, best_score = entry, score
        return best


def suggestion_from_entry(entry, lang):
    """Arma la sugerencia en el idioma en que preguntaron, con el espanol debajo."""
    if lang == "es":
        return {"tema": entry.get("tema", ""), "fuente": "base",
                "decir": entry.get("respuesta_es", ""), "decir_es": "",
                "preguntar": entry.get("preguntar_es", ""), "preguntar_es": ""}
    return {"tema": entry.get("tema", ""), "fuente": "base",
            "decir": entry.get("respuesta_en", ""), "decir_es": entry.get("respuesta_es", ""),
            "preguntar": entry.get("preguntar_en", ""), "preguntar_es": entry.get("preguntar_es", "")}
