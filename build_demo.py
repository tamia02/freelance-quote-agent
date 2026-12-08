"""Rebuild the data block inside index.html. Offline, no network, no key, no timestamps.
All 15 cases come from output.json (the recorded live SIE run) and are tagged source="recorded".
Cases missing from output.json (none today) come from output_offline.json and are tagged source="offline".
output_offline.json (made with `python3 agent.py --out output_offline.json`, keyword-only scorer) can also
add an `offline_addon` block to a recorded row: the staged add-on, scope review and line items that the
recorded run does not have. The recorded draft, guard verdict and trace stay exactly as recorded."""
import json, re
sie = json.load(open("output.json", encoding="utf-8"))
off = json.load(open("output_offline.json", encoding="utf-8"))
OFFLINE_LABEL = "Keyword-only offline row (not a recorded SIE run)"
off_by_case = {r["case"]: r for r in off["results"]}
have = {r["case"] for r in sie["results"]}
results = []
for r in sie["results"]:
    row = dict(r, embedder=sie["embedder"], source="recorded", source_label="Recorded SIE run")
    o = off_by_case.get(r["case"])
    if r.get("addon"):
        # the recorded SIE run already carries the add-on: use it as recorded, not the offline copy
        row["offline_addon"] = {"addon": r["addon"], "scope_review": r.get("scope_review", {}), "label": "Recorded SIE run", "source": "recorded"}
    elif o:
        block = {k: o[k] for k in ("addon", "scope_review") if k in o}
        # line items are only attached when they reproduce the recorded total
        if "line_items" not in r and o.get("line_items") and o.get("total") == r.get("total") and o.get("matched") == r.get("matched"):
            block["line_items"] = o["line_items"]
        if block:
            block["label"] = OFFLINE_LABEL
            block["source"] = "offline"
            row["offline_addon"] = block
    results.append(row)
for r in off["results"]:
    if r["case"] not in have:
        results.append(dict(r, embedder=off["embedder"], source="offline", source_label=OFFLINE_LABEL))
meta = {k: off[k] for k in ("source", "generated_by", "model_info") if k in off}
data = json.dumps({"embedder": "mixed", "recorded_embedder": sie["embedder"], "offline_info": meta, "results": results}, ensure_ascii=False)
html = open("index.html", encoding="utf-8").read()
html = re.sub(r'(<script id="data" type="application/json">).*?(</script>)', lambda m: m.group(1) + data.replace("</", "<\\/") + m.group(2), html, count=1, flags=re.S)
open("index.html", "w", encoding="utf-8").write(html)
print("cases in page:", [(r["case"], r["source"]) for r in results])
