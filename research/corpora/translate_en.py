"""Offline translation of archived page text into English.

Language is detected from the text itself (a missing or foreign `lang` attribute is never trusted),
then translated with the open Argos Translate models, run directly through CTranslate2 so no
torch or stanza install is needed. Translated text feeds term counting only and is never stored.

Dependencies are installed lazily, hash-checked against translate-requirements.txt, into a throwaway
directory, so importing this module and running the tests need nothing beyond the standard library.
Models come from the Argos package index (read at a fixed commit) over HTTPS, one per detected
language, at most MAX_LANGUAGES per run; redirects off the model host are refused and archive members
cannot leave the extraction directory. The index publishes no model hashes, so the archives themselves
are not hash-pinned; each downloaded model's SHA-256 is recorded for the run manifest.
"""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

REQUIREMENTS = Path(__file__).resolve().parent / "translate-requirements.txt"
PINS = tuple(line.split()[0] for line in REQUIREMENTS.read_text(encoding="utf-8").splitlines() if "==" in line and not line.startswith("#"))
INDEX = "https://raw.githubusercontent.com/argosopentech/argospm-index/ff90de60728f7c1338ff6b75974e4c89b2442d22/index.json"
MODEL_HOST = "argos-net.com"
MAX_MODEL_BYTES = 600_000_000
MAX_LANGUAGES = 4
MAX_CHARS = 20_000
CHUNK = 400
# langdetect codes that differ from the Argos package codes.
ALIASES = {"no": "nb", "zh-cn": "zh", "zh-tw": "zt"}
AGENT = "otherwise-research-translate/1.0"


class Unavailable(Exception):
    """No usable translation for this text (unsupported language, language cap, undetectable)."""


def chunks(text, size=CHUNK):
    """Split into sentence-aligned pieces of at most `size` characters (long runs are cut hard)."""
    pieces, current = [], ""
    for sentence in re.split(r"(?<=[.!?。！？])\s+|\n+", text):
        sentence = sentence.strip()
        while len(sentence) > size:
            if current:
                pieces.append(current)
                current = ""
            pieces.append(sentence[:size])
            sentence = sentence[size:]
        if current and len(current) + len(sentence) + 1 > size:
            pieces.append(current)
            current = ""
        current = f"{current} {sentence}".strip()
    if current:
        pieces.append(current)
    return pieces


def install_dependencies(target):
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--no-input", "--disable-pip-version-check",
                    "--require-hashes", "--target", str(target), "-r", str(REQUIREMENTS)], check=True)
    sys.path.insert(0, str(target))


def check_model_url(url):
    u = urlsplit(url)
    if u.scheme != "https" or u.hostname != MODEL_HOST:
        raise ValueError(f"model host not allowed: {url}")


class SameHostRedirects(HTTPRedirectHandler):
    """urllib follows redirects anywhere; a model may only be redirected within the model host."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_model_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def extract_model(archive, root):
    """Unpack the model files of an Argos archive into `root`, refusing any member that would land outside it."""
    root = Path(root).resolve()
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            parts = Path(name).parts
            if name.endswith("/") or len(parts) < 2 or not (parts[1] == "model" or parts[-1] in {"bpe.model", "sentencepiece.model"}):
                continue
            target = root.joinpath(*parts[1:]).resolve()
            if ".." in parts or Path(name).is_absolute() or root not in target.parents:
                raise ValueError(f"archive member escapes the model directory: {name}")
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(name) as src, target.open("wb") as dst:
                shutil.copyfileobj(src, dst)


def download(url, destination):
    check_model_url(url)
    digest, size = hashlib.sha256(), 0
    opener = build_opener(SameHostRedirects)
    with opener.open(Request(url, headers={"User-Agent": AGENT}), timeout=120) as r, destination.open("wb") as out:
        while block := r.read(1 << 20):
            size += len(block)
            if size > MAX_MODEL_BYTES:
                raise ValueError("model exceeds size limit")
            digest.update(block)
            out.write(block)
    return digest.hexdigest()


class Translator:
    """Detect language and translate to English; `loader(code)` returns a callable text->text (injectable for tests)."""

    def __init__(self, loader=None, detect=None):
        self.models = {}
        self.used = []
        self.workdir = None
        self._loader = loader or self._argos
        self._detect = detect
        self._index = None

    def close(self):
        if self.workdir:
            shutil.rmtree(self.workdir, ignore_errors=True)

    def _ready(self):
        if self.workdir is None:
            self.workdir = Path(tempfile.mkdtemp(prefix="translate-"))
            install_dependencies(self.workdir / "deps")

    def detect(self, text):
        """Best language guess for `text` as an Argos code ('en' means no translation needed)."""
        if self._detect:
            return self._detect(text)
        self._ready()
        from langdetect import DetectorFactory, detect
        from langdetect.lang_detect_exception import LangDetectException
        DetectorFactory.seed = 0
        try:
            code = detect(text[:5000])
        except LangDetectException as exc:
            raise Unavailable("language not detectable") from exc
        return ALIASES.get(code, code)

    def translate(self, text, code):
        if code not in self.models:
            if len(self.models) >= MAX_LANGUAGES:
                raise Unavailable(f"language cap reached before {code}")
            self.models[code] = self._loader(code)
        return self.models[code](text[:MAX_CHARS])

    @staticmethod
    def _tokenizer(root, code):
        """The package's own tokenization: SentencePiece when shipped, otherwise Moses + subword-nmt BPE (as Argos does)."""
        if (root / "sentencepiece.model").is_file():
            import sentencepiece
            sp = sentencepiece.SentencePieceProcessor(model_file=str(root / "sentencepiece.model"))
            return (lambda t: sp.encode(t, out_type=str)), (lambda toks: sp.decode_pieces(toks).replace("\u2581", " ").replace("_", " "))
        from sacremoses import MosesDetokenizer, MosesPunctNormalizer, MosesTokenizer
        from subword_nmt.apply_bpe import BPE
        normalizer, tokenizer, detokenizer = MosesPunctNormalizer(code), MosesTokenizer(code), MosesDetokenizer("en")
        with (root / "bpe.model").open(encoding="utf-8") as f:
            bpe = BPE(f)
        return ((lambda t: bpe.segment_tokens(" ".join(tokenizer.tokenize(normalizer.normalize(t))).strip("\r\n ").split(" "))),
                (lambda toks: detokenizer.detokenize(" ".join(toks).replace("@@ ", "").split(" "))))

    def _argos(self, code):
        self._ready()
        if self._index is None:
            with urlopen(Request(INDEX, headers={"User-Agent": AGENT}), timeout=60) as r:
                self._index = json.load(r)
        found = [p for p in self._index if p["from_code"] == code and p["to_code"] == "en"]
        if not found:
            raise Unavailable(f"no Argos model {code}->en")
        package = max(found, key=lambda p: [int(x) for x in str(p["package_version"]).split(".") if x.isdigit()])
        archive = self.workdir / f"{code}.argosmodel"
        digest = download(package["links"][0], archive)
        self.used.append({"from": code, "package_version": str(package["package_version"]), "sha256": digest})
        root = self.workdir / f"model-{code}"
        extract_model(archive, root)
        archive.unlink()
        import ctranslate2
        engine = ctranslate2.Translator(str(root / "model"), device="cpu", inter_threads=1)
        encode, decode = self._tokenizer(root, code)

        def run(text):
            pieces = chunks(text)
            results = engine.translate_batch([encode(p) for p in pieces], beam_size=1, max_decoding_length=256)
            return "\n".join(decode(r.hypotheses[0]) for r in results)

        return run
