"""tests for main.py's command handling (run: python -m unittest tests.test_main).

these drive handle() directly with lines of text, the same way the loop does.
"""

import io
import unittest
from contextlib import redirect_stdout
from unittest import mock

from main import Session, handle, handle_request, help_text, main, pattern_help, plan
from model import Task, day_of, to_slot

FIRST = "gym three times, nothing after 9pm, gym preferably mornings"


class TestHelp(unittest.TestCase):
    def test_help_lists_every_pattern_with_an_example(self):
        text = handle(Session(), "help")
        for example in ["gym 3 times for 2 hours", "i have class on monday at 9am for 2 hours",
                        "nothing after 9pm", "gym preferably mornings",
                        "not tuesday morning", "move gym to tuesday 12pm"]:
            self.assertIn(example, text)
        for label in ["add a task", "add a fixed event", "block time",
                      "add a preference", "reject a slot", "move a task"]:
            self.assertIn(label, text)
        self.assertIn("commas or 'and'", text)
        self.assertIn("commands:", text)

    def test_help_is_printed_on_start_up(self):
        out = io.StringIO()
        with mock.patch("builtins.input", side_effect=["quit"]), redirect_stdout(out):
            main()
        self.assertIn(help_text(), out.getvalue())


class TestMove(unittest.TestCase):
    def planned(self):
        session = Session()
        handle(session, "gym 3 times")
        return session

    def test_both_phrasings_move_one_session_to_tuesday_noon(self):
        for sentence in ["move gym to tuesday 12pm", "gym move to tuesday 12 pm"]:
            with self.subTest(sentence=sentence):
                session = self.planned()
                before = dict(session.schedule)
                out = handle(session, sentence)
                self.assertEqual(out.count("[M] gym"), 1)
                self.assertNotIn("[N]", out)
                self.assertIn("move: one gym session to Tue 12pm-1pm", out)
                self.assertEqual(sum(1 for s in session.schedule.values()
                                     if s == to_slot(1, 12)), 1)
                self.assertEqual(len([c for c, s in session.schedule.items()
                                      if before[c] != s]), 1)
                self.assertIn("cost: 4", out)

    def test_task_and_move_in_one_request(self):
        session = Session()
        out = handle(session, "gym 3 times, move gym to tuesday 12pm")
        self.assertIn(to_slot(1, 12), session.schedule.values())
        self.assertIn("cost: 0", out)               # first plan: nothing to move from

    def test_unknown_task_is_refused(self):
        session = Session()
        out = handle(session, "move gym to tuesday 12pm")
        self.assertIn("there is no task called 'gym'", out)
        self.assertIn("nothing was changed", out)
        self.assertIsNone(session.schedule)
        self.assertEqual(session.pins, {})

    def test_blocked_slot_is_refused_and_nothing_changes(self):
        session = Session()
        handle(session, "gym 2 times, nothing tuesday")
        before = (dict(session.schedule), dict(session.pins))
        out = handle(session, "move gym to tuesday 12pm")
        self.assertIn("cannot go at Tue 12pm-1pm", out)
        self.assertIn("blocked", out)
        self.assertEqual((session.schedule, session.pins), before)

    def test_slot_taken_by_a_fixed_event_is_refused(self):
        session = Session()
        handle(session, "i have class on tuesday at 12pm, gym 2 times")
        out = handle(session, "move gym to tuesday 12pm")
        self.assertIn("taken by a fixed event", out)
        self.assertEqual(session.pins, {})

    def test_the_move_sticks_through_later_requests(self):
        session = self.planned()
        handle(session, "move gym to tuesday 12pm")
        handle(session, "nothing after 9pm")
        self.assertIn(to_slot(1, 12), session.schedule.values())

    def test_a_newer_move_of_the_same_task_replaces_the_pin(self):
        session = self.planned()
        handle(session, "move gym to tuesday 12pm")
        handle(session, "move gym to thursday 12pm")
        self.assertEqual(list(session.pins), ["gym"])
        self.assertEqual(session.pins["gym"].slots, frozenset({to_slot(3, 12)}))

    def test_reset_forgets_pins(self):
        session = self.planned()
        handle(session, "move gym to tuesday 12pm")
        handle(session, "reset")
        self.assertEqual(session.pins, {})

    def test_near_miss_gets_a_did_you_mean_line(self):
        out = handle(Session(), "gym move tuesday 12pm")
        self.assertIn("could not parse at 'tuesday'", out)
        self.assertIn('Did you mean: "move gym to tuesday 12pm"?', out)


class TestCommands(unittest.TestCase):
    def test_blank_help_and_show_before_any_plan(self):
        session = Session()
        self.assertEqual(handle(session, "   "), "")
        self.assertIn("commands:", handle(session, "help"))   # see TestHelp for more
        self.assertIn("nothing planned yet", handle(session, "show"))

    def test_reset_clears_everything(self):
        session = Session()
        handle(session, FIRST)
        self.assertEqual(handle(session, "reset"), "all rules cleared.")
        self.assertEqual((session.tasks, session.blocks, session.schedule), ({}, [], None))
        self.assertIn("nothing planned yet", handle(session, "show"))


class TestPlanning(unittest.TestCase):
    def test_first_request_shows_rules_grid_and_stats(self):
        session = Session()
        out = handle(session, FIRST)
        self.assertIn("task: gym, 3 times", out)
        self.assertIn("block (nothing scheduled): every day 9pm-10pm", out)
        self.assertIn("preference: gym preferably every day 7am-12pm", out)
        self.assertIn("[N] gym", out)
        self.assertIn("cost: 0", out)
        self.assertEqual(len(session.schedule), 3)
        self.assertEqual(len({day_of(s) for s in session.schedule.values()}), 3)  # 3 days
        self.assertIsNone(session.previous)

    def test_second_request_marks_moved_items(self):
        session = Session()
        handle(session, FIRST)                          # gym on mon, wed, fri
        first_schedule = dict(session.schedule)
        out = handle(session, "not monday morning")     # the monday gym must move
        self.assertEqual(out.count("[M] gym"), 1)       # only that one session moves
        self.assertNotIn("[N]", out)
        self.assertEqual(session.previous, first_schedule)
        moved = [c for c, s in session.schedule.items() if first_schedule[c] != s]
        self.assertEqual(len(moved), 1)
        # moving to tuesday costs 3 (move) + 1 (tuesday is right before wednesday's gym)
        self.assertIn("cost: 4", out)

    def test_a_rule_that_changes_nothing_moves_nothing(self):
        session = Session()
        handle(session, FIRST)
        out = handle(session, "not tuesday morning")    # gym is not on tuesday
        self.assertNotIn("[M]", out)
        self.assertIn("cost: 0", out)

    def test_show_repeats_the_latest_plan(self):
        session = Session()
        handle(session, FIRST)
        out = handle(session, "not monday morning")
        self.assertEqual(handle(session, "show"), out.split("\n\n", 1)[1])

    def test_new_task_is_marked_new_and_old_ones_are_not(self):
        session = Session()
        handle(session, "gym")
        out = handle(session, "study for 2 hours")
        self.assertIn("[N] study", out)
        self.assertNotIn("[N] gym", out)

    def test_same_task_name_replaces_the_old_request(self):
        session = Session()
        handle(session, "gym three times")
        handle(session, "gym 2 times")
        self.assertEqual(session.tasks, {"gym": Task("gym", 1, 2)})
        self.assertEqual(len(session.schedule), 2)

    def test_repeating_a_rule_does_not_duplicate_it(self):
        session = Session()
        handle(session, FIRST)
        handle(session, "nothing after 9pm")
        handle(session, "gym preferably mornings")
        self.assertEqual(len(session.blocks), 1)
        self.assertEqual(len(session.preferences), 1)

    def test_fixed_event_appears_on_the_grid(self):
        session = Session()
        out = handle(session, "i have class on monday at 9am for 2 hours")
        self.assertIn("fixed event: class, Mon 9am-11am", out)
        self.assertIn("[F] class", out)


class TestFriendlyFailures(unittest.TestCase):
    def test_parse_error_changes_nothing(self):
        session = Session()
        handle(session, FIRST)
        before = (dict(session.tasks), list(session.blocks), dict(session.schedule))
        out = handle(session, "gym 3")
        self.assertIn("could not understand", out)
        self.assertIn("expected 'times'", out)
        self.assertEqual((session.tasks, session.blocks, session.schedule), before)

    def test_impossible_request_is_not_applied(self):
        session = Session()
        handle(session, "gym")
        handle(session, "nothing weekdays")
        schedule = dict(session.schedule)
        out = handle(session, "nothing weekend")        # now gym has nowhere to go
        self.assertIn("no schedule can satisfy", out)
        self.assertIn("nothing was changed", out)
        self.assertEqual(len(session.blocks), 1)
        self.assertEqual(session.schedule, schedule)

    def test_too_many_sessions_for_one_week_is_not_applied(self):
        session = Session()
        out = handle(session, "gym 8 times")            # only 7 days in a week
        self.assertIn("no schedule can satisfy", out)
        self.assertEqual(session.tasks, {})

    def test_impossible_by_crowding_is_not_applied(self):
        session = Session()
        handle(session, "nothing weekdays, nothing weekend morning, nothing weekend afternoon")
        out = handle(session, "gym 3 times for 5 hours")  # 15 hours, only 5 free evening hours
        self.assertIn("no schedule can satisfy", out)
        self.assertEqual(session.tasks, {})

    def test_search_limit_is_reported_and_not_applied(self):
        session = Session()
        out = handle_request(session, "gym three times, study 2 times", node_limit=1)
        self.assertIn("search limit reached", out)
        self.assertIn("not applied", out)
        self.assertEqual(session.tasks, {})
        self.assertIsNone(session.schedule)


class TestPlan(unittest.TestCase):
    """plan() is the step main.py and gui.py share: it returns data, not text."""

    def test_ok_outcome_lists_the_rules_and_updates_the_session(self):
        session = Session()
        outcome = plan(session, "gym 3 times, nothing after 9pm")
        self.assertEqual(outcome.kind, "ok")
        self.assertEqual(outcome.understood, ["task: gym, 3 times, 1 hour each",
                                              "block (nothing scheduled): every day 9pm-10pm"])
        self.assertEqual(outcome.message, "")
        self.assertEqual(session.result.status, "ok")
        self.assertEqual(len(session.schedule), 3)

    def test_parse_error_outcome_keeps_the_hint_and_changes_nothing(self):
        session = Session()
        outcome = plan(session, "gym move tuesday 12pm")
        self.assertEqual(outcome.kind, "parse_error")
        self.assertEqual(outcome.understood, [])
        self.assertIn("Did you mean", outcome.message)
        self.assertIsNone(session.schedule)

    def test_refused_outcomes_say_why_and_change_nothing(self):
        session = Session()
        plan(session, "gym 3 times")
        schedule = dict(session.schedule)
        for line, text in [("move study to tuesday 12pm", "there is no task called 'study'"),
                           ("gym 8 times", "no schedule can satisfy"),
                           ("nothing monday, move gym to monday 12pm", "cannot go at")]:
            with self.subTest(line=line):
                outcome = plan(session, line)
                self.assertEqual(outcome.kind, "refused")
                self.assertIn(text, outcome.message)
                self.assertTrue(outcome.understood)
                self.assertEqual(session.schedule, schedule)

    def test_search_limit_is_a_refused_outcome(self):
        outcome = plan(Session(), "gym three times, study 2 times", node_limit=1)
        self.assertEqual(outcome.kind, "refused")
        self.assertIn("search limit reached", outcome.message)

    def test_pattern_help_is_the_table_without_the_typed_commands(self):
        self.assertIn("move gym to tuesday 12pm", pattern_help())
        self.assertNotIn("commands:", pattern_help())
        self.assertEqual(help_text(), pattern_help() + "\n\ncommands: show, reset, help, quit")


if __name__ == "__main__":
    unittest.main()
