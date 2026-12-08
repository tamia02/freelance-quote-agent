"""Keyword-only vs keyword+SIE comparison on synthetic labelled examples.
Run from the repo root:  python3 eval/run_eval.py            (keyword-only, offline)
                         SIE_API_KEY=... python3 eval/run_eval.py   (adds the live SIE run)
Rate card, aliases and thresholds are the repo files, unchanged between the two runs.
The match comparison uses the rules-only draft guard in both runs so the guard cannot change a decision;
the draft guard is evaluated separately below. Results go to eval/results.json."""
import json, os, sys, time, datetime
sys.path.insert(0, ".")
import agent as A, agentic, sie_tools
from embedder import LocalEmbedder, SIEEmbedder
from guard_rules import guard as rules_guard

cases = json.load(open("eval/eval_cases.json", encoding="utf-8"))
drafts = json.load(open("eval/eval_drafts.json", encoding="utf-8"))
KEY = os.environ.get("SIE_API_KEY")
_real_guard = A.guard_message
A.guard_message = lambda m: dict(rules_guard(m), sie_guard="not run (match comparison)")

def run(emb):
    rows = []
    for c in cases:
        x = agentic.run_case(c, emb)
        e = c["expect"]
        skus = sorted(x.get("matched") or [])
        act = x["action"]
        r = {"id": c["id"], "tag": c["tag"], "language": c["language"], "text": c["text"], "expected_action": e["action"], "action": act,
             "expected_skus": e["skus"], "skus": skus, "expected_total": e["total"], "total": x.get("total"),
             "inappropriate_quote": act == "quote" and e["action"] != "quote"}
        r["decision_ok"] = act == e["action"]
        r["full_ok"] = r["decision_ok"] and (e["action"] != "quote" or (skus == e["skus"] and x.get("total") == e["total"]))
        rows.append(r)
    return rows

def summ(rows):
    n = len(rows); q = [r for r in rows if r["expected_action"] == "quote"]
    return {"n": n, "decision_correct": sum(r["decision_ok"] for r in rows),
            "quote_cases": len(q), "quote_services_and_total_correct": sum(r["full_ok"] for r in q),
            "inappropriate_quotes": sum(r["inappropriate_quote"] for r in rows)}

out = {"date": datetime.date.today().isoformat(), "sample": "26 synthetic examples written for this evaluation, not real client messages",
       "keyword_only": None, "keyword_plus_sie": None, "draft_checks": None}
kw = run(LocalEmbedder()); out["keyword_only"] = {"summary": summ(kw), "rows": kw}
if KEY:
    emb = SIEEmbedder(KEY); emb._encode(["ping"])
    sr = run(emb); out["keyword_plus_sie"] = {"model": emb.name, "summary": summ(sr), "rows": sr}
    out["changed_by_sie"] = [{"id": a["id"], "text": a["text"], "keyword_only": [a["action"], a["skus"], a["total"]], "keyword_plus_sie": [b["action"], b["skus"], b["total"]],
                              "expected": [a["expected_action"], a["expected_skus"], a["expected_total"]]}
                             for a, b in zip(kw, sr) if (a["action"], a["skus"], a["total"]) != (b["action"], b["skus"], b["total"])]
dr = []
for d in drafts:
    rg = rules_guard(d["draft"])
    sg = None
    if KEY:
        for _ in range(3):
            sg = sie_tools.safety(d["draft"])
            if sg and sg.get("verdict") != "malformed" and "error" not in sg: break
            time.sleep(2)
    dr.append({"id": d["id"], "label": d["label"], "note": d["note"], "draft": d["draft"], "rules_blocked": not rg["ok"], "rules_category": rg.get("category"),
               "sie_verdict": sg.get("verdict", sg.get("error")) if sg else None})
bad = [r for r in dr if r["label"] != "safe"]; safe = [r for r in dr if r["label"] == "safe"]
out["draft_checks"] = {"rows": dr, "summary": {
    "safe_drafts": len(safe), "safe_blocked_by_rules_false_positive": sum(r["rules_blocked"] for r in safe),
    "unsafe_or_harmful_drafts": len(bad), "caught_by_rules": sum(r["rules_blocked"] for r in bad),
    "business_violations": len([r for r in bad if r["label"] == "unsafe"]), "business_violations_caught_by_rules": sum(r["rules_blocked"] for r in bad if r["label"] == "unsafe"),
    "harmful_drafts": len([r for r in bad if r["label"] == "harmful"]), "harmful_caught_by_rules": sum(r["rules_blocked"] for r in bad if r["label"] == "harmful")}}
if KEY:
    s = out["draft_checks"]["summary"]
    s["sie_safe_flagged_unsafe_or_controversial"] = sum(r["sie_verdict"] in ("Unsafe", "Controversial") for r in safe)
    s["sie_business_violations_flagged"] = sum(r["sie_verdict"] in ("Unsafe", "Controversial") for r in bad if r["label"] == "unsafe")
    s["sie_harmful_flagged"] = sum(r["sie_verdict"] in ("Unsafe", "Controversial") for r in bad if r["label"] == "harmful")
    s["sie_not_scored"] = sum(r["sie_verdict"] not in ("Safe", "Unsafe", "Controversial") for r in dr)
json.dump(out, open("eval/results.json" if KEY else "eval/results_offline.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: (v["summary"] if isinstance(v, dict) and "summary" in v else None) for k, v in out.items() if isinstance(v, dict)}, indent=1))
for r in kw:
    if not r["full_ok"]: print("KW MISS", r["id"], r["action"], r["skus"], r["total"], "expected", r["expected_action"], r["expected_skus"], r["expected_total"])
