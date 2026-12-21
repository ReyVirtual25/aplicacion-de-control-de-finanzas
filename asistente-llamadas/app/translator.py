"""Traduccion local ingles <-> espanol con los modelos gratis de Argos Translate.

Usa los modelos directamente (CTranslate2 + SentencePiece) para no instalar PyTorch.
La primera vez baja unos 100 MB por idioma; despues funciona sin internet.
"""
import json
import re
import shutil
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path

from .config import BASE

MODELS_DIR = BASE / "modelos_traduccion"
INDEX_URL = "https://raw.githubusercontent.com/argosopentech/argospm-index/main/index.json"
DEFAULT_LINKS = {
    ("en", "es"): ["https://argos-net.com/v1/translate-en_es-1_0.argosmodel"],
    ("es", "en"): ["https://argos-net.com/v1/translate-es_en-1_9.argosmodel"],
}
PAIRS = (("en", "es"), ("es", "en"))
# Algunos servidores (Cloudflare) rechazan la identificacion por defecto de Python
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) asistente-llamadas/1.0"}


def _open(url, timeout):
    return urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout)


def _links_from_index():
    try:
        with _open(INDEX_URL, 20) as r:
            index = json.loads(r.read().decode("utf-8"))
    except Exception:
        return {}
    links = {}
    for p in index:
        key = (p.get("from_code"), p.get("to_code"))
        if key in DEFAULT_LINKS:
            links[key] = [u for u in p.get("links", []) if u.startswith("http")]
    return links


def _download(urls, dest):
    last = None
    for url in urls:
        try:
            tmp = Path(tempfile.mkdtemp())
            zpath = tmp / "model.zip"
            with _open(url, 60) as r, open(zpath, "wb") as f:
                shutil.copyfileobj(r, f)
            with zipfile.ZipFile(zpath) as z:
                z.extractall(tmp / "x")
            # dentro del zip hay una carpeta que contiene "model/"
            root = next(p.parent for p in (tmp / "x").rglob("model") if p.is_dir())
            if dest.exists():
                shutil.rmtree(dest)
            shutil.move(str(root), str(dest))
            shutil.rmtree(tmp, ignore_errors=True)
            return
        except Exception as e:
            last = e
    raise RuntimeError(f"no pude bajar el modelo de traduccion ({last})")


# Glosario de seguros: arregla palabras que el traductor general confunde.
# ANTES = se cambia en el texto original; DESPUES = se cambia en la traduccion.
ANTES = {
    "es": {"agrego": "añado", "agrega": "añade", "agregar": "añadir", "agregue": "añada",
           "agreguen": "añadan", "agregamos": "añadimos", "agregó": "añadió",
           "agregarlo": "añadirlo", "agregarla": "añadirla", "agregarle": "añadirle",
           "aseguranza": "seguro", "traila": "remolque", "trailas": "remolques",
           "troca": "camioneta", "trocas": "camionetas", "jalo": "remolco", "jalar": "remolcar",
           "parqueado": "estacionado", "aplicación": "solicitud",
           "me cubre": "estoy cubierto", "me cubren": "estoy cubierto",
           "me roban el": "roban mi", "me roban la": "roban mi",
           "me robaron el": "robaron mi", "me robaron la": "robaron mi",
           "asegurar mi": "el seguro para mi", "asegurar el": "el seguro para el",
           "si choco": "si tengo un choque", "choqué": "tuve un choque"},
    "en": {"lienholder": "lender", "lien holder": "lender"},
}
DESPUES = {
    "es": {"política": "póliza", "políticas": "pólizas", "coche": "carro", "coches": "carros"},
    "en": {"an insurance voucher": "proof of insurance", "insurance voucher": "proof of insurance",
           "a voucher": "proof", "voucher": "proof"},
}


def _broken(out, source):
    """Detecta cuando el modelo se traba y repite cosas sin sentido."""
    if "@@" in out or len(out) > 3 * len(source) + 20:
        return True
    if re.search(r"(\w{3,})\1{2,}", out):  # la misma palabra pegada 3 veces o mas
        return True
    words = out.lower().split()
    return len(words) >= 6 and len(set(words)) <= len(words) // 3


def _apply(text, table):
    for old, new in table.items():
        def fix(m, new=new):
            w = m.group(0)
            return new[0].upper() + new[1:] if w[0].isupper() else new
        text = re.sub(rf"\b{re.escape(old)}\b", fix, text, flags=re.IGNORECASE)
    return text


class _SentencePiece:
    def __init__(self, path):
        import sentencepiece as spm
        self.sp = spm.SentencePieceProcessor(model_file=str(path))

    def encode(self, text):
        return self.sp.encode(text, out_type=str)

    def decode(self, tokens):
        return self.sp.decode_pieces(tokens).replace("\u2581", " ")


class _BPE:
    """Algunos modelos (como espanol->ingles) usan BPE en vez de SentencePiece."""

    def __init__(self, path, src, tgt):
        from sacremoses import MosesDetokenizer, MosesPunctNormalizer, MosesTokenizer
        from subword_nmt.apply_bpe import BPE

        self.tok = MosesTokenizer(src)
        self.detok = MosesDetokenizer(tgt)
        self.norm = MosesPunctNormalizer(src)
        with open(path, encoding="utf-8") as f:
            self.bpe = BPE(f)

    def encode(self, text):
        words = " ".join(self.tok.tokenize(self.norm.normalize(text))).strip().split(" ")
        return self.bpe.segment_tokens(words)

    def decode(self, tokens):
        return self.detok.detokenize(" ".join(tokens).replace("@@ ", "").split(" "))


class _Model:
    def __init__(self, folder, src, tgt):
        import ctranslate2

        meta = {}
        if (folder / "metadata.json").exists():
            meta = json.loads((folder / "metadata.json").read_text(encoding="utf-8"))
        self.prefix = meta.get("target_prefix") or ""
        if (folder / "sentencepiece.model").exists():
            self.tokenizer = _SentencePiece(folder / "sentencepiece.model")
        elif (folder / "bpe.model").exists():
            self.tokenizer = _BPE(folder / "bpe.model", src, tgt)
        else:
            raise RuntimeError(f"el modelo en {folder} no tiene tokenizador")
        self.tr = ctranslate2.Translator(str(folder / "model"), device="cpu",
                                         compute_type="int8", inter_threads=1, intra_threads=2)
        self.lock = threading.Lock()

    def translate(self, text, src="", tgt=""):
        text = _apply(text, ANTES.get(src, {}))
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]
        if not sentences:
            return ""
        batch = [self.tokenizer.encode(s) for s in sentences]
        longest = max(len(b) for b in batch)
        kw = dict(beam_size=2, replace_unknowns=True, no_repeat_ngram_size=3,
                  max_decoding_length=min(256, 2 * longest + 10))
        if self.prefix:
            kw["target_prefix"] = [[self.prefix]] * len(batch)
        with self.lock:
            results = self.tr.translate_batch(batch, **kw)
        out = []
        for r in results:
            tokens = r.hypotheses[0]
            if self.prefix and tokens and tokens[0] == self.prefix:
                tokens = tokens[1:]
            out.append(self.tokenizer.decode(tokens))
        out = [o.strip() for o in out if o.strip() and not _broken(o, text)]
        return _apply(" ".join(out), DESPUES.get(tgt, {}))


class Translator:
    def __init__(self, on_status):
        self.on_status = on_status
        self.models = {}
        self.ready = threading.Event()
        threading.Thread(target=self._load, daemon=True).start()

    def _load(self):
        missing = [p for p in PAIRS if not (MODELS_DIR / f"{p[0]}_{p[1]}" / "model").exists()]
        if missing:
            self.on_status("Bajando la traducción (solo la primera vez, unos 200 MB)...", "busy")
            links = _links_from_index()
            for pair in missing:
                urls = links.get(pair, []) + DEFAULT_LINKS[pair]
                try:
                    MODELS_DIR.mkdir(parents=True, exist_ok=True)
                    _download(list(dict.fromkeys(urls)), MODELS_DIR / f"{pair[0]}_{pair[1]}")
                except Exception as e:
                    self.on_status(f"La traducción no está disponible: {e}", "error")
                    return
        for a, b in PAIRS:
            try:
                self.models[(a, b)] = _Model(MODELS_DIR / f"{a}_{b}", a, b)
            except Exception as e:
                self.on_status(f"No pude cargar la traducción {a}->{b}: {e}", "error")
        if self.models:
            self.ready.set()
            if missing:
                self.on_status("Traducción lista.", "ok")

    def translate(self, text, src):
        """Traduce del idioma src (en/es) al otro. Devuelve "" si no se puede."""
        if not text or src not in ("en", "es") or not self.ready.is_set():
            return ""
        tgt = "es" if src == "en" else "en"
        model = self.models.get((src, tgt))
        if model is None:
            return ""
        try:
            return model.translate(text, src, tgt)
        except Exception:
            return ""
