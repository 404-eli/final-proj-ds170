"""search problem for atesked: domains, states, successors, and costs.

problem setup:
the flexible tasks get split into copies (gym#1, gym#2, etc.) in a fixed order, and search places them one by one in that order. everything the search needs to know about the rules gets figured out once, up front, inside build_problem():
- domains[k]: the start slots copy k is allowed to use (it fits on one day and doesnt touch a block or fixed event).
- step_costs[k]: {start slot: cost of placing copy k there}, which is the preference penalty plus the move penalty when re-planning. it does NOT include the adjacent-day penalty, because that depends on where the previous copy went; successors() adds it.

a Pin (from a move request) shrinks the domain of ONE named copy of its task (task name and copy number) down to the pinned slots. the planner figures out which copy number the moved session has; the search just follows orders.

repeated tasks get spread out: two copies of the same task can never share a day, and putting a copy on the day right after the previous one costs ADJACENT_DAY_PENALTY.

a search state is just the tuple (k, placements, mask):
- k: index of the next copy to place (k == len(copies) means we done).
- placements: start slot of each copy placed so far.
- mask: bitmask of the slots those copies already occupy.

states are plain tuples of ints, so they are hashable and work as dictionary keys.
"""

import time
from dataclasses import dataclass, field

from model import (ADJACENT_DAY_PENALTY, MOVE_PENALTY, NUM_SLOTS, day_of,
                   expand_tasks, fits_in_day, mask_of, task_bits)

NODE_LIMIT = 200_000 # default cap on expanded nodes before search taps out.


# what every search function returns:
# status is "ok" (schedule and cost are filled in), "impossible" (no schedule can satisfy the hard rules), or "limit" (we hit the node limit first).
# schedule is a dict {copy: start_slot}, or None when status is not "ok".
@dataclass
class SearchResult:
    status: str
    schedule: dict = None
    cost: int = None
    nodes_expanded: int = 0
    nodes_generated: int = 0
    runtime_seconds: float = 0.0


# everything the search needs, calculated once from the user's rules:
# impossible is true when we can tell the rules cant be satisfied before even searching (check is_impossible); callers just report "impossible" without running a search.
# blocked_pins lists the pins whose slots are all unavailable (blocked, taken by a fixed event, or too late in the day for the task to even fit).
@dataclass
class Problem:
    copies: list # task copies in placement order.
    domains: list # domains[k] = tuple of allowed start slots for copy k.
    step_costs: list # step_costs[k] = {start slot: cost}.
    adjacent_penalty: int = ADJACENT_DAY_PENALTY
    impossible: bool = False
    blocked_pins: list = field(default_factory=list)


# quick sanity checks that prove a week cant be scheduled, without searching:
# 1. some copy has an empty domain (zero legal start slots at all).
# 2. a task asks for more copies than it has days to go on. copies of one task must be on different days, so the number of days that still have an allowed slot for ANY of its copies is a hard cap on its count ("gym 8 times" needs 8 days but a week only has 7, math doesnt lie). a pinned copy has a narrower domain than its siblings, which is why the days get pooled over all copies.
def is_impossible(copies, domains):
    if any(not d for d in domains):
        return True
    counts, days = {}, {}
    for copy, domain in zip(copies, domains):
        counts[copy.task_name] = counts.get(copy.task_name, 0) + 1
        days.setdefault(copy.task_name, set()).update(day_of(s) for s in domain)
    return any(count > len(days[name]) for name, count in counts.items())


# turn the rules into a Problem object:
# 1. expand the tasks into copies, sorted by name then copy number.
# 2. forbidden = every slot used by a block or a fixed event, stored as a bitmask.
# 3. for each copy, keep the start slots where it fits on one day and its bits dont overlap forbidden; these become its domain.
# 4. for each (copy, start), calculate the step cost: the penalty of every preference for that task whose good_slots dont include the start slot, plus move_penalty if an old schedule exists, this copy was in it, and it used to sit at a different slot.
# 5. mark the problem impossible if is_impossible() proves it (checked on the domains before pins are applied, so a pin cant hide spare days).
# 6. apply each pin: the copy it names gets its domain (and cost table) shrunk to the pinned slots that are still allowed. if none are left, the pin goes in blocked_pins and the problem is impossible; a pin for a copy number the task no longer has (like when the count went down) gets ignored.
# old_schedule is the previous {copy: start_slot} dict when re-planning, else None.
def build_problem(tasks, fixed_events=(), blocks=(), preferences=(),
                  old_schedule=None, move_penalty=MOVE_PENALTY,
                  adjacent_penalty=ADJACENT_DAY_PENALTY, pins=()):
    copies = expand_tasks(tasks)
    forbidden = 0
    for event in fixed_events:
        forbidden |= mask_of(event.slots)
    for block in blocks:
        forbidden |= mask_of(block.slots)

    domains, step_costs = [], []
    for copy in copies:
        prefs = [p for p in preferences if p.task_name == copy.task_name]
        domain, costs = [], {}
        for start in range(NUM_SLOTS):
            if not fits_in_day(start, copy.duration):
                continue
            if task_bits(start, copy.duration) & forbidden:
                continue
            cost = sum(p.penalty for p in prefs if start not in p.good_slots)
            if old_schedule is not None and copy in old_schedule \
                    and old_schedule[copy] != start:
                cost += move_penalty
            domain.append(start)
            costs[start] = cost