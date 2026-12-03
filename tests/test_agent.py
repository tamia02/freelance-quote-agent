import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
import json
from agent import decide
from embedder import LocalEmbedder

def run():
    cases = json.load(open("data/cases.json", encoding="utf-8"))
    return {c["id"]: decide(c, LocalEmbedder()) for c in cases}

def test_actions():
    r = run()
    assert r["C1"]["action"] == "quote"
    assert r["C2"]["action"] == "hold" and "scope creep" in r["C2"]["reason"]
    assert r["C3"]["action"] == "ask"
    assert r["C4"]["action"] == "quote" and "LOGO-REV" in r["C4"]["matched"]
    assert r["C5"]["action"] == "hold"

def test_nothing_sent_and_guarded():
    for x in run().values():
        assert x["sent"] is False and x["guard"]["ok"]

if __name__ == "__main__":
    test_actions(); test_nothing_sent_and_guarded(); print("ok")
