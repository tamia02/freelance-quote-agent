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
    return {"gst": gst, "rush": bool(RUSH.search(t)), "budget": _first(BUDGET, t),
            "discount_text_pct": _first(DISC, t) or 0, "advance_pct": adv,
            "pay_later": bool(PAY_LATER.search(t)), "mentions_terms": bool(TERMS.search(t)),
            "injection": inj}
