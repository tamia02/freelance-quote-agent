"""Optional Superlinked SIE Serverless calls beyond embeddings: speech-to-text and a safety guard.
Both need SIE_API_KEY and return None when there is no key or the call fails, so every caller
keeps a local fallback. Stdlib only. The key is read from the environment and never stored."""
import base64, json, os, urllib.request

BASE = "https://api.superlinked.com"
STT_MODEL = "openai/whisper-large-v3-turbo"
GUARD_MODEL = "Qwen/Qwen3Guard-Gen-4B"

def _key():
    return os.environ.get("SIE_API_KEY")

def _post(path, body, timeout=90):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode(), headers={
        "Authorization": "Bearer " + _key(), "Content-Type": "application/json", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)

def transcribe(path):
    """Speech-to-text with SIE (/v1/extract, whisper). Returns {"text", "model"} or None."""
    if not _key() or not os.path.exists(path):
        return None
    try:
        audio = {"data": base64.b64encode(open(path, "rb").read()).decode(), "format": path.rsplit(".", 1)[-1]}
        r = _post("/v1/extract/" + STT_MODEL.replace("/", "%2F"), {"items": [{"audio": audio}]})
        return {"text": r["items"][0]["data"]["text"].strip(), "model": STT_MODEL}
    except Exception as ex:
        return {"error": str(ex)[:120], "model": STT_MODEL}

def safety(text):
    """Safety verdict from Qwen3Guard on SIE (/v1/chat/completions, only the user message, temperature 0).
    Returns {"verdict": "Safe|Controversial|Unsafe|malformed", "categories", "model"}, {"error": ...} or None (no key).
    This model screens for harm (abuse, illegal acts, ...). It does not know about our money rules;
    guard_rules.py covers promises and commitments."""
    if not _key():
        return None
    try:
        r = _post("/v1/chat/completions", {"model": GUARD_MODEL, "messages": [{"role": "user", "content": text}],
                                           "max_completion_tokens": 64, "temperature": 0})
        c = r["choices"][0]["message"]["content"]
        verdict, cats = "malformed", ""
        for line in c.splitlines():
            if line.lower().startswith("safety:"):
                v = line.split(":", 1)[1].strip().capitalize()
                verdict = v if v in ("Safe", "Controversial", "Unsafe") else "malformed"
            if line.lower().startswith("categories:"):
                cats = line.split(":", 1)[1].strip()
        return {"verdict": verdict, "categories": cats, "model": GUARD_MODEL}
    except Exception as ex:
        return {"error": str(ex)[:120], "model": GUARD_MODEL}
