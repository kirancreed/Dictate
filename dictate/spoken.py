"""Spoken formatting: what people say out loud, written the way they mean it. Offline, instant, no AI.

* emails and links: "name at example dot com" -> name@example.com, "example dot com slash docs" -> example.com/docs
* file names: "report dot pdf" -> report.pdf
* spoken punctuation: "comma", "full stop", "question mark", "new line", "new paragraph", brackets, quotes
* symbols: "hashtag launch" -> #launch, "at the rate" -> @, "ampersand" -> &, "slash", "underscore"
* spelled letters: "S A M P L E" -> SAMPLE, "A B 123" -> AB123
* short forms and names: ai -> AI, pdf -> PDF, iphone -> iPhone, github -> GitHub
* code: "camel case user name" -> userName, "snake case", "pascal case", "kebab case", "constant case"
* changes of mind: "Tuesday, no wait, Wednesday" -> "Wednesday", "scratch that" removes what came just before
* noise: a cough or "mm-hmm" on its own types nothing

fit_to_context() makes the text fit what is already in the text box: no stray capital in the middle of a
sentence, a space before the text when needed, and no space or full stop where they don't belong.

Every function here leaves the text as it was if anything goes wrong.
"""
from __future__ import annotations

import re

# --------------------------------------------------------------------------- shared word lists
TLDS = ("com|org|net|in|io|co|ai|dev|app|edu|gov|me|info|biz|xyz|us|uk|tech|online|site|store|"
        "blog|live|cloud|gg|tv|ly|so")
EXTENSIONS = ("pdf|docx?|xlsx?|pptx?|csv|txt|md|json|toml|ya?ml|xml|html?|css|js|ts|tsx|jsx|py|java|"
              "cpp|cs|go|rs|rb|php|sql|sh|bat|ps1|exe|msi|zip|rar|7z|png|jpe?g|gif|svg|webp|mp3|mp4|"
              "wav|mov|log|ini|cfg|env|lock")
DIGIT_WORDS = {"zero": "0", "oh": "0", "o": "0", "one": "1", "two": "2", "three": "3", "four": "4",
               "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9"}
# Words before "comma", "period", "dash" ... that mean the word itself is meant: "put a comma here".
DETERMINERS = {"a", "an", "the", "this", "that", "these", "those", "each", "every", "any", "no", "my", "your",
               "our", "their", "his", "her", "its", "one", "same", "another", "trial", "grace", "time",
               "waiting", "notice", "first", "last", "next", "long", "short", "given", "free", "cooling",
               "holding", "lock", "lock-in", "probation", "month", "week", "year", "day", "test", "billing"}

# Words before "at" that are not the name part of an email address: "she works at infosys dot com".
NOT_EMAIL_NAMES = {"works", "work", "worked", "working", "lives", "live", "lived", "living", "based", "stay",
                   "stays", "stayed", "staying", "studies", "study", "studied", "studying", "job", "jobs", "him",
                   "them", "joined", "join", "interned", "intern", "shop", "shopping", "buy", "bought", "order",
                   "ordered", "available", "listed", "found", "posted", "hosted", "online", "sale", "sold",
                   "everything", "stuff", "items", "it", "us", "me", "her", "look", "looking", "arrive", "arrived"}

# Common words: one of these at the start of a dictation in the middle of a sentence gets a small letter.
COMMON = set("""
a about above after again against all almost also always am an and another any anyone anything are around as
ask at away back be because been before being below best better between both but by call can come could day
did do does doing done down during each even ever every few find first for from get give go going good got
great had has have having he her here hers him his how however i if in into is it its just keep kind know
last later least less let like little look made make many may maybe me might more most much must my need
never new next no nor not nothing now of off often oh ok okay on once one only or other our out over own
please put quite rather really right said same say see she should show since so some something soon still
such sure take tell than thank thanks that the their them then there these they thing think this those
though through thus to today together tomorrow too try under until up upon us use very want was way we
well were what when where whether which while who whom whose why will with within without would yes yet
you your yours also plus send sent check let's i'm it's that's there's we're they're you're don't doesn't
didn't can't won't isn't aren't wasn't i'll we'll you'll he's she's what's here's
""".split())

# Short forms and names that speech recognition writes in the wrong case.
NAMES = {
    "ai": "AI", "api": "API", "apis": "APIs", "pdf": "PDF", "pdfs": "PDFs", "url": "URL", "urls": "URLs",
    "usb": "USB", "hr": "HR", "ceo": "CEO", "ceos": "CEOs", "cto": "CTO", "cfo": "CFO", "coo": "COO",
    "kpi": "KPI", "kpis": "KPIs", "eta": "ETA", "faq": "FAQ", "faqs": "FAQs", "sql": "SQL", "html": "HTML",
    "css": "CSS", "json": "JSON", "xml": "XML", "ui": "UI", "ux": "UX", "pc": "PC", "pcs": "PCs",
    "otp": "OTP", "otps": "OTPs", "upi": "UPI", "gst": "GST", "emi": "EMI", "emis": "EMIs", "atm": "ATM",
    "kyc": "KYC", "ifsc": "IFSC", "pnr": "PNR", "sms": "SMS", "gps": "GPS", "cv": "CV", "llm": "LLM",
    "llms": "LLMs", "saas": "SaaS", "b2b": "B2B", "b2c": "B2C", "id": "ID", "ids": "IDs", "qa": "QA",
    "seo": "SEO", "crm": "CRM", "erp": "ERP", "aws": "AWS", "ip": "IP", "vpn": "VPN", "ram": "RAM",
    "cpu": "CPU", "gpu": "GPU", "ssd": "SSD", "hdmi": "HDMI", "nri": "NRI", "pan": None, "eod": "EOD",
    "asap": "ASAP", "fyi": "FYI", "wfh": "WFH", "ppt": "PPT", "ppts": "PPTs", "iphone": "iPhone",
    "iphones": "iPhones", "ipad": "iPad", "ios": "iOS", "macos": "macOS", "github": "GitHub",
    "youtube": "YouTube", "linkedin": "LinkedIn", "whatsapp": "WhatsApp", "powerpoint": "PowerPoint",
    "javascript": "JavaScript", "typescript": "TypeScript", "chatgpt": "ChatGPT", "gmail": "Gmail",
    "wifi": "Wi-Fi", "wi-fi": "Wi-Fi", "bluetooth": "Bluetooth", "excel": None, "google": "Google",
    "microsoft": "Microsoft", "windows": None, "python": None, "paypal": "PayPal", "gpay": "GPay",
    "phonepe": "PhonePe", "paytm": "Paytm", "ok": None, "tv": "TV", "ac": "AC", "dm": "DM", "dms": "DMs",
}
_KNOWN_CAPS = {v for v in NAMES.values() if v and v.isupper()}
ID_BEFORE = {"my", "your", "his", "her", "our", "their", "the", "user", "login", "email", "employee", "student",
             "customer", "order", "transaction", "session", "an", "this", "that", "apple", "aadhaar", "voter",
             "photo", "government", "valid", "upi", "account", "ticket", "booking", "reference", "tracking"}
ID_AFTER = {"number", "card", "proof", "is", "please", "and", "password", "no"}
NAME_PHRASES = [
    (r"git\s+hub", "GitHub"), (r"you\s+tube", "YouTube"), (r"what'?s\s+app", "WhatsApp"),
    (r"power\s+point", "PowerPoint"), (r"java\s+script", "JavaScript"), (r"type\s+script", "TypeScript"),
    (r"chat\s+gpt", "ChatGPT"), (r"i\s+phone", "iPhone"), (r"mac\s+os", "macOS"), (r"wi\s+fi", "Wi-Fi"),
    (r"pay\s+pal", "PayPal"), (r"phone\s+pe", "PhonePe"), (r"g\s+pay", "GPay"), (r"linked\s+in(?=\s+(?:profile|post|page|account|message|request|connection)s?\b)", "LinkedIn"),
]

NOISE = {"mm", "mmm", "hmm", "hm", "hmmm", "mhm", "mm-hmm", "mmhmm", "uh-huh", "uh-uh", "huh", "ugh", "ah",
         "aah", "oh", "ooh", "eh", "um", "uh", "er", "erm", "ha", "haha", "heh", "cough", "coughs", "coughing",
         "sneeze", "sneezes", "achoo", "sigh", "sighs", "tsk", "shh", "psst", "noise", "music", "laughs",
         "laughter", "laughing", "inaudible", "silence", "breathing", "clears throat"}
_SOUND_TAG = re.compile(r"[\[(](?:cough(?:s|ing)?|sneez(?:e|es|ing)|laugh(?:s|ter|ing)?|noise|music|"
                        r"inaudible|silence|breathing|sigh(?:s)?|clears throat|applause|blank_audio)[\])]", re.I)


def _safe(fn):
    def run(text, *a, **k):
        if not text:
            return text
        try:
            return fn(text, *a, **k)
        except Exception as exc:  # never lose a dictation over formatting
            print(f"[format] left as is ({type(exc).__name__}: {exc})")
            return text
    run.__name__ = fn.__name__
    run.__doc__ = fn.__doc__
    return run


# --------------------------------------------------------------------------- noise
@_safe
def drop_noise(text: str) -> str:
    """'' when the text is only a cough, a sound tag or "mm-hmm"; sound tags are removed anywhere."""
    t = _SOUND_TAG.sub(" ", text)
    words = [w for w in re.split(r"[\s,.!?;:…]+", t.lower()) if w]
    if not words or all(w in NOISE for w in words) or " ".join(words) in NOISE:
        return ""
    if t == text:
        return text
    return re.sub(r"\s{2,}", " ", re.sub(r"\s+([,.!?;:])", r"\1", t)).strip(" ,")


# --------------------------------------------------------------------------- spelled letters
_LETTER = r"(?:[A-Z]\.?)"
_LETTER_RUN = re.compile(rf"(?<![\w.'-])({_LETTER}(?:[\s-]+{_LETTER})+)(?![\w'-])")
_LETTER_DASHED = re.compile(r"(?<![\w-])([A-Za-z](?:-[A-Za-z]){2,})(?![\w-])")


def _join_letters(text: str) -> str:
    def run(m):
        letters = re.findall(r"[A-Z]", m.group(1))
        toks = re.findall(r"[A-Z]\.?", m.group(1))
        inner = [x.endswith(".") for x in toks[:-1]]
        if any(inner) and (not all(inner) or len(toks) < 3):
            return m.group(0)  # "plan B. I think" is two sentences, not "BI"
        if len(letters) == 2 and ("I" in letters or "A" in letters) and m.group(1).count(".") == 0:
            # "I A" or "A I" in a sentence is rarely spelling; "A B" and "B A" still are
            if letters in (["I", "A"], ["A", "I"], ["I", "I"]):
                return m.group(0)
        tail = "." if m.group(1).endswith(".") and m.end() == len(text) else ""
        return "".join(letters) + tail
    text = _LETTER_RUN.sub(run, text)
    text = _LETTER_DASHED.sub(lambda m: m.group(1).replace("-", "").upper(), text)
    # letters next to the digits of an ID: "AB 123" -> AB123 (only spelled letters, 2-3 capitals)
    text = re.sub(r"\b([A-Z]{1,3}) (\d{2,})\b(?![.,:]\d)",
                  lambda m: m.group(0) if m.group(1) in ("I", "A", "AM", "PM", "AND", "OR", "TO", "IN", "AT", "ON")
                  or m.group(1) in _KNOWN_CAPS else m.group(1) + m.group(2), text)
    return text


# --------------------------------------------------------------------------- emails, links, files
_DOT = r"\s*(?:\bdot\b|\.)\s*"
_DOT_WORD = r"\s+dot\s+"
_JOIN = {"dot": ".", "underscore": "_", "hyphen": "-", "dash": "-", "minus": "-"}
_LOCAL = (r"(?P<local>[A-Za-z][\w+]*(?:(?:\s+(?:dot|underscore|hyphen|dash)\s+|[._-])[A-Za-z0-9][\w+]*)*"
          r"(?:\s+(?:\d+|zero|oh|one|two|three|four|five|six|seven|eight|nine)\b)*)")
_EMAIL = re.compile(
    _LOCAL + r"\s*(?:\s(?:at\s+the\s+rate(?:\s+of)?|at)\s|@)\s*"
    r"(?P<domain>[A-Za-z0-9][\w-]*(?:" + _DOT + r"[A-Za-z0-9][\w-]*)*?" + _DOT + r"(?:" + TLDS + r"))\b"
    r"(?!\s*(?:dot|\.)\s*[A-Za-z]{2})", re.I)
_URL = re.compile(
    r"(?P<scheme>\bhttps?\s*(?::|\s+colon)?\s*(?:/\s*/|slash\s+slash|//)\s*)?"
    r"(?P<host>(?:\bwww" + _DOT + r")?[A-Za-z0-9][\w-]*(?:" + _DOT + r"[A-Za-z0-9][\w-]*)*?" + _DOT_WORD +
    r"(?:" + TLDS + r")\b|(?:\bwww\.)?[A-Za-z0-9][\w-]*(?:\.[A-Za-z0-9][\w-]*)*\.(?:" + TLDS + r")\b)"
    r"(?P<path>(?:\s*(?:\bslash\b|/)\s*[\w-]+(?:\.[\w-]+)*)*(?:\s*(?:\bslash\b|/))?)", re.I)
_FILE = re.compile(r"\b([\w-]+(?:\s+(?:underscore|hyphen|dash)\s+[\w-]+)*)\s+dot\s+(" + EXTENSIONS + r")\b", re.I)


def _local_part(s: str) -> str:
    out = []
    for w in re.split(r"\s+", s.strip()):
        lw = w.lower()
        if lw in _JOIN:
            out.append(_JOIN[lw])
        elif lw in DIGIT_WORDS and out:
            out.append(DIGIT_WORDS[lw])
        else:
            out.append(lw)
    return "".join(out)


def _host(s: str) -> str:
    return re.sub(_DOT, ".", s.strip()).lower().replace(" ", "")


def _emails_and_links(text: str) -> str:
    def email(m):
        local = m.group("local").strip()
        if " " not in local and "." not in local and "_" not in local and \
                (local.lower() in COMMON or local.lower() in NOT_EMAIL_NAMES):
            return m.group(0)  # "he works at microsoft dot com"
        return _local_part(m.group("local")) + "@" + _host(m.group("domain"))
    text = _EMAIL.sub(email, text)

    def url(m):
        host = m.group("host")
        prev = text[:m.start()].split()
        if " " not in host.strip() and not m.group("scheme") and not re.search(r"\bslash\b|/", m.group("path") or ""):
            return m.group(0)  # already written as a link, nothing to join
        if prev and prev[-1].lower() in DETERMINERS and "dot" in host.lower() and not m.group("scheme"):
            first = host.split()[0].lower()
            if first not in ("www",):
                return m.group(0)  # "a dot in the box"
        scheme = ""
        if m.group("scheme"):
            scheme = "https://" if m.group("scheme").lower().startswith("https") else "http://"
        path = m.group("path") or ""
        path = re.sub(r"\s*(?:\bslash\b|/)\s*", "/", path)
        return scheme + _host(host) + path
    text = _URL.sub(url, text)
    text = _FILE.sub(_file, text)
    return text


def _file(m):
    name = m.group(1)
    if " " in name.strip():
        name = "".join(_JOIN.get(w.lower(), w) for w in name.split())
    return name + "." + m.group(2).lower()


# --------------------------------------------------------------------------- spoken punctuation
_P = r"[ \t]*[,.;:!?]?[ \t]*"   # punctuation the speech engine may have put around a spoken mark
MARKS = [
    (r"new\s+paragraph|next\s+paragraph", "\n\n", True),
    (r"new\s*line|next\s+line|line\s+break", "\n", True),
    (r"full\s*-?\s*stop|period", ".", False),
    (r"question\s+mark", "?", False),
    (r"exclamation\s+(?:mark|point)", "!", False),
    (r"semi\s*-?\s*colon", ";", False),
    (r"colon", ":", False),
    (r"comma", ",", False),
    (r"ellipsis|dot\s+dot\s+dot", "...", False),
]
_GUARD_AFTER = {"period": r"\s+of\b", "colon": r"\s+(?:cancer|surgery|cleanse)\b",
                "new line": r"\s+(?:of|for)\b", "comma": r"\s+(?:separated|delimited)\b"}


def _prev_word(text: str, i: int) -> str:
    m = re.search(r"([\w'-]+)\W*$", text[:i])
    return m.group(1).lower() if m else ""


def _spoken_marks(text: str, code: bool = False) -> str:
    for pat, mark, is_break in MARKS:
        rx = re.compile(_P + r"\b(?:" + pat + r")\b" + _P, re.I)
        out, last = [], 0
        for m in rx.finditer(text):
            word = re.sub(r"\s+", " ", m.group(0).strip(" \t,.;:!?").lower())
            core_start = m.start() + len(m.group(0)) - len(m.group(0).lstrip(" \t,.;:!?"))
            prev = _prev_word(text, core_start)
            prev2 = [w.lower() for w in re.findall(r"[\w'-]+", text[:core_start])[-2:]]
            if not is_break and word in ("period", "colon", "comma") and any(w in DETERMINERS for w in prev2):
                continue
            guard = _GUARD_AFTER.get(word.replace("next ", "new ").replace("newline", "new line"))
            if word in ("semicolon", "semi colon", "semi-colon", "ellipsis", "dot dot dot"):
                prev = ""
            if prev in DETERMINERS and not (is_break and prev in ("that", "this")) or \
                    (guard and re.match(guard, text[m.end() - len(m.group(0)) + len(m.group(0).rstrip()):], re.I)):
                continue
            if guard and re.match(guard, text[core_start + len(m.group(0).strip(" \t,.;:!?")):], re.I):
                continue
            if word in ("period", "colon") and not prev:
                continue  # a lone "Period." is someone saying the word
            out.append(text[last:m.start()])
            nxt = text[m.end():]
            if is_break:
                out.append(mark)
            else:
                out.append(mark + ("" if not nxt or nxt[0] in "\n" else " "))
            last = m.end()
        out.append(text[last:])
        text = "".join(out)
    # brackets and quotes
    if code or re.search(r"\b(?:close|closed|right)\s+(?:bracket|parenthesis|paren)", text, re.I):
        text = re.sub(r"[ \t]*\b(?:open|left)\s+(?:bracket|parenthesis|paren|round\s+bracket)\b[,.]?[ \t]*", " (",
                      text, flags=re.I)
    text = re.sub(r"[ \t,]*\b(?:close|closed|right)\s+(?:bracket|parenthesis|paren|round\s+bracket)\b[ \t]*", ") ", text, flags=re.I)
    text = re.sub(r"[ \t]*\bopen\s+square\s+bracket\b[ \t]*", " [", text, flags=re.I)
    text = re.sub(r"[ \t]*\bclose\s+square\s+bracket\b[ \t]*", "] ", text, flags=re.I)
    text = re.sub(r"[ \t]*\b(?:open\s+(?:curly\s+)?brace|open\s+curly\s+bracket)\b[ \t]*", " {", text, flags=re.I)
    text = re.sub(r"[ \t]*\b(?:close\s+(?:curly\s+)?brace|close\s+curly\s+bracket)\b[ \t]*", "} ", text, flags=re.I)
    q = re.compile(r"[ \t]*\b(?:open\s+quotes?|begin\s+quote|quote)\b[,:]?[ \t]*(.+?)[ \t,.]*\b(?:close\s+quotes?|"
                   r"end\s+(?:of\s+)?quote|unquote)\b[ \t]*", re.I)
    text = q.sub(lambda m: ' "' + m.group(1).strip() + '" ' if re.search(r"[A-Za-z0-9]", m.group(1))
                 and not re.fullmatch(r"\s*un", m.group(1)) else m.group(0), text)
    text = re.sub(r"[ \t]*\bhyphen\b[ \t]*", "-", text, flags=re.I)
    return text


# --------------------------------------------------------------------------- symbols
_NOT_VERB_BEFORE_SLASH = {"they", "we", "you", "i", "will", "to", "would", "can", "could", "should", "must",
                          "might", "may", "shall", "did", "do", "does", "please", "and", "or"}


def _symbols(text: str) -> str:
    text = re.sub(r"\bhash\s*tag\s+(\w+)", lambda m: "#" + m.group(1), text, flags=re.I)
    text = re.sub(r"\bhash\s+(?:sign|symbol)\s*(?=\w)", "#", text, flags=re.I)
    # "at the rate" (said for @) but not "at the rate of 5%"
    text = re.sub(r"\s*\b(?:at\s+the\s+rate|at\s+sign)\b(?!\s+of\b)\s*(?=[A-Za-z0-9_])",
                  lambda m: " @", text, flags=re.I)
    text = re.sub(r"(?<![\w@])@\s+(?=\w)", "@", text)
    text = re.sub(r"\s*\bampersand\b\s*", " & ", text, flags=re.I)
    text = re.sub(r"\s*\bunderscore\b\s*", "_", text, flags=re.I)
    text = re.sub(r"\s*\bback\s*slash\b\s*", "\\\\", text, flags=re.I)

    def slash(m):
        prev = _prev_word(text, m.start())
        if not prev or prev in _NOT_VERB_BEFORE_SLASH and prev not in ("and", "or"):
            return m.group(0)
        return "/"
    text = re.sub(r"\s*\b(?:forward\s+)?slash\b\s*(?=\w)", slash, text, flags=re.I)
    text = re.sub(r"\s*\basterisk\b\s*", " * ", text, flags=re.I)
    text = re.sub(r"\bdollar\s+sign\s*", "$", text, flags=re.I)
    text = re.sub(r"\s*\bpercent(?:age)?\s+sign\b", "%", text, flags=re.I)
    text = re.sub(r"\s*\bplus\s+sign\b\s*", " + ", text, flags=re.I)
    text = re.sub(r"\s*\bequals?\s+sign\b\s*", " = ", text, flags=re.I)
    text = re.sub(r"\btilde\s*", "~", text, flags=re.I)
    text = re.sub(r"\s*\b(?:pipe\s+(?:symbol|sign)|vertical\s+bar)\b\s*", " | ", text, flags=re.I)
    text = re.sub(r"\s*\bgreater\s+than\s+sign\b\s*", " > ", text, flags=re.I)
    text = re.sub(r"\s*\bless\s+than\s+sign\b\s*", " < ", text, flags=re.I)
    text = re.sub(r"\s*\b(?:em\s+dash|long\s+dash)\b\s*", " – ", text, flags=re.I)
    return text


# --------------------------------------------------------------------------- code
CASES = r"camel\s*case|snake\s*case|pascal\s*case|kebab\s*case|constant\s*case|all\s+caps|upper\s*case|lower\s*case"
_CASE_STOP = (r"equals|and|then|is|to|in|of|the|with|for|from|dot|comma|open|close|plus|minus|times|"
              r"semicolon|colon|new|space")
_CASE_RX = re.compile(r"\b(" + CASES + r")\b[,:]?\s+((?:(?!(?:" + _CASE_STOP + r")\b)[A-Za-z0-9]+[ \t]*){1,8}?)"
                      r"(?=[ \t]*(?:[^\w \t]|$|\b(?:" + CASES + "|" + _CASE_STOP + r")\b))", re.I)


def _cases(text: str) -> str:
    def run(m):
        return _case(m) + re.search(r"[ \t]*$", m.group(2)).group(0)
    return _CASE_RX.sub(run, text)


def _case(m):
    if True:
        kind = re.sub(r"\s+", "", m.group(1).lower())
        words = [w for w in re.split(r"\s+", m.group(2).strip()) if w]
        low = [w.lower() for w in words]
        if kind == "camelcase":
            return low[0] + "".join(w[:1].upper() + w[1:] for w in low[1:])
        if kind == "pascalcase":
            return "".join(w[:1].upper() + w[1:] for w in low)
        if kind == "snakecase":
            return "_".join(low)
        if kind == "kebabcase":
            return "-".join(low)
        if kind == "constantcase":
            return "_".join(w.upper() for w in low)
        if kind in ("allcaps", "uppercase"):
            return " ".join(w.upper() for w in words)
        return " ".join(low)


def _code_words(text: str) -> str:
    """In a code editor or terminal: the symbols programmers say."""
    rules = [(r"\s*\b(?:double\s+equals?|equals\s+equals)\b\s*", " == "), (r"\s*\bnot\s+equals?\b\s*", " != "),
             (r"\s*\bfat\s+arrow\b\s*", " => "), (r"\s*\barrow\b\s*", " -> "), (r"\s*\bequals\b\s*", " = "),
             (r"(?<=\w)\s+dot\s+(?=\w)", "."), (r"\s*\bdash\s*dash\s*(?=\w)", " --"),
             (r"(?<=\s)dash\s+(?=\w)", "-"), (r"\s*\bsemicolon\b", ";"), (r"\s*\bplus\s+plus\b", "++"),
             (r"\s*\bpipe\b\s*", " | "), (r"\s*\btilde\b\s*", "~"), (r"\bdollar\s+", "$")]
    for pat, rep in rules:
        text = re.sub(pat, rep, text, flags=re.I)
    # a number said after an operator is a digit: "x equals five" -> x = 5
    text = re.sub(r"(?<=[=<>+*/(\[,-] )(" + "|".join(DIGIT_WORDS) + r")\b",
                  lambda m: DIGIT_WORDS[m.group(1).lower()], text, flags=re.I)
    return text


# --------------------------------------------------------------------------- short forms and names
def _names(text: str) -> str:
    for pat, rep in NAME_PHRASES:
        text = re.sub(r"(?<![\w@./])" + pat + r"(?![\w@])", rep, text, flags=re.I)

    def word(m):
        w = m.group(0)
        rep = NAMES.get(w.lower())
        if not rep or w == rep:
            return w
        if w.lower() in ("id", "ids"):
            before = re.findall(r"[\w']+", text[:m.start()])[-1:]
            after = re.findall(r"[\w']+", text[m.end():])[:1]
            if not ((before and before[0].lower() in ID_BEFORE) or (after and after[0].lower() in ID_AFTER)):
                return w
        return rep
    return re.sub(r"(?<![\w@./#\\-])[A-Za-z][A-Za-z0-9-]*(?![\w@\\]|\.[A-Za-z0-9]|/)", word, text)


# --------------------------------------------------------------------------- changes of mind
_DAYS = "monday|tuesday|wednesday|thursday|friday|saturday|sunday|today|tomorrow|tonight|yesterday"
_MONTHS = "january|february|march|april|may|june|july|august|september|october|november|december"
_NUMWORD = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7", "eight": "8",
            "nine": "9", "ten": "10", "eleven": "11", "twelve": "12"}
_VALUE = (r"(?:(?:[₹$€£]?\d[\d,.:]*(?:%|st|nd|rd|th|s|k)?|\b(?:" + "|".join(_NUMWORD) + r")\b)"
          r"(?:\s?(?:AM|PM|am|pm|a\.m\.|p\.m\.))?)")
_MIND = r"(?:no,?\s+wait|wait,?\s+no|no,?\s+sorry|sorry|i\s+mean|actually|no|make\s+(?:that|it)|or\s+rather|rather)"
_CHANGE = re.compile(
    r"(?P<x>\b(?:" + _DAYS + r"|" + _MONTHS + r")\b|" + _VALUE + r")(?P<mid>[ \t]*[,.;-]?[ \t]+|[ \t]*[,.;][ \t]*)"
    r"(?P<m>" + _MIND + r")\b[ \t]*[,.;:-]?[ \t]*"
    r"(?P<y>\b(?:" + _DAYS + r"|" + _MONTHS + r")\b|" + _VALUE + r")(?![\w:])", re.I)
_SCRATCH = re.compile(r"[ \t]*[,.;-]?[ \t]*\b(?:scratch\s+that|strike\s+that|(?:delete|erase|cancel|forget)\s+that"
                      r"(?=[ \t]*(?:[,.;!?]|$)))\b[ \t]*[,.;:!?]?[ \t]*", re.I)
_NOT_SCRATCH = {"don't", "dont", "not", "never", "to", "i", "you", "we", "they", "will", "can't", "cannot",
                "won't", "please", "can", "could", "should", "would", "must", "shall", "might", "may", "let's"}


def _kind(v: str) -> str:
    v = v.lower()
    if re.fullmatch(_DAYS, v):
        return "day"
    if re.fullmatch(_MONTHS, v):
        return "month"
    return "value"


def _changes_of_mind(text: str) -> str:
    for _ in range(5):
        m = _CHANGE.search(text)
        if not m:
            break
        x, y = m.group("x"), m.group("y")
        if _kind(x) != _kind(y) or x.lower() == y.lower():
            # not the same kind of thing: leave it (a different sentence may still match later)
            nxt = _CHANGE.search(text, m.end("m"))
            if not nxt:
                break
            m = nxt
            x, y = m.group("x"), m.group("y")
            if _kind(x) != _kind(y):
                break
        if y.lower() in _NUMWORD and re.match(r"[₹$€£]?\d", x):
            y = _NUMWORD[y.lower()]   # "5 PM, actually six" -> 6 PM
        new = y
        mer = re.search(r"\s?(AM|PM|am|pm|a\.m\.|p\.m\.)$", x)
        if mer and not re.search(r"(?i)(am|pm|a\.m\.|p\.m\.)$", y) and re.fullmatch(r"\d{1,2}(?::\d\d)?|[a-z]+", y):
            new = y + mer.group(0)
        cur = re.match(r"[₹$€£]", x)
        if cur and re.fullmatch(r"\d[\d,.]*", y):
            new = cur.group(0) + y
        if y[0].isupper() and _kind(y) in ("day", "month") or x[0].isupper():
            new = new[0].upper() + new[1:]
        text = text[:m.start("x")] + new + text[m.end("y"):]
    # "scratch that" removes what came just before it, back to the start of that sentence
    for _ in range(5):
        m = _SCRATCH.search(text)
        if not m:
            break
        if _prev_word(text, m.start()) in _NOT_SCRATCH and not re.match(r"[ \t]*[,.;-]?[ \t]*\b(?:scratch|strike)", m.group(0), re.I):
            break
        before = text[:m.start()].rstrip(" \t,;-")
        after = text[m.end():].lstrip(" \t,.;:")
        if not before.strip(" .!?\n"):
            break  # nothing before it to take back: "Forget that." is what you meant to write
        stripped = before.rstrip(".!?")
        cut = max(stripped.rfind(c) for c in ".!?\n") if stripped else -1
        if cut < 0 and before[-1:] in ".!?" and not after:
            cut = -1
        keep = before[:cut + 1] if cut >= 0 else ""
        if keep and not keep.endswith("\n"):
            keep += " "
        if after:
            after = after[0].upper() + after[1:]
        text = (keep + after).strip(" \t") if (keep or after) else ""
    return text


# --------------------------------------------------------------------------- tidy
def _tidy(text: str, capitals: bool = True) -> str:
    t = text
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r" *\n *", "\n", t)
    t = re.sub(r"\n{3,}", "\n\n", t)
    t = re.sub(r" +([,.;:!?)\]}])", r"\1", t)
    t = re.sub(r"([(\[{]) +", r"\1", t)
    t = re.sub(r'" ([^"\n]*?) "', r'"\1"', t)
    t = re.sub(r'"\s+([,.!?])', r'"\1', t)
    t = re.sub(r"([?!])\.(?!\.)", r"\1", t)            # "?." -> "?"
    t = re.sub(r"(?<!\.)\.\.(?!\.)", ".", t)              # ".." -> "." (but keep "...")
    t = re.sub(r",([.?!])", r"\1", t)                    # ",." -> "."
    t = re.sub(r"([.?!]),", r"\1", t)
    t = re.sub(r"([,;:])(?=[A-Za-z])", r"\1 ", t)
    t = re.sub(r"(?<=\n)[,.;:]+ ?", "", t)               # a mark left at the start of a line
    t = re.sub(r"\n[.,]$", "\n", t)
    t = re.sub(r"^(?!\.\.\.)[,.;:]+ *", "", t)
    if not capitals:
        return t.strip(" \t")
    # a capital after a sentence ends or a new line starts
    t = re.sub(r"(^|[.!?]\s+|\n)([a-z])(?![\w.-]*[@/]|[\w-]*\.(?:" + TLDS + r")\b)",
               lambda m: m.group(1) + m.group(2).upper(), t)
    if re.fullmatch(r"\S+(?:@|\.(?:" + TLDS + r")\b)\S*\.", t):
        t = t[:-1]   # a lone email or link: no full stop after it
    # no capital after a comma for an everyday word ("Hello, How" -> "Hello, how")
    t = re.sub(r"([,;] )([A-Z][a-z']+)\b", lambda m: m.group(1) + (m.group(2).lower() if m.group(2).lower()
                                                                    in COMMON and not re.match(r"I\b|I'", m.group(2)) else m.group(2)), t)
    return t.strip(" \t")


# --------------------------------------------------------------------------- the whole step
@_safe
def format_spoken(text: str, kind: str = "") -> str:
    """Emails, links, punctuation, symbols, spelled letters, names, code casing and changes of mind.
    kind: the kind of app ("code" for code editors and terminals, or "chat", "email", "document", "")."""
    t = _join_letters(text)
    t = _emails_and_links(t)
    if kind == "code":
        t = _code_words(t)
    t = _cases(t)
    t = _spoken_marks(t, kind == "code")
    t = _symbols(t)
    t = _names(t)
    t = _changes_of_mind(t)
    t = _tidy(t, capitals=kind != "code")
    if kind == "code":
        t = re.sub(r"(?<=\w)\.$", "", t) if not re.search(r"[.!?]\s", t) else t
        t = re.sub(r"(?<=\w) \((?=[\w\"')])", "(", t) if not re.match(r"(?:if|for|while|switch|return)\b", t) else t
    return t


# --------------------------------------------------------------------------- fitting into the text box
_CODE_ONLY = re.compile(r"[A-Za-z0-9]*\d[A-Za-z0-9]*[.]?")


def is_code(text: str) -> bool:
    """A lone code with digits (an OTP, PIN or ID): typed with no full stop or space after it."""
    return bool(_CODE_ONLY.fullmatch(text.strip())) and len(text.strip().rstrip(".")) >= 3


def fit_to_context(text: str, before: str | None, after: str | None, kind: str = "",
                   password: bool = False) -> tuple[str, bool]:
    """(text, space after?) so the text fits where the cursor is.
    before/after: the few characters around the cursor, or None when the app doesn't say."""
    try:
        return _fit(text, before, after, kind, password)
    except Exception as exc:
        print(f"[format] left as is ({type(exc).__name__}: {exc})")
        return text, not password


def _fit(text, before, after, kind, password):
    if not text:
        return text, False
    if password or is_code(text):
        t = text.strip()
        if is_code(t):
            t = t.rstrip(".")
        if password:
            return t, False
        text = t
        lone_code = True
    else:
        lone_code = False
    space_after = not lone_code
    if before is not None:
        b = before.replace("\r", "")
        stripped = b.rstrip(" \t\u00a0")
        start_of_sentence = (not stripped) or stripped[-1] in ".!?:\n" or b.endswith("\n")
        if kind == "code":
            start_of_sentence = False if stripped else start_of_sentence
        first = re.match(r"([A-Za-z][a-z']*)", text)
        if not start_of_sentence and first and not lone_code:
            w = first.group(1)
            if w[0].isupper() and w != "I" and not w.startswith("I'") and w.lower() in COMMON:
                text = w.lower() + text[len(w):]
        elif start_of_sentence and kind != "code" and text[:1].islower():
            text = text[0].upper() + text[1:]
        if b and not b[-1].isspace() and b[-1] not in "([{\"'“‘/@#-_\\" and text[:1] not in ",.!?;:)]}'\"" \
                and not text[:1].isspace():
            text = " " + text
    if after is not None:
        a = after.replace("\r", "")
        if a[:1].isspace() or (a[:1] and a[0] in ",.!?;:)]}'\"”’"):
            space_after = False
        elif a[:1]:
            space_after = True
        nxt = a.lstrip(" \t")
        if nxt[:1] and (nxt[0].islower() or nxt[0].isdigit()) and text.endswith(".") and not text.endswith("..."):
            text = text[:-1]          # the sentence goes on after the cursor
        elif nxt[:1] and nxt[0] in ",.!?;:)]}\"'”’" and text[-1:] in ".!?,":
            text = text[:-1]
    return text, space_after
