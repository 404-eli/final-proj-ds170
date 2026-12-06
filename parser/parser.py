"""recursive-descent parser for atesked: turns tokens into rules.

the grammar (one function below per line):
- request := clause (("," | "and") clause)*
- clause := fixed | task | block | preference | reject | move
- fixed := "i have" NAME+ "on" DAY "at" TIME [","] ["for" NUMBER ("hour"|"hours")]
- task := NAME+ [NUMBER "times"] [","] ["for" NUMBER ("hour"|"hours")]
- block := ("no" | "nothing" | "free") time_expr (also "do not schedule anything" time_expr)
- preference := NAME+ "preferably" time_expr
- reject := "not" time_expr
- move := "move" NAME+ "from" DAY TIME "to" DAY TIME [","] ["for" NUMBER ("hour"|"hours")] (or the short form for a task with one session: "move" NAME+ "to" DAY (TIME | PART) or NAME+ "move" "to" DAY (TIME | PART))
- time_expr := DAY [PART] | DAY TIME | PART | ("before" | "after") TIME | DAY ("before" | "after") TIME

NAME+ is one or more words that arent grammar words, so "geometry class" counts as one name. an optional "class" is just part of the name. a comma right before "for" belongs to the same clause ("i have lab on friday at 3pm, for 2 hours"), not a brand new one.

what comes out:
parse(text) returns a list of rules from model.py:
- task -> Task(name, duration, count)
- block -> Block(slots)
- reject -> Reject(slots) (basically a Block that the "understood" list labels reject)
- preference -> Preference(name, good_slots, penalty=2)
- fixed -> FixedEvent(name, slots)
- move -> Move(name, from_day, from_hour, to_day, to_hour, duration) or, for the short form, Pin(name, None, slots) (one slot for a time, or every slot of that part of the day)

the parser never guesses: if the tokens dont fit the grammar it raises ParseError naming the exact token where it got stuck. a sentence that fits the grammar but puts something outside the 7am-10pm day raises RuleError, whose message says so in plain words.
"""

from dataclasses import dataclass

from help_text import EXAMPLES
from model import (DEFAULT_PENALTY, END_HOUR, FIRST_HOUR, NUM_DAYS, Block,
                   FixedEvent, Move, Pin, Preference, Reject, Task, hour_label,
                   hour_range, to_slot)
from parser.lexer import DAY, KEYWORD, NAME, NUMBER, PART, TIME, tokenize


# the example sentences for "did you mean" come from help_text.EXAMPLES (one per kind of clause), the same list the help table gets built from.

# which examples to suggest, by the kind of clause the parser was in when it stopped. a clause that starts with a name could still turn out to be a task, a preference, or a move, so all three get offered until a keyword settles it.
SUGGESTIONS = {
    "name": ["task", "preference", "move"],
    "preference": ["preference"],
    "move": ["move"],
    "block": ["block"],
    "reject": ["reject"],
    "fixed": ["fixed"],
    None: ["task", "block"],            # no clause had started yet.
}


# raised when the sentence doesnt fit the grammar.
# token is where parsing stopped (None means the sentence ended too early). the message names that token and says what was expected instead.
# suggestions (filled in by parse()) are example sentences from help_text.EXAMPLES; when present, the message gets one extra line: Did you mean: "..." or "..."?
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


# raised when a sentence fits the grammar but cant be scheduled as written, like an event that ends after 10pm. it inherits from ParseError so callers that reject bad sentences catch it too, but its message is plain words with no "could not parse" and no "did you mean" line. token points to where the problem is.
class RuleError(ParseError):
    def __init__(self, message, token=None):
        super().__init__(token, message)
        self.message = message

    def did_you_mean(self):
        return ""


# the parser's position in the token list, plus small helpers every grammar function uses. keeping the position in one object means the grammar functions can stay plain functions that just pass it along.
@dataclass
class Stream:
    tokens: list
    i: int = 0
    clause: str = None      # kind of clause being parsed, used for "did you mean".

    # look at a token without consuming it (returns None past the end).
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

    # consume the next token if it matches one of the keywords; returns whether it did.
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


# the plain-words message for an item that doesnt fit the 7am-10pm day, or None if it fits. used here for fixed events and typed move targets, and by the planner for a move that keeps the old length:
# - starts before 7am: "the day starts at 7am."
# - ends after 10pm: "geometry class would end at 11pm; the day ends at 10pm