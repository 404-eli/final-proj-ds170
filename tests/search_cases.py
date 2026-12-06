"""hand-made weeks for evaluating the search (used by evaluate.py and the tests).

CASES is a list of SearchCase(name, kind, make, expect):
    kind     light, packed, clash, repeated, replan, move or impossible
    make     a function returning the keyword arguments for build_problem()
    expect   "ok" if a schedule exists, "impossible" if none can

the weeks are kept small enough that uniform-cost search (which has no
heuristic to help it) can also finish under the node limit, so a* and ucs can
be compared on every one of them. most weeks block most of the grid to do that;
the "light" ones are wide open on purpose.
"""

from dataclasses import dataclass
from typing import Callable

from model import (Block, FixedEvent, Pin, Preference, Task, all_slots,
                   hour_range, to_slot)
from search.astar import astar
from search.heuristic import make_heuristic
from search.problem import build_problem


@dataclass
class SearchCase:
    name: str
    kind: str
    make: Callable
    expect: str = "ok"


# ----------------------------------------------------------------- helpers

# a Block covering every slot except the listed (day, hour) pairs.
def only_open(pairs):
    return Block(all_slots() - frozenset(to_slot(d, h) for d, h in pairs))


# slots for hours [start, end) on every day of the week.
def every_day(start, end):
    return frozenset().union(*(hour_range(d, start, end) for d in range(7)))


# "nothing after 9pm" on every day.
def nothing_after_9pm():
    return Block(every_day(21, 22))


# the plan made for `week` by a*, used as the "old" schedule when re-planning.
def plan_of(week):
    problem = build_problem(**week)
    return astar(problem, make_heuristic(problem)).schedule


# a re-plan: take a week, solve it, then add a "not ..." block and solve again
# with the first plan as the old schedule (so moving something costs extra).
def after_rejection(base, rejected_slots):
    def make():
        week = base()
        replanned = dict(week)
        replanned["blocks"] = list(week.get("blocks", ())) + [Block(rejected_slots)]
        replanned["old_schedule"] = plan_of(week)
        return replanned
    return make


# a move of a fixed event, as the planner sets it up: solve the week with the
# event where it was, then solve again with the event at its new slots and the
# first plan as the old schedule. any task in the way has to move.
def after_fixed_move(base, event_name, new_slots):
    def make():
        week = base()
        replanned = dict(week)
        replanned["fixed_events"] = [
            FixedEvent(e.name, new_slots) if e.name == event_name else e
            for e in week["fixed_events"]]
        replanned["old_schedule"] = plan_of(week)
        return replanned
    return make


# a move of one session of a task ("move gym from <slot> to <slot>"). copies of
# a task are kept in day order, so the moved session may get a new copy number.
# like the planner, this pins the copy the session has after the move, and
# builds the old schedule in the new copy order, each copy holding the slot its
# session came from (so only the moved session counts as moved).
def after_session_move(base, task_name, source, target):
    def make():
        week = base()
        old = plan_of(week)
        assert source in old.values(), "the moved session is not in the first plan"
        copies = sorted((c for c in old if c.task_name == task_name),
                        key=lambda c: c.number)
        pairs = sorted([(old[c], old[c]) for c in copies if old[c] != source]
                       + [(target, source)])
        rank = [now for now, _ in pairs].index(target) + 1
        replanned = dict(week)
        replanned["old_schedule"] = {**old, **{c: before for c, (_, before)
                                                in zip(copies, pairs)}}
        replanned["pins"] = [Pin(task_name, rank, [target])]
        return replanned
    return make


# ------------------------------------------------------------------- light
# wide-open weeks with a nightly cutoff: easy, many equally good schedules.

def light_basic():
    return dict(
        tasks=[Task("Gym", 1, 2), Task("Study", 1, 1)],
        blocks=[nothing_after_9pm()],
        preferences=[Preference("Gym", every_day(7, 12), 2),
                     Preference("Study", every_day(12, 17), 1)],
    )


def light_fixed_events():
    return dict(
        tasks=[Task("Gym", 1, 3), Task("Read", 1, 1)],
        fixed_events=[FixedEvent("Class", [to_slot(0, 9), to_slot(0, 10)]),
                      FixedEvent("Lab", [to_slot(2, 13), to_slot(2, 14)])],
        blocks=[nothing_after_9pm()],
        preferences=[Preference("Gym", every_day(7, 12), 2),
                     Preference("Read", every_day(17, 21), 1)],
    )


def light_long_tasks():
    return dict(
        tasks=[Task("Gym", 1, 1), Task("Study", 2, 2)],
        blocks=[nothing_after_9pm()],
        preferences=[Preference("Study", every_day(12, 17), 3),
                     Preference("Gym", every_day(7, 12), 2)],
    )


# ------------------------------------------------------------------ packed
# more copies than comfortable room: every open hour matters.

# six copies, exactly six open hours (mon and tue 9-12).
def packed_six_in_six():
    morning = {to_slot(0, h) for h in (9, 10, 11)}
    return dict(
        tasks=[Task("Gym", 1, 2), Task("Study", 1, 2), Task("Read", 1, 2)],
        blocks=[only_open([(d, h) for d in (0, 1) for h in (9, 10, 11)])],
        preferences=[Preference("Gym", morning, 2), Preference("Study", morning, 1)],
    )


# six copies in nine open hours (mon-wed 9-12), one lab hour already taken.
def packed_with_fixed_event():
    open_pairs = [(d, h) for d in range(3) for h in (9, 10, 11)]
    return dict(
        tasks=[Task("Gym", 1, 3), Task("Study", 1, 3)],
        fixed_events=[FixedEvent("Lab", [to_slot(1, 10)])],
        blocks=[only_open(open_pairs)],
        preferences=[Preference("Gym", {to_slot(d, 9) for d in range(3)}, 2),
                     Preference("Study", {to_slot(d, 11) for d in range(3)}, 1)],
    )


# two-hour tasks in short windows next to the 10 pm edge.
def packed_long_tasks():
    open_pairs = [(0, 8), (0, 9), (0, 10), (0, 11), (1, 20), (1, 21), (2, 9),
                  (2, 10), (2, 11), (2, 12)]
    return dict(
        tasks=[Task("Study", 2, 2), Task("Read", 1, 1)],
        fixed_events=[FixedEvent("Lab", [to_slot(0, 9)])],
        blocks=[only_open(open_pairs)],
        preferences=[Preference("Read", {to_slot(1, 20)}, 2),
                     Preference("Study", {to_slot(2, 9), to_slot(2, 10)}, 3)],
    )


# ------------------------------------------------------------------ clashes
# several things want the same few slots, so someone has to pay a penalty.

# gym x2 both want the only open morning.
def clash_one_morning():
    return dict(
        tasks=[Task("Gym", 1, 2), Task("Read", 1, 1)],
        blocks=[only_open([(1, 9), (2, 14), (3, 14), (4, 19)])],
        preferences=[Preference("Gym", {to_slot(1, 9)}, 2),
                     Preference("Read", {to_slot(3, 14)}, 1)],
    )


# three different tasks all prefer the same two slots, with different penalties.
def clash_three_tasks():
    open_pairs = [(0, 9), (0, 10), (1, 9), (1, 10), (2, 9), (2, 10), (3, 9)]
    wanted = {to_slot(0, 9), to_slot(1, 9)}
    return dict(
        tasks=[Task("Gym", 1, 1), Task("Study", 1, 1), Task("Read", 1, 1)],
        blocks=[only_open(open_pairs)],
        preferences=[Preference("Gym", wanted, 3), Preference("Study", wanted, 2),
                     Preference("Read", wanted, 1)],
    )


# ---------------------------------------------------------------- repeated
# one task that must be spread over several different days.

# gym x3 on five open mornings; the preferred mornings (mon-wed) are back to
# back, so spreading out costs a penalty somewhere.
def repeated_trade_off():
    return dict(
        tasks=[Task("Gym", 1, 3)],
        blocks=[only_open([(d, 9) for d in range(5)])],
        preferences=[Preference("Gym", {to_slot(d, 9) for d in range(3)}, 2)],
    )


# gym x5 with only one open hour a day: five of seven days, so some sessions
# must sit on back-to-back days.
def repeated_five_of_seven():
    return dict(
        tasks=[Task("Gym", 1, 5)],
        blocks=[only_open([(d, 9) for d in range(7)])],
    )


# two repeated tasks sharing the same open days.
def repeated_two_tasks():
    return dict(
        tasks=[Task("Gym", 1, 3), Task("Study", 1, 2)],
        blocks=[only_open([(d, h) for d in range(6) for h in (9, 14)])],
        preferences=[Preference("Gym", {to_slot(d, 9) for d in range(6)}, 2),
                     Preference("Study", {to_slot(d, 14) for d in range(6)}, 1)],
    )


# -------------------------------------------------------------------- moves
# the weeks the planner builds for "move ... from ... to ...".

# a lab and a class on a short list of open hours (mon-wed 9-11am), gym x3
# preferring 9am. the lab sits at mon 11am until it is moved onto tuesday 9am,
# the slot gym has taken, so that gym session has to move.
def move_fixed_before():
    open_pairs = [(d, h) for d in range(3) for h in (9, 10, 11)]
    return dict(
        tasks=[Task("Gym", 1, 3), Task("Study", 1, 1)],
        fixed_events=[FixedEvent("Lab", [to_slot(0, 11)])],
        blocks=[only_open(open_pairs)],
        preferences=[Preference("Gym", {to_slot(d, 9) for d in range(3)}, 2),
                     Preference("Study", {to_slot(d, 10) for d in range(3)}, 1)],
    )


# gym x3 on the five open mornings of mon-fri (preferring mon-wed, which are
# back to back) plus a second open hour on thursday afternoon. the first plan
# puts gym on mon, wed and fri at 9am.
def move_session_before():
    open_pairs = [(d, 9) for d in range(5)] + [(3, 14)]
    return dict(
        tasks=[Task("Gym", 1, 3), Task("Read", 1, 1)],
        blocks=[only_open(open_pairs)],
        preferences=[Preference("Gym", {to_slot(d, 9) for d in range(3)}, 2),
                     Preference("Read", {to_slot(3, 14)}, 1)],
    )


# -------------------------------------------------------------- impossible

# gym 8 times: only 7 days, caught before searching.
def impossible_too_many_copies():
    return dict(tasks=[Task("Gym", 1, 8)])


# two tasks and a single open hour: every domain has a slot, but they cannot
# both have it, so search has to find that out.
def impossible_crowded():
    return dict(
        tasks=[Task("Gym", 1, 1), Task("Study", 1, 1)],
        blocks=[only_open([(0, 9)])],
    )


# a three-hour task but only two-hour windows are open: empty domain.
def impossible_no_window():
    return dict(
        tasks=[Task("Study", 3, 1)],
        blocks=[only_open([(0, 9), (0, 10), (1, 14), (1, 15)])],
    )


CASES = [
    SearchCase("light: gym x2 + study", "light", light_basic),
    SearchCase("light: with class and lab", "light", light_fixed_events),
    SearchCase("light: two-hour study blocks", "light", light_long_tasks),
    SearchCase("packed: 6 copies, 6 hours", "packed", packed_six_in_six),
    SearchCase("packed: 6 copies, 9 hours + lab", "packed", packed_with_fixed_event),
    SearchCase("packed: long tasks near 10pm", "packed", packed_long_tasks),
    SearchCase("clash: one open morning", "clash", clash_one_morning),
    SearchCase("clash: three tasks, two slots", "clash", clash_three_tasks),
    SearchCase("repeated: gym x3 trade-off", "repeated", repeated_trade_off),
    SearchCase("repeated: gym x5 of 7 days", "repeated", repeated_five_of_seven),
    SearchCase("repeated: gym x3 + study x2", "repeated", repeated_two_tasks),
    SearchCase("re-plan: 'not monday morning'", "replan",
               after_rejection(light_basic, hour_range(0, 7, 12))),
    SearchCase("re-plan: 'not wednesday morning'", "replan",
               after_rejection(repeated_two_tasks, hour_range(2, 7, 12))),
    SearchCase("move: fixed lab onto a gym session", "move",
               after_fixed_move(move_fixed_before, "Lab", [to_slot(1, 9)])),
    SearchCase("move: one gym session, same order", "move",
               after_session_move(move_session_before, "Gym", to_slot(2, 9), to_slot(3, 9))),
    SearchCase("move: first gym session past another", "move",
               after_session_move(move_session_before, "Gym", to_slot(0, 9), to_slot(3, 9))),
    SearchCase("impossible: gym 8 times", "impossible",
               impossible_too_many_copies, "impossible"),
    SearchCase("impossible: one hour, two tasks", "impossible",
               impossible_crowded, "impossible"),
    SearchCase("impossible: no 3-hour window", "impossible",
               impossible_no_window, "impossible"),
]
