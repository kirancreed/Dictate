"""Spoken formatting and fitting text into the text box. Run: python tests/test_spoken.py (or pytest).

Each case is what the speech engine wrote, the kind of app, and what Dictate should type
(before the AI clean-up, which may only polish it further)."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from dictate.cleanup import clean_text, hide_words  # noqa: E402
from dictate.numbers import format_numbers  # noqa: E402
from dictate.smart import looks_sane, split_for_ai  # noqa: E402
from dictate.spoken import drop_noise, fit_to_context, format_spoken  # noqa: E402


def typed(said: str, kind: str = "") -> str:
    """The offline steps, in the order the app runs them."""
    t = drop_noise(said)
    t = clean_text(t, code=kind == "code")
    return format_spoken(format_numbers(t), kind) if t else t


C, D = "code", ""
CASES = [
    # 1. emails and links
    ("my email is kiran at gmail dot com", D, "My email is kiran@gmail.com."),
    ("my email is kiran zero two at gmail dot com", D, "My email is kiran02@gmail.com."),
    ("mail kiran dot kumar at yahoo dot co dot in", D, "Mail kiran.kumar@yahoo.co.in."),
    ("write to support at the rate dictate dot app", D, "Write to support@dictate.app."),
    ("email me at kiran at gmail dot com", D, "Email me at kiran@gmail.com."),
    ("it's kiran underscore creed at outlook dot com", D, "It's kiran_creed@outlook.com."),
    ("send it to kiran@gmail.com today", D, "Send it to kiran@gmail.com today."),
    ("Kiran at gmail.com", D, "kiran@gmail.com"),
    ("go to github dot com slash kirancreed slash dictate", D, "Go to github.com/kirancreed/dictate."),
    ("visit www dot google dot com", D, "Visit www.google.com."),
    ("the site is https colon slash slash dictate dot dev", D, "The site is https://dictate.dev."),
    ("our domain is example dot co", D, "Our domain is example.co."),
    ("check github.com slash kirancreed", D, "Check github.com/kirancreed."),
    ("open report dot pdf and budget underscore final dot xlsx", D, "Open report.pdf and budget_final.xlsx."),
    ("the file is named final dot docx", D, "The file is named final.docx."),
    ("he works at Microsoft dot net team", D, "He works at microsoft.net team."),
    ("we are at Google now", D, "We are at Google now."),
    ("I'll meet you at the station at five", D, "I'll meet you at the station at five."),
    ("the dot on the map is our office", D, "The dot on the map is our office."),
    # 2. spoken punctuation
    ("hello comma how are you question mark", D, "Hello, how are you?"),
    ("Hello, comma, how are you? Question mark.", D, "Hello, how are you?"),
    ("thanks for coming full stop see you tomorrow", D, "Thanks for coming. See you tomorrow."),
    ("wow exclamation mark", D, "Wow!"),
    ("note colon bring the laptop", D, "Note: bring the laptop."),
    ("bring pens semicolon paper", D, "Bring pens; paper."),
    ("dear sir new paragraph please find the report attached new line regards", D,
     "Dear sir\n\nPlease find the report attached\nRegards."),
    ("buy milk new line buy eggs new line buy bread", D, "Buy milk\nBuy eggs\nBuy bread."),
    ("open bracket optional close bracket", D, "(optional)."),
    ("he said quote I will be there unquote", D, 'He said "I will be there".'),
    ("I'll see you then dot dot dot", D, "I'll see you then..."),
    ("well known hyphen brand", D, "Well known-brand."),
    ("put a comma here", D, "Put a comma here."),
    ("use a comma separated list", D, "Use a comma separated list."),
    ("the trial period of thirty days", D, "The trial period of 30 days."),
    ("it was a great period", D, "It was a great period."),
    ("this is a period drama", D, "This is a period drama."),
    ("my colon surgery went fine", D, "My colon surgery went fine."),
    ("I have a new line of products", D, "I have a new line of products."),
    ("start a new paragraph here", D, "Start a new paragraph here."),
    ("that is a famous quote", D, "That is a famous quote."),
    ("can you quote a price", D, "Can you quote a price."),
    ("quote unquote experts", D, "Quote unquote experts."),
    ("it is open bracket season", D, "It is open bracket season."),
    # 3. symbols
    ("hashtag launch day", D, "#launch day."),
    ("ping me at the rate kiran", D, "Ping me @kiran."),
    ("the loan is at the rate of five percent", D, "The loan is at the rate of 5%."),
    ("salt ampersand pepper", D, "Salt & pepper."),
    ("and slash or", D, "And/or."),
    ("they slash prices every year", D, "They slash prices every year."),
    ("the hash browns were good", D, "The hash browns were good."),
    ("a dash of salt", D, "A dash of salt."),
    ("the dash cam", D, "The dash cam."),
    # 4. spelled letters and codes
    ("my name is K I R A N", D, "My name is KIRAN."),
    ("spell it K-I-R-A-N", D, "Spell it KIRAN."),
    ("the code is A B one two three", D, "The code is AB123."),
    ("my PNR is AB one two three four", D, "My PNR is AB1234."),
    ("my car number is KA zero one AB one two three four", D, "My car number is KA01 AB1234."),
    ("U S A is big", D, "USA is big."),
    ("the letter A is first", D, "The letter A is first."),
    ("grade A students", D, "Grade A students."),
    ("plan B", D, "Plan B"),
    ("he said I and you", D, "He said I and you."),
    # 5. short forms and names
    ("I need the api docs and a pdf copy", D, "I need the API docs and a PDF copy."),
    ("send it on whatsapp and git hub", D, "Send it on WhatsApp and GitHub."),
    ("my iphone and ipad", D, "My iPhone and iPad."),
    ("the ai model is fast", D, "The AI model is fast."),
    ("share the ppt on linkedin", D, "Share the PPT on LinkedIn."),
    ("pay by upi or gst invoice", D, "Pay by UPI or GST invoice."),
    ("my id is pending", D, "My ID is pending."),
    ("Id like to come", D, "Id like to come."),
    ("I'd love to come", D, "I'd love to come."),
    ("connect to the wifi", D, "Connect to the Wi-Fi."),
    # 6. Indian English
    ("yaar the price is two lakh rupees, theek hai", D, "Yaar the price is ₹200,000, theek hai."),
    ("accha send me the kyc documents", D, "Accha send me the KYC documents."),
    ("please do the needful and revert by eod", D, "Please do the needful and revert by EOD."),
    ("the emi is five thousand rupees", D, "The EMI is ₹5,000."),
    # 7. code editors and terminals
    ("camel case user name equals five", C, "userName = 5"),
    ("snake case total amount", C, "total_amount"),
    ("pascal case user service", C, "UserService"),
    ("constant case max size", C, "MAX_SIZE"),
    ("kebab case main menu", C, "main-menu"),
    ("git commit dash m quote fix bug unquote", C, 'git commit -m "fix bug"'),
    ("import os dot path", C, "import os.path"),
    ("npm install dash dash save dev", C, "npm install --save dev"),
    ("if x double equals five", C, "if x == 5"),
    ("open bracket close bracket", C, "()"),
    ("cd projects slash dictate", C, "cd projects/dictate"),
    ("print open bracket quote hello unquote close bracket", C, 'print("hello")'),
    # 8. OTP-style codes on their own
    ("the otp is four five two eight one nine", D, "The OTP is 452819."),
    ("four five two eight one nine", D, "452819."),
    # 12. noise
    ("Mm-hmm.", D, ""), ("Hmm.", D, ""), ("[cough]", D, ""), ("Uh.", D, ""), ("(coughs)", D, ""),
    ("[cough] send the file", D, "Send the file."),
    ("mm I like it", D, "I like it."),
    ("Yes.", D, "Yes."), ("No.", D, "No."), ("OK.", D, "OK."), ("Thank you", D, "Thank you"),
    ("oh no", D, "Oh no"), ("ha ha that's funny", D, "Ha ha that's funny."),
    # 13. changes of mind
    ("meet on Tuesday, no wait, Wednesday", D, "Meet on Wednesday."),
    ("meet at five PM, actually six", D, "Meet at 6 PM."),
    ("it costs five hundred no six hundred rupees", D, "It costs ₹600."),
    ("the deadline is today, no tomorrow", D, "The deadline is tomorrow."),
    ("The deadline is today. No, tomorrow.", D, "The deadline is tomorrow."),
    ("we need twenty, sorry, thirty chairs", D, "We need 30 chairs."),
    ("book it for March, I mean April", D, "Book it for April."),
    ("send it today scratch that send it tomorrow", D, "Send it tomorrow."),
    ("Send it today. Scratch that. Send it on Monday.", D, "Send it on Monday."),
    ("Hi team. The demo is at three. Scratch that. Hi everyone.", D, "Hi team. Hi everyone."),
    ("don't forget that the meeting is at ten", D, "Don't forget that the meeting is at 10."),
    ("I can't forget that day", D, "I can't forget that day."),
    ("please delete that", D, "Please delete that."),
    ("forget that", D, "Forget that"),
    ("I actually liked it", D, "I actually liked it."),
    ("no, I don't think so", D, "No, I don't think so."),
    ("sorry, I'm late", D, "Sorry, I'm late."),
    ("I was there on Monday, actually it was Tuesday", D, "I was there on Monday, actually it was Tuesday."),
    ("I have no idea", D, "I have no idea."),
]

# (text, before cursor, after cursor, kind, password) -> (typed, space after)
FIT = [
    ("Hello there.", None, None, "", False, "Hello there.", True),            # app doesn't say: as today
    ("Hello there.", "", "", "", False, "Hello there.", True),                # empty box
    ("And the report.", "I sent the email", "", "", False, " and the report.", True),
    ("The report.", "I sent the email ", "", "", False, "the report.", True),
    ("Also the slides.", "Done. ", "", "", False, "Also the slides.", True),
    ("also the slides.", "Done. ", "", "", False, "Also the slides.", True),
    ("New idea.", "Done.\n", "", "", False, "New idea.", True),
    ("Rahul and me.", "Meet ", "", "", False, "Rahul and me.", True),        # a name keeps its capital
    ("I think so.", "Well, ", "", "", False, "I think so.", True),
    ("Very quickly.", "We need to ", " before Friday.", "", False, "very quickly", False),
    ("Very quickly.", "We need to ", "before Friday.", "", False, "very quickly", True),
    ("The new one.", "Use (", ")", "", False, "the new one", False),
    ("Tomorrow.", "See you", ".", "", False, " tomorrow", False),
    ("452819.", None, None, "", False, "452819", False),                     # a lone code: no full stop or space
    ("AB1234", "PNR: ", "", "", False, "AB1234", False),
    ("my secret 42", None, None, "", True, "my secret 42", False),           # a password box
    ("ls dash la", "$ ", "", "code", False, "ls dash la", True),
    ("Print.", "x = 1\n", "", "code", False, "Print.", True),
]

SANE = [
    ("Call 9841234567 now.", "Call 98412 34567 now.", False),
    ("Mail kiran@gmail.com today.", "Mail Kiran at Gmail today.", False),
    ("See github.com/kirancreed now.", "See GitHub now.", False),
    ("The code is AB1234.", "The code is AB 1234.", False),
    ("Tag #launch today", "Tag launch today", False),
    ("Mail kiran@gmail.com today um.", "Mail kiran@gmail.com today.", True),
    ("so um yeah we ship it on monday", "So, we ship it on Monday.", True),
]


def test_cases():
    bad = [(s, k, w, typed(s, k)) for s, k, w in CASES if typed(s, k) != w]
    assert not bad, bad


def test_fit():
    bad = []
    for text, b, a, kind, pw, want, want_space in FIT:
        got = fit_to_context(text, b, a, kind, pw)
        if got != (want, want_space):
            bad.append((text, b, a, got, (want, want_space)))
    assert not bad, bad


def test_sane():
    bad = [(b, a) for b, a, ok in SANE if looks_sane(b, a) != ok]
    assert not bad, bad


def test_long_text_is_split_without_losing_anything():
    t = " ".join(f"Sentence {i} has a few words in it." for i in range(200)) + "\n\nLast part"
    parts = split_for_ai(t)
    assert len(parts) > 1 and "".join(p + s for p, s in parts) == t
    assert all(len(p.split()) <= 300 for p, _ in parts)


def test_profanity_masked_after_spelling():
    assert hide_words(typed("what the F U C K"), None, True) == "What the ****."
    assert hide_words(typed("this is shit"), None, True) == "This is ****."
    assert hide_words(typed("this is shit"), None, False) == "This is shit."


if __name__ == "__main__":
    ok = 0
    for s, k, w in CASES:
        got = typed(s, k)
        if got == w:
            ok += 1
        else:
            print(f"FAIL {s!r} ({k or 'any app'})\n     want {w!r}\n     got  {got!r}")
    for text, b, a, kind, pw, want, want_space in FIT:
        got = fit_to_context(text, b, a, kind, pw)
        if got == (want, want_space):
            ok += 1
        else:
            print(f"FAIL fit {text!r} before={b!r} after={a!r}\n     want {(want, want_space)!r}\n     got  {got!r}")
    for b, a, want in SANE:
        if looks_sane(b, a) == want:
            ok += 1
        else:
            print(f"FAIL sane {b!r} -> {a!r} should be {want}")
    extra = [test_long_text_is_split_without_losing_anything, test_profanity_masked_after_spelling]
    for fn in extra:
        try:
            fn()
            ok += 1
        except AssertionError as exc:
            print(f"FAIL {fn.__name__} {exc}")
    print(f"{ok} / {len(CASES) + len(FIT) + len(SANE) + len(extra)} passed")
