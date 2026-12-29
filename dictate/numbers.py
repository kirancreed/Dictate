"""Spoken numbers, written the way people write them.

Speech recognition often writes numbers out as words ("twenty five", "nine eight four one ...").
This step turns them into their written form before the AI clean-up, on every PC and offline,
the same way every time:

* one to nine in a normal sentence stay words ("I have two options"); 10 and up become digits;
* counting gets commas ("1, 2, 3, 4, 5"); phone numbers, OTPs, PINs and IDs get none (1234567890);
* money (₹500, $10.50), percent (50%), time (5:30 PM), dates (March 3), years (2026), units (5 kg),
  ordinals (21st), decimals and versions (3.5, 1.0.1), ranges and simple maths are written with digits;
* phrases such as "one of them", "at once", "first of all" and "a hundred times better" stay words.

Anything already written with digits is left as it is. format_numbers() never raises: on any
problem it returns the text unchanged.
"""
from __future__ import annotations

import re

# --------------------------------------------------------------------------- vocabulary
UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
         "eight": 8, "nine": 9}
TEENS = {"ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15,
         "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
        "eighty": 80, "ninety": 90}
SCALES = {"thousand": 1000, "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000,
          "crore": 10_000_000, "crores": 10_000_000, "million": 1_000_000, "billion": 1_000_000_000}
BIG_WORDS = {"million", "billion"}     # kept as a word: "3 million", "$2 million"
ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7,
            "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12, "thirteenth": 13,
            "fourteenth": 14, "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
            "nineteenth": 19, "twentieth": 20, "thirtieth": 30, "fortieth": 40, "fiftieth": 50,
            "sixtieth": 60, "seventieth": 70, "eightieth": 80, "ninetieth": 90, "hundredth": 100,
            "thousandth": 1000}
PLURAL_TENS = {"twenties": 20, "thirties": 30, "forties": 40, "fifties": 50, "sixties": 60,
               "seventies": 70, "eighties": 80, "nineties": 90}
CARDINAL = {**UNITS, **TEENS, **TENS}
NUMBER_WORDS = set(CARDINAL) | {"hundred"} | set(SCALES) | set(ORDINALS)

MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september",
          "october", "november", "december"]
MONTHS_SET = set(MONTHS) - {"may"}      # "may" is too often the verb; "May 3" still works after a number check
CODE_WORDS = {"number", "phone", "mobile", "cell", "contact", "otp", "pin", "pincode", "zip", "code",
              "id", "account", "acct", "order", "invoice", "card", "ending", "extension", "ext",
              "reference", "ref", "ticket", "tracking", "passcode", "aadhaar", "aadhar", "whatsapp",
              "dial", "call", "pnr", "imei", "serial", "otp's"}
LABEL_WORDS = {"chapter", "page", "pages", "step", "line", "lines", "room", "table", "figure", "fig", "section",
               "level", "version", "size", "grade", "class", "floor", "item", "option", "options", "episode",
               "season", "verse", "slide", "row", "column", "platform", "gate", "seat", "flat", "apartment",
               "house", "block", "sector", "phase", "round", "part", "volume", "vol", "rank", "lane"}
YEAR_CONTEXT = {"in", "since", "by", "year", "until", "till", "from", "of", "before", "after", "around",
                "during", "circa"} | set(MONTHS)
TIME_CONTEXT = {"at", "by", "till", "until", "around", "before", "after", "from", "between"}
TIME_AFTER = [("in", "the", "morning"), ("in", "the", "evening"), ("in", "the", "afternoon"),
              ("at", "night"), ("tonight",), ("tomorrow",), ("today",)]
CURRENCY_AFTER = {"rupees": "₹", "rupee": "₹", "rs": "₹", "inr": "₹", "dollars": "$", "dollar": "$",
                  "bucks": "$", "usd": "$", "euros": "€", "euro": "€", "pounds": "£", "pound": "£",
                  "yen": "¥"}
CURRENCY_BEFORE = {"rupees": "₹", "rs": "₹", "inr": "₹", "usd": "$"}
UNITS_AFTER = {
    "kilograms": "kg", "kilogram": "kg", "kilos": "kg", "kilo": "kg", "kg": "kg", "kgs": "kg",
    "grams": "g", "gram": "g", "milligrams": "mg", "mg": "mg",
    "kilometers": "km", "kilometer": "km", "kilometres": "km", "kilometre": "km", "km": "km", "kms": "km",
    "meters": "m", "meter": "m", "metres": "m", "metre": "m",
    "centimeters": "cm", "centimeter": "cm", "centimetres": "cm", "cm": "cm",
    "millimeters": "mm", "millimetres": "mm", "mm": "mm",
    "liters": "L", "liter": "L", "litres": "L", "litre": "L", "ml": "ml", "milliliters": "ml",
    "feet": "ft", "foot": "ft", "ft": "ft", "inches": "in", "inch": "in",
    "gb": "GB", "gigabytes": "GB", "gigabyte": "GB", "mb": "MB", "megabytes": "MB", "megabyte": "MB",
    "tb": "TB", "terabytes": "TB", "terabyte": "TB", "kb": "KB", "kilobytes": "KB",
    "megapixels": "MP", "megapixel": "MP", "mp": "MP", "hertz": "Hz", "hz": "Hz", "ghz": "GHz",
    "mph": "mph", "kmph": "km/h", "kph": "km/h", "mah": "mAh", "watts": "W", "watt": "W", "kw": "kW",
    "volts": "V", "volt": "V",
}
DURATION_WORDS = {"minutes", "minute", "hours", "hour", "days", "day", "weeks", "week", "months", "month",
                  "years", "year", "seconds", "mins", "hrs", "nights", "km/h"}
# after these, a number stays a word: "a hundred times better", "a million thanks"
IDIOM_AFTER_A = {"times", "thanks", "apologies", "ways", "reasons", "miles", "things", "questions", "pieces"}
SENT_END = re.compile(r"[.!?]\s*$|^\s*$")

TOKEN = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?|\d+(?:[.,:/]\d+)*|\s+|[^\sA-Za-z\d]")


def _sep(n: int) -> str:
    return f"{n:,}"


def _ord_suffix(n: int) -> str:
    if 10 <= n % 100 <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


# --------------------------------------------------------------------------- parsing one number
def _cls(w: str) -> str | None:
    if w in UNITS:
        return "unit"
    if w in TEENS:
        return "teen"
    if w in TENS:
        return "tens"
    if w == "hundred":
        return "hundred"
    if w in SCALES:
        return "scale"
    return None


def _compound(words: list[str], i: int):
    """Longest compound number from words[i]: (value, next index, info) or None."""
    total = current = 0
    last = None
    j = i
    info = {"scale": False, "hundred": False, "big": None, "words": 0, "classes": []}
    while j < len(words):
        w = words[j]
        c = _cls(w)
        if w == "and":
            if last in ("hundred", "scale") and j + 1 < len(words) and _cls(words[j + 1]) in ("unit", "teen", "tens"):
                last = "and"
                j += 1
                continue
            break
        if c == "unit":
            if last == "unit" or last == "teen" or (last == "tens" and current % 10):
                break
            if w == "zero" and last is not None:
                break
            current += UNITS[w]
        elif c == "teen":
            if last not in (None, "hundred", "scale", "and"):
                break
            current += TEENS[w]
        elif c == "tens":
            if last not in (None, "hundred", "scale", "and"):
                break
            current += TENS[w]
        elif c == "hundred":
            if last not in ("unit", "teen", "tens"):
                break
            current *= 100
            info["hundred"] = True
        elif c == "scale":
            if last not in ("unit", "teen", "tens", "hundred"):
                break
            total += current * SCALES[w]
            current = 0
            info["scale"] = True
            if w in BIG_WORDS:
                info["big"] = w
        else:
            break
        info["classes"].append(c)
        last = c
        j += 1
    if j == i or last == "and":
        if last == "and":
            j -= 1
        if j == i:
            return None
    info["words"] = j - i
    info["last"] = last
    return total + current, j, info


# --------------------------------------------------------------------------- the formatter
class _Text:
    def __init__(self, text: str):
        self.tok = TOKEN.findall(text)
        self.low = [t.lower() for t in self.tok]
        self.out: dict[int, tuple[int, str]] = {}   # start token -> (end token, replacement)
        self.used = [False] * len(self.tok)

    def is_word(self, k: int) -> bool:
        return 0 <= k < len(self.tok) and self.tok[k][:1].isalpha()

    def next_word(self, k: int, allow: str = " ") -> int | None:
        """The next word token after k when only `allow` characters (spaces) sit between."""
        m = k + 1
        gap = ""
        while m < len(self.tok) and not self.is_word(m) and not self.tok[m][:1].isdigit():
            gap += self.tok[m]
            m += 1
        if m < len(self.tok) and self.is_word(m) and all(ch in allow for ch in gap):
            return m
        return None

    def prev_word(self, k: int, allow: str = " ") -> int | None:
        m = k - 1
        gap = ""
        while m >= 0 and not self.is_word(m) and not self.tok[m][:1].isdigit():
            gap = self.tok[m] + gap
            m -= 1
        if m >= 0 and self.is_word(m) and all(ch in allow for ch in gap):
            return m
        return None

    def words_after(self, k: int, n: int, allow: str = " ") -> list[str]:
        res, m = [], k
        for _ in range(n):
            m = self.next_word(m, allow)
            if m is None:
                break
            res.append(self.low[m])
        return res

    def words_before(self, k: int, n: int, allow: str = " ,") -> list[str]:
        res, m = [], k
        for _ in range(n):
            m = self.prev_word(m, allow)
            if m is None:
                break
            res.append(self.low[m])
        return res

    def at_sentence_start(self, k: int) -> bool:
        before = "".join(self.tok[:k])
        return bool(SENT_END.search(before))

    def set(self, a: int, b: int, text: str):
        """Replace tokens a..b (inclusive) by text."""
        for m in range(a, b + 1):
            self.used[m] = True
        self.out[a] = (b, text)

    def render(self) -> str:
        res, k = [], 0
        while k < len(self.tok):
            if k in self.out:
                b, t = self.out[k]
                res.append(t)
                k = b + 1
            else:
                res.append(self.tok[k])
                k += 1
        return "".join(res)


def _hyphen_blocked(t: _Text, k: int) -> bool:
    """A number word joined by a hyphen to a non-number word (one-on-one, two-wheeler, first-class)."""
    for d in (-1, 1):
        h = k + d
        w = k + 2 * d
        if 0 <= h < len(t.tok) and t.tok[h] == "-" and t.is_word(w):
            if t.low[w] not in NUMBER_WORDS:
                return True
    return False


def _atoms(t: _Text) -> list[dict]:
    """Runs of number words joined by single spaces or hyphens."""
    atoms = []
    k = 0
    n = len(t.tok)
    while k < n:
        w = t.low[k]
        start_ok = (w in NUMBER_WORDS and w not in ("hundred",) and w not in SCALES) or \
                   (w in ("double", "triple") and _nw(t, k) in UNITS) or \
                   (w == "a" and _nw(t, k) in ("hundred", "thousand", "million", "billion", "lakh", "crore")) or \
                   (w == "hundred" and _nw(t, k) in ("percent",))
        if not t.is_word(k) or not start_ok or _hyphen_blocked(t, k) or t.used[k]:
            k += 1
            continue
        idx = [k]
        while True:
            last = idx[-1]
            if t.low[last] in ORDINALS:
                break
            m = last + 1
            if m + 1 < n and t.tok[m] in (" ", "-") and t.is_word(m + 1):
                nxt = t.low[m + 1]
                after = _nw(t, m + 1)
                prev = t.low[last]
                ok = False
                if nxt in NUMBER_WORDS and not _hyphen_blocked(t, m + 1):
                    ok = True
                elif nxt == "and" and (prev == "hundred" or prev in SCALES) and after in CARDINAL:
                    ok = True
                elif nxt in ("point", "dot") and (prev in CARDINAL or prev == "oh") and (after in CARDINAL or after == "oh"):
                    ok = True
                elif nxt == "oh" and (prev in CARDINAL or prev == "oh") and (after in UNITS or after == "oh" or
                                                                          after in ("am", "pm", "a", "p")):
                    ok = True
                elif nxt in ("double", "triple") and after in UNITS:
                    ok = True
                if ok:
                    idx.append(m + 1)
                    continue
            break
        # a lone "a" or "double" with nothing after it isn't a number
        words = [t.low[i] for i in idx]
        if words[-1] in ("and", "point", "dot", "oh", "double", "triple", "a"):
            idx = idx[:-1]
            words = words[:-1]
        if idx and any(x in NUMBER_WORDS for x in words):
            atoms.append({"a": idx[0], "b": idx[-1], "idx": idx, "words": words})
            k = idx[-1] + 1
        else:
            k += 1
    return atoms


def _nw(t: _Text, k: int) -> str:
    m = t.next_word(k, " -")
    return t.low[m] if m is not None else ""


def _elements(words: list[str]):
    """Split an atom's words into numbers and markers."""
    els = []
    i = 0
    while i < len(words):
        w = words[i]
        if w in ("point", "dot", "oh"):
            els.append((w, None, None))
            i += 1
        elif w in ("double", "triple"):
            els.append(("rep", 2 if w == "double" else 3, None))
            i += 1
        elif w == "a" or (w == "hundred" and i == 0):
            r = _compound(["one"] + words[i + (1 if w == "a" else 0):], 0)
            if r is None:
                return None
            val, j, info = r
            info["a"] = True
            els.append(("num", val, info))
            i += j
        elif w in ORDINALS:
            els.append(("ord", ORDINALS[w], None))
            i += 1
        else:
            r = _compound(words, i)
            if r is None:
                return None
            val, j, info = r
            if j < len(words) and words[j] in ORDINALS and info["last"] == "tens" and ORDINALS[words[j]] < 10:
                els.append(("ord", val + ORDINALS[words[j]], None))   # twenty first
                i = j + 1
                continue
            if j < len(words) and words[j] in ("hundredth", "thousandth") and info["last"] in ("unit", "teen", "tens"):
                els.append(("ord", val * ORDINALS[words[j]], None))
                i = j + 1
                continue
            els.append(("num", val, info))
            i = j
    return els


def _digits_of(els) -> str | None:
    """Digit-by-digit reading: nine oh one, double five, twenty twenty six (in a code)."""
    out = ""
    rep = 1
    for kind, val, info in els:
        if kind == "rep":
            rep = val
            continue
        if kind == "oh":
            out += "0" * rep
        elif kind == "num":
            if info["scale"] and info.get("a"):
                return None
            out += (str(val) if rep == 1 else str(val) * rep)
        else:
            return None
        rep = 1
    return out


def _is_single_digit(el) -> bool:
    return el[0] == "num" and el[2]["words"] == 1 and el[1] < 10


def _time_parts(els):
    """(hour, minute or None) when the atom reads as a clock time: five / five thirty / nine oh five."""
    nums = [e for e in els]
    if len(nums) == 1 and nums[0][0] == "num" and 1 <= nums[0][1] <= 12 and nums[0][2]["words"] == 1:
        return nums[0][1], None
    if len(nums) >= 2 and nums[0][0] == "num" and 1 <= nums[0][1] <= 12 and nums[0][2]["words"] == 1:
        rest = nums[1:]
        if len(rest) == 1 and rest[0][0] == "num" and 10 <= rest[0][1] <= 59 and not rest[0][2]["scale"] \
                and not rest[0][2]["hundred"]:
            return nums[0][1], rest[0][1]
        if len(rest) == 2 and rest[0][0] == "oh" and rest[1][0] == "num" and rest[1][1] < 10:
            return nums[0][1], rest[1][1]
    return None


def format_numbers(text: str) -> str:
    """Write the spoken numbers in text with digits where people would (see the module notes)."""
    if not text or not re.search(r"[A-Za-z]", text):
        return text
    try:
        return _format(text)
    except Exception as exc:   # never lose a dictation over this
        print(f"[numbers] left as is ({exc})")
        return text


_NAMES = [(re.compile(r"\bcovid[- ]nineteen\b", re.I), "COVID-19"),
          (re.compile(r"\bG twenty\b"), "G20"), (re.compile(r"\bG seven\b"), "G7"),
          (re.compile(r"\bweb three\b", re.I), "Web3"),
          (re.compile(r"\btwenty[- ]four (seven|by seven|/ ?seven)\b", re.I), "24/7"),
          (re.compile(r"\bQ (one|two|three|four)\b"), lambda m: "Q" + str(UNITS[m.group(1).lower()])),
          (re.compile(r"\bfiscal year (twenty [a-z]+|[a-z]+teen|twenty|thirty)\b", re.I), None)]


def _format(text: str) -> str:
    for rx, rep in _NAMES:
        if rep is None:
            def fy(m):
                v = _compound(m.group(1).lower().split(), 0)
                return f"FY{v[0]}" if v and v[1] == len(m.group(1).split()) else m.group(0)
            text = rx.sub(fy, text)
        else:
            text = rx.sub(rep, text)
    t = _Text(text)
    atoms = _atoms(t)
    for at in atoms:
        at["els"] = _elements(at["words"])
    atoms = [a for a in atoms if a["els"]]
    for k, w in enumerate(t.low):
        if w in PLURAL_TENS and t.prev_word(k) is not None and t.low[t.prev_word(k)] == "the":
            t.set(k, k, f"{PLURAL_TENS[w]}s")
    _groups(t, atoms)
    for at in atoms:
        if not at.get("done"):
            _one(t, at, atoms)
    _ranges(t, atoms)
    return t.render()


# --------------------------------------------------------------------------- lists, codes and counting
def _code_context(t: _Text, k: int) -> bool:
    before = t.words_before(k, 4)
    return any(w in CODE_WORDS for w in before)


def _groups(t: _Text, atoms: list[dict]):
    """Atoms one after the other with only commas, spaces or "and" between: lists, phone numbers."""
    i = 0
    while i < len(atoms):
        grp = [atoms[i]]
        seps = []
        j = i + 1
        while j < len(atoms):
            gap = "".join(t.tok[grp[-1]["b"] + 1:atoms[j]["a"]])
            if re.fullmatch(r"\s*,\s*|\s+|\s*,?\s*(and|or)\s+", gap, re.I):
                grp.append(atoms[j])
                seps.append(gap)
                j += 1
            else:
                break
        i = j
        els = [e for a in grp for e in a["els"]]
        has_marks = any(e[0] in ("oh", "rep") for e in els)
        all_digits = all(_is_single_digit(e) or e[0] in ("oh", "rep") for e in els)
        a0, b1 = grp[0]["a"], grp[-1]["b"]
        code = _code_context(t, a0)
        if not code and all_digits:
            # spelled letters just before the digits are an ID: "A B one two three" -> AB123
            p = t.prev_word(a0)
            w = t.tok[p] if p is not None else ""
            if w.isalpha() and w.isupper() and len(w) <= 3 and w not in _NOT_ID_LETTERS and w.lower() not in CODE_WORDS:
                pp = t.prev_word(p)
                if w != "A" or (pp is not None and len(t.tok[pp]) == 1 and t.tok[pp].isupper()):
                    code = True
        nxt = t.words_after(b1, 1)
        if any(e[0] in ("point", "dot", "ord") for e in els):
            continue
        if "score" in t.words_before(a0, 3) or "ratio" in t.words_before(a0, 3):
            continue
        if _time_after(t, b1) or (nxt and (nxt[0] in CURRENCY_AFTER or nxt[0] in UNITS_AFTER or nxt[0] in
                                           ("percent", "o'clock", "hours"))):
            if len(grp) == 1:
                continue
        if all_digits and len(els) >= 2 and not any("and" in s.lower() or "or" in s.lower() for s in seps) or \
                (code and all_digits and len(els) >= 1 and not any(" and " in s.lower() for s in seps)):
            digits = _digits_of(els)
            vals = [e[1] for e in els if e[0] == "num"]
            counting = len(vals) >= 2 and not has_marks and (
                all(vals[m + 1] - vals[m] == 1 for m in range(len(vals) - 1)) or
                all(vals[m] - vals[m + 1] == 1 for m in range(len(vals) - 1)))
            if digits and (code or has_marks or (not counting and len(digits) >= 4)):
                # a phone number, OTP, PIN or ID: one string, no commas
                pb = t.prev_word(a0)
                if pb is not None and t.low[pb] == "plus" and len(digits) > 10:
                    a0 = pb
                    digits = "+" + digits[:-10] + " " + digits[-10:]
                # letters said before the digits of an ID: "A B one two three" -> AB123
                if code:
                    letters = ""
                    k = a0
                    while True:
                        p = t.prev_word(k)
                        w = t.tok[p] if p is not None else ""
                        if (w.isalpha() and w.isupper() and len(w) <= 3 and w not in _NOT_ID_LETTERS and w.lower() not in CODE_WORDS
                                and (len(w) == 1 or not letters)) or (w == "A" and letters):
                            letters = t.tok[p] + letters
                            k = p
                        else:
                            break
                    if letters:
                        a0 = k
                        digits = letters + digits
                t.set(a0, b1, digits)
                for a in grp:
                    a["done"] = True
                continue
            if counting or (len(grp) >= 3 and all_digits):
                # counting or a list of numbers: digits, with commas
                parts = [str(e[1]) for e in els if e[0] == "num"]
                if len(grp) == 1 or all(re.fullmatch(r"\s+", s) for s in seps):
                    t.set(a0, b1, ", ".join(parts))
                else:
                    for a, p in zip(grp, parts):
                        t.set(a["a"], a["b"], p)
                for a in grp:
                    a["done"] = True
                continue
        if len(grp) >= 3 and all(len(a["els"]) == 1 and a["els"][0][0] == "num" for a in grp):
            # a list of mixed numbers said one after another: 10, 20, 30
            for a in grp:
                t.set(a["a"], a["b"], str(a["els"][0][1]))
                a["done"] = True


# Capital letters that are words or common short forms, not the start of an ID
_NOT_ID_LETTERS = {"I", "A", "OK", "AM", "PM", "TV", "AC", "IT", "HR", "AI", "UK", "US", "USA", "EU", "UN", "CEO",
                   "CTO", "CFO", "MD", "DR", "MR", "MRS", "MS", "NO", "THE", "AND", "TO", "OF", "IN", "ON", "AT"}


def _time_after(t: _Text, b: int) -> str | None:
    """'AM'/'PM' when the words after token b say a.m./p.m. Sets t.meridiem_end to its last token."""
    m = b + 1
    s = "".join(t.tok[m:m + 6])
    mt = re.match(r"\s?([aApP])(?:\.\s?[mM]\.|\s?[mM]\b)", s)
    if not mt:
        return None
    # count tokens consumed
    used, k = 0, m
    while used < mt.end() and k < len(t.tok):
        used += len(t.tok[k])
        k += 1
    t.meridiem_end = k - 1
    return mt.group(1).upper() + "M"


# --------------------------------------------------------------------------- one number in context
def _one(t: _Text, at: dict, atoms: list[dict]):
    els = at["els"]
    a, b = at["a"], at["b"]
    words = at["words"]
    nxt = t.words_after(b, 3)
    nxt1 = nxt[0] if nxt else ""
    prv = t.words_before(a, 3, allow=" ")
    prv1 = prv[0] if prv else ""

    # decimals and versions: three point five, one point zero point one
    if any(e[0] == "point" for e in els):
        parts, cur = [], []
        for e in els:
            if e[0] == "point":
                parts.append(cur)
                cur = []
            else:
                cur.append(e)
        parts.append(cur)
        strs = []
        big = None
        for p in parts:
            if p and p[-1][0] == "num" and p[-1][2].get("big") and p is parts[-1]:
                big = p[-1][2]["big"]
                v = p[-1][1] // SCALES[big]
                p = p[:-1] + [("num", v, dict(p[-1][2], scale=False))]
            d = _digits_of(p) if len(p) != 1 else str(p[0][1]) if p[0][0] == "num" else _digits_of(p)
            if d is None:
                return
            strs.append(d)
        num = ".".join(strs)
        _finish(t, at, num, nxt, value=None, force=True, big=big)
        return
    # IP addresses: one nine two dot one six eight dot ...
    if any(e[0] == "dot" for e in els):
        parts, cur = [], []
        for e in els:
            if e[0] == "dot":
                parts.append(cur)
                cur = []
            else:
                cur.append(e)
        parts.append(cur)
        ds = [_digits_of(p) for p in parts]
        if all(ds):
            t.set(a, b, ".".join(ds))
        return

    # ordinals: the twenty first floor, march third, the third of march
    if len(els) == 1 and els[0][0] == "ord":
        v = els[0][1]
        month_before = prv1 in MONTHS_SET or (prv1 == "may" and True)
        if month_before:
            mi = t.prev_word(a)
            month = t.tok[mi].capitalize()
            yr = _year_after(t, b, atoms)
            if yr:
                t.set(mi, yr[1], f"{month} {v}, {yr[0]}")
            else:
                t.set(mi, b, f"{month} {v}")
            return
        if nxt[:1] == ["of"] and len(nxt) >= 2 and nxt[1] in MONTHS:
            of_i = t.next_word(b)
            mo_i = t.next_word(of_i)
            start = a
            p = t.prev_word(a)
            if p is not None and t.low[p] == "the":
                start = p
            t.set(start, mo_i, f"{v} {t.tok[mo_i].capitalize()}")
            return
        if v >= 10:
            t.set(a, b, f"{v}{_ord_suffix(v)}")
        return
    if len(els) == 2 and els[0][0] == "num" and els[0][1] < 10 and els[1][0] == "ord" and words[-1] == "third":
        t.set(a, b, f"{t.tok[a]}-{t.tok[b]}")   # one third -> one-third
        return
    if any(e[0] == "ord" for e in els):
        return

    # clock times: five thirty pm, at five p.m., nine oh five am, at six thirty, ten fifteen in the morning
    tp = _time_parts(els)
    mer = _time_after(t, b)
    if tp and mer:
        h, mnt = tp
        t.set(a, t.meridiem_end, f"{h}:{mnt:02d} {mer}" if mnt is not None else f"{h} {mer}")
        at["done"] = True
        at["time"] = mer
        return
    if tp and nxt1 == "o'clock" and tp[1] is None:
        t.set(a, b, str(tp[0]))
        return
    if tp and tp[1] is not None:   # five thirty, eleven fifteen: a clock time
        t.set(a, b, f"{tp[0]}:{tp[1]:02d}")
        return
    # eighteen hundred hours
    if len(els) == 1 and els[0][0] == "num" and els[0][2]["hundred"] and nxt1 == "hours" and els[0][1] % 100 == 0 \
            and 100 <= els[0][1] <= 2400 and els[0][2]["words"] == 2:
        hi = t.next_word(b)
        t.set(a, hi, f"{els[0][1] // 100:02d}:00")
        return

    # years: twenty twenty six, nineteen ninety eight, twenty oh five
    yr = _year_of(els)
    if yr:
        t.set(a, b, str(yr))
        return
    # the nineties, nineteen nineties
    if t.is_word(b + 2) and t.tok[b + 1] == " " and t.low[b + 2] in PLURAL_TENS and len(els) == 1 \
            and els[0][0] == "num" and 10 <= els[0][1] <= 20:
        t.set(a, b + 2, f"{els[0][1]}{PLURAL_TENS[t.low[b + 2]]}s")
        return

    # score: two one / two nil
    if "score" in t.words_before(a, 3, allow=" ,"):
        if len(els) == 2 and all(_is_single_digit(e) for e in els):
            t.set(a, b, f"{els[0][1]}-{els[1][1]}")
            return
        if len(els) == 1 and nxt1 == "nil":
            t.set(a, t.next_word(b), f"{els[0][1]}-0")
            return

    # a code said as one number: order number seventy seven, invoice number twenty twenty six oh one
    if _code_context(t, a) and len(els) >= 1:
        d = _digits_of(els)
        if d is not None and not (len(els) == 1 and els[0][2]["scale"]):
            t.set(a, b, d)
            return

    if len(els) == 1 and els[0][0] == "num":
        _finish(t, at, None, nxt, value=els[0][1], info=els[0][2], prv=prv)
        return
    # several numbers in a row that aren't a list or a code: leave them as said


def _year_of(els) -> int | None:
    if len(els) == 2 and all(e[0] == "num" for e in els):
        f, s = els[0], els[1]
        if f[2]["words"] == 1 and 13 <= f[1] <= 20 and 10 <= s[1] <= 99 and not s[2]["hundred"] and not s[2]["scale"]:
            return f[1] * 100 + s[1]
    if len(els) == 3 and els[0][0] == "num" and els[1][0] == "oh" and els[2][0] == "num":
        if els[0][2]["words"] == 1 and 10 <= els[0][1] <= 20 and els[2][1] < 10:
            return els[0][1] * 100 + els[2][1]
    return None


def _year_after(t: _Text, b: int, atoms: list[dict]):
    """(year, last token) for a year said right after token b (march third twenty twenty six)."""
    for at in atoms:
        if at["a"] > b:
            gap = "".join(t.tok[b + 1:at["a"]])
            if not re.fullmatch(r"\s*,?\s*", gap):
                return None
            y = _year_of(at["els"])
            if y is None and len(at["els"]) == 1 and at["els"][0][0] == "num" and 1900 <= at["els"][0][1] <= 2099:
                y = at["els"][0][1]
            if y:
                at["done"] = True
                return y, at["b"]
            return None
    return None


def _finish(t: _Text, at: dict, num: str | None, nxt: list[str], value: int | None, info: dict | None = None,
            force: bool = False, big: str | None = None, prv: list[str] | None = None):
    """Write one number with what follows it: money, percent, units, durations, or plain."""
    a, b = at["a"], at["b"]
    prv = prv if prv is not None else t.words_before(a, 3, allow=" ")
    prv1 = prv[0] if prv else ""
    nxt1 = nxt[0] if nxt else ""
    info = info or {}
    if info.get("big") and value is not None and value % SCALES[info["big"]] == 0 and value // SCALES[info["big"]] < 1000:
        big = info["big"]
        num = str(value // SCALES[big])
    elif num is None and value is not None:
        year_like = (1000 <= value <= 2099 and (prv1 in YEAR_CONTEXT or
                     (info.get("scale") and value >= 2000 and value % 1000 < 100 and not info.get("hundred"))))
        num = str(value) if (value < 1000 or year_like) else _sep(value)
    if big:
        num = f"{num} {big}"
    nxt_i = t.next_word(b)
    # minus five / negative ten (not maths between two numbers): the sign goes on the number
    if prv1 in ("minus", "negative") and value is not None:
        pi = t.prev_word(a)
        before_minus = t.prev_word(pi) if pi is not None else None
        if before_minus is None or t.low[before_minus] not in NUMBER_WORDS:
            num = "-" + num
            a = at["a"] = pi
            force = True

    # "a hundred times better", "a million thanks": a figure of speech, not a number
    if info.get("a") and (nxt1 in IDIOM_AFTER_A or (big and (not nxt1 or t.next_word(b, " ") is None))):
        return
    # money after: five hundred rupees, ten dollars fifty, ten dollars and fifty cents
    if nxt1 in CURRENCY_AFTER and not (nxt1 in ("pound", "pounds") and t.words_after(nxt_i, 1)[:1] == ["of"]):
        sym = CURRENCY_AFTER[nxt1]
        end = nxt_i
        cents = None
        rest = t.words_after(nxt_i, 3)
        if rest and rest[0] in CARDINAL and sym in "$€£":
            r = _compound(rest, 0)
            if r and r[0] < 100:
                cents, k = r[0], r[1]
                end = nxt_i
                for _ in range(k):
                    end = t.next_word(end)
                if t.words_after(end, 1)[:1] == ["cents"]:
                    end = t.next_word(end)
        elif rest[:1] == ["and"] and len(rest) >= 3 and rest[1] in CARDINAL and sym in "$€£":
            r = _compound(rest[1:], 0)
            after = t.words_after(nxt_i, 2 + r[1])[1 + r[1]:] if r else []
            if r and r[0] < 100 and after[:1] == ["cents"]:
                cents = r[0]
                end = nxt_i
                for _ in range(2 + r[1]):
                    end = t.next_word(end)
        money = f"{sym}{num}" + (f".{cents:02d}" if cents is not None else "")
        t.set(a, end, money)
        return
    if nxt1 == "cents" and value is not None:
        t.set(a, b, str(value))
        return
    # money before: rupees two lakh
    if prv1 in CURRENCY_BEFORE:
        pi = t.prev_word(a)
        t.set(pi, b, f"{CURRENCY_BEFORE[prv1]}{num}")
        return
    # percent
    if nxt1 in ("percent", "per") and (nxt1 == "percent" or t.words_after(nxt_i, 1)[:1] == ["cent"]):
        end = nxt_i if nxt1 == "percent" else t.next_word(nxt_i)
        t.set(a, end, f"{num}%")
        at["pct"] = True
        return
    # degrees
    if nxt1 in ("degrees", "degree"):
        end = nxt_i
        sym = "°"
        n2 = t.words_after(nxt_i, 1)
        if n2[:1] in (["celsius"], ["centigrade"], ["c"]):
            sym, end = "°C", t.next_word(nxt_i)
        elif n2[:1] in (["fahrenheit"], ["f"]):
            sym, end = "°F", t.next_word(nxt_i)
        t.set(a, end, f"{num}{sym}")
        return
    # units: five kg, sixty kilometers per hour
    if nxt1 in UNITS_AFTER:
        unit = UNITS_AFTER[nxt1]
        end = nxt_i
        n2 = t.words_after(nxt_i, 2)
        if unit == "km" and n2[:2] == ["per", "hour"]:
            unit, end = "km/h", t.next_word(t.next_word(nxt_i))
        keep = t.tok[nxt_i] if t.tok[nxt_i].isupper() and len(t.tok[nxt_i]) > 1 and unit.upper() == t.tok[nxt_i] else unit
        t.set(a, end, f"{num} {keep}")
        return
    # durations: ten minutes, two hours
    if nxt1 in DURATION_WORDS and value is not None and not info.get("a"):
        if value == 1 and nxt1 in ("day", "year", "month", "week") and prv1 not in ("for", "in", "after", "every"):
            return   # "one day we will go"
        if value < 10 and t.at_sentence_start(a) and t.next_word(nxt_i) is not None:
            return   # "Seven days a week."
        t.set(a, b, num)
        return
    # one and a half
    if nxt[:3] == ["and", "a", "half"] and value is not None and value < 1000:
        end = nxt_i
        for _ in range(2):
            end = t.next_word(end)
        t.set(a, end, f"{value}.5")
        return
    # one third, two thirds
    if value is not None and value < 10 and nxt1 in ("third", "thirds", "quarter", "quarters", "fifth", "fifths") \
            and info.get("words") == 1 and nxt1 in ("third", "thirds"):
        t.set(a, nxt_i, f"{t.tok[a]}-{t.tok[nxt_i]}")
        return
    # maths: two plus two equals four, ten divided by two, five times three, three by four
    ops = {"plus": "+", "minus": "-", "times": "×", "into": "×", "equals": "=", "by": "×", "over": "/"}
    if value is not None and (nxt1 in ops or nxt[:2] == ["divided", "by"] or nxt[:2] == ["multiplied", "by"]):
        k = nxt_i if nxt1 in ops else t.next_word(nxt_i)
        sym = ops.get(nxt1) or ("÷" if nxt1 == "divided" else "×")
        after = t.next_word(k)
        if after is not None and t.low[after] in CARDINAL and not (nxt1 == "by" and value == 1 and t.low[after] == "one"):
            r = _compound([t.low[x] for x in _word_run(t, after)], 0)
            if r:
                run = _word_run(t, after)[:r[1]]
                t.set(a, run[-1], f"{value} {sym} {r[0]}")
                # equals ...
                n3 = t.words_after(run[-1], 2)
                if n3[:1] in (["equals"], ["is"]) and len(n3) > 1 and n3[1] in CARDINAL:
                    e_i = t.next_word(run[-1])
                    s = t.next_word(e_i)
                    r2 = _compound([t.low[x] for x in _word_run(t, s)], 0)
                    if r2:
                        run2 = _word_run(t, s)[:r2[1]]
                        t.out[a] = (run2[-1], f"{value} {sym} {r[0]} = {r2[0]}")
                        for m in range(a, run2[-1] + 1):
                            t.used[m] = True
                for other in atoms_after(t, a):
                    other["done"] = True
                return
    # a ratio of three to one
    if value is not None and "ratio" in t.words_before(a, 3) and nxt1 == "to":
        k = t.next_word(nxt_i)
        if k is not None and t.low[k] in CARDINAL:
            r = _compound([t.low[x] for x in _word_run(t, k)], 0)
            if r:
                run = _word_run(t, k)[:r[1]]
                t.set(a, run[-1], f"{value}:{r[0]}")
                return
    # two out of ten
    if nxt[:2] == ["out", "of"] and value is not None:
        t.set(a, b, num)
        at["digits"] = True
        return
    # month then day: march third (cardinal: march three)
    if prv1 in MONTHS_SET and value is not None and 1 <= value <= 31:
        mi = t.prev_word(a)
        t.set(mi, b, f"{t.tok[mi].capitalize()} {value}")
        return
    # labels: chapter five, step one, size ten
    if prv1 in LABEL_WORDS and value is not None:
        t.set(a, b, num)
        return
    if force:
        t.set(a, b, num)
        return
    if value is None:
        return
    # plain numbers: one to nine stay words; ten and up become digits (but not to start a sentence)
    if value < 10 and not info.get("a"):
        return
    if info.get("a") and nxt1 in IDIOM_AFTER_A:
        return
    if t.at_sentence_start(a) and not info.get("a") and t.next_word(b) is not None:
        return   # "Twenty people came." reads better than "20 people came."
    t.set(a, b, num)
    at["digits"] = True


def _word_run(t: _Text, k: int) -> list[int]:
    run = [k]
    while True:
        m = run[-1] + 1
        if m + 1 < len(t.tok) and t.tok[m] in (" ", "-") and t.is_word(m + 1) and \
                (t.low[m + 1] in NUMBER_WORDS or t.low[m + 1] == "and"):
            run.append(m + 1)
        else:
            return run


def atoms_after(t: _Text, a: int):
    return []


def _ranges(t: _Text, atoms: list[dict]):
    """Both ends of a range alike: from one to ten -> 1 to 10; five to ten pm -> 5 to 10 PM;
    twenty and thirty percent -> 20% and 30%."""
    for x, y in zip(atoms, atoms[1:]):
        gap = "".join(t.tok[x["b"] + 1:y["a"]]).lower()
        if gap.strip() not in ("to", "and", "or", "-", "through", "till", "until"):
            continue
        if len(x["els"]) != 1 or x["els"][0][0] != "num" or x["used_by"] if "used_by" in x else False:
            continue
        if any(t.used[m] for m in range(x["a"], x["b"] + 1)) and not (x.get("digits") and y.get("pct")):
            continue
        yv = y["els"]
        y_changed = any(t.used[m] for m in range(y["a"], y["b"] + 1))
        if not y_changed:
            continue
        v = x["els"][0][1]
        if y.get("time"):
            if 1 <= v <= 12:
                t.set(x["a"], x["b"], str(v))
        elif y.get("pct"):
            t.set(x["a"], x["b"], f"{v}%")
        elif y.get("digits") or (len(yv) == 1 and yv[0][0] == "num"):
            t.set(x["a"], x["b"], str(v) if v < 1000 else _sep(v))


__all__ = ["format_numbers"]
