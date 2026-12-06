"""text display for atesked: prints the week as a grid, then the search stats.

what the grid looks like:
rows are the hours 7 am - 9 pm (the 15 slots of a day) and columns are mon-sun.
every cell is one hour and holds a short mark plus a name:
- [F] class: fixed event (the search never moves it).
- [M] class: fixed event that a move request just moved.
- [N] gym: task copy that is new (not in the previous schedule).
- [M] gym: task copy that moved compared with the previous schedule.
- gym: task copy sitting at the exact same slot as before.
- x: blocked, nothing can be scheduled here.
- .: free.

a schedule gets passed in as a dict {copy: start_slot}. the search keeps its placements as a tuple lined up with the list of copies, so the caller builds this using dict(zip(copies, placements)).
"""

from model import (DAY_NAMES, FIRST_HOUR, HOURS_PER_DAY, NUM_DAYS, Block,
                   FixedEvent, Move, Pin, Preference, Reject, Task, from_slot,
                   hour_label, to_slot)

CELL_WIDTH = 13       # characters per day column: "[N] " mark, up to 8 name letters, 1 gap.
NAME_WIDTH = CELL_WIDTH - 5
LABEL_WIDTH = 5       # characters for the hour label column ("12pm ").
BLOCKED_MARK = "x"    # the mark for a blocked slot (since it got no name).


# builds the text that goes inside one grid cell, padded to CELL_WIDTH.
# the mark (like "[N]") gets followed by a space and the name cut down to fit.
# an empty mark gives an unmarked cell, which keeps all the names lined up nicely in a column.
def make_cell(mark, name):
    return f"{mark:<3} {name[:NAME_WIDTH]}".ljust(CELL_WIDTH)


# figures out the mark of every placed copy by comparing with the old schedule.
# copies of one task are interchangeable (kept in day order), so we compare by slot instead of copy number: a session is unchanged if its task already had a session at that slot. for the rest of a task's sessions:
# - no old schedule at all, or the task had zero sessions before -> [N] (new).
# - as many as old slots that are no longer used -> [M] (moved).
# - anything left over -> [N] (an added session).
# so moving one of three gym sessions marks only one, no matter how the copy numbers shift around. returns {copy: mark} with "" for unchanged.
def placement_marks(placements, old_placements):
    old_slots = {}
    for copy, start in (old_placements or {}).items():
        old_slots.setdefault(copy.task_name, set()).add(start)
    marks, changed = {}, {}
    for copy, start in placements.items():
        before = old_slots.get(copy.task_name)
        if before is None:
            marks[copy] = "[N]"
        elif start in before:
            marks[copy] = ""
        else:
            changed.setdefault(copy.task_name, []).append(copy)
    for name, copies in changed.items():
        now = {start for copy, start in placements.items() if copy.task_name == name}
        gone = len(old_slots[name] - now)           # old slots nothing sits on anymore.
        for i, copy in enumerate(copies):
            marks[copy] = "[M]" if i < gone else "[N]"
    return marks


# fills a dict {slot: (mark, name)} for every occupied or blocked slot.
# the mark is "[F]", "[N]", "[M]", "" (unchanged), or "x" (blocked, no name).
# layers get written from lowest to highest priority so a later layer overwrites an earlier one if they overlap:
# 1. blocked slots ("x").
# 2. placed task copies (a task of duration d fills slots start .. start+d-1).
# 3. fixed events, which beat everything else because the search never moves them; uses "[M]" instead of "[F]" for the ones the latest request moved.
# both the text grid and the gui read this, so they always stay in sync.
def build_marks(fixed_events, blocks, placements, old_placements, moved_events=()):
    marks = {}
    for block in blocks:
        for slot in block.slots:
            marks[slot] = (BLOCKED_MARK, "")
    copy_marks = placement_marks(placements, old_placements)
    for copy, start in placements.items():
        for slot in range(start, start + copy.duration):
            marks[slot] = (copy_marks[copy], copy.task_name)
    for event in fixed_events:
        mark = "[M]" if event in moved_events else "[F]"
        for slot in event.slots:
            marks[slot] = (mark, event.name)
    return marks


# same layers as text: {slot: cell_text}, each padded to CELL_WIDTH.
def build_cells(fixed_events, blocks, placements, old_placements, moved_events=()):
    cells = {}
    marks = build_marks(fixed_events, blocks, placements, old_placements, moved_events)
    for slot, (mark, name) in marks.items():
        cells[slot] = (BLOCKED_MARK.ljust(CELL_WIDTH) if mark == BLOCKED_MARK
                       else make_cell(mark, name))
    return cells


# renders the whole week as one big multi-line string:
# builds the slot -> cell lookup, prints a header row of day names, then for each hour 7..21 prints one row that looks up the cell for each of the 7 days (an empty slot shows "."). separators get drawn with "-".
def render_grid(fixed_events, blocks, placements, old_placements=None, moved_events=()):
    cells = build_cells(fixed_events, blocks, placements, old_placements, moved_events)
    blank = ".".ljust(CELL_WIDTH)
    header = " " * LABEL_WIDTH + "".join(f"{d:<{CELL_WIDTH}}" for d in DAY_NAMES)
    lines = [header.rstrip(), "-" * len(header)]
    for hour in range(FIRST_HOUR, FIRST_HOUR + HOURS_PER_DAY):
        row = f"{hour_label(hour):<{LABEL_WIDTH}}"
        for day in range(NUM_DAYS):
            row += cells.get(to_slot(day, hour), blank)
        lines.append(row.rstrip())
    return "\n".join(lines)


# renders the stats line(s) for a search result.
# the result object comes from the search code and should have status, cost, nodes_expanded, and runtime_seconds. only an "ok" result has a real cost, so the other two statuses print a quick explanation instead.
def render_stats(result):
    if result.status == "impossible":
        return "no schedule exists: the rules leave no room for every task."
    if result.status == "limit":
        return (f"search limit reached after {result.nodes_expanded} nodes "
                "without finishing; try fewer or simpler requests.")
    return (f"cost: {result.cost}   "
            f"nodes expanded: {result.nodes_expanded}   "
            f"runtime: {result.runtime_seconds:.4f}s")


# prints the grid (when a schedule exists) followed by the stats.
# an impossible or limit result got no schedule, so only the stats message shows up.
def print_schedule(result, fixed_events, blocks, placements=None, old_placements=None):
    if result.status == "ok":
        print(render_grid(fixed_events, blocks, placements, old_placements))
        print()
    print(render_stats(result))


# describing the rules:
# these turn parsed rules into short sentences, so the command-line loop can show the user what it understood.

# joins consecutive hours into runs of (start_hour, end_hour_exclusive), like [9, 10, 11, 14] -> [(9, 12), (14, 15)].
def hour_runs(hours):
    runs = []
    for hour in sorted(hours):
        if runs and runs[-1][1] == hour:
            runs[-1] = (runs[-1][0], hour + 1)
        else:
            runs.append((hour, hour + 1))
    return runs


# turns a list of day numbers into text. all seven days becomes "every day"; three or more days in a row get shortened to a range ("Mon-Fri"); the rest just get listed out.
def format_days(days):
    days = sorted(days)
    if len(days) == NUM_DAYS:
        return "every day"
    pieces, i = [], 0
    while i < len(days):
        j = i
        while j + 1 < len(days) and days[j + 1] == days[j] + 1:
            j += 1
        if j - i >= 2:
            pieces.append(f"{DAY_NAMES[days[i]]}-{DAY_NAMES[days[j]]}")
        else:
            pieces.extend(DAY_NAMES[d] for d in days[i:j + 1])
        i = j + 1
    return ", ".join(pieces)


# a set of slots as text, e.g. "Mon-Fri 9pm-10pm" or "Tue 7am-12pm".
# steps: collect the hours used on each day, turn them into runs, then group
# days that have identical runs so "every day 9pm-10pm" is one phrase and not
# seven.
def describe_slots(slots):
    hours_by_day = {}
    for slot in slots:
        day, hour = from_slot(slot)
        hours_by_day.setdefault(day, []).append(hour)
    groups = {}
    for day, hours in hours_by_day.items():
        groups.setdefault(tuple(hour_runs(hours)), []).append(day)
    parts = []
    for runs, days in groups.items():
        if runs == ((FIRST_HOUR, FIRST_HOUR + HOURS_PER_DAY),):
            when = "all day"
        else:
            when = ", ".join(f"{hour_label(a)}-{hour_label(b)}" for a, b in runs)
        parts.append(f"{format_days(days)} {when}")
    return "; ".join(parts) if parts else "no hours at all"


# a day and hour as "Mon 9am", for the move sentences.
def day_time_text(day, hour):
    return f"{DAY_NAMES[day]} {hour_label(hour)}"


# one rule as a short labelled sentence for the "understood" list. every rule
# starts with its label: fixed event, flexible task, block, preference, reject
# or move. Reject is checked before Block because it is a kind of Block.
def describe_rule(rule):
    if isinstance(rule, Task):
        times = "once" if rule.count == 1 else f"{rule.count} times"
        hours = "1 hour" if rule.duration == 1 else f"{rule.duration} hours"
        return f"flexible task: {rule.name}, {times}, {hours} each"
    if isinstance(rule, Reject):
        return f"reject: {describe_slots(rule.slots)}"
    if isinstance(rule, Block):
        return f"block: {describe_slots(rule.slots)}"
    if isinstance(rule, Preference):
        return (f"preference: {rule.task_name} preferably {describe_slots(rule.good_slots)}"
                f" (penalty {rule.penalty} otherwise)")
    if isinstance(rule, Move):
        length = "" if rule.duration is None else f", for {rule.duration} hours"
        return (f"move: {rule.name} from {day_time_text(rule.from_day, rule.from_hour)} "
                f"to {day_time_text(rule.to_day, rule.to_hour)}{length}")
    if isinstance(rule, Pin):
        return f"move: one {rule.task_name} session to {describe_slots(rule.slots)}"
    if isinstance(rule, FixedEvent):
        return f"fixed event: {rule.name}, {describe_slots(rule.slots)}"
    return str(rule)
