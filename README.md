# AteSked

AteSked is a weekly planner you talk to in plain English. You type requests such as
`i have geometry class on monday at 9am for 2 hours, gym 3 times, nothing after 9pm`,
and it builds a Monday-to-Sunday schedule. A hand-written recursive-descent parser
turns each sentence into rules: fixed events, flexible tasks, blocked times,
preferences, rejected slots and moves. An A* search, also written from scratch, then
finds the schedule with the lowest total penalty. Each new request is added to the
earlier ones and the week is planned again, with a small extra cost for moving
things, so the schedule changes as little as possible. Moved items are marked `[M]`
and new ones `[N]` on the grid. There are two front ends that share the same planner:
a terminal loop (`main.py`) and a window (`gui.py`). The project was built for
the Intro to AI course (DS 170) and uses only the Python standard library: no search,
scheduling or NLP libraries, and no machine learning.

## Requirements and how to run

- Python 3.10 or newer (developed and tested on 3.14). Nothing to install.
- Run everything from the project root (the folder that contains `main.py`).

```
python main.py        # the planner in the terminal (type "help" for examples, "quit" to leave)
python gui.py         # the same planner in a window (see "GUI" below)
python evaluate.py    # runs all experiments, prints three tables and a summary,
                      # saves them in results/ (takes about 3 minutes)
python -m unittest    # all tests (274)
python demo.py        # a short hard-coded demo, no typing needed
```

Inside `main.py` you can type a request sentence or one of these commands:

| command | what it does |
|---|---|
| `show` | print the current schedule again |
| `reset` | forget every rule and start over |
| `help` | print the table of sentence patterns |
| `quit` | leave |

## How to talk to AteSked

Type one request, or several joined with commas or "and". Everything is lowercased
first, so capitals do not matter. This is the same table `help` prints (it lives in
`help_text.py`):

| To do this | Type |
|---|---|
| Add a fixed event | `i have geometry class on monday at 9am for 2 hours` |
| Add a flexible task | `gym 3 times`, `study for 2 hours` |
| Block time | `nothing after 9pm`, `free sunday` |
| Add a preference | `gym preferably mornings` |
| Reject a slot | `not tuesday morning` |
| Move anything | `move geometry class from monday 9am to tuesday 3pm` |

Notes:

- Join requests with commas or "and", for example
  `gym 3 times, nothing after 9pm, gym preferably mornings`.
- The day runs from **7am to 10pm**. Nothing can start before 7am or end after 10pm,
  and AteSked says so in plain words if you try
  (`the day starts at 7am.` or `geometry class would end at 11pm; the day ends at 10pm.`).
- Before it plans, AteSked repeats back what it understood. Every rule is labelled
  `fixed event`, `flexible task`, `block`, `preference`, `reject` or `move`.

### Fixed events and flexible tasks

AteSked has two kinds of items, and they behave differently.

| | fixed event | flexible task |
|---|---|---|
| example | `i have geometry class on monday at 9am for 2 hours` | `gym 3 times`, `study for 2 hours` |
| you give | a name, a day, a start time, a length | a name, a length and a count |
| who chooses the time | you | the planner |
| can the planner move it? | **never**. Only a `move` request changes it. | yes, when the plan changes (this costs 3, so it avoids it) |
| repeated | one event can cover several days (`on weekdays`) | sessions always fall on different days |

What follows from that:

- A `not ...` or `nothing ...` request that would cover a fixed event is **refused**:
  `geometry class is fixed. To change it, type: move geometry class from monday 9am to <day> <time>`.
  Nothing changes.
- A new fixed event that overlaps another fixed event is refused, and the message
  names the clash. Two events may share a name (a class on Monday and another on
  Wednesday).
- Moving a fixed event changes it directly and then re-plans the flexible tasks
  around it. A gym session that was in the way moves too, and the grid marks both
  as `[M]`.
- Moving one session of a flexible task (`move gym from friday 7am to friday 5pm`)
  moves only that session. The other sessions stay where they were.

### Moving things

| you type | what happens |
|---|---|
| `move geometry class from monday 9am to tuesday 3pm` | finds the item called that at the "from" time (any hour of it works) and moves it |
| `move geometry class from monday 9am to tuesday 3pm for 3 hours` | the same, with a new length for a fixed event |
| `move study to tuesday 12pm` | the short form, only for a task that has a single session |
| `gym move to tuesday 12pm` | the short form, name first |

A move is refused, and nothing changes, when:

- there is nothing with that name at the "from" time (`There's no gym on Tuesday at 7am.`);
- the target is blocked or taken by another fixed event
  (`Tuesday 3pm is taken by lab (fixed).`);
- the item would not fit before 10pm, or would start before 7am;
- the task already has a session on the target day (a task is placed at most once a
  day), or `for n hours` asks for a different length than the task has (all
  sessions of a task are the same length);
- the short form is used for a task with several sessions (it asks you to use the
  `from` form to say which one);
- the re-plan would be impossible (some other task would have nowhere to go).

A moved session stays where you put it through later requests (it is "pinned") until
you type `reset`, or until you give the task a new count or length.

## Example session

The six inputs below were typed one after another in the same session (`python
main.py`, then each line at the `atesked>` prompt; the opening help table is left
out). Marks on the grid: `[F]` fixed event, `[N]` new this round, `[M]` moved this
round, `x` blocked, `.` free. A name with no mark was already there and did not
move. Runtimes differ a little on every run.

```
atesked> i have geometry class on monday at 9am for 2 hours
understood:
  fixed event: geometry class, Mon 9am-11am

     Mon          Tue          Wed          Thu          Fri          Sat          Sun
------------------------------------------------------------------------------------------------
7am  .            .            .            .            .            .            .
8am  .            .            .            .            .            .            .
9am  [F] geometry .            .            .            .            .            .
10am [F] geometry .            .            .            .            .            .
11am .            .            .            .            .            .            .
12pm .            .            .            .            .            .            .
1pm  .            .            .            .            .            .            .
2pm  .            .            .            .            .            .            .
3pm  .            .            .            .            .            .            .
4pm  .            .            .            .            .            .            .
5pm  .            .            .            .            .            .            .
6pm  .            .            .            .            .            .            .
7pm  .            .            .            .            .            .            .
8pm  .            .            .            .            .            .            .
9pm  .            .            .            .            .            .            .

cost: 0   nodes expanded: 0   runtime: 0.0003s

atesked> gym 3 times, gym preferably mornings
understood:
  flexible task: gym, 3 times, 1 hour each
  preference: gym preferably every day 7am-12pm (penalty 2 otherwise)

     Mon          Tue          Wed          Thu          Fri          Sat          Sun
------------------------------------------------------------------------------------------------
7am  [N] gym      .            [N] gym      .            [N] gym      .            .
8am  .            .            .            .            .            .            .
9am  [F] geometry .            .            .            .            .            .
10am [F] geometry .            .            .            .            .            .
11am .            .            .            .            .            .            .
12pm .            .            .            .            .            .            .
1pm  .            .            .            .            .            .            .
2pm  .            .            .            .            .            .            .
3pm  .            .            .            .            .            .            .
4pm  .            .            .            .            .            .            .
5pm  .            .            .            .            .            .            .
6pm  .            .            .            .            .            .            .
7pm  .            .            .            .            .            .            .
8pm  .            .            .            .            .            .            .
9pm  .            .            .            .            .            .            .

cost: 0   nodes expanded: 3   runtime: 0.0003s

atesked> move geometry class from monday 9am to tuesday 3pm
understood:
  move: geometry class from Mon 9am to Tue 3pm

     Mon          Tue          Wed          Thu          Fri          Sat          Sun
------------------------------------------------------------------------------------------------
7am      gym      .                gym      .                gym      .            .
8am  .            .            .            .            .            .            .
9am  .            .            .            .            .            .            .
10am .            .            .            .            .            .            .
11am .            .            .            .            .            .            .
12pm .            .            .            .            .            .            .
1pm  .            .            .            .            .            .            .
2pm  .            .            .            .            .            .            .
3pm  .            [M] geometry .            .            .            .            .
4pm  .            [M] geometry .            .            .            .            .
5pm  .            .            .            .            .            .            .
6pm  .            .            .            .            .            .            .
7pm  .            .            .            .            .            .            .
8pm  .            .            .            .            .            .            .
9pm  .            .            .            .            .            .            .

cost: 0   nodes expanded: 3   runtime: 0.0003s

atesked> not tuesday 3pm
understood:
  reject: Tue 3pm-4pm

geometry class is fixed. To change it, type: move geometry class from tuesday 3pm to <day> <time>
nothing was changed.

atesked> move gym from friday 7am to friday 5pm
understood:
  move: gym from Fri 7am to Fri 5pm

     Mon          Tue          Wed          Thu          Fri          Sat          Sun
------------------------------------------------------------------------------------------------
7am      gym      .                gym      .            .            .            .
8am  .            .            .            .            .            .            .
9am  .            .            .            .            .            .            .
10am .            .            .            .            .            .            .
11am .            .            .            .            .            .            .
12pm .            .            .            .            .            .            .
1pm  .            .            .            .            .            .            .
2pm  .            .            .            .            .            .            .
3pm  .            [F] geometry .            .            .            .            .
4pm  .            [F] geometry .            .            .            .            .
5pm  .            .            .            .            [M] gym      .            .
6pm  .            .            .            .            .            .            .
7pm  .            .            .            .            .            .            .
8pm  .            .            .            .            .            .            .
9pm  .            .            .            .            .            .            .

cost: 5   nodes expanded: 3   runtime: 0.0003s

atesked> i have geometry class on monday at 9pm for 2 hours
geometry class would end at 11pm; the day ends at 10pm.
```

What happened:

1. The fixed event goes on the grid exactly where you said (`[F]`).
2. `gym 3 times` and `gym preferably mornings` give three gym sessions on three
   different days, all at 7am (the morning preference), with a day between them.
   Cost 0. The class is not moved.
3. Moving the fixed event changes it directly. It is marked `[M]`, the gym sessions
   do not move because nothing was in the way, and the cost is still 0.
4. `not tuesday 3pm` would cover the class, which is fixed now, so it is refused and
   the message shows how to move it.
5. Moving one gym session from Friday 7am to 5pm moves only that session (`[M]`). The
   cost is 5: 3 for moving a session and 2 because 5pm breaks the "mornings" preference.
6. An event that would end after 10pm is refused with a plain message. Nothing changes.

### Other messages

A move that cannot happen says why, and when a sentence cannot be parsed the error
names the word where it stopped and suggests a sentence that works:

```
atesked> move gym from tuesday 7am to friday 5pm
understood:
  move: gym from Tue 7am to Fri 5pm

There's no gym on Tuesday at 7am.
nothing was changed.

atesked> move gym to tuesday 12pm
understood:
  move: one gym session to Tue 12pm-1pm

gym has 3 sessions, so say which one to move: move gym from monday 7am to <day> <time>
nothing was changed.

atesked> gym move tuesday 12pm
sorry, I could not understand that.
  could not parse at 'tuesday' (position 9): expected 'to'
  Did you mean: "move geometry class from monday 9am to tuesday 3pm"?
type 'help' to see everything I understand.
```

## GUI

Open it from the project root, the same folder as `main.py`:

```
python gui.py
```

A window built with tkinter, which is part of Python, so there is nothing to
install. (On some Linux systems tkinter is a separate package, for example
`python3-tk`.) It is only another front end: it calls the same `planner.plan()` as
`main.py`, so the parser, the search and the results are the same. Type the six
inputs from the example session to see the same plans, with the same costs and
node counts. Nothing needs the terminal: all the instructions are inside the window.
It is about 1200 x 500 pixels.

![AteSked window](docs/gui.png)
<!-- screenshot placeholder: run python gui.py, type the example session, save a
     screenshot as docs/gui.png -->

```
 [ text box ........................................ ] [Send] [Reset] [Help]
 Try this: gym 3 times
 fill in a sentence: [+ Fixed event] [+ Flexible task] [Move]
 +- How to talk to AteSked -+  Mon Tue Wed Thu Fri Sat Sun  +- Understood -+
 | Add a fixed event        |  7am  .. the week grid ..     | fixed event:  |
 |    i have geometry ...   |  ...                          | geometry ...  |
 | ...                      |  legend: fixed new moved ...  |               |
 +--------------------------+                               +---------------+
 cost: 0   nodes expanded: 3   runtime: 0.0007s
```

- **Top:** a text box with Send (Enter also sends), Reset and Help. Reset forgets
  every rule. Help opens a second window with every pattern and two examples of
  each, the fixed vs flexible explanation, the 7am to 10pm limit and a short list of
  what AteSked cannot understand.
- **"Try this" hint:** one line under the text box. It starts with an example
  sentence and shows a different pattern after each request that works. After a
  sentence that cannot be parsed it shows the "Did you mean" example instead.
- **Template buttons:** `+ Fixed event`, `+ Flexible task` and `Move`. Each only puts
  a sentence with blanks into the text box and selects the first blank, for example
  `i have ___ class on ___ at ___ for ___ hours`. Type over the blank, press Tab to
  jump to the next one, then press Send. A button never sends anything by itself, and
  a sentence that still has blanks is not sent (the status line says to fill them in).
  A template replaces what is in the box.
- **Left, "How to talk to AteSked":** always visible. The pattern table with one
  example per row, then the short notes: join requests with commas or "and", the
  7am to 10pm day, and fixed events vs flexible tasks.
- **Middle:** the week, Mon to Sun by 7am to 9pm, with a color legend underneath.
  Grey with a lock is a fixed event, green is new, orange is moved (a moved fixed
  event too), light red with an `x` is blocked, white is empty. A task that did not
  move this round is pale blue so it stands out from an empty slot (the text grid
  leaves these unmarked).
- **Right:** "Understood" lists the labelled rules found in your last request.
- **Bottom:** cost, nodes expanded and runtime. If the request could not be applied,
  the reason is shown here in red: a parse error with its "Did you mean" hint, a
  fixed event in the way, an impossible week, a move that cannot happen, or the
  search limit. Nothing changes when that happens, and the text stays in the box so
  you can fix it.
- While a long search runs the window waits for it (a few seconds at most, because
  of the node limit) and the status line says "planning...".

## The grammar

Copied from `parser/parser.py`.

```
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
```

`NAME+` is one or more words that are not grammar words, so `geometry class` is one
name, and `class` is optional (`i have org meeting on friday at 3pm` works). A comma
directly before `for` belongs to the same clause. The parser has no guessing: if the
tokens do not fit, it raises an error that names the word where it stopped.

- DAY: `mon`..`sun`, the full names, `weekdays`, `weekend`. A move names one single day.
- TIME: `9pm`, `9 pm`, `9:30pm` (minutes round to the nearest hour, 30 rounds up), `noon`.
- NUMBER: `1` to `10`, or `one` to `ten`.
- PART: `morning` (7am-12pm), `afternoon` (12pm-5pm), `evening` (5pm-10pm), plural forms too.
- Defaults: 1 hour long, 1 time, preference penalty 2.
- A sentence that fits the grammar but does not fit the day (an event that would end
  after 10pm, a target before 7am) gets a plain-words message, not "could not parse".

### What it does not understand

All of these were tried against the current parser:

- **Unknown words get glued onto the task name instead of being rejected.** `gym twice`,
  `gym every day` and `remove gym` are all read as new tasks with those whole phrases as
  names. Use `gym 2 times`. There is no way to delete one item (use `reset`).
- **Reserved words cannot appear in names**, because they are grammar words: `no`,
  `nothing`, `free`, `not`, `preferably`, `before`, `after`, `times`, `hour`, `hours`,
  `for`, `on`, `at`, `i`, `have`, `and`, `move`, `to`, `from`. So `go to the gym` and
  `study from home` are errors. A hyphen is fine (`no-bake dessert`).
- **Fixed word order.** `nothing monday after 9pm` works; `nothing after 9pm on monday`
  does not. A move has no "at": `move gym from monday 9am to tuesday at 3pm` fails.
- **Numbers above 10:** `gym 11 times` and `study for 11 hours` are errors. No
  fractions (`half an hour`).
- **Lists of days:** `nothing monday and tuesday` fails because "and" starts a new
  clause. Use `nothing monday, nothing tuesday`, or `weekdays` / `weekend`.
- **Time ranges** (`from 9am to 5pm`, `between 9 and 5`, `i have lab on monday from 9am
  to 11am`) and parts of the day other than morning, afternoon and evening (`night`,
  `lunch`). Give a fixed event a start time and a length instead.
- **A bare time as a preference** (`gym preferably 3pm`). Use a day and time
  (`gym preferably tuesday 3pm`), a part of the day, or `before`/`after` a time.
- **Several things after one preference:** `gym preferably mornings for 2 hours` fails;
  say the duration in the task (`gym for 2 hours, gym preferably mornings`).
- **Several times for one event:** `i have class on monday at 9am and 3pm` fails.
- **Custom penalties.** Every preference costs 2 when broken.
- **Moving to several days or a part of the day with the full form.** `move gym from
  monday 9am to weekdays 3pm` and `... to tuesday morning` fail. Only the short form
  (`move study to tuesday morning`) takes a part of the day.

## Folder overview

```
main.py              the terminal loop (python main.py): reads lines, calls plan(), prints
gui.py               the tkinter window (python gui.py): only draws, plans through planner.plan()
planner.py           plan(session, line): the planning step both front ends share. It applies
                     the rules, protects fixed events, handles moves, runs A*
help_text.py         the pattern table, notes and help text (shared by terminal, errors, window),
                     plus the window's templates, example lists and full help
model.py             slots, time helpers, and the rule types
                     (FixedEvent, Block, Reject, Task, Preference, Pin, Move, Copy)
display.py           prints the week grid, the stats line, and describes rules in words
demo.py              short demo that plans a hard-coded week
evaluate.py          runs all experiments and writes the tables in results/
plan.md              the build plan this project followed
parser/
  lexer.py           text -> tokens (DAY, TIME, NUMBER, PART, KEYWORD, NAME)
  parser.py          tokens -> rules (recursive descent), error messages
  keyword_baseline.py  simple regex/keyword parser, only used to compare against
search/
  problem.py         domains, successors, costs, impossibility checks, pins
  heuristic.py       the A* heuristic (and the zero heuristic used for UCS)
  astar.py           A*, and uniform-cost search when the heuristic is zero
  dfs.py             depth-first search (first schedule found)
tests/
  test_*.py          unit tests for every module (test_planner.py covers fixed events
                     and moves, test_gui.py drives the real window, test_help_text.py
                     checks every help example parses)
  parser_cases.py    64 sentences with expected rules (21 must be rejected)
  search_cases.py    19 hand-made weeks (light, packed, clash, repeated, re-plan,
                     move, impossible)
results/             the tables written by evaluate.py
```

How the search works, briefly: the week is 105 one-hour slots (Monday to Sunday,
7am to 10pm). Fixed events simply occupy their slots. Each flexible task is split into
copies (gym #1, #2, #3) that are placed one at a time. A state is the copies placed so
far plus a bitmask of the taken slots. A step costs the preference penalty, plus 1 if a
repeated task lands on the day after its previous copy, plus 3 if re-planning moves a
copy. Copies of one task must be on different days. A* uses a heuristic that adds up
the cheapest unavoidable cost of each copy still to place. A moved session is a
"pin": the search must put that exact copy at the chosen time.

## Results

Produced by `python evaluate.py` (seed 170) and saved in `results/`. Runtimes change
from run to run (they depend on how busy the machine is); node counts and costs do not.

### Table 1: parser vs keyword baseline

| parser | sentences fully correct | rules extracted correctly | reject sentences correctly rejected |
|---|---|---|---|
| my parser | 43/43 (100%) | 51/51 (100%) | 21/21 (100%) |
| keyword baseline | 27/43 (63%) | 35/51 (69%) | 6/21 (29%) |

64 test sentences: 43 to parse and 21 that must be rejected. The baseline never raises
an error, so it counts as rejecting a sentence only when it returns no rules. It
misses all ten move sentences (it has no move rule), the comma-before-`for` sentences
and `not tuesday 3pm` (it splits on every comma, and it ignores a time after a day),
three valid sentences whose task names contain a grammar word (`no-bake dessert`,
`free-weights`, `not-for-profit meeting`), and 15 of the 21 reject sentences. Some of
these sentences were written to expose keyword matching, so the baseline's score
reflects that choice. The full list is in `results/table1_parser.md`.

### Table 2: search on the hand-made weeks

| week | kind | status | A* (cost / nodes / time) | UCS (cost / nodes / time) | DFS (cost / nodes / time) | A* = UCS? |
|---|---|---|---|---|---|---|
| light: gym x2 + study | light | ok | 0 / 3 / 0.98 ms | 0 / 3 / 0.48 ms | 2 / 3 / 0.21 ms | yes |
| light: with class and lab | light | ok | 0 / 4 / 0.53 ms | 0 / 4 / 0.32 ms | 3 / 4 / 0.14 ms | yes |
| light: two-hour study blocks | light | ok | 0 / 3 / 0.36 ms | 0 / 3 / 0.24 ms | 7 / 3 / 0.10 ms | yes |
| packed: 6 copies, 6 hours | packed | ok | 6 / 103 / 0.39 ms | 6 / 160 / 0.38 ms | 6 / 6 / 0.02 ms | yes |
| packed: 6 copies, 9 hours + lab | packed | ok | 4 / 6 / 0.07 ms | 4 / 33 / 0.10 ms | 6 / 6 / 0.02 ms | yes |
| packed: long tasks near 10pm | packed | ok | 3 / 11 / 0.09 ms | 3 / 25 / 0.07 ms | 9 / 3 / 0.01 ms | yes |
| clash: one open morning | clash | ok | 2 / 4 / 0.04 ms | 2 / 4 / 0.02 ms | 3 / 3 / 0.01 ms | yes |
| clash: three tasks, two slots | clash | ok | 1 / 6 / 0.06 ms | 1 / 6 / 0.04 ms | 1 / 3 / 0.01 ms | yes |
| repeated: gym x3 trade-off | repeated | ok | 2 / 6 / 0.05 ms | 2 / 7 / 0.03 ms | 2 / 3 / 0.01 ms | yes |
| repeated: gym x5 of 7 days | repeated | ok | 2 / 5 / 0.07 ms | 2 / 72 / 0.19 ms | 4 / 5 / 0.02 ms | yes |
| repeated: gym x3 + study x2 | repeated | ok | 0 / 5 / 0.10 ms | 0 / 5 / 0.05 ms | 3 / 5 / 0.03 ms | yes |
| re-plan: 'not monday morning' | replan | ok | 4 / 22 / 1.86 ms | 4 / 32 / 1.52 ms | 12 / 3 / 0.10 ms | yes |
| re-plan: 'not wednesday morning' | replan | ok | 4 / 5 / 0.09 ms | 4 / 11 / 0.07 ms | 14 / 5 / 0.03 ms | yes |
| move: fixed lab onto a gym session | move | ok | 7 / 4 / 0.05 ms | 7 / 15 / 0.16 ms | 7 / 4 / 0.03 ms | yes |
| move: one gym session, same order | move | ok | 8 / 4 / 0.07 ms | 8 / 9 / 0.04 ms | 12 / 4 / 0.02 ms | yes |
| move: first gym session past another | move | ok | 9 / 4 / 0.05 ms | 9 / 11 / 0.03 ms | 15 / 4 / 0.01 ms | yes |
| impossible: gym 8 times | impossible | impossible | - / 0 / 0.13 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |
| impossible: one hour, two tasks | impossible | impossible | - / 2 / 0.03 ms | - / 2 / 0.00 ms | - / 2 / 0.00 ms | yes |
| impossible: no 3-hour window | impossible | impossible | - / 0 / 0.01 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |

The three `move` weeks are built the way the planner builds them: plan the week, then
plan it again after one fixed event or one gym session is moved, with the first plan
as the old schedule.

### Table 3: scaling with the number of tasks

| tasks | A* status | A* nodes (avg) | A* ms (avg) | UCS status | UCS nodes (avg) | UCS ms (avg) |
|---|---|---|---|---|---|---|
| 2 | ok | 2 | 0.35 | ok | 2 | 0.18 |
| 3 | ok | 3 | 0.39 | ok | 3 | 0.27 |
| 4 | ok | 5 | 0.68 | ok | 5 | 0.42 |
| 5 | ok | 7 | 0.95 | ok | 7 | 0.63 |
| 6 | ok | 10 | 1.26 | ok | 10 | 0.88 |
| 7 | ok | 7220 | 2043.62 | ok | 7220 | 1437.50 |
| 8 | limit hit in 2/3 runs | 33843 | 13672.09 | limit hit in 2/3 runs | 33843 | 9208.98 |

Each row averages 3 random weeks (seed 170) of one-session tasks with one random
preference each; the tasks compete for the same few slots. The node limit for this
table is 50,000 (the planner itself uses 200,000). A run that reaches the limit is
reported as a limit hit, and its nodes and time are those spent before stopping.

### Summary

- A* = UCS on 19 of 19 weeks (every week).
- node savings of A* over UCS on the hand-made weeks: 34.9% fewer nodes on average (over the 16 weeks where UCS expanded any nodes; A* was strictly better on 10 of them).
- node savings of A* over UCS on the scaling weeks: 0.0% on average over 19 runs.
- DFS cost vs optimal: 3.4 higher on average (it matched the optimal cost on 4 of 16 solvable weeks).
- largest task count A* finished under the 50,000-node limit in all 3 runs: 7. the limit was hit at 8 tasks.

## Known limitations

- **One-hour slots only.** The week is 7am to 10pm in whole hours, so minutes are
  rounded and nothing can start before 7am or end after 10pm. An item cannot cross
  midnight or span two days.
- **The search does not scale past about 7 competing tasks.** In Table 3, 7 tasks that
  all want the same few slots took thousands of nodes (7,220 on average), and at 8
  tasks two of three runs hit the 50,000-node limit without finishing. A request with
  no real competition for time is solved almost instantly, so ordinary requests are
  fast. When the planner's own limit (200,000 nodes) is reached, the request is not
  applied and AteSked says so.
- **A\* gives little help when tasks compete.** The heuristic adds up each task's
  cheapest cost taken alone, so it cannot see that several tasks want the same slot.
  On the scaling weeks A* expands exactly the same nodes as UCS (0% savings) and is
  slower because it computes the heuristic. It does help when a cost is forced by
  itself, such as the back-to-back-days cost of `gym 7 times`, or in the move weeks.
- **Seven sessions of one task is the most.** A task cannot be repeated more times than
  there are days with a free slot (`gym 8 times` is reported impossible straight away),
  and its sessions are always on different days.
- **Moves stick, and there is no undo.** A moved session stays pinned until `reset`,
  and a later request that clashes with it is refused rather than moving it. Rules
  only accumulate: there is no command to remove one block, preference or event
  (use `reset`). Re-typing a fixed event with a different time adds a second event,
  it does not change the first; use `move` for that.
- **Tasks have one length.** All sessions of a task are the same length, and a move
  cannot change that.
- **The sentence patterns are fixed.** See "What it does not understand" above. Two
  gaps are worth knowing about: extra words after a task name become part of the
  name, and a name cannot contain a grammar word such as `to`, `from` or `move`.
- **Single user, plain interface.** There is no saving between runs and no calendar
  import. The terminal output is plain text and the window uses only default
  tkinter widgets. Its template buttons only fill the text box, so every request is
  still typed and sent by you. There is no dragging of items on the grid.
