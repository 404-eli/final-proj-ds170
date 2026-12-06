"""tests for evaluate.py's helpers (run: python -m unittest tests.test_evaluate).

these never call main(), so they do not write to results/ or run the slow
scaling experiment.
"""

import random
import unittest

import evaluate as ev
from model import Block, Task
from parser.keyword_baseline import parse_baseline
from parser.parser import parse


class TestFormatting(unittest.TestCase):
    def test_markdown_table(self):
        text = ev.markdown_table(["a", "b"], [[1, "x"], [2, "y"]])
        self.assertEqual(text.splitlines(), ["| a | b |", "|---|---|", "| 1 | x |", "| 2 | y |"])

    def test_fraction(self):
        self.assertEqual(ev.fraction(3, 4), "3/4 (75%)")
        self.assertEqual(ev.fraction(0, 0), "n/a")


class TestParserScoring(unittest.TestCase):
    def test_rules_found_uses_each_returned_rule_once(self):
        a, b = Task("a"), Task("b")
        self.assertEqual(ev.rules_found([a, b], [b, a]), 2)
        self.assertEqual(ev.rules_found([a, a], [a]), 1)
        self.assertEqual(ev.rules_found([a], []), 0)

    def test_attempt_treats_parse_errors_and_empty_answers_as_rejected(self):
        self.assertIsNone(ev.attempt(parse, "gym 3"))                  # ParseError
        self.assertIsNone(ev.attempt(parse_baseline, "nothing after"))  # no rules
        self.assertEqual(ev.attempt(parse, "gym"), [Task("gym")])

    def test_my_parser_gets_everything_right_and_the_baseline_does_not(self):
        real, baseline = ev.score_parser(parse), ev.score_parser(parse_baseline)
        self.assertEqual(real["full"], real["accepted"])
        self.assertEqual(real["rules_ok"], real["rules_total"])
        self.assertEqual(real["rejected_ok"], real["rejects"])
        self.assertEqual(real["wrong"], [])
        self.assertLess(baseline["full"], baseline["accepted"])
        self.assertLess(baseline["rejected_ok"], baseline["rejects"])
        self.assertTrue(baseline["wrong"])


class TestScalingWeeks(unittest.TestCase):
    def test_random_week_is_repeatable_and_has_the_right_shape(self):
        first = ev.random_week(5, random.Random("170-5-0"))
        again = ev.random_week(5, random.Random("170-5-0"))
        other = ev.random_week(5, random.Random("170-5-1"))
        self.assertEqual(first, again)
        self.assertNotEqual(first, other)
        tasks, prefs = first
        self.assertEqual(len(tasks), 5)
        self.assertTrue(all(t.duration == 1 and t.count == 1 for t in tasks))
        self.assertTrue(all(len(p.good_slots) == ev.GOOD_SLOTS_PER_TASK for p in prefs))
        self.assertTrue(all(1 <= p.penalty <= 3 for p in prefs))

    def test_run_status(self):
        class Run:
            def __init__(self, status):
                self.status = status
        self.assertEqual(ev.run_status([Run("ok")] * 3), "ok")
        self.assertEqual(ev.run_status([Run("ok"), Run("limit"), Run("limit")]),
                         "limit hit in 2/3 runs")


class TestSearchTableHelpers(unittest.TestCase):
    def test_same_answer_compares_status_and_cost(self):
        class R:
            def __init__(self, status, cost):
                self.status, self.cost = status, cost
        self.assertTrue(ev.same_answer(R("ok", 2), R("ok", 2)))
        self.assertFalse(ev.same_answer(R("ok", 2), R("ok", 3)))
        self.assertFalse(ev.same_answer(R("ok", 2), R("limit", None)))
        self.assertTrue(ev.same_answer(R("impossible", None), R("impossible", None)))


if __name__ == "__main__":
    unittest.main()
