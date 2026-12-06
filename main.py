"""atesked command-line loop: type requests in plain english, get a schedule.

run from the project root:  python main.py

commands:
    <any request sentence>   add rules and re-plan, e.g.
                             gym three times, nothing after 9pm, gym preferably mornings
    move geometry class from monday 9am to tuesday 3pm
                             move a fixed event or one session of a task
    show                     print the current schedule again
    reset                    forget every rule and start over
    help                     show the table of sentence patterns
    quit                     leave

each request adds to the rules from earlier requests and the week is planned
again with a*. the previous schedule is passed in, so moving something costs
extra and the grid marks what moved ([M]) or is new ([N]).

the planning step itself is planner.plan(), which gui.py uses too; this file
only reads lines, calls it and prints the result.
"""

from display import render_grid, render_stats
from help_text import help_text, pattern_help
from planner import Outcome, Session, plan   # noqa: F401  (re-exported for gui.py and tests)
from search.problem import NODE_LIMIT


# the grid and the stats line for a successful plan, as text.
def render_plan(session):
    grid = render_grid(session.fixed_events, session.blocks,
                       session.schedule, session.previous, session.moved_events)
    return grid + "\n\n" + render_stats(session.result)


# handle one request sentence and return the text to print: plan() does the
# work and this turns its outcome into text.
#   parse error   a friendly message with the parser's "did you mean" hint
#   refused       the rules that were understood (if any), then the reason
#   ok            the rules that were understood, the grid and the stats
def handle_request(session, line, node_limit=NODE_LIMIT):
    outcome = plan(session, line, node_limit)
    if outcome.kind == "parse_error":
        message = outcome.message.replace("\n", "\n  ")
        return (f"sorry, I could not understand that.\n  {message}\n"
                "type 'help' to see everything I understand.")
    if outcome.kind == "refused" and not outcome.understood:
        return outcome.message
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
