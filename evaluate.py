"""evaluation for atesked: runs every experiment, prints three tables and a summary.

run from the project root:  python evaluate.py

    table 1  parser vs keyword baseline on tests/parser_cases.py
    table 2  a*, ucs and dfs on every week in tests/search_cases.py
    table 3  how a* and ucs scale from 2 to 8 flexible tasks

each table is printed and also saved as markdown in results/. random choices use
the fixed SEED, so the weeks in table 3 are the same on every run (runtimes
still vary a little from run to run).
"""

import os
import random
import time

from model import NUM_SLOTS, Preference, Task
from parser.keyword_baseline import parse_baseline
from parser.parser import ParseError, parse
from search.astar import astar
from search.dfs import dfs
from search.heuristic import make_heuristic, zero_heuristic
from search.problem import NODE_LIMIT, build_problem
from tests.parser_cases import CASES as PARSER_CASES
from tests.search_cases import CASES as SEARCH_CASES

SEED = 170
RESULTS_DIR = "results"
SIZES = range(2, 9)          # numbers of flexible tasks in table 3
SCALING_NODE_LIMIT = 50_000  # node limit for table 3 only (see scaling_table)
RUNS_PER_SIZE = 3            # random weeks averaged for each size
POPULAR_SLOTS = 6            # table 3: shared pool the tasks' preferred slots come from
GOOD_SLOTS_PER_TASK = 2      # table 3: how many pool slots each task prefers


# --------------------------------------------------------------- formatting

# a markdown table from a header row and a list of rows (all cells are text).
def markdown_table(headers, rows):
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join("---" for _ in headers) + "|"]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


# "n/total (p%)" for a count out of a total.
def fraction(count, total):
    return f"{count}/{total} ({100 * count / total:.0f}%)" if total else "n/a"


# print a titled block and save the same text to results/<filename>.
def show_and_save(filename, title, body):
    text = f"### {title}\n\n{body}\n"
    print(text)
    with open(os.path.join(RESULTS_DIR, filename), "w", encoding="utf-8") as f:
        f.write(text)


# --------------------------------------------------------- table 1: parser

# run a parser on a sentence. returns the list of rules, or None when the
# sentence was rejected: the real parser rejects by raising ParseError; the
# baseline never raises, so for it "rejected" means it found no rules at all.
def attempt(parse_fn, text):
    try:
        rules = parse_fn(text)
    except ParseError:
        return None
    return rules or None


# how many of the expected rules appear in what the parser returned (each
# returned rule can be used once).
def rules_found(expected, got):
    remaining = list(got)
    found = 0
    for rule in expected:
        if rule in remaining:
            remaining.remove(rule)
            found += 1
    return found


# score one parser on every case:
#   sentences fully correct  = the returned rules equal the expected rules exactly
#   rules extracted correctly = expected rules that were returned (over all sentences)
#   rejects correctly rejected = reject sentences that were refused
# also returns the sentences it got wrong, for the note under the table.
def score_parser(parse_fn):
    full = rules_ok = rules_total = rejected_ok = 0
    accepted = rejects = 0
    wrong = []
    for text, expected in PARSER_CASES:
        got = attempt(parse_fn, text)
        if expected is None:
            rejects += 1
            if got is None:
                rejected_ok += 1
            else:
                wrong.append(f'"{text}" (should be rejected)')
        else:
            accepted += 1
            rules_total += len(expected)
            rules_ok += rules_found(expected, got or [])
            if got == expected:
                full += 1
            else:
                wrong.append(f'"{text}"')
    return dict(full=full, accepted=accepted, rules_ok=rules_ok, rules_total=rules_total,
                rejected_ok=rejected_ok, rejects=rejects, wrong=wrong)


def parser_table():
    real, baseline = score_parser(parse), score_parser(parse_baseline)
    rows = [[name, fraction(s["full"], s["accepted"]),
             fraction(s["rules_ok"], s["rules_total"]),
             fraction(s["rejected_ok"], s["rejects"])]
            for name, s in [("my parser", real), ("keyword baseline", baseline)]]
    body = markdown_table(
        ["parser", "sentences fully correct", "rules extracted correctly",
         "reject sentences correctly rejected"], rows)
    body += ("\n\nsentences: %d to parse, %d that must be rejected. the baseline never "
             "raises an error, so it counts as rejecting a sentence only when it returns "
             "no rules." % (real["accepted"], real["rejects"]))
    for name, s in [("my parser", real), ("keyword baseline", baseline)]:
        body += f"\n\n{name} got these wrong:\n" + (
            "\n".join(f"- {w}" for w in s["wrong"]) if s["wrong"] else "- none")
    show_and_save("table1_parser.md", "Table 1: parser vs keyword baseline", body)
    return real, baseline


# --------------------------------------------------------- table 2: search

# solve one problem with a*, ucs and dfs. runtime for a* includes building its
# heuristic. returns {"astar": result, "ucs": result, "dfs": result}.
def solve_three(problem, node_limit=NODE_LIMIT):
    start = time.perf_counter()
    result = astar(problem, make_heuristic(problem), node_limit)
    result.runtime_seconds = time.perf_counter() - start
    return {"astar": result, "ucs": astar(problem, zero_heuristic, node_limit),
            "dfs": dfs(problem, node_limit)}


# "cost / nodes expanded / runtime" for one result ("-" when there is no cost).
def cell(result):
    cost = "-" if result.cost is None else result.cost
    return f"{cost} / {result.nodes_expanded} / {1000 * result.runtime_seconds:.2f} ms"


# a* and ucs agree when they end in the same status with the same cost.
def same_answer(a, u):
    return a.status == u.status and a.cost == u.cost


def search_table():
    rows, results = [], []
    for case in SEARCH_CASES:
        problem = build_problem(**case.make())
        r = solve_three(problem)
        results.append((case, r))
        rows.append([case.name, case.kind, r["astar"].status, cell(r["astar"]),
                     cell(r["ucs"]), cell(r["dfs"]),
                     "yes" if same_answer(r["astar"], r["ucs"]) else "NO"])
    body = markdown_table(
        ["week", "kind", "status", "A* (cost / nodes / time)",
         "UCS (cost / nodes / time)", "DFS (cost / nodes / time)", "A* = UCS?"], rows)
    show_and_save("table2_search.md", "Table 2: search on the hand-made weeks", body)
    return results


# ------------------------------------------------------- table 3: scaling

# a random week of n one-session tasks, each with one random preference.
# every task prefers GOOD_SLOTS_PER_TASK slots taken from one shared pool of
# POPULAR_SLOTS slots, with a random penalty of 1-3. because the pool is small,
# tasks compete for the same slots and the more tasks there are, the more a*
# has to search. the rng makes the week repeatable.
def random_week(n, rng):
    pool = rng.sample(range(NUM_SLOTS), POPULAR_SLOTS)
    tasks = [Task(f"task{i + 1}") for i in range(n)]
    prefs = [Preference(t.name, set(rng.sample(pool, GOOD_SLOTS_PER_TASK)),
                        rng.randint(1, 3)) for t in tasks]
    return tasks, prefs


# "ok" if every run finished, otherwise how many hit the node limit.
def run_status(results):
    limits = sum(1 for r in results if r.status == "limit")
    return "ok" if limits == 0 else f"limit hit in {limits}/{len(results)} runs"


def average(values):
    return sum(values) / len(values)


# the node limit here is SCALING_NODE_LIMIT (50,000), lower than the 200,000
# used everywhere else. every node costs about half a millisecond, so a run that
# hits 200,000 takes one to two minutes and the hard weeks would make the whole
# script take around ten minutes. the table says which limit was used.
def scaling_table():
    rows, data = [], {}
    for n in SIZES:
        a_runs, u_runs = [], []
        for run in range(RUNS_PER_SIZE):
            tasks, prefs = random_week(n, random.Random(f"{SEED}-{n}-{run}"))
            problem = build_problem(tasks, preferences=prefs)
            r = solve_three(problem, SCALING_NODE_LIMIT)
            a_runs.append(r["astar"])
            u_runs.append(r["ucs"])
        data[n] = (a_runs, u_runs)
        rows.append([n,
                     run_status(a_runs), f"{average([r.nodes_expanded for r in a_runs]):.0f}",
                     f"{1000 * average([r.runtime_seconds for r in a_runs]):.2f}",
                     run_status(u_runs), f"{average([r.nodes_expanded for r in u_runs]):.0f}",
                     f"{1000 * average([r.runtime_seconds for r in u_runs]):.2f}"])
    body = markdown_table(
        ["tasks", "A* status", "A* nodes (avg)", "A* ms (avg)",
         "UCS status", "UCS nodes (avg)", "UCS ms (avg)"], rows)
    body += (f"\n\neach row averages {RUNS_PER_SIZE} random weeks (seed {SEED}) of one-session "
             f"tasks with one random preference each. node limit for this table: "
             f"{SCALING_NODE_LIMIT:,} (a run that reaches it is reported as a limit hit; "
             f"its nodes and time are those spent before stopping).")
    show_and_save("table3_scaling.md", "Table 3: scaling with the number of tasks", body)
    return data


# ------------------------------------------------------------------ summary

# a short plain-text summary of the three tables, also saved to results/.
def summary(search_results, scaling):
    lines = []

    both_ok = [(c, r) for c, r in search_results
               if r["astar"].status == "ok" and r["ucs"].status == "ok"]
    savings = [100 * (1 - r["astar"].nodes_expanded / r["ucs"].nodes_expanded)
               for _, r in both_ok if r["ucs"].nodes_expanded > 0]
    agree = sum(1 for _, r in search_results if same_answer(r["astar"], r["ucs"]))
    lines.append(f"A* = UCS on {agree} of {len(search_results)} weeks "
                 f"({'every week' if agree == len(search_results) else 'NOT every week'}).")
    lines.append(f"node savings of A* over UCS on the hand-made weeks: "
                 f"{average(savings):.1f}% fewer nodes on average "
                 f"(over the {len(savings)} weeks where UCS expanded any nodes; "
                 f"A* was strictly better on {sum(1 for s in savings if s > 0)} of them).")

    scaling_savings = []
    for a_runs, u_runs in scaling.values():
        for a, u in zip(a_runs, u_runs):
            if a.status == u.status == "ok" and u.nodes_expanded > 0:
                scaling_savings.append(100 * (1 - a.nodes_expanded / u.nodes_expanded))
    lines.append(f"node savings of A* over UCS on the scaling weeks: "
                 f"{average(scaling_savings):.1f}% on average over {len(scaling_savings)} runs.")

    dfs_ok = [(c, r) for c, r in search_results
              if r["astar"].status == "ok" and r["dfs"].status == "ok"]
    extra = [r["dfs"].cost - r["astar"].cost for _, r in dfs_ok]
    optimal = sum(1 for e in extra if e == 0)
    lines.append(f"DFS cost vs optimal: {average(extra):.1f} higher on average "
                 f"(it matched the optimal cost on {optimal} of {len(extra)} solvable weeks).")

    finished = [n for n, (a_runs, _) in scaling.items()
                if all(r.status == "ok" for r in a_runs)]
    largest = max(finished) if finished else 0
    if largest == max(SIZES):
        lines.append(f"largest task count A* finished under the {SCALING_NODE_LIMIT:,}-node "
                     f"limit in all {RUNS_PER_SIZE} runs: {largest} (the largest size tested; "
                     f"the limit was never reached).")
    else:
        hit = [n for n in scaling if n not in finished]
        lines.append(f"largest task count A* finished under the {SCALING_NODE_LIMIT:,}-node "
                     f"limit in all {RUNS_PER_SIZE} runs: {largest}. the limit was hit "
                     f"at {', '.join(str(n) for n in hit)} tasks.")

    text = "\n".join(f"- {line}" for line in lines)
    show_and_save("summary.md", "Summary", text)


def main():
    random.seed(SEED)
    os.makedirs(RESULTS_DIR, exist_ok=True)
    parser_table()
    search_results = search_table()
    scaling = scaling_table()
    summary(search_results, scaling)


if __name__ == "__main__":
    main()
