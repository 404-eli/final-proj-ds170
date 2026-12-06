"""lexer for atesked: turns a request sentence into a list of tokens.

what a token is:
every token has a kind, a value the parser can use directly, the text it came from, and its position in the (lowercased) sentence:
- DAY: tuple of day numbers (0 = monday), like "tue" -> (1,) or "weekdays" -> (0, 1, 2, 3, 4).
- TIME: clock hour 0-24 (24-hour clock), like "9pm" -> 21, "9:30pm" -> 22, or "noon" -> 12.
- NUMBER: int 1-10, like "3" -> 3 or "three" -> 3.
- PART: (start_hour, end_hour), like "morning" -> (7, 12).
- KEYWORD: the word itself, like "nothing", "preferably", "and", or ",".
- NAME: the word itself, like "gym" or "study".

the lexer never guesses. a word it does not recognize becomes a NAME, and figuring out whether that NAME actually makes sense is the parser's job.
"""

import re
from dataclasses import dataclass

DAY, TIME, NUMBER, PART, KEYWORD, NAME = "DAY", "TIME", "NUMBER", "PART", "KEYWORD", "NAME"


# one piece of the sentence. frozen so tokens can be compared in tests and never change after the lexer creates them.
@dataclass(frozen=True)
class Token:
    kind: str
    value: object
    text: str       # exact characters matched, e.g. "9 pm".
    pos: int        # index of the first character in the lowercased sentence.


# day words -> the day numbers they stand for (0 = monday).
# "weekdays" and "weekend" stand for several days at once, so every value is a tuple.
DAY_WORDS = {
    "mon": (0,), "monday": (0,),
    "tue": (1,), "tues": (1,), "tuesday": (1,),
    "wed": (2,), "wednesday": (2,),
    "thu": (3,), "thur": (3,), "thurs": (3,), "thursday": (3,),
    "fri": (4,), "friday": (4,),
    "sat": (5,), "saturday": (5,),
    "sun": (6,), "sunday": (6,),
    "weekdays": (0, 1, 2, 3, 4),
    "weekend": (5, 6),
}

# parts of the day -> (first hour, hour it ends at). plurals are accepted too, since people write "gym preferably mornings".
PART_WORDS = {
    "morning": (7, 12), "mornings": (7, 12),
    "afternoon": (12, 17), "afternoons": (12, 17),
    "evening": (17, 22), "evenings": (17, 22),
}

# number words -> value. digits "1".."10" get handled separately.
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

# words with a fixed meaning in the grammar. "," gets added by the lexer itself.
KEYWORDS = {"no", "nothing", "free", "preferably", "not", "before", "after",
            "times", "hours", "hour", "for", "on", "at", "i", "have", "and",
            "move", "to", "from"}

# a clock time with am/pm: "9pm", "9 pm", "9:30pm". the \b at the end stops "9pmx" or "5 amazing" from being read as a time.
TIME_RE = re.compile(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b")

# any other word: letters and digits, with apostrophes or hyphens inside ("don't", "check-in").
WORD_RE = re.compile(r"[a-z0-9]+(?:['-][a-z0-9]+)*")

# sentence punctuation that carries no meaning here and gets skipped.
IGNORED_CHARS = ".!?;"


# turns a matched clock time into a 24-hour clock hour:
# 1. 12 am is hour 0 and 12 pm is hour 12, so we take hour mod 12 and add 12 for pm (9pm -> 21, 12pm -> 12, 12am -> 0).
# 2. the planner only works in whole hours, so minutes round to the nearest hour, with 30 or more rounding up (9:30pm -> 22, 9:29pm -> 21).
# returns None when the digits arent a real clock time (like 13pm, 0am, or 9:75pm), so the caller treats them as a normal word instead of guessing.
# the result can fall outside the 7-22 grid (like 24 for 11:45pm); the model's hour_range clips it to the grid later.
def clock_hour(hour, minute, meridiem):
    if not 1 <= hour <= 12 or minute > 59:
        return None
    result = hour % 12 + (12 if meridiem == "pm" else 0)
    return result + 1 if minute >= 30 else result


# decides what a single word is by checking the lists in a strict order: keyword -> day -> part of day -> number (digits 1-10 or one..ten) -> "noon", falling back to NAME.
# keywords come first so a grammar word never gets mistaken for anything else.
def classify_word(word, pos):
    if word in KEYWORDS:
        return Token(KEYWORD, word, word, pos)
    if word in DAY_WORDS:
        return Token(DAY, DAY_WORDS[word], word, pos)
    if word in PART_WORDS:
        return Token(PART, PART_WORDS[word], word, pos)
    if word in NUMBER_WORDS:
        return Token(NUMBER, NUMBER_WORDS[word], word, pos)
    if word.isdigit() and 1 <= int(word) <= 10:
        return Token(NUMBER, int(word), word, pos)
    if word == "noon":
        return Token(TIME, 12, word, pos)
    return Token(NAME, word, word, pos)


# splits a sentence into tokens:
# 1. lowercase the whole sentence so "Gym", "GYM", and "gym" all look the same.
# 2. walk left to right, skipping spaces at each step, then trying in order: a comma (becomes KEYWORD ","), a clock time (becomes TIME so "9 pm" stays one token instead of "9" and "pm"), a word (goes to classify_word()), sentence punctuation (. ! ? ; gets skipped), or anything else (a one-character NAME so the parser can reject it later).
# time gets checked before word so "9pm" doesnt get swallowed as a word.
# 3. every token remembers where it started, so error messages can point right at it.
def tokenize(text):
    text = text.lower()
    tokens = []
    pos = 0
    while pos < len(text):
        char = text[pos]
        if char.isspace():
            pos += 1
            continue
        if char == ",":
            tokens.append(Token(KEYWORD, ",", ",", pos))
            pos += 1
            continue

        match = TIME_RE.match(text, pos)
        if match:
            hour = clock_hour(int(match.group(1)), int(match.group(2) or 0), match.group(3))
            if hour is not None:
                tokens.append(Token(TIME, hour, match.group(0), pos))
                pos = match.end()
                continue

        match = WORD_RE.match(text, pos)
        if match:
            tokens.append(classify_word(match.group(0), pos))
            pos = match.end()
            continue

        if char not in IGNORED_CHARS:
            tokens.append(Token(NAME, char, char, pos))
        pos += 1
    return tokens