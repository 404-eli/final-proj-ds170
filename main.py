"""atesked command-line loop: type requests in plain english and get a schedule.

run from the project root using python main.py:
- <any request sentence>: add rules and re-plan, like "gym three times, nothing after 9pm, gym preferably mornings".
- move geometry class from monday 9am to tuesday 3pm: move a fixed event or one session of a task.
- show: print the current schedule again.
- reset: forget every rule and start fresh.
- help: show the table of sentence patterns.
- quit: leave the program.

each request adds onto the rules from earlier requests, and the week gets planned again with a*. the previous schedule gets passed in, so moving stuff around costs extra and the grid marks what moved ([M]) or what is new ([N]).

the actual planning step happens inside planner.plan(), which gui.py uses too; this file only reads lines, calls it, and prints the output.
"""

from display import render_grid, render_stats
from help_text import help_text, pattern_help
from planner import Outcome, Session, plan   # noqa: F401  (re-exported for gui.py and tests)
from search.problem import NODE_LIMIT


# builds the grid and the stats line for a successful plan, returned as text.
def render_plan(session):
    grid = render_grid(session.fixed_events, session.blocks,
                       session.schedule, session.previous, session.moved_events)
    return grid + "\n\n" + render_stats(session.result)


# handles one request sentence and returns the text to print: plan() does the heavy lifting, and this turns its outcome into readable text:
# - parse error: a friendly message with the parser's "did you mean" hint.
# - refused: the rules that were understood (if any), followed by the reason why.
# - ok: the rules that were understood, the grid, and the stats.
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


# handles one line typed by the user and returns the text to print.
# "quit" gets caught by the loop in main(); everything else goes right here.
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


# keeps reading lines until the user types quit (or closes the input).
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