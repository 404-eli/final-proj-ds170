"""recursive-descent parser for atesked: turns tokens into rules.

the grammar (one function below per line)
-----------------------------------------
    request    := clause (("," | "and") clause)*
    clause     := fixed | task | block | preference | reject | move
    fixed      := "i have" NAME+ "on" DAY "at" TIME [","] ["for" NUMBER ("hour"|"hours")]
    task       := NAME+ [NUMBER "times"] [","] ["for" NUMBER ("hour"|"hours")]
    block      := ("no" | "nothing" | "free") time_expr
                  (also "do not schedule anything" time_expr)
    preference := NAME+ "preferably" time_expr
    reject     := "not" time_expr
    move       := "move" NAME+ "from" DAY TIME "to" DAY TIME [","]
                  ["for" NUMBER ("hour"|"hours")]
                  (short form, for a task with one session:
                   "move" NAME+ "to" DAY (TIME | PART)   or   NAME+ "move" "to" DAY (TIME | PART))
    time_expr  := DAY [PART] | DAY TIME | PART | ("before" | "after") TIME
                  | DAY ("before" | "after") TIME

NAME+ is one or more words that are not grammar words, so "geometry class" is
one name. an optional "class" is simply part of the name. a comma directly
before "for" belongs to the same clause ("i have lab on friday at 3pm, for 2
hours"), not to a new one.

what comes out
--------------
parse(text) returns a list of rules from model.py:
    task        -> Task(name, duration, count)
    block       -> Block(slots)
    reject      -> Reject(slots)     (a Block that the "understood" list labels reject)
    preference  -> Preference(name, good_slots, penalty=2)
    fixed       -> FixedEvent(name, slots)
    move        -> Move(name, from_day, from_hour, to_day, to_hour, duration)
                   or, for the short form, Pin(name, None, slots) (one slot for a
                   time, or every slot of that part of the day)

the parser never guesses: if the tokens do not fit the grammar it raises
ParseError naming the token where it got stuck. a sentence that fits the
grammar but puts something outside the 7am-10pm day raises RuleError, whose
message says so in plain words.
"""

from dataclasses import dataclass

from help_text import EXAMPLES
from model import (DEFAULT_PENALTY, END_HOUR, FIRST_HOUR, NUM_DAYS, Block,
                   FixedEvent, Move, Pin, Preference, Reject, Task, hour_label,
                   hour_range, to_slot)
from parser.lexer import DAY, KEYWORD, NAME, NUMBER, PART, TIME, tokenize


# the example sentences for "did you mean" come from help_text.EXAMPLES (one
# per kind of clause), the same list the help table is built from.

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
# suggestions (filled in by parse()) are example sentences from help_text.EXAMPLES; when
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


# raised when a sentence fits the grammar but cannot be scheduled as written,
# for example an event that would end after 10pm. it is a ParseError so callers
# that reject bad sentences catch it too, but its message is plain words with
# no "could not parse" and no "did you mean" line. token is where the problem is.
class RuleError(ParseError):
    def __init__(self, message, token=None):
        super().__init__(token, message)
        self.message = message

    def did_you_mean(self):
        return ""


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


# the plain-words message for an item that does not fit the 7am-10pm day, or
# None if it fits. used here for fixed events and typed move targets, and by the
# planner for a move that keeps the old length.
#   starts before 7am           "the day starts at 7am."
#   ends after 10pm             "geometry class would end at 11pm; the day ends at 10pm."
# an end past midnight is labelled with "the next day" so it is not misread.
def day_limit_message(name, start, duration):
    if start < FIRST_HOUR:
        return f"the day starts at {hour_label(FIRST_HOUR)}."
    end = start + duration
    if end > END_HOUR:
        label = hour_label(end) + (" the next day" if end > 24 else "")
        return f"{name} would end at {label}; the day ends at {hour_label(END_HOUR)}."
    return None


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
#   "move"                           -> move ("move gym from monday 9am to tuesday 3pm")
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
        return parse_move_rest(s, parse_name(s), allow_from=True)
    if token is not None and token.kind == NAME:
        s.clause = "name"
        name = parse_name(s)
        if s.accept_keyword("preferably"):
            s.clause = "preference"
            return parse_preference_rest(s, name)
        if s.accept_keyword("move"):
            s.clause = "move"
            return parse_move_rest(s, name, allow_from=False)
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


# a task or event name (NAME+): one or more NAME tokens joined by spaces, so
# "geometry class" or "study group" is a single name. it stops at the first
# non-NAME token, which is a grammar word ("on", "from", "to", "preferably"...),
# a number, a day or a comma.
def parse_name(s):
    words = [s.expect_kind(NAME, "a task name").value]
    while s.peek() is not None and s.peek().kind == NAME:
        words.append(s.advance().value)
    return " ".join(words)


# ------------------------------------------------------------- clause bodies
# each function below runs after the clause's first word(s) are consumed.

# task := NAME+ [NUMBER "times"] [","] ["for" NUMBER ("hour"|"hours")]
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
# the same hard rule as a block, kept as a Reject so it can be labelled "reject".
def parse_reject_rest(s):
    return Reject(parse_time_expr(s))


# preference := NAME "preferably" time_expr
# the name and "preferably" are already consumed. placing the task outside the
# time expression's slots will cost DEFAULT_PENALTY.
def parse_preference_rest(s, name):
    return Preference(name, parse_time_expr(s), DEFAULT_PENALTY)


# fixed := "i have" NAME+ "on" DAY "at" TIME [","] ["for" NUMBER ("hour"|"hours")]
# "i have" is already consumed. the event occupies `duration` hours starting at
# the given hour on each day named. an event that would start before 7am or end
# after 10pm cannot be shown on the grid, so it is a RuleError with a plain
# message ("the day starts at 7am." / "geometry class would end at 11pm; the day
# ends at 10pm."), pointing at the duration number if given, otherwise the time.
def parse_fixed_rest(s):
    name = parse_name(s)
    s.expect_keyword("on")
    days = s.expect_kind(DAY, "a day such as 'monday'").value
    s.expect_keyword("at")
    time_token = s.expect_kind(TIME, "a time such as '9am'")
    duration, duration_token = parse_duration(s)
    start = time_token.value
    problem = day_limit_message(name, start, duration)
    if problem:
        raise RuleError(problem, (duration_token or time_token) if start >= FIRST_HOUR
                        else time_token)
    slots = [to_slot(day, hour) for day in days for hour in range(start, start + duration)]
    return FixedEvent(name, slots)


# move := "move" NAME+ "from" DAY TIME "to" DAY TIME [","] ["for" NUMBER ("hour"|"hours")]
#          or the short form "move" NAME+ "to" DAY (TIME | PART)
#          or "NAME+ move to DAY (TIME | PART)"
# the name (and "move") are already consumed. what follows decides the form:
#   "from"  the full form. it names where the item is now and where it goes, and
#           returns a Move for the planner to resolve. a missing "for n hours"
#           means "keep the old length". a target before 7am, or one that ends
#           after 10pm (when the length is typed or is at least one hour), is a
#           RuleError with a plain message.
#   "to"    the short form, for a task with one session. the target must be one
#           single day: "weekdays" would not say where to put one session. then
#           either a TIME (the one slot starting at that hour, 7am-9pm) or a
#           PART (every slot in that part of that day). returns a Pin whose copy
#           number is still None; the planner fills it in.
# allow_from is false for "NAME move to ...", which only has the short form.
def parse_move_rest(s, name, allow_from):
    if allow_from and s.at_keyword("from"):
        return parse_full_move(s, name)
    s.expect_keyword("from", "to") if allow_from else s.expect_keyword("to")
    day = parse_single_day(s)
    token = s.peek()
    if token is not None and token.kind == PART:
        return Pin(name, None, hour_range(day, *s.advance().value))
    if token is not None and token.kind == TIME:
        problem = day_limit_message(name, token.value, 1)
        if problem:
            raise RuleError(problem, token)
        s.advance()
        return Pin(name, None, [to_slot(day, token.value)])
    raise ParseError(token, "a time such as '12pm' or a part of the day such as 'morning'")


# the full form, after the name: "from DAY TIME to DAY TIME [,] [for n hours]".
def parse_full_move(s, name):
    s.expect_keyword("from")
    from_day, from_hour, _ = parse_day_time(s)
    s.expect_keyword("to")
    to_day, to_hour, time_token = parse_day_time(s)
    duration, duration_token = parse_duration(s, default=None)
    problem = day_limit_message(name, to_hour, duration or 1)
    if problem:
        raise RuleError(problem, duration_token if to_hour >= FIRST_HOUR and duration_token
                        else time_token)
    return Move(name, from_day, from_hour, to_day, to_hour, duration)


# one single day as its number. "weekdays" is refused because a move names one place.
def parse_single_day(s):
    day_token = s.expect_kind(DAY, "a day such as 'tuesday'")
    if len(day_token.value) != 1:
        raise ParseError(day_token, "a single day such as 'tuesday'")
    return day_token.value[0]


# DAY TIME as (day number, hour, the time token).
def parse_day_time(s):
    day = parse_single_day(s)
    time_token = s.expect_kind(TIME, "a time such as '9am'")
    return day, time_token.value, time_token


# optional [","] "for <n> hour(s)". returns (hours, the number token or None).
# a comma directly before "for" belongs to this clause. with no "for", the
# duration is `default` (1 hour, or None where the caller wants to know it was
# left out).
def parse_duration(s, default=1):
    following = s.peek(1)
    if s.at_keyword(",") and following is not None and following.kind == KEYWORD \
            and following.value == "for":
        s.advance()
    if not s.accept_keyword("for"):
        return default, None
    number = s.expect_kind(NUMBER, "a number of hours")
    s.expect_keyword("hour", "hours")
    return number.value, number


# --------------------------------------------------------------- time_expr

# time_expr := DAY [PART] | DAY TIME | PART | ("before"|"after") TIME
#              | DAY ("before"|"after") TIME
# returns the frozenset of slots the expression names. look at the first token:
#   DAY alone                 -> every hour of those days
#   DAY PART                  -> that part of the day on those days
#   DAY TIME                  -> the one hour starting at that time on those days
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
        if following is not None and following.kind == TIME:
            hour = s.advance().value
            return slots_for(days, (hour, hour + 1))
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
