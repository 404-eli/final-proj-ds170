# AteSked — Build Plan for Claude Code (revised Dec 6)

## Project summary

AteSked is a command-line weekly planner. The user types requests in plain English
("gym three times, nothing after 9pm, gym preferably mornings"). A hand-written
parser turns the text into rules, and an A* search written from scratch builds the
schedule with the lowest total penalty. This is a solo course project for
Intro to AI (CMSC/DS 170).

## Current status

- DONE: Phase 1 (model, display, A*, UCS, DFS), Phase 2 (parser), Phase 3
  (command-line loop with re-planning). These already exist in the repo.
- TO DO, in this order: Phase A (bug fixes), Phase B (evaluation),
  Phase C (README), Phase D (report support). Phase E (website) is optional and
  only starts after A–D are done.

Before changing anything, read the existing code and compare it with the
"Core design" section below. Keep the existing file names and structure; only
change what each phase asks for. Report any place where the code differs from
the design instead of silently rewriting it.

## Hard rules for this project

- Python 3.10+, standard library only (heapq, dataclasses, time, random, re).
  No scheduling, search, or NLP libraries. No web framework in the core.
- A*, uniform-cost search (UCS), depth-first search (DFS), and the parser stay
  written from scratch. Do not use constraint solvers or parser generators.
- No machine learning. A rejected slot becomes a new hard rule, nothing more.
- Keep code small and readable, with short docstrings.
- Run all tests after every change. Do not start a new phase until the current
  phase's "Done when" check passes. Stop after each phase and summarize what
  changed, file by file.
- Do NOT run `git commit` (or `git add`, `git push`) at any point. I review and
  commit the changes myself. When a phase is done, suggest a commit message
  instead.

## Folder layout

```
atesked/
├── main.py              # command-line loop
├── model.py             # Slot helpers, Task, rules, Schedule
├── display.py           # text grid + stats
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
│   ├── parser_cases.py  # 15+ sentences with expected rules
│   └── search_cases.py  # 12+ weeks
├── evaluate.py          # runs all experiments, prints and saves tables
├── results/             # evaluate.py writes tables here (created in Phase B)
└── README.md
```

## Core design (reference)

**Time.** Monday to Sunday, 7 AM to 10 PM, one-hour slots: 105 slots numbered
0–104, `slot = day * 15 + (hour - 7)`, day 0 = Monday. A task of duration d
starting at slot s uses s .. s+d-1, all on the same day, ending by 10 PM.

**Occupancy.** Int bitmask, bit i = slot i. Overlap: `mask & task_bits != 0`.

**Rules.** `FixedEvent(name, slots)`, `Block(slots)`,
`Task(name, duration, count)`, `Preference(task_name, good_slots, penalty)`.

**Task copies.** Each Task becomes copies (Gym#1, Gym#2, ...) in a fixed order:
sorted by task name, then copy number.

**Domains.** Before search, each copy's allowed start slots: fits on one day,
touches no Block or FixedEvent. Empty domain → "impossible" without searching.

**State.** `(k, placements, mask)`, hashable.

**Successors.** For each slot in domain[k]: skip if it overlaps mask; skip if
the previous copy of the same task starts at or after it; skip if it is on the
same day as the previous copy of the same task.

**Cost.** Preference penalty + `ADJACENT_DAY_PENALTY` (1) if the previous copy
of the same task is on the day before + `MOVE_PENALTY` (3) if re-planning and
the copy's slot differs from the previous schedule.

**Too many copies.** If a task's count is more than the number of days that
still have an allowed slot for it, report "impossible" before searching.

**Heuristic.** For each copy, precompute its minimum possible preference
penalty over its domain (move penalty 0 in the minimum if any slot matches the
old placement; adjacent-day penalty always counted as 0). h(state) = sum of
those minimums for copies k..end. Must never overestimate.

**A*.** heapq entries `(f, -k, counter, g, state)`: lowest f first; among equal
f, prefer states with more tasks placed (-k), then the counter. Keep `best_g`
and skip states reached with higher g. Goal test when a state is popped. Node
limit 200,000 → status "limit". Result object: schedule, cost,
nodes_expanded, nodes_generated, runtime_seconds, status
("ok" | "impossible" | "limit"). UCS = same function with h = 0.

**DFS.** Explicit stack, returns the first complete schedule, same result object.

## Phase A — Bug fixes (~2 h)

Two known bugs:
1. "gym 3 times" puts all three sessions on the same day (Mon 7, 8, 9 AM).
2. "gym 8 times" hits the 200,000-node limit even though a schedule exists.

Do:
1. In `search/problem.py`, add the same-day check to the successors and the
   adjacent-day penalty to the step cost, as in Core design.
2. Add the "too many copies" check before search. After fix 1, "gym 8 times"
   must return "impossible" instantly (8 sessions, only 7 days).
3. In `search/astar.py`, change the heap entry to `(f, -k, counter, g, state)`
   so that among equal scores A* goes deeper first. This keeps the result
   optimal but stops it from wandering through thousands of tied partial
   schedules.
4. Check the heuristic still ignores the adjacent-day penalty.
5. Add tests to `tests/test_search.py`:
   - "gym 3 times" on an empty week → 3 different days, none back-to-back,
     cost 0;
   - "gym 8 times" → status "impossible", 0 nodes expanded;
   - "gym 7 times" → ok, one per day;
   - the reference example at the bottom of this file gives cost 1;
   - A* cost == UCS cost on all existing hand-made weeks;
   - h(start) ≤ optimal cost on all of them.
6. Re-run these four demo inputs in order and print the output:
   `i have class on monday at 9am for 2 hours`,
   `study preferably mornings, gym preferably afternoons`,
   `gym, study for 2 hours, nothing after 9pm`,
   `gym 3 times`.

**Done when:** all tests pass and "gym 3 times" lands on 3 spread-out days.

## Phase A2 — Make the parser easier to talk to (~1.5 h)

Problem: "gym move to tuesday 12 pm" fails with "could not parse at 'tuesday':
expected ',' or 'and'", and nothing tells the user which phrasings work.

1. **Help text.** On start-up and on `help`, print the supported patterns as a
   short table with one example each: add a task, add a fixed event, block time,
   add a preference, reject a slot, move a task. Mention that clauses are joined
   with commas or "and".
2. **Better errors.** When parsing fails, keep the position info but add one
   line, "Did you mean: <closest pattern example>?", chosen from the clause the
   parser was trying when it stopped (e.g. stopped after a NAME →
   suggest the task, preference, and move patterns).
3. **Move pattern.** Add to the grammar:
   ```
   move := "move" NAME "to" DAY (TIME | PART)
   ```
   Also accept "NAME move to DAY ..." and "TIME" written as "12 pm" or "12pm".
   Behaviour: pin one copy of that task to the slot as a hard rule
   (a `Pin(task_name, slot)` rule). In the search, the pinned slot is the only
   domain for one copy of that task (choose the copy whose old placement is
   closest in time, so the fewest other items move). With a PART instead of a
   TIME, the domain is every slot in that part of that day. Then re-plan
   everything else with the move penalty as usual. If the slot is blocked or
   taken by a fixed event, reply with a clear message and change nothing. If the
   task doesn't exist, say so.
4. Add parser cases for the move pattern (at least 3, including one that must
   be rejected) and search tests: after "gym 3 times", "move gym to tuesday
   12pm" puts one gym session at Tue 12 PM, marked [M], and A* cost == UCS cost.

**Done when:** "move gym to tuesday 12pm" and "gym move to tuesday 12 pm" both
work in `main.py`, `help` shows the pattern table, and all tests pass.

## Phase B — Evaluation (~5 h)

1. Check `tests/parser_cases.py` has at least 15 sentences with expected rules:
   normal requests, unusual phrasing, and at least 3 that must be rejected.
   Add any missing ones.
2. Check `tests/search_cases.py` has at least 12 weeks: light, packed,
   clashes, repeated tasks, a re-plan after a rejection, and impossible
   requests. Add any missing ones.
3. `evaluate.py` (fixed random seed) prints three tables and also saves each as
   a Markdown file in `results/`:
   - **Table 1 — Parser:** for my parser and the keyword baseline, the number
     and percentage of sentences fully correct, rules extracted correctly, and
     reject sentences correctly rejected.
   - **Table 2 — Search:** for each week, cost / nodes expanded / runtime for
     A*, UCS, and DFS, plus a column "A* = UCS?" (yes/no).
   - **Table 3 — Scaling:** 2 to 8 flexible tasks (one-session tasks with
     random preferences, same seed), nodes expanded and runtime for A* and UCS,
     and the status (ok/limit). Run each size 3 times and report the average.
4. After the tables, print a short plain-text summary: average node savings of
   A* over UCS, how much worse DFS cost was on average, and the largest task
   count A* finished under the limit.

**Done when:** `python evaluate.py` runs without errors, every "A* = UCS?" is
yes, and the files exist in `results/`.

## Phase C — README (~1 h)

Write `README.md` with:
1. One-paragraph description of AteSked.
2. Requirements (Python 3.10+, no installs) and how to run `python main.py`,
   `python evaluate.py`, and the tests.
3. Example session using the demo inputs from Phase A, with sample output.
4. The grammar (copy from `parser/parser.py`) and a list of what it does not
   understand.
5. Folder overview.
6. Results: paste the tables from `results/`.
7. Known limitations (e.g. one-hour slots only, up to about N tasks before
   hitting the node limit, from Table 3).

**Done when:** following the README on a fresh clone runs everything.

## Phase D — Report support (~3 h, written by me)

Claude Code only helps: list the key numbers from `results/` that the report
needs, and explain any result I ask about. I write the report myself.

## Phase E — Optional simple GUI (only if A–D are done, ~2–3 h)

A small desktop window built with Tkinter (part of Python's standard library,
no installs). It is only a new front end: it calls the same planning function
that `main.py` uses. The parser and search do not change.

1. If `main.py` mixes the planning logic with printing, first move the logic
   into one function, e.g. `plan(text, state) -> result`, that both `main.py`
   and the GUI call. `main.py` must behave exactly as before.
2. Create `gui.py` (run with `python gui.py`) with:
   - **Top:** a text box and a "Send" button (Enter also sends), plus "Reset"
     and "Help" buttons. Help shows the same pattern table as the
     command-line `help`.
   - **Middle:** the week as a grid: 7 columns (Mon–Sun) × 15 rows
     (7 AM–9 PM). Each cell shows the item name. Colors: fixed = grey,
     new = green, moved = orange, blocked = light red with "x", empty = white.
     Add a small color legend.
   - **Right side:** "Understood" panel listing the parsed rules of the last
     request.
   - **Bottom:** status line with cost, nodes expanded, and runtime, or the
     error message (parse error with its "Did you mean" hint, impossible, or
     search limit) shown in red.
3. Keep it plain: default Tkinter widgets, one window, no images, no extra
   libraries.
4. Add a short "GUI" section to the README with the run command and a
   screenshot placeholder.

**Done when:** `python gui.py` opens the window, the four demo inputs plus
"gym 3 times" and "move gym to tuesday 12pm" show the right colors and
numbers, `main.py` still works, and all tests pass.

## Reference example (for tests)

3 days, slots Morning/Afternoon/Evening. Class Mon morning (fixed). Nothing
Wed evening. Gym ×2 (penalty 2 outside morning), Study ×1 (penalty 1 outside
afternoon), back-to-back penalty 1. Best schedule: Gym Tue AM, Gym Wed AM,
Study Mon PM, cost 1 (0 + 0 + 1 for back-to-back days).
After "not Tuesday morning": best cost is 2 (e.g. Gym Mon PM + Wed AM,
Study Tue PM).