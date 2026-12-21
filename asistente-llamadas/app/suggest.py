"""Sugerencias con Ollama (local) cuando la base de conocimiento no tiene la respuesta."""
import json
import threading
import urllib.error
import urllib.request

PROMPTS = {
    "en": """You are the assistant at a Texas insurance agency (auto, home, renters and landlord insurance). You are on a live phone call with a client.

Recent conversation ("Agent" is you, "Client" is the client):
{context}

The client just said: "{last}"

Write what YOU, the agent, should say back to the client right now, in English.
Rules:
One or two short, natural, friendly sentences, like a real person on the phone.
You are the agent, never the client.
Never make up prices, numbers, dates, limits or policy details. If the answer depends on the client's policy, say you'll check it.
If you need more information to answer well, add one short question to ask the client.

Example:
Client: "Will my rate go up if I file this claim?"
{{"answer": "It depends on the type of claim and who was at fault. Let me check your policy so I can give you a straight answer.", "ask": "Can you tell me what happened?"}}

Reply only with JSON: {{"answer": "...", "ask": "..."}} and use "" for ask if nothing is missing.""",
    "es": """Eres asistente de una agencia de seguros en Texas (seguros de auto, casa, inquilinos y landlord). Estás en una llamada en vivo con un cliente.

Conversación reciente ("Agente" eres tú, "Cliente" es el cliente):
{context}

El cliente acaba de decir: "{last}"

Escribe lo que TÚ, como asistente de la agencia, le debes contestar al cliente ahorita, en español de Latinoamérica, hablándole de usted.
Reglas:
Una o dos oraciones cortas, naturales y amables, como una persona real en el teléfono.
Tú eres quien atiende en la agencia, nunca el cliente.
Escribe solo en español, nunca en portugués ni en inglés.
Nunca inventes precios, números, fechas, límites ni detalles de la póliza. Si la respuesta depende de su póliza, di que la vas a revisar.
Si te falta información para contestar bien, agrega una pregunta corta para hacerle al cliente.

Ejemplo:
Cliente: "¿Me sube el seguro si hago el reclamo?"
{{"answer": "Depende del tipo de reclamo y de quién tuvo la culpa. Déjeme revisar su póliza para darle una respuesta clara.", "ask": "¿Me puede contar qué pasó?"}}

Responde solo con JSON: {{"answer": "...", "ask": "..."}} y usa "" en ask si no falta nada.""",
}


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
        lang = lang if lang in PROMPTS else "en"
        labels = {"Yo": "Agent" if lang == "en" else "Agente", "Cliente": "Client" if lang == "en" else "Cliente"}
        context = "\n".join(f"{labels.get(sp, sp)}: {t}" for sp, t in context_lines[-8:])
        start = "(start of the call)" if lang == "en" else "(inicio de la llamada)"
        prompt = PROMPTS[lang].format(context=context or start, last=last)
        body = json.dumps({
            "model": self.cfg.get("modelo_ollama", "qwen2.5:3b"),
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "keep_alive": "10m",  # se queda cargado durante la llamada para responder mas rapido
            "options": {"temperature": 0.3, "num_ctx": 2048, "num_predict": 150,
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
