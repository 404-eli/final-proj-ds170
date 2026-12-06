"""recursive-descent parser for atesked: turns tokens into rules.

the grammar (one function below per line)
-----------------------------------------
    request    := clause (("," | "and") clause)*
    clause     := task | block | preference | fixed | reject | move
    task       := NAME [NUMBER "times"] ["for" NUMBER ("hour"|"hours")]
    block      := ("no" | "nothing" | "free") time_expr
                  (also "do not schedule anything" time_expr)
    preference := NAME "preferably" time_expr
    fixed      := "i have" NAME "on" DAY "at" TIME ["for" NUMBER ("hour"|"hours")]
    reject     := "not" time_expr
    move       := "move" NAME "to" DAY (TIME | PART)
                  (also NAME "move" "to" DAY (TIME | PART))
    time_expr  := DAY [PART] | PART | ("before" | "after") TIME
                  | DAY ("before" | "after") TIME

what comes out
--------------
parse(text) returns a list of rules from model.py:
    task        -> Task(name, duration, count)
    block       -> Block(slots)
    reject      -> Block(slots)      (a "not ..." sentence is just a hard rule)
    preference  -> Preference(task_name, good_slots, penalty=2)
    fixed       -> FixedEvent(name, slots)
    move        -> Pin(task_name, slots)   (one slot for a time, or every slot
                                            of that part of the day)

the parser never guesses: if the tokens do not fit the grammar it raises
ParseError naming the token where it got stuck.
"""

from dataclasses import dataclass

from model import (DEFAULT_PENALTY, END_HOUR, FIRST_HOUR, NUM_DAYS, Block,
                   FixedEvent, Pin, Preference, Task, hour_range, to_slot)
from parser.lexer import DAY, KEYWORD, NAME, NUMBER, PART, TIME, tokenize


# the sentence patterns the parser understands, one example each: (key, what it
# does, example). the help table in main.py is built from this list, and
# ParseError picks its "did you mean" examples from it, so the three can never
# drift apart.
PATTERNS = [
    ("task", "add a task", "gym 3 times for 2 hours"),
    ("fixed", "add a fixed event", "i have class on monday at 9am for 2 hours"),
    ("block", "block time", "nothing after 9pm"),
    ("preference", "add a preference", "gym preferably mornings"),
    ("reject", "reject a slot", "not tuesday morning"),
    ("move", "move a task", "move gym to tuesday 12pm"),
]
EXAMPLES = {key: example for key, _, example in PATTERNS}

# which examples to suggest, by the kind of clause the parser was in when it
# stopped. a clause that starts with a name could still turn out to be a task,
# a preference or a move, so all three are offered until a keyword settles it.
SUGGESTIONS = {
    "name": ["task", "preference", "move"],
    "preference": ["preference"],
    "move": ["move"],
    "block": ["block"],
    "reject": ["reject"],
    "fixed": ["fixed"],
    None: ["task", "block"],            # no clause had started yet
}


# raised when the sentence does not fit the grammar.
# token is the token where parsing stopped (None means the sentence ended too
# early). the message names that token and says what was expected instead.
# suggestions (filled in by parse()) are example sentences from PATTERNS; when
# present, the message gets one extra line: Did you mean: "..." or "..."?
class ParseError(Exception):
    def __init__(self, token, expected):
        self.token = token
        self.expected = expected
        self.suggestions = []
        if token is None:
            where = "the end of the request"
        else:
            where = f"'{token.text}' (position {token.pos})"
        self.message = f"could not parse at {where}: expected {expected}"
        super().__init__(self.message)

    # the "did you mean" line, or "" when there are no suggestions.
    def did_you_mean(self):
        quoted = [f'"{example}"' for example in self.suggestions]
        if not quoted:
            return ""
        if len(quoted) == 1:
            return f"Did you mean: {quoted[0]}?"
        return f"Did you mean: {', '.join(quoted[:-1])} or {quoted[-1]}?"

    def __str__(self):
        hint = self.did_you_mean()
        return f"{self.message}\n{hint}" if hint else self.message


# the parser's position in the token list, plus small helpers every grammar
# function uses. keeping the position in one object means the grammar
# functions can be plain functions that just pass it along.
@dataclass
class Stream:
    tokens: list
    i: int = 0
    clause: str = None      # kind of clause being parsed, used for "did you mean"

    # look at a token without consuming it (None past the end).
    def peek(self, offset=0):
        j = self.i + offset
        return self.tokens[j] if j < len(self.tokens) else None

    # consume and return the current token.
    def advance(self):
        token = self.tokens[self.i]
        self.i += 1
        return token

    # true if the next token is the given keyword (or one of several).
    def at_keyword(self, *words):
        token = self.peek()
        return token is not None and token.kind == KEYWORD and token.value in words

    # consume the next token if it is one of the keywords; says whether it did.
    def accept_keyword(self, *words):
        if self.at_keyword(*words):
            self.advance()
            return True
        return False

    # consume a required keyword or fail at the current token.
    def expect_keyword(self, *words):
        if not self.at_keyword(*words):
            raise ParseError(self.peek(), " or ".join(f"'{w}'" for w in words))
        return self.advance()

    # consume a required token of one kind or fail at the current token.
    def expect_kind(self, kind, description):
        token = self.peek()
        if token is None or token.kind != kind:
            raise ParseError(token, description)
        return self.advance()


# ----------------------------------------------------------------- entry point

# parse a whole sentence into a list of rules.
# steps: tokenize, then parse one request. if that fails, look at which kind of
# clause the parser was in when it stopped (stream.clause) and attach example
# sentences for it to the error before re-raising, so the user sees
# "Did you mean: ...?" under the position message.
def parse(text):
    stream = Stream(tokenize(text))
    try:
        return parse_request(stream)
    except ParseError as error:
        error.suggestions = [EXAMPLES[key] for key in SUGGESTIONS[stream.clause]]
        raise


# request := clause (("," | "and") clause)*
# parse one clause, then keep going for as long as a "," or "and" follows.
# a separator must be followed by another clause, so "gym," is an error.
# when the loop stops, any token still left over is an error: the request
# should have ended there.
def parse_request(s):
    rules = [parse_clause(s)]
    while s.accept_keyword(",", "and"):
        rules.append(parse_clause(s))
    if s.peek() is not None:
        raise ParseError(s.peek(), "',' or 'and' or the end of the request")
    return rules


# clause := task | block | preference | fixed | reject | move
# the first token(s) decide which kind of clause it is, so the parser never
# has to back up:
#   "no" / "nothing" / "free"        -> block
#   "do not schedule anything"       -> block
#   "not"                            -> reject
#   "i"                              -> fixed (must continue "have ...")
#   "move"                           -> move ("move gym to tuesday 12pm")
#   a name                           -> preference if "preferably" follows the
#                                       name, move if "move" follows it
#                                       ("gym move to tuesday 12pm"),
#                                       otherwise task
# anything else cannot start a clause.
# s.clause records the kind as soon as it is known, for the error suggestions.
def parse_clause(s):
    s.clause = None
    token = s.peek()
    if s.at_keyword("no", "nothing", "free"):
        s.clause = "block"
        s.advance()
        return parse_block_rest(s)
    if starts_do_not_schedule_anything(s):
        s.clause = "block"
        for _ in range(4):
            s.advance()
        return parse_block_rest(s)
    if s.at_keyword("not"):
        s.clause = "reject"
        s.advance()
        return parse_reject_rest(s)
    if s.at_keyword("i"):
        s.clause = "fixed"
        s.advance()
        s.expect_keyword("have")
        return parse_fixed_rest(s)
    if s.at_keyword("move"):
        s.clause = "move"
        s.advance()
        return parse_move_rest(s, parse_name(s))
    if token is not None and token.kind == NAME:
        s.clause = "name"
        name = parse_name(s)
        if s.accept_keyword("preferably"):
            s.clause = "preference"
            return parse_preference_rest(s, name)
        if s.accept_keyword("move"):
            s.clause = "move"
            return parse_move_rest(s, name)
        return parse_task_rest(s, name)
    raise ParseError(token, "a task name, 'no ...', 'not ...', 'i have ...' or 'move ...'")


# the four-word phrase "do not schedule anything". "do", "schedule" and
# "anything" are ordinary NAME tokens (so a task like "do laundry" still
# works); only this exact run of four tokens counts as a block.
def starts_do_not_schedule_anything(s):
    wanted = [(NAME, "do"), (KEYWORD, "not"), (NAME, "schedule"), (NAME, "anything")]
    for offset, (kind, value) in enumerate(wanted):
        token = s.peek(offset)
        if token is None or token.kind != kind or token.value != value:
            return False
    return True


# a task or event name: one or more NAME tokens joined by spaces, so
# "study group" is a single name. it stops at the first non-NAME token.
def parse_name(s):
    words = [s.expect_kind(NAME, "a task name").value]
    while s.peek() is not None and s.peek().kind == NAME:
        words.append(s.advance().value)
    return " ".join(words)


# ------------------------------------------------------------- clause bodies
# each function below runs after the clause's first word(s) are consumed.

# task := NAME [NUMBER "times"] ["for" NUMBER ("hour"|"hours")]
# the name is already parsed. an optional "<n> times" sets the count, and an
# optional "for <n> hours" sets the duration. defaults are count 1, duration 1.
# a number must be followed by "times", so "gym 3" is an error, not a guess.
def parse_task_rest(s, name):
    count = 1
    token = s.peek()
    if token is not None and token.kind == NUMBER:
        count = s.advance().value
        s.expect_keyword("times")
    duration, _ = parse_duration(s)
    return Task(name, duration, count)


# block := ("no" | "nothing" | "free") time_expr
# the keyword is already consumed; the time expression gives the blocked slots.
def parse_block_rest(s):
    return Block(parse_time_expr(s))


# reject := "not" time_expr
# the same hard rule as a block; the command-line loop treats "not ..."
# sentences as a request to rule that time out.
def parse_reject_rest(s):
    return Block(parse_time_expr(s))


# preference := NAME "preferably" time_expr
# the name and "preferably" are already consumed. placing the task outside the
# time expression's slots will cost DEFAULT_PENALTY.
def parse_preference_rest(s, name):
    return Preference(name, parse_time_expr(s), DEFAULT_PENALTY)


# fixed := "i have" NAME "on" DAY "at" TIME ["for" NUMBER ("hour"|"hours")]
# "i have" is already consumed. the event occupies `duration` hours starting at
# the given hour on each day named. an event that would start before 7 am or end
# after 10 pm cannot be shown on the grid, so it is an error at the token that
# causes it (the duration number if given, otherwise the time).
def parse_fixed_rest(s):
    name = parse_name(s)
    s.expect_keyword("on")
    days = s.expect_kind(DAY, "a day such as 'monday'").value
    s.expect_keyword("at")
    time_token = s.expect_kind(TIME, "a time such as '9am'")
    duration, duration_token = parse_duration(s)
    start = time_token.value
    if start < FIRST_HOUR:
        raise ParseError(time_token, "a start time of 7am or later")
    if start + duration > END_HOUR:
        raise ParseError(duration_token or time_token, "an event that ends by 10pm")
    slots = [to_slot(day, hour) for day in days for hour in range(start, start + duration)]
    return FixedEvent(name, slots)


# move := "move" NAME "to" DAY (TIME | PART)   or   NAME "move" "to" DAY (TIME | PART)
# the name (and "move") are already consumed. the target must be one single
# day: "weekdays" would not say where to put one session. then either:
#   a TIME  -> the one slot starting at that hour (must be 7am-9pm, because a
#              session cannot start outside the grid)
#   a PART  -> every slot in that part of that day ("tuesday morning")
# returns a Pin: the search keeps one copy of the task inside those slots.
def parse_move_rest(s, name):
    s.expect_keyword("to")
    day_token = s.expect_kind(DAY, "a day such as 'tuesday'")
    if len(day_token.value) != 1:
        raise ParseError(day_token, "a single day such as 'tuesday'")
    day = day_token.value[0]
    token = s.peek()
    if token is not None and token.kind == PART:
        return Pin(name, hour_range(day, *s.advance().value))
    if token is not None and token.kind == TIME:
        if not FIRST_HOUR <= token.value < END_HOUR:
            raise ParseError(token, "a start time between 7am and 9pm")
        s.advance()
        return Pin(name, [to_slot(day, token.value)])
    raise ParseError(token, "a time such as '12pm' or a part of the day such as 'morning'")


# optional "for <n> hour(s)". returns (hours, the number token or None).
# with no "for", the duration defaults to 1 hour.
def parse_duration(s):
    if not s.accept_keyword("for"):
        return 1, None
    number = s.expect_kind(NUMBER, "a number of hours")
    s.expect_keyword("hour", "hours")
    return number.value, number


# --------------------------------------------------------------- time_expr

# time_expr := DAY [PART] | PART | ("before"|"after") TIME | DAY ("before"|"after") TIME
# returns the frozenset of slots the expression names. look at the first token:
#   DAY alone                 -> every hour of those days
#   DAY PART                  -> that part of the day on those days
#   DAY before/after TIME     -> the hours before/after that time on those days
#   PART                      -> that part of the day on every day
#   before/after TIME         -> the hours before/after that time on every day
# "weekdays" and "weekend" are DAY tokens covering several days at once.
def parse_time_expr(s):
    token = s.peek()
    if token is not None and token.kind == DAY:
        days = s.advance().value
        following = s.peek()
        if following is not None and following.kind == PART:
            return slots_for(days, s.advance().value)
        if s.at_keyword("before", "after"):
            return slots_for(days, parse_time_bound(s))
        return slots_for(days, (FIRST_HOUR, END_HOUR))
    if token is not None and token.kind == PART:
        return slots_for(range(NUM_DAYS), s.advance().value)
    if s.at_keyword("before", "after"):
        return slots_for(range(NUM_DAYS), parse_time_bound(s))
    raise ParseError(token, "a day, a part of the day, or 'before'/'after' a time")


# "before 9am" or "after 9pm" as an (start_hour, end_hour) pair.
# "before T" covers the hours from 7 am up to T, and "after T" covers T up to
# 10 pm. a slot named "9pm" is the hour 9-10 pm, so "after 9pm" includes it.
def parse_time_bound(s):
    word = s.expect_keyword("before", "after").value
    hour = s.expect_kind(TIME, "a time such as '9pm'").value
    return (FIRST_HOUR, hour) if word == "before" else (hour, END_HOUR)


# all slots in hours [start_hour, end_hour) on each of the given days.
# hour_range clips to the 7 am - 10 pm grid, so bounds outside it are safe.
def slots_for(days, hours):
    slots = set()
    for day in days:
        slots |= hour_range(day, hours[0], hours[1])
    return frozenset(slots)
