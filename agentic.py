"""Agent loop: plan -> act -> observe, with tools and a visible reasoning log.

The planner is a transparent rule-based policy (no LLM, no paid service): at each
step it looks at the state, writes down why, and picks the next tool. Tools:
read_request, match_rate_card, retry_match, check_history, apply_rules, guard_reply,
hold_for_approval, schedule_followup. The log is stored in output.json as `trace`.
Nothing is ever sent. Reminders go to a queue for the freelancer."""
import re
import agent as A

MAX_STEPS = 10

def t_read_request(st):
    st["text"], st["extra"] = A.extract(st["case"])
    x = st["extra"]
    seen = [f"{k}={x[k]}" for k in ("gst", "budget", "advance_pct") if x.get(k) is not None]
    seen += [k for k in ("rush", "pay_later") if x.get(k)]
    if x.get("injection"):
        seen.append("agent-directed instructions found")
    return (f"read {st['case']['format']} input ({st['case']['language']}), {len(st['text'])} chars, asks_free={x['asks_free']}"
            + ("; signals: " + ", ".join(seen) if seen else ""))

def t_match(st):
    st["cands"] = A.match(st["text"], st["emb"])
    top = st["cands"][0] if st["cands"] else (0, None)
    st["top_conf"] = top[0]
    return "top matches: " + ", ".join(f"{k} {s}" for s, k in st["cands"][:3]) if st["cands"] else "no match above 0"

def t_retry_match(st):
    """Observe-and-replan step: low confidence on the whole message, so score each sentence on its own."""
    st["retried"] = True
    parts = [p.strip() for p in re.split(r"[.!?\n]|\u0964", st["text"]) if len(p.strip()) > 8]
    best = {}
    for p in parts:
        for s, k in A.match(p, st["emb"]):
            best[k] = max(best.get(k, 0), s)
    merged = sorted(((s, k) for k, s in best.items()), reverse=True)[:3]
    if merged and merged[0][0] > st["top_conf"]:
        st["cands"], st["top_conf"] = merged, merged[0][0]
        return f"sentence-level match improved confidence to {merged[0][0]} ({merged[0][1]})"
    return "sentence-level match did not improve confidence, keep the first result"

def t_history(st):
    """Look up the client's past invoices and disputes. An overdue invoice or a scope dispute makes the rules hold."""
    h = A.check_history(st["case"])
    st["history"] = st["extra"]["history"] = h
    return ("HOLD FLAG: " if h["flag"] else "") + h["summary"]

def t_apply_rules(st):
    st["decision"] = A.apply_rules(st["case"], st["text"], st["extra"], st["cands"])
    d = st["decision"]
    obs = f"rules say {d['action'].upper()}: {d['reason']}"
    if d.get("addon"):
        a = d["addon"]
        obs += ("; add-on draft prepared for review (total " + str(a["total"]) + ", original stays HOLD)" if a["status"] == "ready_for_review"
                else "; add-on blocked: " + "; ".join(a["blockers"]))
    return obs

def t_guard(st):
    g = A.guard_message(st["decision"]["draft_reply"])
    st["guard"] = g
    if not g["ok"]:
        st["decision"].update(action="hold", needs_human_approval=True)
    sg = g.get("sie_guard")
    sg = (" (rules + SIE " + sg["model"] + ": " + sg.get("verdict", sg.get("error", "?")) + ")") if isinstance(sg, dict) else " (rules only: no SIE key)"
    return ("guard ok" if g["ok"] else "guard blocked the draft, forcing a hold") + sg

def t_hold(st):
    st["queued"] = True
    st["approval_queue"] = {"for": "freelancer", "item": st["case"]["id"], "draft": st["decision"]["draft_reply"]}
    return "put the draft in the freelancer approval queue, not sent"

def t_followup(st):
    a = st["decision"]["action"]
    hours, why = {"ask": (24, "client has not answered the question"),
                  "hold": (4, "freelancer has not decided on the held item"),
                  "quote": (48, "client has not replied to the quote")}[a]
    st["followups"] = [{"case": st["case"]["id"], "due_in_hours": hours, "reminder_for": "freelancer",
                        "text": f"Check {st['case']['id']}: {why}."}]
    return f"queued a reminder in {hours}h: {why}"

def plan(st):
    """Return (thought, tool_name) or None when done."""
    if "text" not in st:
        return "I need the plain text of the request first.", t_read_request
    if "cands" not in st:
        return "Score every rate-card item against the text (SIE embeddings plus keywords).", t_match
    if st["top_conf"] < A.RULES["min_match_confidence"] and not st.get("retried"):
        return f"Top confidence {st['top_conf']} is below {A.RULES['min_match_confidence']}. Before asking the client, try matching sentence by sentence.", t_retry_match
    if "history" not in st:
        return "Check what I know about this client (overdue invoices, past scope disputes) before deciding.", t_history
    if "decision" not in st:
        return "Apply the rules: injection check, client history, scope creep, discount limit, payment terms, confidence, quote size.", t_apply_rules
    if "guard" not in st:
        return "Check the draft reply for promises or money commitments before anything leaves.", t_guard
    d = st["decision"]
    if (d["action"] == "hold" or d.get("needs_human_approval")) and not st.get("queued"):
        return "A human must decide this one, so queue it for approval.", t_hold
    if "followups" not in st:
        return "Nothing should be forgotten, so schedule a reminder.", t_followup
    return None

def run_case(case, emb):
    st = {"case": case, "emb": emb}
    trace = []
    for n in range(1, MAX_STEPS + 1):
        p = plan(st)
        if not p:
            break
        thought, tool = p
        obs = tool(st)
        trace.append({"step": n, "plan": thought, "tool": tool.__name__[2:], "observation": obs})
    d = st["decision"]
    out = {"case": case["id"], "client": case["client"], "format": case["format"],
           "language": case["language"], "reply_language": A.reply_lang(case), "extracted_text": st["text"],
           "candidates": [{"sku": k, "confidence": s} for s, k in st["cands"]]}
    if st["extra"].get("stt"):
        out["stt"] = st["extra"]["stt"]
        if st["extra"].get("stt_reference"):
            out["stt_reference_transcript"] = st["extra"]["stt_reference"]
    out.update(d)
    out.update(guard=st["guard"], sent=False, trace=trace, followups=st.get("followups", []))
    if "approval_queue" in st:
        out["approval_queue"] = st["approval_queue"]
    return out
