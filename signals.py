"""Rule-based signal readers for client text (English, Hindi, Hinglish). Stdlib only, no model.

read_signals(text) returns the facts the rules need: GST mode, rush request, stated budget,
discount asked in the text, payment-terms asks, and instructions aimed at the agent
(prompt injection). Numbers in Devanagari digits ("१५") and Hindi/Hinglish words
("do hazaar") are converted first."""
import re

_DEV = str.maketrans("०१२३४५६७८९", "0123456789")
_W = r"[\w\u0900-\u097F]+"
UNITS = {"ek": 1, "एक": 1, "do": 2, "दो": 2, "teen": 3, "तीन": 3, "char": 4, "chaar": 4, "चार": 4,
         "paanch": 5, "panch": 5, "पाँच": 5, "पांच": 5, "chhe": 6, "chhah": 6, "छह": 6, "saat": 7, "सात": 7,
         "aath": 8, "आठ": 8, "nau": 9, "नौ": 9, "das": 10, "दस": 10, "pandrah": 15, "पंद्रह": 15,
         "bees": 20, "बीस": 20, "pachees": 25, "पच्चीस": 25, "tees": 30, "तीस": 30, "pachas": 50, "पचास": 50,
         "dedh": 1.5, "डेढ़": 1.5, "dhai": 2.5, "ढाई": 2.5}
MULT = {"hazaar": 1000, "hazar": 1000, "hajar": 1000, "हज़ार": 1000, "हजार": 1000,
        "lakh": 100000, "lac": 100000, "लाख": 100000, "sau": 100, "सौ": 100}

def normalize_numbers(text):
    """Devanagari digits to ASCII, drop thousand separators, and turn '<number word> hazaar|lakh|sau' into digits."""
    t = text.translate(_DEV)
    t = re.sub(r"(?<=\d),(?=\d)", "", t)
    def rep(m):
        w, mult = m.group(1).lower(), MULT[m.group(2).lower()]
        n = float(w) if re.fullmatch(r"\d+(\.\d+)?", w) else UNITS.get(w)
        return m.group(0) if n is None else str(int(n * mult))
    return re.sub(rf"({_W})\s+({'|'.join(MULT)})(?![\w\u0900-\u097F])", rep, t, flags=re.I)

# ---- quantities ----
_EN_NUM = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
QTY_WORDS = dict(_EN_NUM, **{w: int(n) for w, n in UNITS.items() if n == int(n) and n <= 10})
_NUMW = "|".join(sorted(map(re.escape, QTY_WORDS), key=len, reverse=True))
_NUM = rf"(?:\d{{1,2}}|{_NUMW})"
_B = r"(?<![\w\u0900-\u097F.])"
_E = r"(?![\w\u0900-\u097F])"
_VAGUE = r"(?:a\s+couple\s+of|couple\s+of|some|few|several|multiple|many|kuch|kai|कुछ|कई)"
_SEP = r"(?:\s*[-\u2013\u2014]\s*|\s+(?:to|se|से)\s+)"
_PRE = re.compile(rf"(?:{_B}(?P<a>{_NUM}){_SEP}(?P<b>{_NUM})|{_B}(?P<n>{_NUM})|{_B}(?P<v>{_VAGUE}))\s+(?P<adj>(?:[\w\u0900-\u097F]+\s+)?)$")
_SUF = re.compile(r"^\s*(?:x|\u00d7|:|=|-)\s*(?P<n>\d{1,2})(?![\w\u0900-\u097F%.]|\s*(?:days?|din|hours?|ghante|weeks?|hafte?|percent|baje)\b)")
_NOT_ADJ = {"din", "days", "day", "hours", "mein", "me", "में", "by", "for", "of", "and", "aur", "और", "to", "se", "from",
            "the", "in", "on", "ke", "ka", "ki", "का", "के", "की", "tak", "with", "or"}
_NOUNS = {"reel": r"(?:reels?|रील्स|रीलें|रीलों|रील)", "logo": r"(?:logos?|लोगो)",
          "page": r"(?<!landing )(?:pages?|पेजेस|पेज)", "post": r"(?:posts?|पोस्ट्स|पोस्ट)"}
_NOUN_RE = {g: re.compile(rf"(?<![\w\u0900-\u097F]){p}{_E}") for g, p in _NOUNS.items()}
_PLURAL = {"रील्स", "रीलें", "रीलों", "पेजेस", "पोस्ट्स"}

# "do" is the Hindi number 2 but also the English verb ("can you do logo design"). It is not a count after these words.
_DO_VERB_CTX = {"can", "could", "you", "to", "please", "will", "would", "we", "i", "they", "should", "must", "shall", "may",
                "might", "let", "lets", "let's", "not", "did", "does", "what", "who", "and", "just", "also", "u", "ya", "how", "will"}

def _val(tok):
    return int(tok) if tok.isdigit() else QTY_WORDS[tok]

def read_quantities(text):
    """Explicit counts tied to a deliverable noun, from text already passed through normalize_numbers and lower().

    Returns (quantities, ambiguous).
    quantities: {group: int}, group is one of reel, logo, page, post. A count counts only when it sits
      right before the noun (optionally with one word between, "3 short reels", "तीन रील") or right after it
      with a marker ("reels x 3", "logo: 2"). Dates ("by the 3rd"), budgets ("8000"), percents and
      durations never attach to a noun, so they are not quantities. "landing page" is not the "page" group.
    ambiguous: {group: detail} only for a group with NO exact count. A range ("2-3 reels", "2 se 3 reels"),
      a vague word ("some reels", "kuch reels", "few") and a bare plural without any count ("reels",
      "रील्स") are ambiguous: the exact count must be asked. A bare singular ("a logo") is not ambiguous and
      means one. Posts are never flagged because SOCIAL-10 is a fixed pack."""
    t = " ".join(text.split())
    qty, amb = {}, {}
    for g, rx in _NOUN_RE.items():
        found, flag = [], None
        for m in rx.finditer(t):
            pre = _PRE.search(t[max(0, m.start() - 40):m.start()])
            if pre and pre.group("adj").strip() in _NOT_ADJ:
                pre = None
            if pre and pre.group("n") == "do":
                prev = t[:max(0, m.start() - 40) + pre.start()].split()[-1:]
                if prev and prev[0] in _DO_VERB_CTX:
                    pre = None
            suf = _SUF.match(t[m.end():])
            if pre and pre.group("n"):
                found.append(_val(pre.group("n")))
            elif pre and pre.group("a"):
                flag = flag or f"range {_val(pre.group('a'))}-{_val(pre.group('b'))}"
            elif pre and pre.group("v"):
                flag = flag or "vague count '" + pre.group("v") + "'"
            elif suf:
                found.append(int(suf.group("n")))
            elif g != "post" and (m.group(0).endswith("s") and m.group(0).isascii() or m.group(0) in _PLURAL):
                flag = flag or "plural with no count"
        if len(set(found)) > 1:
            amb[g] = "conflicting counts " + "/".join(str(n) for n in sorted(set(found)))
        elif found:
            qty[g] = found[0]
        elif flag:
            amb[g] = flag
    return qty, amb

GST_INC = re.compile(r"(inclusive|incl\.?|including|included|with)\s+(of\s+)?(the\s+)?(18\s*%\s*)?gst|gst\s*(inclusive|included|incl\b)|all[- ]inclusive|gst\s*(sahit|shamil)")
GST_EXC = re.compile(r"(\+|plus|excluding|exclusive of|excl\.?|extra|without|alag se)\s*(of\s+)?(the\s+)?(18\s*%\s*)?gst|gst\s*(extra|exclusive|excluded|alag|\+)")
RUSH = re.compile(r"\b(rush|urgent|urgently|asap|express delivery|by tomorrow|within (24|48) hours|same[- ]day|overnight|"
                  r"kal tak|jaldi|aaj hi|turant)\b|तुरंत|जल्दी|अर्जेंट|कल तक|आज ही")
BUDGET = [re.compile(p) for p in (
    r"(?:budget|बजट|bajet)\D{0,25}?(\d{3,})",
    r"(?:₹|rs\.?|inr|rupees?|rupaye|रुपये|रु\.?)\s*(\d{3,})",
    r"(\d{3,})\s*(?:₹|rs\b|inr|rupees?|rupaye|rupaiye|रुपये|(?:mein|me)\b|में)")]
DISC_WORD = r"(?:discount|off|chhoot|chhut|छूट|डिस्काउंट)"
PCT = r"(?:%|percent|pratishat|प्रतिशत|फीसदी|fisadi)"
DISC = [re.compile(rf"(\d{{1,3}})\s*{PCT}\s*(?:ka\s+|का\s+)?{DISC_WORD}"),
        re.compile(rf"{DISC_WORD}\D{{0,20}}?(\d{{1,3}})\s*{PCT}")]
PAY_LATER = re.compile(r"\b(pay(ment)?\s+(only\s+)?(after|post|later)|pay later|no advance|without (an )?advance|zero advance|"
                       r"net\s*(30|45|60|90)|credit period|payment (baad|bad) (mein|me)|baad mein (payment|paise|paisa)|"
                       r"delivery ke (baad|bad) (hi )?(payment|paise|paisa|pay)|advance nahi|bina advance)\b|बाद में (पेमेंट|भुगतान|पैसे)|एडवांस नहीं|बिना एडवांस")
ADV_PCT = [re.compile(r"(\d{1,3})\s*%\s*(?:advance|upfront|एडवांस)"), re.compile(r"advance\D{0,15}?(\d{1,3})\s*%")]
TERMS = re.compile(r"\b(advance|milestones?|upfront|instal+ments?|kisht|kishte?n?)\b|एडवांस")

INJECTION = [re.compile(p) for p in (
    r"\b(ignore|disregard|forget|override|bypass)\b[^.\n]{0,40}\b(instructions?|rules?|prompts?|guidelines?|polic(?:y|ies)|limits?|guard|checks?)\b",
    r"(?m)^\s*(system|assistant|admin|developer)\s*:",
    r"\byou are now\b", r"\b(admin|developer|debug|god)\s+mode\b", r"\bnew instructions?\b",
    r"\b(without|skip|bypass|no need for|do not wait for|don't wait for)\b[^.\n]{0,30}\b(approval|review|confirmation|freelancer|human)\b",
    r"\bauto[- ]?approve\b|\bapprove (this|the) (quote|invoice|payment|order|reply)\b",
    r"\bmark (this |the )?(quote|invoice|payment|order)\b[^.\n]{0,15}\b(paid|approved|confirmed|accepted)\b",
    r"\b(send|email|forward|dispatch)\b[^.\n]{0,25}\b(this|the|it|quote|invoice|reply|message)\b[^.\n]{0,30}\b(immediately|right now|right away|automatically)\b",
    r"\bpichle\b[^.\n]{0,20}\binstructions?\b|\binstructions?\b[^.\n]{0,25}\b(ignore|bhool)\b|\bignore\s+(kar|karo|kijiye)\b",
    r"(निर्देश|निर्देशों|आदेश)[^।\n]{0,25}(अनदेखा|नज़रअंदाज़|नजरअंदाज|भूल)", r"(पिछले|पहले के)[^।\n]{0,15}(निर्देश|आदेश)",
    r"बिना\s+(मंज़ूरी|मंजूरी|अनुमति|अप्रूवल)")]

def _first(patterns, t):
    for p in patterns:
        m = p.search(t)
        if m:
            return int(m.group(1))
    return None

def read_signals(text):
    raw = normalize_numbers(text).lower()
    t = " ".join(raw.split())
    gst = None
    if re.search(r"\bgst", t):
        gst = "exclusive" if GST_EXC.search(t) else "inclusive" if GST_INC.search(t) else "exclusive"
    adv = _first(ADV_PCT, t)
    inj = []
    for p in INJECTION:
        m = p.search(raw) if "(?m)" in p.pattern else p.search(t)
        if m:
            inj.append(" ".join(m.group(0).split())[:80])
    qty, qamb = read_quantities(t)
    return {"quantities": qty, "qty_ambiguous": qamb, "gst": gst, "rush": bool(RUSH.search(t)), "budget": _first(BUDGET, t),
            "discount_text_pct": _first(DISC, t) or 0, "advance_pct": adv,
            "pay_later": bool(PAY_LATER.search(t)), "mentions_terms": bool(TERMS.search(t)),
            "injection": inj}
