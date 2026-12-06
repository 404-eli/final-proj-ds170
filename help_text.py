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


# the table of patterns followed by the notes, as text. the window shows this part.
def pattern_help():
    width = max(len(what) for _, what, _ in PATTERNS)
    rows = [f"  {what:<{width}}   {', '.join(examples)}" for _, what, examples in PATTERNS]
    return "\n".join(["what you can type (one line of examples for each):", *rows,
                      "", *NOTES])


# the command-line help: the table, the notes and the typed commands.
def help_text():
    return pattern_help() + "\n\ncommands: show, reset, help, quit"
