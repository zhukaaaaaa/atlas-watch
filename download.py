import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

MODEL = Path(__file__).resolve().parent / "models/qwen2.5-0.5b-instruct-q4_k_m.gguf"
SHA = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"


def verify(path):
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != SHA:
            raise ValueError("Model checksum mismatch")


SIZE = 491400032
URL = (
    "https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/" + MODEL.name
)


class TrustedRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        u = urllib.parse.urlsplit(newurl)
        if (
            u.scheme != "https"
            or u.username is not None
            or u.port not in (None, 443)
            or not (
                u.hostname == "huggingface.co"
                or (u.hostname or "").endswith((".hf.co", ".huggingface.co"))
            )
        ):
            raise ValueError("Unexpected model download destination")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch():
    MODEL.parent.mkdir(exist_ok=True)
    if MODEL.exists():
        verify(MODEL)
        return
    opener = urllib.request.build_opener(TrustedRedirect)
    with tempfile.NamedTemporaryFile(dir=MODEL.parent, delete=False) as out:
        tmp = Path(out.name)
    try:
        with opener.open(URL, timeout=30) as src, tmp.open("wb") as f:
            while chunk := src.read(1024 * 1024):
                if f.tell() + len(chunk) > SIZE:
                    raise ValueError("Oversized model")
                f.write(chunk)
        verify(tmp)
        os.replace(tmp, MODEL)
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    fetch()
    print("Model ready")
