"""the help text for atesked, shared by the command line (main.py) and the window.

PATTERNS is the one list of sentence patterns. the help table is built from it,
and the parser takes its "did you mean" examples from it, so the help, the
error hints and the parser can never drift apart.
"""

# (key, what it does, example sentences). the key matches the parser's clause
# kinds; the first example of each is the one used in "did you mean" hints.
PATTERNS = [
    ("fixed", "Add a fixed event", ["i have geometry class on monday at 9am for 2 hours"]),
    ("task", "Add a flexible task", ["gym 3 times", "study for 2 hours"]),
    ("block", "Block time", ["nothing after 9pm", "free sunday"]),
    ("preference", "Add a preference", ["gym preferably mornings"]),
    ("reject", "Reject a slot", ["not tuesday morning"]),
    ("move", "Move anything", ["move geometry class from monday 9am to tuesday 3pm"]),
]
EXAMPLES = {key: examples[0] for key, _, examples in PATTERNS}

# short notes printed under the table.
NOTES = [
    'join requests with commas or "and", for example:',
    "  gym 3 times, nothing after 9pm, gym preferably mornings",
    "the day runs from 7am to 10pm.",
    "fixed events only move when you type a move request.",
    "flexible tasks are placed by the planner, which may move them when the plan changes.",
]


# the table of patterns followed by the notes, as text.
def pattern_help():
    width = max(len(what) for _, what, _ in PATTERNS)
    rows = [f"  {what:<{width}}   {', '.join(examples)}" for _, what, examples in PATTERNS]
    return "\n".join(["what you can type (one line of examples for each):", *rows,
                      "", *NOTES])


# the command-line help: the table, the notes and the typed commands.
def help_text():
    return pattern_help() + "\n\ncommands: show, reset, help, quit"


# ---------------------------------------------------------------------------
# everything below is only used by the window (gui.py). the command line help
# above is unchanged.
# ---------------------------------------------------------------------------

# two examples for every pattern, for the help window. the first one of each is
# the same as in PATTERNS, so the two help texts always agree.
HELP_EXAMPLES = {
    "fixed": ["i have geometry class on monday at 9am for 2 hours",
              "i have lab on wednesday at 2pm"],
    "task": ["gym 3 times", "study for 2 hours"],
    "block": ["nothing after 9pm", "free sunday"],
    "preference": ["gym preferably mornings", "study preferably after 6pm"],
    "reject": ["not tuesday morning", "not friday 3pm"],
    "move": ["move geometry class from monday 9am to tuesday 3pm",
             "move gym from friday 7am to friday 5pm"],
}

# sentences with blanks for the template buttons. each blank is BLANK; the
# window selects the first one so typing fills it in.
BLANK = "___"
TEMPLATES = {
    "fixed": f"i have {BLANK} class on {BLANK} at {BLANK} for {BLANK} hours",
    "task": f"{BLANK} {BLANK} times for {BLANK} hours",
    "move": f"move {BLANK} from {BLANK} {BLANK} to {BLANK} {BLANK}",
}

FIXED_VS_FLEXIBLE = [
    "a fixed event has a name, a day, a start time and a length. you choose the "
    "time and the planner never moves it. only a move request changes it.",
    "a flexible task has a name, a length and a count (gym 3 times). the planner "
    "chooses the times, always on different days, and may move them when the plan "
    "changes (this costs a little, so it avoids it).",
    "a not or nothing request that would cover a fixed event is refused, and the "
    "message tells you how to move it.",
]

LIMITS = [
    "the day runs from 7am to 10pm. nothing can start before 7am or end after 10pm.",
    "times are whole hours: minutes are rounded (9:30pm becomes 10pm).",
]

CANNOT_UNDERSTAND = [
    "words it does not know are glued onto a task name: 'gym twice' becomes a new "
    "task called 'gym twice'. write 'gym 2 times'.",
    "grammar words cannot be part of a name: no, nothing, free, not, preferably, "
    "before, after, times, hour, hours, for, on, at, i, have, and, move, to, from.",
    "numbers above 10, fractions (half an hour), time ranges (from 9am to 5pm) and "
    "parts of the day other than morning, afternoon and evening.",
    "a different word order: 'nothing monday after 9pm' works, 'nothing after 9pm "
    "on monday' does not.",
    "lists of days joined with 'and' (nothing monday and tuesday). use weekdays or "
    "weekend, or separate requests with commas.",
    "deleting one item. there is no delete: Reset clears everything.",
]


# the always-visible panel: one example per pattern, then the short notes.
def panel_text():
    rows = [f"{what}\n    {examples[0]}" for _, what, examples in PATTERNS]
    return "\n\n".join(rows) + "\n\n" + "\n".join(NOTES)


# the full help window: every pattern with two examples, fixed vs flexible,
# the 7am-10pm limit, and what it cannot understand.
def window_help():
    lines = ["what you can type (two examples for each):", ""]
    for key, what, _ in PATTERNS:
        lines.append(what)
        lines.extend(f"    {example}" for example in HELP_EXAMPLES[key])
    lines += ["", *NOTES, "", "fixed events and flexible tasks:"]
    lines += [f"  - {text}" for text in FIXED_VS_FLEXIBLE]
    lines += ["", "the day:"] + [f"  - {text}" for text in LIMITS]
    lines += ["", "what AteSked can't understand:"]
    lines += [f"  - {text}" for text in CANNOT_UNDERSTAND]
    lines += ["", "buttons: Send (or Enter) plans, Reset forgets every rule, and the "
              "template buttons only fill the text box with a sentence to complete."]
    return "\n".join(lines)
