"""Sugerencias con Ollama (local) cuando la base de conocimiento no tiene la respuesta."""
import json
import threading
import urllib.error
import urllib.request

PROMPT = """You help a bilingual assistant at a Texas insurance agency (auto, home, renters and landlord insurance) during a live phone call.

Recent conversation ("Agent" is the assistant, "Client" is the other person):
{context}

The client just said: "{last}"

Write what the agent can say right now, in {language}.
Rules:
One or two short, natural, friendly sentences, like a real person talking on the phone.
Never make up prices, numbers, dates, limits or policy details. If the answer depends on the client's policy, say you'll check it.
If information is missing to answer well, add one short question the agent should ask the client.
Reply only with JSON like this: {{"answer": "...", "ask": "..."}} and use "" for ask if nothing is missing."""

LANG_NAMES = {"en": "English", "es": "Spanish (Latin American, casual but respectful, use 'usted')"}


class Suggester:
    """Pide una sugerencia a la vez. Si llega otra pregunta mientras piensa, usa la mas nueva."""

    def __init__(self, cfg, on_result, on_error):
        self.cfg = cfg
        self.on_result = on_result
        self.on_error = on_error
        self.pending = None
        self.cond = threading.Condition()
        threading.Thread(target=self._run, daemon=True).start()

    def submit(self, context_lines, last, lang):
        with self.cond:
            self.pending = (context_lines, last, lang)
            self.cond.notify()

    def _run(self):
        while True:
            with self.cond:
                while self.pending is None:
                    self.cond.wait()
                job, self.pending = self.pending, None
            try:
                answer, ask = self._ask(*job)
                if answer:
                    self.on_result(answer, ask, job[2])
            except Exception as e:
                self.on_error(str(e))

    def _ask(self, context_lines, last, lang):
        labels = {"Yo": "Agent", "Cliente": "Client"}
        context = "\n".join(f"{labels.get(sp, sp)}: {t}" for sp, t in context_lines[-8:])
        prompt = PROMPT.format(context=context or "(start of the call)", last=last,
                               language=LANG_NAMES.get(lang, "English"))
        body = json.dumps({
            "model": self.cfg.get("modelo_ollama", "qwen2.5:3b"),
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "keep_alive": "10m",  # se queda cargado durante la llamada para responder mas rapido
            "options": {"temperature": 0.4, "num_ctx": 2048, "num_predict": 150,
                        "num_thread": int(self.cfg.get("hilos_ollama", 4))},
        }).encode("utf-8")
        url = self.cfg.get("url_ollama", "http://localhost:11434").rstrip("/") + "/api/generate"
        req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                data = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise RuntimeError("Falta el modelo de Ollama (ollama pull qwen2.5:3b)")
            raise RuntimeError(f"Ollama dio un error ({e.code})")
        except (urllib.error.URLError, TimeoutError, ConnectionError):
            raise RuntimeError("Ollama no está abierto, no hay sugerencias de IA")
        try:
            out = json.loads(data.get("response", "{}"))
        except json.JSONDecodeError:
            return data.get("response", "").strip(), ""
        return str(out.get("answer", "")).strip(), str(out.get("ask", "")).strip()
