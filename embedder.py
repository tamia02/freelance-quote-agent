"""Swappable similarity layer.
Default: local keyword overlap (no network).
With SIE_API_KEY set, `SIEEmbedder` is used (Superlinked Inference Engine).
"""
import os, re

def tokens(s):
    return set(re.findall(r"[\w\u0900-\u097F]+", s.lower()))

class LocalEmbedder:
    name = "local-keyword"
    def score(self, text, item):
        t = text.lower()
        best = 0.0
        for kw in item["keywords"]:
            if kw.lower() in t:
                best = max(best, 0.55 + 0.45 * min(1.0, len(kw) / 14))
            else:
                a, b = tokens(kw), tokens(t)
                if a:
                    best = max(best, 0.5 * len(a & b) / len(a))
        return round(min(best, 1.0), 2)

class SIEEmbedder(LocalEmbedder):
    name = "sie"
    def __init__(self, key):
        self.key = key
        # TODO: call SIE embeddings once console access exists; until then
        # this falls back to the local scorer so the pipeline stays runnable.
    def score(self, text, item):
        return super().score(text, item)

def get_embedder():
    key = os.environ.get("SIE_API_KEY")
    return SIEEmbedder(key) if key else LocalEmbedder()
