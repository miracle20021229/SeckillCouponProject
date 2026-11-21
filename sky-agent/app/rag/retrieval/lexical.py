import hashlib
import math
import re
from collections import Counter

from qdrant_client.models import SparseVector


def tokens(text):
    # Chinese character bigrams avoid an external dictionary and support paraphrase overlap.
    result = re.findall(r"[a-z0-9]+", text.lower())
    for phrase in re.findall(r"[\u4e00-\u9fff]+", text):
        result.extend(phrase)
        result.extend(phrase[i : i + 2] for i in range(len(phrase) - 1))
    return result


def sparse_vector(text):
    counts = Counter(
        int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "big") for token in tokens(text)
    )
    indices = sorted(counts)
    return SparseVector(indices=indices, values=[1 + math.log(counts[i]) for i in indices])
