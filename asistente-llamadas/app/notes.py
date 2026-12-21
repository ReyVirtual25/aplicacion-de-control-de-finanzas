"""Arma la nota de la llamada con Ollama (local) y la guarda en una carpeta."""
import datetime
import json
import re
import urllib.error
import urllib.request
from pathlib import Path


class NoteError(Exception):
    pass


PROMPTS = {
    "en": """You help an insurance agency assistant write a quick note for the client's file after a phone call.
In the transcript, "Agent" is the assistant and "Client" is the other person on the call.

Write the note in English, the way a real person types a quick note in the system: casual, clear and short.
Rules:
Write exactly two short paragraphs separated by one blank line.
Paragraph 1: what the client wants and their situation.
Paragraph 2: what was done on the call and what happens next.
No headings, no bullet points, no dashes, no lists, no greeting, no sign off.
Only use facts from the transcript. Never make up names, numbers, dates or policy details.
Refer to the person as "the client" or by name if the transcript says it.

Transcript:
{transcript}

Note:""",
    "es": """Ayudas a quien atiende en una agencia de seguros a escribir una nota rapida para el archivo del cliente despues de una llamada.
En la transcripcion, "Agente" es quien atiende en la agencia y "Cliente" es la otra persona en la llamada.

Escribe la nota en espanol, como la escribiria una persona real en el sistema: casual, clara y corta.
Reglas:
Escribe exactamente dos parrafos cortos separados por una linea en blanco.
Parrafo 1: lo que quiere el cliente y su situacion.
Parrafo 2: lo que se hizo en la llamada y que sigue.
Sin encabezados, sin vinetas, sin guiones, sin listas, sin saludo, sin despedida.
Usa solo datos de la transcripcion. Nunca inventes nombres, numeros, fechas ni detalles de la poliza.
Llama a la persona "el cliente" o por su nombre si aparece en la transcripcion.

Transcripcion:
{transcript}

Nota:""",
}

LABELS = {"en": {"Yo": "Agent", "Cliente": "Client"},
          "es": {"Yo": "Agente", "Cliente": "Cliente"}}

MAX_CHARS = 24000  # que quepa en la memoria del modelo (unos 30 minutos de llamada)


def format_transcript(lines, lang):
    labels = LABELS.get(lang, LABELS["en"])
    text = "\n".join(f"{labels.get(sp, sp)}: {t}" for _, sp, _, t in lines)
    if len(text) > MAX_CHARS:
        text = text[:6000] + "\n[...]\n" + text[-(MAX_CHARS - 6000):]
    return text


def clean_note(text):
    """Quita encabezados, vinetas y guiones, y deja dos parrafos."""
    text = text.strip().replace("\r", "")
    text = re.sub(r"[ \t]*[—–][ \t]*", ", ", text)
    text = re.sub(r"[ \t]+-[ \t]+", ", ", text)
    text = re.sub(r"\*\*|__|`", "", text)
    out = []
    for line in text.split("\n"):
        s = line.strip()
        if not s:
            out.append("")
            continue
        s = re.sub(r"^([-*•#>]+|\d+[.)])\s*", "", s)
        if re.match(r"^(note|nota|paragraph|p[aá]rrafo)\s*\d*\s*:?\s*$", s, re.I):
            continue
        s = re.sub(r"^(note|nota)\s*:\s*", "", s, flags=re.I)
        out.append(s)
    paras = [" ".join(p.split()) for p in "\n".join(out).split("\n\n")]
    paras = [p for p in paras if p]
    if len(paras) > 2:
        paras = [paras[0], " ".join(paras[1:])]
    return "\n\n".join(paras)


def generate_note(cfg, lines):
    lang = cfg.get("idioma_nota", "en")
    if lang not in PROMPTS:
        lang = "en"
    prompt = PROMPTS[lang].format(transcript=format_transcript(lines, lang))
    model = cfg.get("modelo_ollama", "qwen2.5:3b")
    body = json.dumps({
        "model": model,
        "prompt": prompt,
        "stream": False,
        "keep_alive": "2m",  # libera la memoria a los 2 minutos
        "options": {"temperature": 0.3, "num_ctx": 8192},
    }).encode("utf-8")
    url = cfg.get("url_ollama", "http://localhost:11434").rstrip("/") + "/api/generate"
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise NoteError(f"Falta el modelo. Abre PowerShell y escribe: ollama pull {model}")
        raise NoteError(f"Ollama dio un error ({e.code}).")
    except (urllib.error.URLError, TimeoutError, ConnectionError):
        raise NoteError("No pude conectar con Ollama. Abre Ollama (busca 'Ollama' en el menu "
                        "de Windows) y presiona Reintentar.")
    note = clean_note(data.get("response", ""))
    if not note:
        raise NoteError("El modelo no devolvio nada. Presiona Reintentar.")
    return note


def notes_folder(cfg):
    if cfg.get("carpeta_notas"):
        return Path(cfg["carpeta_notas"])
    try:
        from PySide6.QtCore import QStandardPaths
        docs = QStandardPaths.writableLocation(QStandardPaths.DocumentsLocation)
        if docs:
            return Path(docs) / "NotasLlamadas"
    except Exception:
        pass
    return Path.home() / "Documents" / "NotasLlamadas"


def save_note(cfg, text, path=None):
    if path is None:
        folder = notes_folder(cfg)
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M")
        path = folder / f"{stamp}.txt"
        n = 2
        while path.exists():
            path = folder / f"{stamp}_{n}.txt"
            n += 1
    Path(path).write_text(text.strip() + "\n", encoding="utf-8")
    return str(path)
