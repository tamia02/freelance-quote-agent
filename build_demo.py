"""Rebuild the data block inside index.html. Offline, no network, no key.
Cases C1-C5 come from output.json (the recorded SIE run). Cases C6+ come from
output_offline.json (made with `python3 agent.py --out output_offline.json`, keyword-only scorer).
Each result is tagged with the scorer that produced it, and the page shows that tag."""
import json, re
sie = json.load(open("output.json", encoding="utf-8"))
off = json.load(open("output_offline.json", encoding="utf-8"))
have = {r["case"] for r in sie["results"]}
results = [dict(r, embedder=sie["embedder"]) for r in sie["results"]]
results += [dict(r, embedder=off["embedder"]) for r in off["results"] if r["case"] not in have]
data = json.dumps({"embedder": "mixed", "results": results}, ensure_ascii=False)
html = open("index.html", encoding="utf-8").read()
html = re.sub(r'(<script id="data" type="application/json">).*?(</script>)', lambda m: m.group(1) + data.replace("</", "<\\/") + m.group(2), html, count=1, flags=re.S)
open("index.html", "w", encoding="utf-8").write(html)
print("cases in page:", [r["case"] for r in results])
