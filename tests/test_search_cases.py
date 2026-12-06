"""tests for tests/search_cases.py (run: python -m unittest tests.test_search_cases).

checks the evaluation weeks themselves: there are enough of them, they cover
every kind, and on each one a*, ucs and dfs behave as they should.
"""

import unittest

from model import day_of
from search.astar import astar
from search.dfs import dfs
from search.heuristic import make_heuristic, zero_heuristic
from search.problem import build_problem, initial_state
from tests.search_cases import CASES


class TestCaseList(unittest.TestCase):
    def test_at_least_twelve_weeks_with_unique_names(self):
        self.assertGreaterEqual(len(CASES), 12)
        self.assertEqual(len({c.name for c in CASES}), len(CASES))

    def test_every_kind_is_covered(self):
        kinds = {c.kind for c in CASES}
        self.assertEqual(kinds, {"light", "packed", "clash", "repeated", "replan",
                                 "move", "impossible"})

    def test_there_are_fixed_and_flexible_move_weeks(self):
        moves = [c for c in CASES if c.kind == "move"]
        self.assertGreaterEqual(len(moves), 2)
        weeks = [c.make() for c in moves]
        self.assertTrue(any(not w.get("pins") for w in weeks))      # a fixed event moved
        self.assertTrue(any(w.get("pins") for w in weeks))          # a session moved

    def test_replans_carry_an_old_schedule_and_the_others_do_not(self):
        for case in CASES:
            with self.subTest(week=case.name):
                week = case.make()
                self.assertEqual(week.get("old_schedule") is not None,
                                 case.kind in ("replan", "move"))


class TestEveryWeek(unittest.TestCase):
    def solve(self, case):
        problem = build_problem(**case.make())
        h = make_heuristic(problem)
        return problem, h, astar(problem, h), astar(problem, zero_heuristic), dfs(problem)

    def test_status_is_what_the_case_expects(self):
        for case in CASES:
            with self.subTest(week=case.name):
                _, _, a, u, d = self.solve(case)
                self.assertEqual((a.status, u.status, d.status), (case.expect,) * 3)

    def test_astar_equals_ucs_and_heuristic_is_admissible(self):
        for case in CASES:
            with self.subTest(week=case.name):
                problem, h, a, u, d = self.solve(case)
                self.assertEqual(a.cost, u.cost)
                self.assertLessEqual(a.nodes_expanded, u.nodes_expanded)
                if a.status == "ok":
                    self.assertLessEqual(h(initial_state()), a.cost)
                    self.assertGreaterEqual(d.cost, a.cost)

    def test_repeated_tasks_are_on_different_days(self):
        for case in CASES:
            with self.subTest(week=case.name):
                _, _, a, _, _ = self.solve(case)
                if a.status != "ok":
                    continue
                days = {}
                for copy, start in a.schedule.items():
                    days.setdefault(copy.task_name, []).append(day_of(start))
                for task_days in days.values():
                    self.assertEqual(len(task_days), len(set(task_days)))

    def test_a_fixed_event_move_week_makes_a_task_move(self):
        case = next(c for c in CASES if c.kind == "move" and not c.make().get("pins"))
        week = case.make()
        problem = build_problem(**week)
        result = astar(problem, make_heuristic(problem))
        old = week["old_schedule"]
        moved = [c for c, s in result.schedule.items() if old[c] != s]
        self.assertEqual(len(moved), 1)                             # the clashing session only

    def test_a_session_move_week_moves_only_the_pinned_session(self):
        for case in (c for c in CASES if c.kind == "move" and c.make().get("pins")):
            with self.subTest(week=case.name):
                week = case.make()
                (pin,) = week["pins"]
                problem = build_problem(**week)
                result = astar(problem, make_heuristic(problem))
                old = week["old_schedule"]
                moved = [c for c, s in result.schedule.items() if old[c] != s]
                self.assertEqual([(c.task_name, c.number) for c in moved],
                                 [(pin.task_name, pin.copy_index)])
                self.assertIn(result.schedule[moved[0]], pin.slots)

    def test_the_first_replan_week_really_moves_something(self):
        case = next(c for c in CASES if c.kind == "replan")
        week = case.make()
        problem = build_problem(**week)
        result = astar(problem, make_heuristic(problem))
        old = week["old_schedule"]
        self.assertTrue(any(old[c] != s for c, s in result.schedule.items()))


if __name__ == "__main__":
    unittest.main()
