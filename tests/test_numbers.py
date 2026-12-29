"""Tests for dictate.numbers: spoken numbers written the way people write them.

Run:  python -m pytest tests/test_numbers.py   (or: python tests/test_numbers.py)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dictate.numbers import format_numbers  # noqa: E402

CASES = [
    # --- counting and lists
    ("one two three four five", "1, 2, 3, 4, 5"),
    ("Checking one, two, three, four, five.", "Checking 1, 2, 3, 4, 5."),
    ("count from one to ten", "count from 1 to 10"),
    ("options one, two and three", "options 1, 2 and 3"),
    ("step one, open the file", "step 1, open the file"),
    ("Step one, open the file.", "Step 1, open the file."),
    ("chapter five, page twelve, line three", "chapter 5, page 12, line 3"),
    ("table four, figure two", "table 4, figure 2"),
    ("room two oh four", "room 204"),
    ("five, four, three, two, one", "5, 4, 3, 2, 1"),
    # --- plain numbers in sentences
    ("I have two options", "I have two options"),
    ("we invited nine people", "we invited nine people"),
    ("we invited ten people", "we invited 10 people"),
    ("there are twenty five students", "there are 25 students"),
    ("there are twenty-five students", "there are 25 students"),
    ("about one hundred and twenty", "about 120"),
    ("a hundred people", "100 people"),
    ("fifteen hundred", "1,500"),
    ("two thousand five hundred", "2,500"),
    ("it is one lakh fifty thousand", "it is 150,000"),
    ("two crore", "20,000,000"),
    ("three million", "3 million"),
    ("two point five billion", "2.5 billion"),
    ("three point five", "3.5"),
    ("zero point two five", "0.25"),
    ("minus five", "-5"),
    ("negative ten", "-10"),
    ("one and a half", "1.5"),
    ("half of it", "half of it"),
    ("three quarters", "three quarters"),
    ("one third", "one-third"),
    ("two out of ten", "2 out of 10"),
    ("Twenty people came.", "Twenty people came."),
    ("Twenty five.", "25."),
    ("two crore people", "two crore people") if False else ("we have two crore people", "we have 20,000,000 people"),
    ("Then twenty people came.", "Then 20 people came."),
    ("it costs about forty two thousand", "it costs about 42,000"),
    ("there were eleven of us", "there were 11 of us"),
    # --- codes: no commas, no hyphens
    ("my number is one two three four five six seven eight nine zero", "my number is 1234567890"),
    ("my number is one, two, three, four, five, six, seven, eight, nine, zero.", "my number is 1234567890."),
    ("plus nine one one two three four five six seven eight nine zero", "+91 1234567890"),
    ("my number is double one triple two three four five six seven", "my number is 1122234567"),
    ("the OTP is four five two eight one nine", "the OTP is 452819"),
    ("PIN one two three four", "PIN 1234"),
    ("pincode six zero zero zero zero one", "pincode 600001"),
    ("order number seven seven eight one two", "order number 77812"),
    ("account number ending four two one nine", "account number ending 4219"),
    ("employee ID A B one two three", "employee ID AB123"),
    ("invoice number twenty twenty six oh one", "invoice number 202601"),
    ("card ending in four oh two one", "card ending in 4021"),
    ("call one two three four five six seven eight nine zero", "call 1234567890"),
    ("the code is one two three", "the code is 123"),
    # --- money
    ("five hundred rupees", "₹500"),
    ("rupees two lakh", "₹200,000"),
    ("fifty thousand rupees", "₹50,000"),
    ("ten dollars", "$10"),
    ("ten dollars fifty", "$10.50"),
    ("ten dollars and fifty cents", "$10.50"),
    ("fifty cents", "50 cents"),
    ("twenty euros", "€20"),
    ("five pounds", "£5"),
    ("two million dollars", "$2 million"),
    ("three rupees", "₹3"),
    ("it was three hundred bucks", "it was $300"),
    # --- percent and ratios
    ("fifty percent", "50%"),
    ("five percent", "5%"),
    ("twelve point five percent", "12.5%"),
    ("the percentage is high", "the percentage is high"),
    ("a ratio of three to one", "a ratio of 3:1"),
    ("the score was two one", "the score was 2-1"),
    ("the score was two nil", "the score was 2-0"),
    # --- time and duration
    ("five thirty pm", "5:30 PM"),
    ("at five pm", "at 5 PM"),
    ("at five p.m.", "at 5 PM"),
    ("at five o'clock", "at 5 o'clock"),
    ("ten fifteen in the morning", "10:15 in the morning"),
    ("meet at six thirty", "meet at 6:30"),
    ("eighteen hundred hours", "18:00"),
    ("half past four", "half past four"),
    ("quarter to six", "quarter to six"),
    ("ten minutes", "10 minutes"),
    ("two hours", "2 hours"),
    ("three days", "3 days"),
    ("two weeks", "2 weeks"),
    ("six months", "6 months"),
    ("five years", "5 years"),
    ("it took one hour and thirty minutes", "it took 1 hour and 30 minutes"),
    ("in a minute", "in a minute"),
    ("wait a second", "wait a second"),
    ("nine oh five am", "9:05 AM"),
    # --- dates and years
    ("march third", "March 3"),
    ("the third of march", "3 March"),
    ("march third twenty twenty six", "March 3, 2026"),
    ("on the twenty first", "on the 21st"),
    ("in twenty twenty six", "in 2026"),
    ("in two thousand twenty six", "in 2026"),
    ("nineteen ninety eight", "1998"),
    ("born in nineteen ninety eight", "born in 1998"),
    ("the nineties", "the 90s"),
    ("Q three", "Q3"),
    ("fiscal year twenty six", "FY26"),
    ("by january fifteenth", "by January 15"),
    ("on the fifth of june", "on 5 June"),
    # --- units
    ("five kilograms", "5 kg"),
    ("five kg", "5 kg"),
    ("two kilometers", "2 km"),
    ("ten meters", "10 m"),
    ("three centimeters", "3 cm"),
    ("thirty degrees", "30°"),
    ("thirty degrees celsius", "30°C"),
    ("two liters", "2 L"),
    ("five hundred ml", "500 ml"),
    ("five feet ten inches", "5 ft 10 in"),
    ("sixty kilometers per hour", "60 km/h"),
    ("eight GB RAM", "8 GB RAM"),
    ("one TB", "1 TB"),
    ("five hundred MB", "500 MB"),
    ("three by four", "3 × 4"),
    ("size ten shoes", "size 10 shoes"),
    # --- ordinals
    ("he came first in the race", "he came first in the race"),
    ("the twenty first floor", "the 21st floor"),
    ("the fifth time", "the fifth time"),
    ("the hundredth customer", "the 100th customer"),
    ("first of all", "first of all"),
    ("at first", "at first"),
    ("on the second day", "on the second day"),
    ("the twelfth man", "the 12th man"),
    # --- ranges, maths, versions
    ("ten to fifteen people", "10 to 15 people"),
    ("from five to ten pm", "from 5 to 10 PM"),
    ("between twenty and thirty percent", "between 20% and 30%"),
    ("two plus two equals four", "2 + 2 = 4"),
    ("ten divided by two", "10 ÷ 2"),
    ("five times three", "5 × 3"),
    ("I called five times", "I called five times"),
    ("version one point two", "version 1.2"),
    ("one point zero point one", "1.0.1"),
    ("python three point twelve", "python 3.12"),
    ("windows eleven", "windows 11"),
    ("COVID nineteen", "COVID-19"),
    ("IP one nine two dot one six eight dot one dot one", "IP 192.168.1.1"),
    # --- words that stay words
    ("one of them", "one of them"),
    ("one of the best", "one of the best"),
    ("the one who called", "the one who called"),
    ("no one came", "no one came"),
    ("one by one", "one by one"),
    ("at once", "at once"),
    ("a hundred times better", "a hundred times better"),
    ("a million thanks", "a million thanks"),
    ("a thousand apologies", "a thousand apologies"),
    ("on second thought", "on second thought"),
    ("one-on-one meeting", "one-on-one meeting"),
    ("a two-wheeler", "a two-wheeler"),
    ("third party apps", "third party apps"),
    ("a couple of days", "a couple of days"),
    ("Formula One", "Formula One"),
    ("one day we will go", "one day we will go"),
    ("I want one", "I want one"),
    ("the point is clear", "the point is clear"),
    ("oh no", "oh no"),
    ("Oh, that is nice.", "Oh, that is nice."),
    ("we should go", "we should go"),
    ("one more thing", "one more thing"),
    ("can I have a second", "can I have a second"),
    # --- already digits: untouched
    ("Meet at 5:30 PM on 12/05.", "Meet at 5:30 PM on 12/05."),
    ("It costs ₹500.", "It costs ₹500."),
    # --- mixed sentences
    ("call me at five pm on one two three four five six seven eight nine zero about the fifty thousand rupees",
     "call me at 5 PM on 1234567890 about the ₹50,000"),
    ("we need twenty five chairs and two tables by march third",
     "we need 25 chairs and two tables by March 3"),
    ("the meeting is at ten thirty am and lasts two hours",
     "the meeting is at 10:30 AM and lasts 2 hours"),
]


def run() -> tuple[int, list]:
    fails = []
    for said, want in CASES:
        got = format_numbers(said)
        if got != want:
            fails.append((said, want, got))
    return len(CASES), fails


def test_numbers():
    total, fails = run()
    assert not fails, "\n".join(f"{s!r}: want {w!r}, got {g!r}" for s, w, g in fails)


if __name__ == "__main__":
    total, fails = run()
    for s, w, g in fails:
        print(f"FAIL {s!r}\n     want {w!r}\n     got  {g!r}")
    print(f"{total - len(fails)} / {total} passed")
