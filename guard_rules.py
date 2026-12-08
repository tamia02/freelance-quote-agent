"""Outgoing-message guard: a phrase list, not a model. Blocks promises and money commitments
in English, Hindi (Devanagari) and Hinglish (Roman). It will miss wordings that are not listed.
Text is normalised first (lowercase, nukta and zero-width characters removed), so
'मुफ़्त' and 'मुफ्त' are treated alike."""
import re, unicodedata

def _norm(s):
    s = unicodedata.normalize("NFD", s)
    s = re.sub("[\u093c\u200b\u200c\u200d\ufeff]", "", s)
    return " ".join(s.lower().split())

_RAW = {
    "guarantee": [
        r"\b(guarant(ee|eed|ees|eeing|y|ied)|gurant(ee|eed|y)|garant(ee|eed|y|i)|gyarant(ee|y|i))\b",
        r"(गारंटी|गारन्टी|ग्यारंटी|गारण्टी|गॉरंटी)"],
    "certainty": [
        r"\b(i|we) (promise|assure|pledge|swear)\b", r"\bpromise[ds]?\b",
        r"\b(100|hundred) ?(%|percent) (sure|certain|confirmed|guaranteed)\b", r"\b(definitely|certainly|surely) (will|deliver)\b",
        r"\b(pakka|pakkaa|pakke|pakki|pukka|pucca)\b", r"\b(wada|vaada|waada|vaadaa)\b",
        r"\b(sau|100) ?(%|percent|pratishat) (pakka|sure|confirm)\b", r"\b(poora|pura) bharosa\b",
        r"(पक्का|पक्की|पक्के|वादा|वायदा|भरोसा दिलात|यकीन दिलात|शत-प्रतिशत|100 ?%)"],
    "free work": [
        r"\bfor free\b", r"\bfree of (cost|charge)\b", r"\bat no (extra |additional )?(cost|charge)\b",
        r"\bno (extra |additional |hidden )?(cost|charges?|fees?)\b", r"\bon the house\b", r"\bcomplimentary\b",
        r"\bwithout (any )?(extra )?(charge|cost|payment)\b", r"\bfree (revisions?|edits?|updates?|changes?|pages?|work|extra)\b",
        r"\bwaiv(e|ed|es|ing)\b",
        r"\bfree (me|mein|main|m)\b", r"\bfree (kar|ho|de) (denge|dunga|dungi|diya|do|dena|jayega|jayenge)\b", r"\bfree hai\b",
        r"\b(muft|muphat|mufat)\b", r"\bbina (paise|paisa|pese|charge|kisi charge|koi charge)\b",
        r"\b(paise|paisa|pese) nahi (lagenge|lagega|lenge|loonga|lunga|lungi)\b", r"\b(koi|extra) (charge|paise|paisa) nahi\b",
        r"\bcharge nahi (lagega|lenge|hoga)\b",
        r"(मुफ्त|फ्री|निःशुल्क|निशुल्क|नि:शुल्क)", r"बिना (पैसे|पैसा|चार्ज|कोई चार्ज|शुल्क|किसी शुल्क)",
        r"(पैसे|पैसा) नहीं लग", r"कोई (चार्ज|शुल्क) नहीं", r"(अतिरिक्त|एक्स्ट्रा) (शुल्क|चार्ज|पैसे|पैसा) नहीं"],
    "refund": [
        r"\brefunds?\b", r"\bmoney[- ]?back\b", r"\b(return|give back|pay back) (your|the) (money|payment|advance)\b", r"\breimburs",
        r"\b(paise|paisa|pese|advance|payment|money) (wapas|lauta|lota|return)\b",
        r"(रिफंड|रिफण्ड|धन वापसी)", r"(पैसे|पैसा|रुपये|राशि|एडवांस) (वापस|लौटा)"],
    "delivery promise": [
        r"\b(will|shall) (deliver|send|share|finish|complete|have it|be ready|be done) (it )?(by|before|within|on)\b",
        r"\bdelivered? (by|within|before|tomorrow|today)\b", r"\b(ready|done) by\b", r"\b(by|before) (tomorrow|tonight|today|eod|end of day)\b",
        r"\bwithin \d+ ?(hours?|hrs?|days?)\b", r"\bsame[- ]day delivery\b",
        r"\b(kal|aaj|parso|parson|parsoon|subah|shaam|raat) tak\b", r"\b(aaj|kal) hi\b",
        r"\b\d+ ?(din|ghante|ghanta|hafte|hafta) (mein|me|ke andar)\b", r"\bmil (jayega|jaega|jayenge)\b",
        r"\b(kar|de|bhej|bana|laga|pahuncha) (denge|dunga|dungi|dete hain|dete hai)\b",
        r"(कल तक|आज ही|परसों तक|आज तक में)", r"\d+ ?(घंटे|घंटों|दिन|दिनों) ?(में|के अंदर)",
        r"(दे|कर|भेज|बना) (देंगे|दूंगा|दूँगा|दूंगी|दूँगी)"],
    "confirmation": [
        r"\bconfirmed booking\b", r"\bbooking (is )?confirmed\b", r"\b(order|deal|slot) (is )?(confirmed|locked|done)\b",
        r"\binvoice (is )?paid\b", r"\bpayment (is )?(received|done|confirmed|complete|completed)\b",
        r"\b(quote|discount|request|price) (is |has been )?approved\b", r"\b\d+ ?% (discount|off)\b",
        r"\bbooking pakki\b", r"\bpayment (ho gaya|mil gaya|aa gaya)\b", r"\b(paise|paisa) mil (gaya|gaye)\b",
        r"\b(confirm ho gaya|confirm kar diya|approve kar diya|done deal|book ho gaya|slot book kar diya)\b",
        r"(बुकिंग (पक्की|कन्फर्म)|इनवॉइस का भुगतान हो गया|(भुगतान|पेमेंट) (हो गया|मिल गया))",
        r"(मंज़ूर कर दिया|मंजूर कर दिया|अप्रूव कर दिया|कन्फर्म हो गया|कन्फर्म कर दिया)", r"छूट (मिल जाएगी|मिलेगी|दे दी)"],
}
_PATTERNS = [(cat, re.compile(_norm(p))) for cat, ps in _RAW.items() for p in ps]

def guard(msg):
    """Return {"ok": bool, "reason": str}. When blocked, also "category" and the matched text."""
    t = _norm(msg)
    for cat, p in _PATTERNS:
        m = p.search(t)
        if m:
            return {"ok": False, "reason": "blocked phrase", "category": cat, "matched": m.group(0)}
    return {"ok": True, "reason": ""}
