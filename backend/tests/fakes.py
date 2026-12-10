import hashlib
import re

import numpy as np

DIM = 256
_WORD = re.compile(r"\w+")


def fake_embed(texts: list[str]) -> np.ndarray:
    """Stand-in for a sentence-transformers model: bag of words hashed into DIM buckets.

    Deterministic and instant; texts sharing words get similar vectors, so search results
    in tests are meaningful. Rows are L2-normalised like the real model's output.
    """
    vectors = np.zeros((len(texts), DIM), dtype=np.float32)
    for row, text in enumerate(texts):
        for word in _WORD.findall(text.lower()):
            bucket = (
                int.from_bytes(hashlib.md5(word.encode()).digest()[:4], "little") % DIM
            )
            vectors[row, bucket] += 1
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    return vectors / np.where(norms == 0, 1, norms)


def make_docx(text: str) -> bytes:
    """A DOCX with one paragraph per line of `text`."""
    from io import BytesIO

    from docx import Document

    doc = Document()
    for line in text.splitlines():
        doc.add_paragraph(line)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def make_pdf(text: str) -> bytes:
    """A minimal one-page PDF showing `text` line by line (Helvetica, WinAnsi for æøå)."""

    def escape(line: str) -> bytes:
        raw = line.encode("cp1252")
        return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    lines = b"".join(b"(" + escape(line) + b") '\n" for line in text.splitlines())
    stream = b"BT /F1 10 Tf 14 TL 50 800 Td\n" + lines + b"ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>"
        ),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    pdf = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref = len(pdf)
    pdf += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    pdf += b"".join(b"%010d 00000 n \n" % o for o in offsets)
    pdf += b"trailer\n<< /Size %d /Root 1 0 R >>\n" % (len(objects) + 1)
    pdf += b"startxref\n%d\n%%%%EOF\n" % xref
    return pdf


class FakeLLM:
    """Returns a fixed reply and records every call; stands in for an LLMClient."""

    def __init__(self, reply: str = ""):
        self.reply = reply
        self.calls: list[tuple[str, str]] = []

    def complete(self, system: str, prompt: str) -> str:
        self.calls.append((system, prompt))
        return self.reply
