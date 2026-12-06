# AteSked — Build Plan for Claude Code (revised Dec 6, v2)

## Project summary

AteSked is a weekly planner. The user types requests in plain English
("i have geometry class on monday at 9am for 2 hours, gym 3 times, nothing after
9pm"). A hand-written parser turns the text into rules, and an A* search written
from scratch builds the schedule with the lowest total penalty. It runs in the
terminal (`main.py`) and, optionally, in a simple Tkinter window (`gui.py`).
This is a solo course project for Intro to AI (CMSC/DS 170). The two syllabus
areas are Natural Language Processing (the parser) and Problem Solving and
Search (A*).

## Current status

- DONE: Phase 1 (model, display, A*, UCS, DFS), Phase 2 (parser), Phase 3
  (command-line loop), Phase A (bug fixes), Phase A2 (help, error hints, first
  move pattern), Phase B (first evaluation run).
- TO DO, in this order: Phase A3 (named fixed events, fixed vs flexible, new
  move pattern), Phase B2 (re-run the evaluation), Phase C (README),
  Phase D (report support), Phase E (optional GUI).

Before changing anything, read the existing code and compare it with the
"Core design" section below. Keep the existing file names and structure; only
change what each phase asks for. Report any place where the code differs from
the design instead of silently rewriting it.

## Hard rules for this project

- Python 3.10+, standard library only (heapq, dataclasses, time, random, re,
  tkinter). No scheduling, search, or NLP libraries. No web framework.
- A*, uniform-cost search (UCS), depth-first search (DFS), and the parser stay
  written from scratch. Do not use constraint solvers or parser generators.
- No machine learning. A rejected slot becomes a new hard rule, nothing more.
- Every user request goes through the parser. The GUI must never collect rule
  details (type, day, time, duration) through dropdowns, radio buttons, or
  form fields; buttons may only insert a sentence template into the text box.
- Keep code small and readable, with short docstrings.
- Run all tests after every change. Do not start a new phase until the current
  phase's "Done when" check passes. Stop after each phase and summarize what
  changed, file by file.
- Do NOT run `git commit`, `git add`, or `git push` at any point. I review and
  commit the changes myself. When a phase is done, suggest a commit message
  instead.

## Folder layout

```
atesked/
├── main.py              # command-line loop
├── gui.py               # optional Tkinter window (Phase E)
├── planner.py           # plan(text, state) -> result, shared by main.py and gui.py
├── model.py             # Slot helpers, rules, Schedule
├── display.py           # text grid + stats
├── help_text.py         # the pattern table and help text, shared by CLI and GUI
├── parser/
│   ├── lexer.py
│   ├── parser.py
│   └── keyword_baseline.py
├── search/
│   ├── problem.py       # domains, successors, costs
│   ├── heuristic.py
│   ├── astar.py         # A*; UCS when h = 0
│   └── dfs.py
├── tests/
│   ├── test_search.py
│   ├── test_parser.py
│   ├── parser_cases.py  # sentences with expected rules
│   └── search_cases.py  # 12+ weeks
├── evaluate.py          # runs all experiments, prints and saves tables
├── results/
└── README.md
```

(`planner.py` and `help_text.py` are new if they do not exist yet; if the same
logic already lives elsewhere, move it there without changing behaviour.)

## Core design (reference)

**Time.** Monday to Sunday, 7 AM to 10 PM, one-hour slots: 105 slots numbered
0–104, `slot = day * 15 + (hour - 7)`, day 0 = Monday. An item of duration d
starting at slot s uses s .. s+d-1, all on the same day, ending by 10 PM.

**Occupancy.** Int bitmask, bit i = slot i.

**Two kinds of items.**
- **Fixed event**: has a name, a day, a start time, and a duration set by the
  user. The search never moves it. Only an explicit `move` request changes it.
- **Flexible task**: has a name, a duration, and a count. A* chooses where it
  goes and may move it when re-planning.

**Rules.** `FixedEvent(name, slots)`, `Block(slots)`,
`Task(name, duration, count)`, `Preference(task_name, good_slots, penalty)`,
`Pin(task_name, copy_index, slots)` (one copy of a flexible task forced into
the given slots).

**Task copies.** Each Task becomes copies (Gym#1, Gym#2, ...) in a fixed order:
sorted by task name, then copy number.

**Domains.** Before search, each copy's allowed start slots: fits on one day,
touches no Block or FixedEvent; a pinned copy's domain is only its pin.
Empty domain → "impossible" without searching.

**Successors.** For each slot in domain[k]: skip if it overlaps mask; skip if
the previous copy of the same task starts at or after it; skip if it is on the
same day as the previous copy of the same task.

**Cost.** Preference penalty + `ADJACENT_DAY_PENALTY` (1) if the previous copy
of the same task is on the day before + `MOVE_PENALTY` (3) if re-planning and
the copy's slot differs from the previous schedule.

**Too many copies.** If a task's count is more than the number of days that
still have an allowed slot for it, report "impossible" before searching.

**Heuristic.** For each copy, its minimum possible preference penalty over its
domain (move penalty 0 in the minimum if any slot matches the old placement;
adjacent-day penalty always 0). h(state) = sum for copies k..end. Must never
overestimate.

**A*.** heapq entries `(f, -k, counter, g, state)`. Keep `best_g`. Goal test
on pop. Node limit 200,000 → status "limit". Result: schedule, cost,
nodes_expanded, nodes_generated, runtime_seconds, status
("ok" | "impossible" | "limit"). UCS = same function with h = 0.

**DFS.** Explicit stack, first complete schedule, same result object.

## Grammar (target after Phase A3)

```
request    := clause (("," | "and") clause)*
clause     := fixed | task | block | preference | reject | move
fixed      := "i have" NAME+ ["class"] "on" DAY "at" TIME [","] ["for" NUMBER ("hour"|"hours")]
task       := NAME+ [NUMBER "times"] [","] ["for" NUMBER ("hour"|"hours")]
block      := ("no" | "nothing" | "free") time_expr
              | "do not schedule anything" time_expr
preference := NAME+ "preferably" time_expr
reject     := "not" time_expr
move       := "move" NAME+ ["class"] "from" DAY TIME "to" DAY TIME [","] ["for" NUMBER ("hour"|"hours")]
time_expr  := DAY [PART] | PART | ("before" | "after") TIME | DAY ("before"|"after") TIME
TIME       := "9am" | "9 am" | "9:00am" | "12pm" | "12 pm" | "noon" ...
```

- `NAME+` is one or more words not used as keywords; it stops at the next
  keyword ("on", "from", "to", "preferably", a NUMBER followed by "times", ...).
- If "class" follows the name, it is kept in the stored name
  ("geometry class"). "class" is optional: "i have org meeting on friday at
  3pm" is valid.
- Default duration 1 hour, default count 1, default preference penalty 2.
- A comma directly before "for" belongs to the same clause, not a new one.
- The earlier Phase A2 move form (`move NAME to DAY TIME`) keeps working for
  flexible tasks with only one copy; with several copies it replies asking for
  the `from` form.

## Phase A3 — Named fixed events, fixed vs flexible, and the new move (~3–4 h)

1. **Lexer and parser:** implement the grammar above. Multi-word names, optional
   "class", comma before "for", "12 pm" and "12pm".
2. **Time checks with clear messages** (no generic "could not parse"):
   - an item that would end after 10 PM: "geometry class would end at 11pm;
     the day ends at 10pm."
   - a time before 7 AM: "the day starts at 7am."
3. **Fixed events are protected:**
   - A* never moves them (already true; add a test).
   - A `not ...` or `nothing ...` request that would cover a fixed event is
     refused with: "<name> is fixed. To change it, type: move <name> from
     <day> <time> to <day> <time>". Nothing changes.
   - Adding a fixed event that overlaps another fixed event is refused with the
     name of the clash.
4. **Move:**
   - Find the item at the "from" day and time by name (case-insensitive).
     If none: "There's no <name> on <day> at <time>."
   - If "for n hours" is missing, keep the old duration.
   - Target checks: must fit by 10 PM; must not overlap a Block or another
     fixed event ("Tuesday 3pm is taken by <name> (fixed).").
   - Fixed event: update its slots directly, then re-run A* for the flexible
     tasks with the old schedule passed in, so clashing tasks move and are
     marked [M]. The moved fixed event is marked [M] too.
   - Flexible task: add a Pin for that exact copy (the one at the "from" slot),
     replacing any older pin for the same copy, then re-run A*.
   - If the re-plan is impossible, refuse the move and change nothing.
5. **"Understood" output** labels every rule: `fixed event`, `flexible task`,
   `block`, `preference`, `reject`, `move`.
6. **Help text:** move the pattern table into `help_text.py` and update it:

   | To do this | Type |
   |---|---|
   | Add a fixed event | `i have geometry class on monday at 9am for 2 hours` |
   | Add a flexible task | `gym 3 times`, `study for 2 hours` |
   | Block time | `nothing after 9pm`, `free sunday` |
   | Add a preference | `gym preferably mornings` |
   | Reject a slot | `not tuesday morning` |
   | Move anything | `move geometry class from monday 9am to tuesday 3pm` |

   Plus notes: join requests with commas or "and"; the day runs 7 AM–10 PM;
   fixed events only move with `move`; flexible tasks are placed by the planner.
   `main.py` prints it on start-up and on `help`.
7. **Error hints:** the "Did you mean" line uses the new table's examples.
8. **Tests** (add to `parser_cases.py` and `test_search.py`):
   - parser: multi-word fixed event names; fixed event without "class";
     `move ... from ... to ...` with and without "for n hours"; comma before
     "for"; "12 pm"; at least 3 new sentences that must be rejected
     (e.g. ending after 10 PM, move with no "from", missing time);
   - search: moving a fixed event makes a clashing gym session move ([M]);
     moving one of three gym sessions moves only that one; `not` on a fixed
     event is refused; a move to a blocked slot is refused and nothing changes;
     A* cost == UCS cost on all new weeks.
9. Run these in `main.py` and show the output:
   `i have geometry class on monday at 9am for 2 hours`,
   `gym 3 times, gym preferably mornings`,
   `move geometry class from monday 9am to tuesday 3pm`,
   `not tuesday 3pm`,
   `move gym from <one gym day and time> to friday 5pm`,
   `i have geometry class on monday at 9pm for 2 hours`.

**Done when:** all tests pass and the six inputs above behave as described.

## Phase B2 — Re-run the evaluation (~1 h)

The parser changed, so the tables must be regenerated.
1. Make sure `parser_cases.py` includes the Phase A3 cases (keep the old ones).
2. Make sure `search_cases.py` includes at least 2 move weeks (one fixed, one
   flexible).
3. Run `python evaluate.py`. Show all three tables and the summary, and say
   what changed compared with the previous run in `results/`.

**Done when:** it runs without errors, every "A* = UCS?" is yes, and
`results/` holds the new tables.

## Phase C — README (~1 h)

If a README already exists, update it instead of rewriting it.
1. One-paragraph description of AteSked.
2. Requirements (Python 3.10+, no installs) and how to run `python main.py`,
   `python evaluate.py`, the tests, and (if Phase E is done) `python gui.py`.
3. "How to talk to AteSked": the pattern table from `help_text.py`, the
   fixed vs flexible explanation, and the 7 AM–10 PM limit.
4. Example session using the Phase A3 inputs, with sample output.
5. The full grammar and a list of what it does not understand.
6. Folder overview.
7. Results: the tables from `results/`.
8. Known limitations (one-hour slots, the task count where the node limit is
   reached from Table 3, the fixed set of sentence patterns).

**Done when:** following the README on a fresh clone runs everything.

## Phase D — Report support (~3 h, written by me)

Claude Code only helps: list the key numbers from `results/` that the report
needs, and explain any result I ask about. I write the report myself.

## Phase E — Optional simple GUI (only if A3–D are done, ~3 h)

A Tkinter window. It is only a new front end: it calls `planner.plan()`, the
same function `main.py` uses. The parser and search do not change.

1. Make sure `main.py` and `gui.py` both use `planner.plan()` and
   `help_text.py`. `main.py` must behave exactly as before.
2. `gui.py` (run with `python gui.py`), one window:
   - **Top:** a text box, a "Send" button (Enter also sends), "Reset", and
     "Help". Under the text box, a one-line "Try this" hint (on a parse error
     it shows the "Did you mean" example).
   - **Template buttons:** "+ Fixed event", "+ Flexible task", "Move". Each only
     inserts a sentence to complete into the text box, e.g.
     `i have ___ class on ___ at ___ for ___ hours`, and selects the first
     blank. They never send anything by themselves.
   - **Left: "How to talk to AteSked" panel**, always visible, showing the
     pattern table from `help_text.py` with one example per row and the short
     notes (commas/"and", 7 AM–10 PM, fixed vs flexible).
   - **Middle:** the week grid, 7 columns (Mon–Sun) × 15 rows (7 AM–9 PM),
     each cell showing the item name. Colors: fixed = grey with a lock symbol,
     new flexible = green, moved = orange, blocked = light red with "x",
     empty = white. Color legend under the grid.
   - **Right: "Understood" panel** listing the parsed rules of the last
     request, each labelled fixed event / flexible task / block / preference /
     reject / move.
   - **Bottom:** status line with cost, nodes expanded, and runtime, or the
     error message in red.
   - **Help button:** opens a separate window with every pattern, two examples
     each, the fixed vs flexible explanation, the 7 AM–10 PM limit, and a short
     "what AteSked can't understand" list. All instructions must be available
     inside the GUI; nothing should require the terminal.
3. Default Tkinter widgets only, no images, no extra libraries.
4. Add a "GUI" section to the README with the run command and a screenshot
   placeholder.

**Done when:** `python gui.py` opens the window; the six Phase A3 inputs show
the right colors, labels, and numbers; template buttons only fill the text
box; Help shows the full rules; `main.py` still works; all tests pass.

## Reference example (for tests)

3 days, slots Morning/Afternoon/Evening. Class Mon morning (fixed). Nothing
Wed evening. Gym ×2 (penalty 2 outside morning), Study ×1 (penalty 1 outside
afternoon), back-to-back penalty 1. Best schedule: Gym Tue AM, Gym Wed AM,
Study Mon PM, cost 1 (0 + 0 + 1 for back-to-back days).
After "not Tuesday morning": best cost is 2 (e.g. Gym Mon PM + Wed AM,
Study Tue PM).