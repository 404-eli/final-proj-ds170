"""atesked command-line loop: type requests in plain english, get a schedule.

run from the project root:  python main.py

commands:
    <any request sentence>   add rules and re-plan, e.g.
                             gym three times, nothing after 9pm, gym preferably mornings
    move gym to tuesday 12pm move one gym session to that time (see 'help')
    show                     print the current schedule again
    reset                    forget every rule and start over
    help                     show this list
    quit                     leave

each request adds to the rules from earlier requests and the week is planned
again with a*. the previous schedule is passed in, so moving something costs
extra and the grid marks what moved ([M]) or is new ([N]).

plan() holds the planning step and returns data; gui.py calls it too.
"""

from dataclasses import dataclass, field

from display import describe_rule, describe_slots, render_grid, render_stats
from model import Block, FixedEvent, Pin, Preference, Task
from parser.parser import PATTERNS, ParseError, parse
from search.astar import astar
from search.heuristic import make_heuristic
from search.problem import NODE_LIMIT, build_problem


# the table of every sentence pattern with one example, built from
# parser.PATTERNS so it always matches what the parser accepts. gui.py shows
# this part on its own.
def pattern_help():
    width = max(len(what) for _, what, _ in PATTERNS)
    rows = [f"  {what:<{width}}   {example}" for _, what, example in PATTERNS]
    return "\n".join([
        "what you can type (one example of each):",
        *rows,
        "",
        "join several requests with commas or 'and', for example:",
        "  gym three times, nothing after 9pm, gym preferably mornings",
    ])


# the command-line help: the pattern table plus the typed commands.
def help_text():
    return pattern_help() + "\n\ncommands: show, reset, help, quit"


# everything the planner remembers between requests.
# tasks is a dict by name, so asking for "gym" again replaces the old gym
# request instead of adding a second one. schedule is the current plan
# ({copy: start_slot}) and previous is the plan before the latest request; the
# grid compares the two to mark moved and new items. pins holds at most one
# "move" rule per task (a newer move of the same task replaces the older one).
@dataclass
class Session:
    tasks: dict = field(default_factory=dict)
    fixed_events: list = field(default_factory=list)
    blocks: list = field(default_factory=list)
    preferences: list = field(default_factory=list)
    pins: dict = field(default_factory=dict)
    schedule: dict = None
    previous: dict = None
    result: object = None


# return a copy of the session's rules with the new rules added.
# the session itself is not touched, so a request that fails (impossible week,
# search limit) can be thrown away without leaving the rules half-updated.
#   Task        replaces an earlier task with the same name
#   FixedEvent  replaces an earlier event with the same name
#   Block, Preference   added unless an identical one is already there
#   Pin         replaces an earlier move of the same task
def with_rules(session, rules):
    tasks = dict(session.tasks)
    pins = dict(session.pins)
    fixed = list(session.fixed_events)
    blocks = list(session.blocks)
    prefs = list(session.preferences)
    for rule in rules:
        if isinstance(rule, Task):
            tasks[rule.name] = rule
        elif isinstance(rule, FixedEvent):
            fixed = [e for e in fixed if e.name != rule.name] + [rule]
        elif isinstance(rule, Block):
            if rule not in blocks:
                blocks.append(rule)
        elif isinstance(rule, Preference):
            if rule not in prefs:
                prefs.append(rule)
        elif isinstance(rule, Pin):
            pins[rule.task_name] = rule
    return tasks, fixed, blocks, prefs, pins


# the grid and the stats line for a successful plan, as text.
def render_plan(session):
    grid = render_grid(session.fixed_events, session.blocks,
                       session.schedule, session.previous)
    return grid + "\n\n" + render_stats(session.result)


# what plan() found out about one request, as data, so the command line and
# the gui can each present it their own way.
#   kind        "ok" (applied), "parse_error" (not understood) or "refused"
#               (understood, but not applied)
#   understood  one sentence per parsed rule, empty when parsing failed
#   message     why the request failed (empty when kind is "ok"); for a parse
#               error this is the parser's own message with its "did you mean" hint
@dataclass
class Outcome:
    kind: str
    understood: list = field(default_factory=list)
    message: str = ""


# plan one request sentence: the shared planning step used by main() and gui.py.
# it does no printing. steps:
#   1. parse it. a ParseError gives a "parse_error" outcome and nothing changes.
#   2. add the rules to a copy of the current rules. a "move" of a task that
#      does not exist is refused here.
#   3. build the search problem and run a*, passing the current schedule so the
#      move penalty applies. if some task has no legal slot at all, skip the search.
#      a move whose time is blocked, taken by a fixed event, or too late for the
#      task to fit gets its own message.
#   4. "ok": keep the new rules and schedule in the session (session.result holds
#      the stats). "impossible" or "limit": explain, and leave everything as it
#      was so the user can try a different request.
def plan(session, line, node_limit=NODE_LIMIT):
    try:
        rules = parse(line)
    except ParseError as error:
        return Outcome("parse_error", [], str(error))

    tasks, fixed, blocks, prefs, pins = with_rules(session, rules)
    understood = [describe_rule(r) for r in rules]
    for rule in rules:
        if isinstance(rule, Pin) and rule.task_name not in tasks:
            return Outcome("refused", understood,
                           f"there is no task called '{rule.task_name}' "
                           f"to move. add it first (for example: {rule.task_name} 3 times). "
                           "nothing was changed.")

    problem = build_problem(list(tasks.values()), fixed, blocks, prefs,
                            old_schedule=session.schedule, pins=list(pins.values()))
    if problem.blocked_pins:
        pin = problem.blocked_pins[0]
        return Outcome("refused", understood,
                       f"{pin.task_name} cannot go at "
                       f"{describe_slots(pin.slots)}: that time is blocked, taken by a fixed "
                       "event, or too late in the day for the session to fit. "
                       "nothing was changed.")

    if problem.impossible:
        result = None
    else:
        try:
            result = astar(problem, make_heuristic(problem), node_limit)
        except KeyboardInterrupt:
            return Outcome("refused", understood, "search cancelled. nothing was changed.")

    if result is None or result.status == "impossible":
        return Outcome("refused", understood,
                       "no schedule can satisfy these rules together, so "
                       "I did not apply this request. nothing was changed.")
    if result.status == "limit":
        return Outcome("refused", understood,
                       render_stats(result) +
                       "\nthis request was not applied. nothing was changed.")

    session.tasks, session.fixed_events = tasks, fixed
    session.blocks, session.preferences, session.pins = blocks, prefs, pins
    session.previous, session.schedule, session.result = session.schedule, result.schedule, result
    return Outcome("ok", understood)


# handle one request sentence and return the text to print: plan() does the
# work and this turns its outcome into text.
def handle_request(session, line, node_limit=NODE_LIMIT):
    outcome = plan(session, line, node_limit)
    if outcome.kind == "parse_error":
        message = outcome.message.replace("\n", "\n  ")
        return (f"sorry, I could not understand that.\n  {message}\n"
                "type 'help' to see everything I understand.")
    understood = "understood:\n" + "\n".join(f"  {s}" for s in outcome.understood)
    if outcome.kind == "refused":
        return understood + "\n\n" + outcome.message
    return understood + "\n\n" + render_plan(session)


# handle one line typed by the user and return the text to print.
# "quit" is handled by the loop in main(); everything else is here.
def handle(session, line):
    command = line.strip().lower()
    if not command:
        return ""
    if command == "help":
        return help_text()
    if command == "reset":
        session.__init__()
        return "all rules cleared."
    if command == "show":
        if session.result is None:
            return "nothing planned yet. type a request first (or 'help')."
        return render_plan(session)
    return handle_request(session, line)


# read lines until the user types quit (or closes the input).
def main():
    session = Session()
    print("atesked: weekly planner. type 'quit' to leave.\n")
    print(help_text())
    while True:
        try:
            line = input("\natesked> ")
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if line.strip().lower() in ("quit", "exit"):
            break
        text = handle(session, line)
        if text:
            print(text)


if __name__ == "__main__":
    main()
