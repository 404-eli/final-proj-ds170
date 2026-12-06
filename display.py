"""text display for atesked: prints the week as a grid, then the search stats.

what the grid looks like
------------------------
rows are the hours 7 am - 9 pm (the 15 slots of a day) and columns are mon-sun.
every cell is one hour and holds a short mark plus a name:

    [F] class    fixed event (the search never moves it)
    [M] class    fixed event that a move request has just moved
    [N] gym      task copy that is new (not in the previous schedule)
    [M] gym      task copy that moved compared with the previous schedule
        gym      task copy at the same slot as in the previous schedule
    x            blocked, nothing may be scheduled here
    .            free

a schedule is passed in as a dict {copy: start_slot}. the search keeps its
placements as a tuple lined up with the list of copies, so the caller builds
this with dict(zip(copies, placements)).
"""

from model import (DAY_NAMES, FIRST_HOUR, HOURS_PER_DAY, NUM_DAYS, Block,
                   FixedEvent, Move, Pin, Preference, Reject, Task, from_slot,
                   hour_label, to_slot)

CELL_WIDTH = 13       # characters per day column: "[N] " mark, up to 8 name letters, 1 gap
NAME_WIDTH = CELL_WIDTH - 5
LABEL_WIDTH = 5       # characters for the hour label column ("12pm ")
BLOCKED_MARK = "x"    # the mark of a blocked slot (it has no name)


# build the text that goes inside one grid cell, padded to CELL_WIDTH.
# the mark (e.g. "[N]") is followed by a space and the name cut down to fit.
# an empty mark gives an unmarked cell, which keeps names lined up in a column.
def make_cell(mark, name):
    return f"{mark:<3} {name[:NAME_WIDTH]}".ljust(CELL_WIDTH)


# work out the mark of every placed copy by comparing with the old schedule.
# copies of one task are interchangeable (they are kept in day order), so the
# comparison is by slot and not by copy number: a session is unchanged if its
# task already had a session at that slot. for the rest of a task's sessions:
#   no old schedule at all, or the task had no sessions before -> [N] (new)
#   as many as old slots that are no longer used               -> [M] (moved)
#   any left over                                              -> [N] (an added session)
# so moving one of three gym sessions marks exactly one, however the copy
# numbers shift. returns {copy: mark} with "" for unchanged.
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
        gone = len(old_slots[name] - now)           # old slots nothing sits on any more
        for i, copy in enumerate(copies):
            marks[copy] = "[M]" if i < gone else "[N]"
    return marks


# fill a dict {slot: (mark, name)} for every occupied or blocked slot.
# the mark is "[F]", "[N]", "[M]", "" (unchanged) or "x" (blocked, no name).
# the layers are written from lowest to highest priority so a later layer
# overwrites an earlier one on overlap:
#   1. blocked slots ("x")
#   2. placed task copies (a task of duration d fills slots start .. start+d-1)
#   3. fixed events, which win over everything because the search never moves
#      them; "[M]" instead of "[F]" for the ones the latest request moved
# the text grid and the gui both read this, so they always agree.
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


# the same layers as text: {slot: cell_text}, each padded to CELL_WIDTH.
def build_cells(fixed_events, blocks, placements, old_placements, moved_events=()):
    cells = {}
    marks = build_marks(fixed_events, blocks, placements, old_placements, moved_events)
    for slot, (mark, name) in marks.items():
        cells[slot] = (BLOCKED_MARK.ljust(CELL_WIDTH) if mark == BLOCKED_MARK
                       else make_cell(mark, name))
    return cells


# render the whole week as one multi-line string.
# steps: build the slot -> cell lookup, print a header row of day names, then
# for each hour 7..21 print one row that looks up the cell for each of the
# 7 days (an unoccupied slot shows "."). separators are drawn with "-".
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


# render the stats line(s) for a search result.
# the result object comes from the search code and is expected to have
# status, cost, nodes_expanded and runtime_seconds. only an "ok" result has a
# meaningful cost, so the other two statuses print a short explanation instead.
def render_stats(result):
    if result.status == "impossible":
        return "no schedule exists: the rules leave no room for every task."
    if result.status == "limit":
        return (f"search limit reached after {result.nodes_expanded} nodes "
                "without finishing; try fewer or simpler requests.")
    return (f"cost: {result.cost}   "
            f"nodes expanded: {result.nodes_expanded}   "
            f"runtime: {result.runtime_seconds:.4f}s")


# print the grid (when there is a schedule) followed by the stats.
# an impossible or limit result has no schedule, so only the stats message shows.
def print_schedule(result, fixed_events, blocks, placements=None, old_placements=None):
    if result.status == "ok":
        print(render_grid(fixed_events, blocks, placements, old_placements))
        print()
    print(render_stats(result))


# ------------------------------------------------------- describing the rules
# these turn parsed rules into short sentences, so the command-line loop can
# show the user what it understood.

# join consecutive hours into runs of (start_hour, end_hour_exclusive).
# [9, 10, 11, 14] -> [(9, 12), (14, 15)]
def hour_runs(hours):
    runs = []
    for hour in sorted(hours):
        if runs and runs[-1][1] == hour:
            runs[-1] = (runs[-1][0], hour + 1)
        else:
            runs.append((hour, hour + 1))
    return runs


# a list of day numbers as text. all seven days is "every day"; three or more
# days in a row are shortened to a range ("Mon-Fri"); the rest are listed.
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
