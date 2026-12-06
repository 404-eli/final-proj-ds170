"""depth-first search for atesked just returns whatever complete schedule it finds first"""

import time

from search.problem import NODE_LIMIT, initial_state, is_goal, make_result, successors


# depth-first search using a stack instead of recursion
# this is the basic baseline it stops at the very first full schedule it sees
# which follows all the hard rules but is usually NOT the cheapest one at all
#
# how it works
#   1. if a task has an empty domain already return impossible right away
#   2. keep a stack of state and cost so far and pop whatever is on top
#   3. if its a goal return it otherwise expand it and push the children
#     in reverse order so the earliest start slot gets popped first
#   4. if we hit node_limit expansions bail out with limit before my PC freezes
#   5. if the stack goes empty we tried every single branch and failed impossible
# we dont need a visited set here every state only happens through one exact
# sequence of placements so we never run into the same state twice anyway
def dfs(problem, node_limit=NODE_LIMIT):
    start_time = time.perf_counter()
    if problem.impossible:
        return make_result("impossible", problem, None, None, 0, 0, start_time)

    stack = [(initial_state(), 0)]
    expanded = generated = 0

    while stack:
        state, g = stack.pop()
        if is_goal(problem, state):          # found a full schedule good enough
            return make_result("ok", problem, state, g, expanded, generated, start_time)
        if expanded >= node_limit:           # hit the limit abort mission
            return make_result("limit", problem, None, None, expanded, generated, start_time)
        expanded += 1
        children = successors(problem, state)
        generated += len(children)
        for nxt, step in reversed(children): # backwards so the earliest slot gets popped first
            stack.append((nxt, g + step))

    return make_result("impossible", problem, None, None, expanded, generated, start_time)