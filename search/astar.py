"""A* search (and uniform-cost search) for AteSked using heapq."""

import heapq
import time

from search.problem import (NODE_LIMIT, initial_state, is_goal, make_result,
                            successors)


# A* search: this basically finds the schedule with the lowest penalty points.
#
# Since we pass the heuristic inside, this one function actually do two jobs:
#   astar(problem, make_heuristic(problem))  -> normal A*
#   astar(problem, zero_heuristic)           -> uniform-cost search (cause guess is always 0)
#
# how it works:
#   1. if a task dont have any allowed slot at all, just stop immediately: "impossible".
#   2. the priority queue stores (f, -k, counter, g, state):
#        g = penalty so far, h = guess for the remaining, f = g + h.
#      smallest f gets popped first. If two states tie on f, whichever got more
#      tasks placed (-k) goes first so A* dives deeper instead of wasting time
#      checking a million half-finished schedules. The counter is just there so
#      Python dont crash trying to compare two state tuples directly.
#   3. best_g remembers the cheapest penalty we seen so far for each state.
#      If a state pops out with a higher penalty, its an outdated copy so ignore it.
#   4. if the popped state is a full schedule, return it! We know its the best
#      one because the heuristic never overestimates, and we re-push states
#      whenever we find a cheaper path to them.
#      if not done yet, try putting the next task into every allowed slot.
#   5. pull the emergency brake ("limit") after NODE_LIMIT expansions so my laptop
#      doesnt melt. If the queue goes empty, no schedule exists: "impossible".
#
# nodes_expanded = states where we tried placing the next task
# nodes_generated = new states we pushed into the queue
def astar(problem, heuristic, node_limit=NODE_LIMIT):
    start_time = time.perf_counter()
    if problem.impossible:
        return make_result("impossible", problem, None, None, 0, 0, start_time)

    start = initial_state()
    best_g = {start: 0}
    counter = 0
    frontier = [(heuristic(start), -start[0], counter, 0, start)]
    expanded = generated = 0

    while frontier:
        _, _, _, g, state = heapq.heappop(frontier)
        if g > best_g[state]:           # old duplicate with worse penalty, bye
            continue
        if is_goal(problem, state):     # all tasks placed, goods!
            return make_result("ok", problem, state, g, expanded, generated, start_time)
        if expanded >= node_limit:      # safety stop before things get out of hand
            return make_result("limit", problem, None, None, expanded, generated, start_time)
        expanded += 1
        for nxt, step in successors(problem, state):
            new_g = g + step
            h = heuristic(nxt)
            if h == float("inf"):       # remaining tasks wont fit anyway, throw it out
                continue
            if new_g < best_g.get(nxt, float("inf")):   # found a cheaper way to get here
                best_g[nxt] = new_g
                counter += 1
                generated += 1
                heapq.heappush(frontier, (new_g + h, -nxt[0], counter, new_g, nxt))

    return make_result("impossible", problem, None, None, expanded, generated, start_time)



# References:
# Russell, S. J., & Norvig, P. (2021). Artificial Intelligence: A Modern Approach (4th ed.). Pearson.
# https://www.amazon.com/Artificial-Intelligence-A-Modern-Approach/dp/0134610997
# and
# Kumar, R. (2024, November 7). The A* Algorithm: A complete guide. DataCamp. https://www.datacamp.com/tutorial/a-star-algorithm