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
