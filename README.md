# AteSked

AteSked is a command-line weekly planner. You type your requests in plain English,
for example `gym three times, nothing after 9pm, gym preferably mornings`, and it
builds a Monday-to-Sunday schedule for you. A hand-written recursive-descent parser
turns each sentence into rules (tasks, blocked times, preferences, fixed events,
moves). An A* search, also written from scratch, then finds the schedule with the
lowest total penalty. Each new request is added to the earlier ones and the week is
planned again, with a small extra cost for moving things, so the schedule changes as
little as possible. Moved items are marked `[M]` and new ones `[N]` on the printed
grid. The project was built for the Intro to AI course (DS 170) and uses only the Python
standard library: no search, scheduling or NLP libraries, and no machine learning.

## Requirements and how to run

- Python 3.10 or newer (developed and tested on 3.14). Nothing to install.
- Run everything from the project root (the folder that contains `main.py`).

```
python main.py        # the planner (type "help" for examples, "quit" to leave)
python gui.py         # the same planner in a small window (see "GUI" below)
python evaluate.py    # runs all experiments, prints three tables and a summary,
                      # saves them in results/ (takes about 3 minutes)
python -m unittest    # all tests (181)
python demo.py        # a short hard-coded demo, no typing needed
```

Inside `main.py` you can type a request sentence or one of these commands:

| command | what it does |
|---|---|
| `show` | print the current schedule again |
| `reset` | forget every rule and start over |
| `help` | print the table of sentence patterns |
| `quit` | leave |

## Example session

These are the four inputs from the demo, typed one after another in the same session
(`python main.py`, then each line at the `atesked>` prompt; the opening help table is
left out here).

Marks on the grid: `[F]` fixed event, `[N]` new this round, `[M]` moved this round,
`x` blocked, `.` free. A name with no mark was already there and did not move.

```
atesked> i have class on monday at 9am for 2 hours
understood:
  fixed event: class, Mon 9am-11am

     Mon        Tue        Wed        Thu        Fri        Sat        Sun
----------------------------------------------------------------------------------
7am  .          .          .          .          .          .          .
8am  .          .          .          .          .          .          .
9am  [F] class  .          .          .          .          .          .
10am [F] class  .          .          .          .          .          .
11am .          .          .          .          .          .          .
12pm .          .          .          .          .          .          .
1pm  .          .          .          .          .          .          .
2pm  .          .          .          .          .          .          .
3pm  .          .          .          .          .          .          .
4pm  .          .          .          .          .          .          .
5pm  .          .          .          .          .          .          .
6pm  .          .          .          .          .          .          .
7pm  .          .          .          .          .          .          .
8pm  .          .          .          .          .          .          .
9pm  .          .          .          .          .          .          .

cost: 0   nodes expanded: 0   runtime: 0.0000s

atesked> study preferably mornings, gym preferably afternoons
understood:
  preference: study preferably every day 7am-12pm (penalty 2 otherwise)
  preference: gym preferably every day 12pm-5pm (penalty 2 otherwise)

     Mon        Tue        Wed        Thu        Fri        Sat        Sun
----------------------------------------------------------------------------------
7am  .          .          .          .          .          .          .
8am  .          .          .          .          .          .          .
9am  [F] class  .          .          .          .          .          .
10am [F] class  .          .          .          .          .          .
11am .          .          .          .          .          .          .
12pm .          .          .          .          .          .          .
1pm  .          .          .          .          .          .          .
2pm  .          .          .          .          .          .          .
3pm  .          .          .          .          .          .          .
4pm  .          .          .          .          .          .          .
5pm  .          .          .          .          .          .          .
6pm  .          .          .          .          .          .          .
7pm  .          .          .          .          .          .          .
8pm  .          .          .          .          .          .          .
9pm  .          .          .          .          .          .          .

cost: 0   nodes expanded: 0   runtime: 0.0000s

atesked> gym, study for 2 hours, nothing after 9pm
understood:
  task: gym, once, 1 hour each
  task: study, once, 2 hours each
  block (nothing scheduled): every day 9pm-10pm

     Mon        Tue        Wed        Thu        Fri        Sat        Sun
----------------------------------------------------------------------------------
7am  [N] study  .          .          .          .          .          .
8am  [N] study  .          .          .          .          .          .
9am  [F] class  .          .          .          .          .          .
10am [F] class  .          .          .          .          .          .
11am .          .          .          .          .          .          .
12pm [N] gym    .          .          .          .          .          .
1pm  .          .          .          .          .          .          .
2pm  .          .          .          .          .          .          .
3pm  .          .          .          .          .          .          .
4pm  .          .          .          .          .          .          .
5pm  .          .          .          .          .          .          .
6pm  .          .          .          .          .          .          .
7pm  .          .          .          .          .          .          .
8pm  .          .          .          .          .          .          .
9pm  x          x          x          x          x          x          x

cost: 0   nodes expanded: 2   runtime: 0.0002s

atesked> gym 3 times
understood:
  task: gym, 3 times, 1 hour each

     Mon        Tue        Wed        Thu        Fri        Sat        Sun
----------------------------------------------------------------------------------
7am      study  .          .          .          .          .          .
8am      study  .          .          .          .          .          .
9am  [F] class  .          .          .          .          .          .
10am [F] class  .          .          .          .          .          .
11am .          .          .          .          .          .          .
12pm     gym    .          [N] gym    .          [N] gym    .          .
1pm  .          .          .          .          .          .          .
2pm  .          .          .          .          .          .          .
3pm  .          .          .          .          .          .          .
4pm  .          .          .          .          .          .          .
5pm  .          .          .          .          .          .          .
6pm  .          .          .          .          .          .          .
7pm  .          .          .          .          .          .          .
8pm  .          .          .          .          .          .          .
9pm  x          x          x          x          x          x          x

cost: 0   nodes expanded: 4   runtime: 0.0004s
```

(Runtimes differ a little on every run.)

Notes on what happened:

- The second input only stores two preferences; with no tasks yet the grid is
  unchanged. The `nothing after 9pm` in the third input blocks the 9pm row (the last
  hour of the day).
- The third input put study in the morning and gym in the afternoon, as the two
  preferences asked, working around the class.
- In the fourth input the three gym sessions land on three different days with a day
  between them (Mon, Wed, Fri). A repeated task never lands twice on one day, and
  two sessions on back-to-back days cost 1 extra, so the search spreads them out.
- The first gym session did not move, so it has no mark. The two new ones are `[N]`.

### Moving a session, and what an error looks like

Continuing the session above (gym on Mon, Wed and Fri at 12pm):

```
atesked> move gym to tuesday 12pm
understood:
  move: one gym session to Tue 12pm-1pm

     Mon        Tue        Wed        Thu        Fri        Sat        Sun
----------------------------------------------------------------------------------
7am      study  .          .          .          .          .          .
8am      study  .          .          .          .          .          .
9am  [F] class  .          .          .          .          .          .
10am [F] class  .          .          .          .          .          .
11am .          .          .          .          .          .          .
12pm .          [M] gym        gym    .              gym    .          .
1pm  .          .          .          .          .          .          .
...
9pm  x          x          x          x          x          x          x

cost: 4   nodes expanded: 4   runtime: 0.0003s
```

One gym session goes to Tuesday 12pm and is marked `[M]`; the others stay put. Which
session moves is the one whose old slot is closest in time to the target (here Monday
and Wednesday tie, and Monday's moved). The cost of 4 is 3 for moving a session plus 1
because Tuesday and Wednesday are back-to-back days for gym. The move is remembered
until `reset`. `gym move to tuesday 12pm` works too. If the time is blocked, taken by
a fixed event, or the task does not exist, AteSked says so and changes nothing.

When a sentence cannot be parsed, the error names the word where it stopped and
suggests a sentence that works:

```
atesked> gym move tuesday 12pm
sorry, I could not understand that.
  could not parse at 'tuesday' (position 9): expected 'to'
  Did you mean: "move gym to tuesday 12pm"?
type 'help' to see everything I understand.
```

## GUI

```
python gui.py
```

A small window built with tkinter, which is part of Python, so there is nothing to
install. (On some Linux systems tkinter is a separate package, for example
`python3-tk`.) It is only another front end: it calls the same `plan()` function as
`main.py`, so the parser, the search and the results are the same.

![AteSked window](docs/gui.png)
<!-- screenshot placeholder: run python gui.py, type the example session, save a
     screenshot as docs/gui.png -->

- **Top:** type a request and press Send or Enter. Reset forgets every rule. Help
  opens the table of sentence patterns.
- **Middle:** the week, Mon to Sun by 7am to 9pm, with a color legend underneath.
  Grey is a fixed event, green is new, orange is moved, light red with an `x` is
  blocked, white is empty. A task that did not move this round is pale blue, so it
  stands out from an empty slot (the text grid leaves these unmarked).
- **Right:** "Understood" lists the rules found in your last request.
- **Bottom:** cost, nodes expanded and runtime. If the request could not be applied,
  the reason is shown here in red: a parse error with its "Did you mean" hint, an
  impossible week, a move that cannot happen, or the search limit. Nothing changes
  when that happens, and the text stays in the box so you can fix it.
- While a long search runs the window waits for it (a few seconds at most, because of
  the node limit) and the status line says "planning...".

## The grammar

Copied from `parser/parser.py`. Several clauses can be joined in one sentence with a
comma or "and". Everything is lowercased first, so capitals do not matter.

```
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
```

- DAY: `mon`..`sun`, the full names, `weekdays`, `weekend`.
- TIME: `9pm`, `9 pm`, `9:30pm` (minutes round to the nearest hour, 30 rounds up), `noon`.
- NUMBER: `1` to `10`, or `one` to `ten`.
- PART: `morning` (7am-12pm), `afternoon` (12pm-5pm), `evening` (5pm-10pm), plural forms too.
- Defaults: 1 hour long, 1 time, preference penalty 2.
- If a sentence does not fit, the parser raises an error that names the word where it
  stopped. It never guesses.

### What it does not understand

All of these were tried and fail or behave unexpectedly:

- **Unknown words get glued onto the task name instead of being rejected.** `gym twice`,
  `gym every day` and `remove gym` are all read as new tasks with those whole phrases as
  names. Use `gym 2 times`; there is no way to delete one task (use `reset`).
- **Reserved words cannot appear in task names**, because they are grammar words: `no`,
  `nothing`, `free`, `not`, `preferably`, `before`, `after`, `times`, `hour`, `hours`,
  `for`, `on`, `at`, `i`, `have`, `and`, `move`, `to`. So `go to the gym` is an error.
  A hyphen is fine (`no-bake dessert`).
- **Fixed word order.** `nothing monday after 9pm` works; `nothing after 9pm on monday`
  does not. `move gym to tuesday at 3pm` does not (no "at" in a move).
- **Numbers above 10:** `gym 11 times` and `study for 11 hours` are errors. No
  fractions (`half an hour`).
- **Lists of days:** `nothing monday and tuesday` fails because "and" starts a new
  clause. Use `nothing monday, nothing tuesday`, or `weekdays` / `weekend`.
- **Time ranges** (`from 9am to 5pm`, `between 9 and 5`) and parts of the day other
  than morning, afternoon and evening (`night`, `lunch`).
- **A bare time as a preference** (`gym preferably 3pm`). Use a part of the day, or
  `before`/`after` a time.
- **Several things after one preference:** `gym preferably mornings for 2 hours` fails;
  say the duration in the task (`gym for 2 hours, gym preferably mornings`).
- **Custom penalties.** Every preference costs 2 when broken.
- **Moving to several days at once** (`move gym to weekdays 12pm`) and starting before
  7am or at 10pm or later.

## Folder overview

```
main.py              the command-line loop (python main.py) and plan(), the planning
                     step that both front ends call
gui.py               the tkinter window (python gui.py); only draws, plans through main.plan()
model.py             slots, time helpers, and the rule types
                     (FixedEvent, Block, Task, Preference, Pin, Copy)
display.py           prints the week grid, the stats line, and describes rules in words
demo.py              short demo that plans a hard-coded week
evaluate.py          runs all experiments and writes the tables in results/
parser/
  lexer.py           text -> tokens (DAY, TIME, NUMBER, PART, KEYWORD, NAME)
  parser.py          tokens -> rules (recursive descent), error messages, help patterns
  keyword_baseline.py  simple regex/keyword parser, only used to compare against
search/
  problem.py         domains, successors, costs, impossibility checks, move pins
  heuristic.py       the A* heuristic (and the zero heuristic used for UCS)
  astar.py           A*, and uniform-cost search when the heuristic is zero
  dfs.py             depth-first search (first schedule found)
tests/
  test_*.py          unit tests for every module
  parser_cases.py    41 sentences with expected rules (12 must be rejected)
  search_cases.py    16 hand-made weeks (light, packed, clash, repeated, re-plan,
                     impossible)
results/             the tables written by evaluate.py
```

How the search works, briefly: the week is 105 one-hour slots (Monday to Sunday,
7am to 10pm). Each task is split into copies (gym #1, #2, #3) that are placed one at a
time. A state is the copies placed so far plus a bitmask of the taken slots. A step
costs the preference penalty, plus 1 if a repeated task lands on the day after its
previous copy, plus 3 if re-planning moves a copy. Copies of one task must be on
different days. A* uses a heuristic that adds up the cheapest unavoidable cost of each
copy still to place.

## Results

Produced by `python evaluate.py` (seed 170) and saved in `results/`. Runtimes change
slightly from run to run; node counts and costs do not.

### Table 1: parser vs keyword baseline

| parser | sentences fully correct | rules extracted correctly | reject sentences correctly rejected |
|---|---|---|---|
| my parser | 29/29 (100%) | 36/36 (100%) | 12/12 (100%) |
| keyword baseline | 22/29 (76%) | 29/36 (81%) | 4/12 (33%) |

41 test sentences: 29 to parse and 12 that must be rejected. The baseline never raises
an error, so it counts as rejecting a sentence only when it returns no rules. It misses
the move sentences (it has no move rule), three valid sentences whose task names
contain a grammar word (`no-bake dessert`, `free-weights`, `not-for-profit meeting`),
and 8 of the 12 reject sentences. Those three name sentences were written to expose
keyword matching, so the baseline's score reflects that choice. The full list is in
`results/table1_parser.md`.

### Table 2: search on the hand-made weeks

| week | kind | status | A* (cost / nodes / time) | UCS (cost / nodes / time) | DFS (cost / nodes / time) | A* = UCS? |
|---|---|---|---|---|---|---|
| light: gym x2 + study | light | ok | 0 / 3 / 1.46 ms | 0 / 3 / 0.67 ms | 2 / 3 / 0.30 ms | yes |
| light: with class and lab | light | ok | 0 / 4 / 1.98 ms | 0 / 4 / 1.16 ms | 3 / 4 / 0.32 ms | yes |
| light: two-hour study blocks | light | ok | 0 / 3 / 1.03 ms | 0 / 3 / 0.70 ms | 7 / 3 / 0.23 ms | yes |
| packed: 6 copies, 6 hours | packed | ok | 6 / 103 / 1.07 ms | 6 / 160 / 0.98 ms | 6 / 6 / 0.04 ms | yes |
| packed: 6 copies, 9 hours + lab | packed | ok | 4 / 6 / 0.17 ms | 4 / 33 / 0.25 ms | 6 / 6 / 0.05 ms | yes |
| packed: long tasks near 10pm | packed | ok | 3 / 11 / 0.22 ms | 3 / 25 / 0.17 ms | 9 / 3 / 0.03 ms | yes |
| clash: one open morning | clash | ok | 2 / 4 / 0.14 ms | 2 / 4 / 0.04 ms | 3 / 3 / 0.02 ms | yes |
| clash: three tasks, two slots | clash | ok | 1 / 6 / 0.16 ms | 1 / 6 / 0.11 ms | 1 / 3 / 0.03 ms | yes |
| repeated: gym x3 trade-off | repeated | ok | 2 / 6 / 0.13 ms | 2 / 7 / 0.07 ms | 2 / 3 / 0.02 ms | yes |
| repeated: gym x5 of 7 days | repeated | ok | 2 / 5 / 2.30 ms | 2 / 72 / 0.45 ms | 4 / 5 / 0.05 ms | yes |
| repeated: gym x3 + study x2 | repeated | ok | 0 / 5 / 0.30 ms | 0 / 5 / 0.13 ms | 3 / 5 / 0.07 ms | yes |
| re-plan: 'not monday morning' | replan | ok | 4 / 22 / 7.66 ms | 4 / 32 / 7.74 ms | 12 / 3 / 3.61 ms | yes |
| re-plan: 'not wednesday morning' | replan | ok | 4 / 5 / 0.26 ms | 4 / 11 / 0.39 ms | 14 / 5 / 0.06 ms | yes |
| impossible: gym 8 times | impossible | impossible | - / 0 / 0.27 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |
| impossible: one hour, two tasks | impossible | impossible | - / 2 / 0.04 ms | - / 2 / 0.01 ms | - / 2 / 0.01 ms | yes |
| impossible: no 3-hour window | impossible | impossible | - / 0 / 0.02 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |

### Table 3: scaling with the number of tasks

| tasks | A* status | A* nodes (avg) | A* ms (avg) | UCS status | UCS nodes (avg) | UCS ms (avg) |
|---|---|---|---|---|---|---|
| 2 | ok | 2 | 0.79 | ok | 2 | 0.43 |
| 3 | ok | 3 | 1.10 | ok | 3 | 0.67 |
| 4 | ok | 5 | 1.71 | ok | 5 | 1.59 |
| 5 | ok | 7 | 4.67 | ok | 7 | 3.17 |
| 6 | ok | 10 | 6.49 | ok | 10 | 4.36 |
| 7 | ok | 7220 | 13530.64 | ok | 7220 | 4898.19 |
| 8 | limit hit in 2/3 runs | 33843 | 29551.24 | limit hit in 2/3 runs | 33843 | 10822.31 |

Each row averages 3 random weeks (seed 170) of one-session tasks with one random
preference each; the tasks compete for the same few slots. The node limit for this
table is 50,000 (the planner itself uses 200,000). A run that reaches the limit is
reported as a limit hit, and its nodes and time are those spent before stopping.

### Summary

- A* = UCS on 16 of 16 weeks: both always find the same optimal cost.
- Node savings of A* over UCS on the hand-made weeks: 28.2% fewer nodes on average
  (over the 13 weeks where UCS expanded any nodes; A* was strictly better on 7 of them).
- Node savings of A* over UCS on the scaling weeks: 0.0% on average over 19 runs.
- DFS cost vs optimal: 3.4 higher on average (it matched the optimal cost on 3 of 13
  solvable weeks).
- Largest task count A* finished under the 50,000-node limit in all 3 runs: 7. The
  limit was hit at 8 tasks.

## Known limitations

- **One-hour slots only.** The week is 7am to 10pm in whole hours, so minutes are
  rounded and nothing can start before 7am or end after 10pm. A task cannot cross
  midnight or span two days.
- **The search does not scale past about 7 competing tasks.** In Table 3, 7 tasks that
  all want the same few slots took thousands of nodes and several seconds, and at 8
  tasks two of three runs hit the node limit without finishing. A task with no real
  competition for time is solved almost instantly, so ordinary requests are fast.
- **A\* gives little help when tasks compete.** The heuristic adds up each task's
  cheapest cost taken alone, so it cannot see that several tasks want the same slot.
  On the scaling weeks A* expands exactly the same nodes as UCS (0% savings) and is
  slower because it computes the heuristic. It does help when a cost is forced by
  itself, such as the back-to-back-days cost of `gym 7 times`.
- **Seven sessions of one task is the most.** A task cannot be repeated more times than
  there are days with a free slot (`gym 8 times` is reported impossible straight away),
  and its sessions are always on different days.
- **A move sticks.** After `move gym to tuesday 12pm` the pin stays until `reset`, one
  per task, and a later request that clashes with it is refused rather than moving it.
- **The parser is small on purpose.** See "What it does not understand" above. Two
  gaps are worth knowing about: extra words after a task name become part of the name,
  and a task name cannot contain `to` or `move`.
- **Single user, text only.** There is no saving between runs, no calendar import, and
  the output is plain text in the terminal.
