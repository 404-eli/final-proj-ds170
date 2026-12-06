"""heuristics for a* search.

a heuristic h(state) just estimates the cost still left to pay. for a* to give us an
optimal schedule it must never overestimate (being admissible).
"""

from model import day_of

INF = float("inf")


# the "brain empty" heuristic. running a* with this is literally just uniform-cost search.
def zero_heuristic(state):
    return 0


# build the heuristic for one problem. it adds two lower bounds together, one for each
# type of cost, so the total can only be smaller than the real remaining cost.
#
# part 1, preference and move cost: every copy that havent been placed yet
# still has to pay at least its cheapest step cost, so the remaining cost is at
# least the sum of those minimums. the minimum for a copy ignores every other
# task. step_costs already includes the move penalty, so the minimum counts it
# as 0 whenever the copy's old slot is still inside its domain.
# suffix[k] = sum of the minimums for copies k .. end (built backwards so each
# call is just one fast list lookup).
#
# part 2, adjacent-day cost: copies of the same task must go on different days, and
# putting one right after the previous day costs adjacent_penalty. from the task's
# allowed days we can figure out the fewest back-to-back pairs that are unavoidable
# (check forced_adjacent). its 0 for most tasks, but "gym 7 times" has to use all
# 7 days, so 6 pairs are forced no matter what. without this part a* has no clue
# about that cost and would waste time expanding cheaper partial schedules.
# this stays a lower bound because it looks at days only, ignoring other tasks.
# when the days left cant fit the copies still left to place, the bound becomes
# infinite, meaning this state is a dead end.
#
# h is consistent: each part drops by at most what the move actually cost, so
# h(s) <= cost(s, s') + h(s'). thats why a* can safely skip states we already
# reached for cheaper.
def make_heuristic(problem):
    n = len(problem.copies)
    suffix = [0] * (n + 1)
    for k in range(n - 1, -1, -1):
        cheapest = min(problem.step_costs[k].values(), default=0)
        suffix[k] = suffix[k + 1] + cheapest

    # group the copies by task: groups[g] = [first copy index, count, best function].
    # allowed days get pooled over every copy of the task (a pinned copy has a
    # narrower domain than its siblings); a bigger pool of days only makes the
    # bound smaller, so it stays safe.
    groups, group_of, group_days = [], [0] * n, []
    for k, copy in enumerate(problem.copies):
        if k == 0 or problem.copies[k - 1].task_name != copy.task_name:
            groups.append([k, 0, None])
            group_days.append(set())
        groups[-1][1] += 1
        group_days[-1].update(day_of(s) for s in problem.domains[k])
        group_of[k] = len(groups) - 1
    for group, days in zip(groups, group_days):
        group[2] = forced_adjacent(sorted(days), problem.adjacent_penalty)

    # whole_task_cost[g] = forced adjacent cost of groups g.. end, untouched yet.
    whole_task_cost = [0] * (len(groups) + 1)
    for g in range(len(groups) - 1, -1, -1):
        _, count, best = groups[g]
        whole_task_cost[g] = whole_task_cost[g + 1] + best(None, count)

    def h(state):
        k, placements, _ = state
        if k == n:
            return 0
        g = group_of[k]
        first, count, best = groups[g]
        placed = k - first
        last_day = day_of(placements[k - 1]) if placed else None
        return suffix[k] + best(last_day, count - placed) + whole_task_cost[g + 1]

    return h


# returns best(last_day, remaining): the fewest adjacent-day penalties still
# unavoidable when `remaining` more copies have to go on different days, all after
# last_day (None means nothing placed yet), picking from the allowed days.
# it tries each allowed later day for the next copy, adds the penalty if that
# day is right after last_day, and recurses; answers get saved in memo so each
# (last_day, remaining) pair only gets solved once. returns INF if we run out of days.
def forced_adjacent(days, penalty):
    memo = {}

    def best(last_day, remaining):
        if remaining == 0:
            return 0
        key = (last_day, remaining)
        if key not in memo:
            result = INF
            for day in days:
                if last_day is not None and day <= last_day:
                    continue
                step = penalty if last_day is not None and day == last_day + 1 else 0
                result = min(result, step + best(day, remaining - 1))
            memo[key] = result
        return memo[key]

    return best