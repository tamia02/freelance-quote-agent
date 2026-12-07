import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
os.chdir(os.path.join(os.path.dirname(__file__), ".."))
import json
from agent import decide
from embedder import LocalEmbedder, get_embedder

def run(emb=None):
    from pdf_io import write_pdf
    if not os.path.exists("data/briefs/c5.pdf"):
        os.makedirs("data/briefs", exist_ok=True)
        write_pdf("data/briefs/c5.pdf", ["Client brief - Urban Chai (synthetic)", "Request: landing page and website copywriting", "discount_asked_pct: 25", "Please confirm price and timeline."])
    cases = json.load(open("data/cases.json", encoding="utf-8"))
    return {c["id"]: decide(c, emb or LocalEmbedder()) for c in cases}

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

def test_sie_if_key():
    if not os.environ.get("SIE_API_KEY"):
        return
    emb = get_embedder()
    assert emb.name.startswith("sie:")
    r = run(emb)
    assert r["C1"]["action"] == "quote" and r["C2"]["action"] == "hold" and r["C3"]["action"] == "ask"
    assert r["C4"]["action"] == "quote" and r["C5"]["action"] == "hold"

def test_reply_in_client_language():
    r = run()
    assert r["C2"]["reply_language"] == "hinglish" and "agreed scope" in r["C2"]["draft_reply"] and r["C2"]["draft_reply"] != r["C2"]["draft_reply_en"]
    assert r["C4"]["reply_language"] == "hi" and any("\u0900" <= ch <= "\u097f" for ch in r["C4"]["draft_reply"])
    assert str(r["C4"]["total"]) in r["C4"]["draft_reply"]
    for x in r.values():
        assert x["draft_reply_en"] and x["guard"]["ok"]

def test_guard_blocks_hindi_and_hinglish_promises():
    from agent import guard
    assert not guard("Ye kaam bina paise ke ho jayega, guarantee hai")["ok"]
    assert not guard("यह काम मुफ्त में हो जाएगा")["ok"]
    assert not guard("We guarantee delivery")["ok"]
    assert guard("Shukriya. logo design ka quote INR 8000 hai.")["ok"]

def test_agent_loop_trace():
    from agentic import run_case
    cases = json.load(open("data/cases.json", encoding="utf-8"))
    for c in cases:
        r = run_case(c, LocalEmbedder())
        tools = [s["tool"] for s in r["trace"]]
        assert tools[0] == "read_request" and "apply_rules" in tools and tools[-1] == "followup"
        assert r["sent"] is False and r["followups"]
        if r["action"] == "hold":
            assert "hold" in tools and r["approval_queue"]

if __name__ == "__main__":
    test_actions(); test_nothing_sent_and_guarded(); test_sie_if_key(); test_agent_loop_trace(); test_reply_in_client_language(); test_guard_blocks_hindi_and_hinglish_promises(); print("ok")
