"""Basic clean-up of the text: always on (unless cleanup = false), instant, no AI.

* removes filler sounds: um, uh, erm, hmm, ah ...
* removes a word or phrase said twice by accident: "the the" -> "the",
  "it's not necessary it's not necessary to show" -> "it's not necessary to show"
* fixes spaces around punctuation, and a lone "i" -> "I"
* capital letter at the start and after . ! ?
* adds a full stop at the end of an English sentence that has none
"""
from __future__ import annotations

import re

_FILLERS = r"(?:u+m+|u+h+m*|e+r+m+|e+h+|h+m+|m+h*m+|a+h+)"
# A filler and the comma after it. "So, um, I think" -> "So, , I think" -> "So, I think" below.
_FILLER_RE = re.compile(rf"\b{_FILLERS}\b,?", re.IGNORECASE)
# Digits and number words are never "repeats": "seven seven eight", "one two one two" are numbers.
_NUM = (r"(?:\d+|zero|oh|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|"
        r"fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
        r"hundred|thousand|lakh|crore|million|billion|double|triple)")
# Nor are spoken symbols ("slash slash", "dot dot dot"), spelled letters ("A A R O N") or "bye bye".
_KEEP = r"(?:dot|slash|dash|underscore|hash|star|bye|no|ha|[A-HJ-Z])"
_REPEAT_RE = re.compile(rf"\b(?!{_NUM}\b|{_KEEP}\b)(\w+)(\s+\1\b)+", re.IGNORECASE)
_HAS_NUM = re.compile(rf"\b{_NUM}\b", re.IGNORECASE)
# The same 2 to 8 words said twice in a row (commas and spaces between them don't matter).
_PHRASE_REPEAT_RE = re.compile(r"\b((?:[\w']+[\s,]+){1,7}[\w']+)(?:[\s,]+\1\b)+", re.IGNORECASE)
_SPACE_BEFORE_PUNCT = re.compile(r"\s+([,.!?;:])")
# (but not inside web addresses, emails and file names: "github.com", "report.pdf")
_NO_SPACE_AFTER = re.compile(r"([,!?;]|\.(?=[A-Za-z]{2})(?!(?:com|org|net|in|io|co|ai|dev|app|edu|gov|me|info|"
                             r"biz|xyz|us|uk|tech|online|site|pdf|docx?|xlsx?|pptx?|csv|txt|md|json|py|js|ts|"
                             r"html?|png|jpe?g|zip|exe)\b))(?=[A-Za-z])")
_SENTENCE_START = re.compile(r"(^|[.!?]\s+)([a-z])")
_LONE_I = re.compile(r"\bi\b(?=(?:'[a-z]+)?\b)")
_REPEATED_PUNCT = re.compile(r"([,.])(?:\s*\1)+|,\s*\.")


def clean_text(text: str, code: bool = False) -> str:
    """code: the text goes into a code editor or terminal, so no capital letter at the start
    and no full stop at the end."""
    if not text:
        return text
    t = " " + text.strip() + " "
    t = _FILLER_RE.sub(" ", t)
    t = _PHRASE_REPEAT_RE.sub(lambda m: m.group(0) if _HAS_NUM.search(m.group(1)) else m.group(1), t)
    t = _REPEAT_RE.sub(lambda m: m.group(1), t)
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = _SPACE_BEFORE_PUNCT.sub(r"\1", t)
    t = _REPEATED_PUNCT.sub(lambda m: m.group(1) or ".", t)
    t = _NO_SPACE_AFTER.sub(r"\1 ", t)
    t = re.sub(r"^[,.;:\s]+", "", t)  # a filler at the very start can leave a stray comma
    t = _LONE_I.sub("I", t)
    if code:
        return t
    t = _SENTENCE_START.sub(lambda m: m.group(1) + m.group(2).upper(), t)
    if len(t.split()) >= 3 and re.search(r"[A-Za-z0-9]$", t):
        t += "."
    return t


# --------------------------------------------------------------------------- hidden words
# Common English swear words. Each also hides its longer forms ("fucking", "shitty").
CURSE_WORDS = [
    "fuck", "motherfuck", "shit", "bullshit", "bitch", "bastard", "asshole", "arsehole", "dick", "dickhead",
    "cunt", "cock", "prick", "pussy", "twat", "wanker", "slut", "whore", "damn", "goddamn", "crap",
    "bollocks", "bugger", "douche", "jackass", "dumbass", "piss",
]
# Short words that would also match harmless longer words, so only the exact word is hidden.
_EXACT_ONLY = {"cock", "dick", "prick", "piss", "crap", "damn"}


def _pattern(words: list[str], allow_suffix: bool):
    parts = []
    for w in sorted({w.strip().lower() for w in words if w and w.strip()}, key=len, reverse=True):
        body = r"\s+".join(re.escape(x) for x in w.split())
        suffix = r"\w*" if allow_suffix and w not in _EXACT_ONLY else r"(?:s|es)?"
        parts.append(body + suffix)
    if not parts:
        return None
    return re.compile(r"(?<![\w])(?:" + "|".join(parts) + r")(?![\w])", re.IGNORECASE)


def hide_words(text: str, own_words: list[str] | None = None, curse_words: bool = True) -> str:
    """Replace swear words (if curse_words) and the user's own words with stars: "****"."""
    if not text:
        return text
    stars = lambda m: re.sub(r"\S", "*", m.group(0))  # noqa: E731  keep the spaces of a phrase
    if curse_words:
        text = _pattern(CURSE_WORDS, allow_suffix=True).sub(stars, text)
    own = _pattern(list(own_words or []), allow_suffix=False)
    if own is not None:
        text = own.sub(stars, text)
    return text


def apply_own_words(text: str, words: list[str] | None) -> str:
    """Your own words and names, always spelled the way you wrote them: "chat gpt" -> "ChatGPT"
    when the list has "ChatGPT", "rahul" -> "Rahul". Matches whole words, ignoring capitals,
    spaces and hyphens inside the word."""
    if not text or not words:
        return text
    for word in sorted({w.strip() for w in words if w and w.strip()}, key=len, reverse=True):
        letters = [re.escape(ch) for ch in re.sub(r"[\s\-]+", "", word)]
        if not letters:
            continue
        sep = r"[\s\-]?" if len(letters) >= 4 else ""  # "chat gpt" -> "ChatGPT", but not "a i" -> "AI"
        pattern = r"(?<![\w])" + sep.join(letters) + r"(?![\w])"
        text = re.sub(pattern, lambda m, w=word: w, text, flags=re.IGNORECASE)
    return text
