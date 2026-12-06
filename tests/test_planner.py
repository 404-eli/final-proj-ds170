"""tests for planner.py: fixed events vs flexible tasks, and the move requests.

run: python -m unittest tests.test_planner

these drive handle() (the text the user sees) and plan() (the data) with whole
sentences, the way the command line does. the last class re-solves every
planning step with UCS and checks that A* found the same cost.
"""

import unittest
from unittest import mock

from main import Session, handle
from model import from_slot, to_slot
from planner import plan
from search.astar import astar as real_astar
from search.heuristic import zero_heuristic


# the slots of a task's sessions, as (day, hour) pairs in time order.
def sessions(session, name):
    return sorted(from_slot(s) for c, s in session.schedule.items() if c.task_name == name)


# a snapshot of everything a refused request must leave alone.
def snapshot(session):
    return (dict(session.tasks), list(session.fixed_events), list(session.blocks),
            list(session.preferences), dict(session.pins), list(session.moved_events),
            dict(session.schedule or {}), session.previous)


class TestFixedEventsAreProtected(unittest.TestCase):
    def planned(self):
        session = Session()
        handle(session, "i have geometry class on monday at 9am for 2 hours")
        handle(session, "gym 3 times, gym preferably mornings")
        return session

    def test_the_search_never_moves_a_fixed_event_or_puts_a_task_on_it(self):
        session = self.planned()
        events = list(session.fixed_events)
        for line in ["not monday morning", "nothing after 8pm", "study for 2 hours 2 times",
                     "not wednesday morning", "gym preferably evenings"]:
            handle(session, line)
            self.assertEqual(session.fixed_events, events)
            taken = set().union(*(e.slots for e in session.fixed_events))
            for copy, start in session.schedule.items():
                self.assertFalse(taken & set(range(start, start + copy.duration)), line)

    def test_not_on_a_fixed_event_is_refused_with_the_move_hint(self):
        session = self.planned()
        before = snapshot(session)
        out = handle(session, "not monday morning")           # covers monday 9-11am
        self.assertIn("geometry class is fixed. To change it, type: "
                      "move geometry class from monday 9am to <day> <time>", out)
        self.assertIn("nothing was changed", out)
        self.assertEqual(snapshot(session), before)

    def test_nothing_on_a_fixed_event_is_refused_too(self):
        session = self.planned()
        before = snapshot(session)
        for line in ["nothing monday", "free monday", "no mon morning",
                     "do not schedule anything monday after 10am"]:
            with self.subTest(line=line):
                out = handle(session, line)
                self.assertIn("geometry class is fixed", out)
                self.assertEqual(snapshot(session), before)

    def test_a_block_beside_a_fixed_event_is_fine(self):
        session = self.planned()
        out = handle(session, "nothing monday afternoon")
        self.assertIn("block: Mon 12pm-5pm", out)
        self.assertEqual(len(session.blocks), 1)

    def test_the_refusal_names_the_event_and_the_day_it_is_on(self):
        session = Session()
        handle(session, "i have org meeting on friday at 3pm")
        out = handle(session, "not friday")
        self.assertIn("org meeting is fixed. To change it, type: "
                      "move org meeting from friday 3pm to <day> <time>", out)

    def test_a_fixed_event_that_overlaps_another_is_refused_with_the_clash(self):
        session = self.planned()
        before = snapshot(session)
        out = handle(session, "i have lab on monday at 10am for 2 hours")
        self.assertIn("lab overlaps geometry class (fixed) on Monday 10am.", out)
        self.assertEqual(snapshot(session), before)

    def test_the_same_event_twice_is_ignored_and_the_same_name_may_repeat(self):
        session = self.planned()
        handle(session, "i have geometry class on monday at 9am for 2 hours")
        self.assertEqual(len(session.fixed_events), 1)
        out = handle(session, "i have geometry class on wednesday at 9am for 2 hours")
        self.assertNotIn("overlaps", out)
        self.assertEqual(len(session.fixed_events), 2)

    def test_a_fixed_event_added_over_a_block_is_allowed(self):
        session = Session()
        handle(session, "nothing monday")
        out = handle(session, "i have dentist on monday at 3pm")
        self.assertIn("fixed event: dentist", out)

    def test_time_limit_messages_reach_the_user_in_plain_words(self):
        session = self.planned()
        before = snapshot(session)
        out = handle(session, "i have geometry class on monday at 9pm for 2 hours")
        self.assertEqual(out, "geometry class would end at 11pm; the day ends at 10pm.")
        self.assertEqual(handle(session, "i have lab on friday at 6am"), "the day starts at 7am.")
        self.assertEqual(snapshot(session), before)

    def test_plan_marks_these_as_refused_without_understood_rules(self):
        outcome = plan(Session(), "i have geometry class on monday at 9pm for 2 hours")
        self.assertEqual((outcome.kind, outcome.understood), ("refused", []))


class TestMovingAFixedEvent(unittest.TestCase):
    def planned(self):
        session = Session()
        handle(session, "i have geometry class on monday at 9am for 2 hours")
        handle(session, "gym 3 times, gym preferably mornings")     # gym mon/wed/fri 7am
        return session

    def test_a_move_into_free_time_marks_only_the_event(self):
        session = self.planned()
        gym = sessions(session, "gym")
        out = handle(session, "move geometry class from monday 9am to tuesday 3pm")
        self.assertEqual(out.count("[M] geometry"), 2)             # both of its hours
        self.assertNotIn("[M] gym", out)
        self.assertEqual(sessions(session, "gym"), gym)
        self.assertEqual([e.slots for e in session.fixed_events],
                         [frozenset({to_slot(1, 15), to_slot(1, 16)})])
        self.assertIn("move: geometry class from Mon 9am to Tue 3pm", out)

    def test_the_mark_lasts_one_request(self):
        session = self.planned()
        handle(session, "move geometry class from monday 9am to tuesday 3pm")
        out = handle(session, "study")
        self.assertIn("[F] geometry", out)
        self.assertNotIn("[M] geometry", out)

    def test_a_clashing_gym_session_moves_and_is_marked(self):
        session = self.planned()
        out = handle(session, "move geometry class from monday 9am to wednesday 7am")
        self.assertEqual(out.count("[M] gym"), 1)                   # only the wednesday one
        self.assertIn("[M] geometry", out)
        gym = sessions(session, "gym")
        self.assertEqual(len(gym), 3)
        self.assertNotIn((2, 7), gym)                              # wednesday 7am is taken now
        self.assertIn((0, 7), gym)                                 # the other two stayed
        self.assertIn((4, 7), gym)
        self.assertIn("cost: 3", out)                               # one session displaced

    def test_the_length_is_kept_or_changed(self):
        session = self.planned()
        handle(session, "move geometry class from monday 9am to tuesday 3pm")
        (event,) = session.fixed_events
        self.assertEqual(len(event.slots), 2)
        handle(session, "move geometry class from tuesday 3pm to tuesday 3pm for 3 hours")
        (event,) = session.fixed_events
        self.assertEqual(event.slots, frozenset(to_slot(1, h) for h in (15, 16, 17)))

    def test_any_hour_of_the_event_finds_it(self):
        session = self.planned()
        out = handle(session, "move geometry class from monday 10am to tuesday 3pm")
        self.assertIn("[M] geometry", out)

    def test_one_day_of_a_multi_day_event_moves_alone(self):
        session = Session()
        handle(session, "i have standup on weekdays at 9am")
        handle(session, "move standup from thursday 9am to monday 10am")
        slots = sorted(from_slot(s) for e in session.fixed_events for s in e.slots)
        self.assertEqual(slots, [(0, 9), (0, 10), (1, 9), (2, 9), (4, 9)])
        self.assertEqual(len(session.fixed_events), 2)

    def test_moving_to_a_taken_or_blocked_time_is_refused_and_changes_nothing(self):
        session = self.planned()
        handle(session, "i have lab on tuesday at 3pm")
        handle(session, "nothing sunday")
        before = snapshot(session)
        for line, text in [
                ("move geometry class from monday 9am to tuesday 3pm",
                 "Tuesday 3pm is taken by lab (fixed)."),
                ("move geometry class from monday 9am to sunday 9am",
                 "Sunday 9am is blocked"),
                ("move geometry class from monday 9am to monday 10am", None)]:
            with self.subTest(line=line):
                out = handle(session, line)
                if text:
                    self.assertIn(text, out)
                    self.assertEqual(snapshot(session), before)

    def test_moving_onto_its_own_old_hours_is_allowed(self):
        session = self.planned()
        out = handle(session, "move geometry class from monday 9am to monday 10am")
        self.assertIn("[M] geometry", out)
        self.assertEqual(session.fixed_events[0].slots,
                         frozenset({to_slot(0, 10), to_slot(0, 11)}))

    def test_there_is_no_such_item_at_that_time(self):
        session = self.planned()
        before = snapshot(session)
        for line, text in [
                ("move geometry class from tuesday 9am to friday 9am",
                 "There's no geometry class on Tuesday at 9am."),
                ("move chemistry from monday 9am to friday 9am",
                 "There's no chemistry on Monday at 9am."),
                ("move geometry class from monday 6am to friday 9am",
                 "There's no geometry class on Monday at 6am.")]:
            with self.subTest(line=line):
                out = handle(session, line)
                self.assertIn(text, out)
                self.assertEqual(snapshot(session), before)

    def test_time_limits_apply_to_the_target(self):
        session = self.planned()
        before = snapshot(session)
        # the old length (2 hours) is used when none is typed, so this one is
        # caught by the planner, after the sentence has been understood
        out = handle(session, "move geometry class from monday 9am to friday 9pm")
        self.assertIn("geometry class would end at 11pm; the day ends at 10pm.", out)
        self.assertIn("nothing was changed", out)
        # a typed length is caught while parsing, so only the message comes back
        self.assertEqual(
            handle(session, "move geometry class from monday 9am to friday 9pm for 2 hours"),
            "geometry class would end at 11pm; the day ends at 10pm.")
        self.assertEqual(handle(session, "move geometry class from monday 9am to friday 6am"),
                         "the day starts at 7am.")
        self.assertEqual(snapshot(session), before)

    def test_a_move_that_leaves_the_week_impossible_is_refused(self):
        # a moved gym session is pinned at thursday 12pm. moving the lab there
        # would leave that session nowhere to go, so the move is refused.
        session = self.planned()
        handle(session, "move gym from wednesday 7am to thursday 12pm")
        handle(session, "i have lab on tuesday at 3pm")
        before = snapshot(session)
        out = handle(session, "move lab from tuesday 3pm to thursday 12pm")
        self.assertIn("gym cannot go at Thu 12pm-1pm", out)
        self.assertIn("nothing was changed", out)
        self.assertEqual(snapshot(session), before)


class TestMovingOneSessionOfATask(unittest.TestCase):
    def planned(self):
        session = Session()
        handle(session, "gym 3 times")                          # mon, wed, fri at 7am
        return session

    def test_only_the_named_session_moves(self):
        session = self.planned()
        out = handle(session, "move gym from wednesday 7am to thursday 5pm")
        self.assertEqual(out.count("[M] gym"), 1)
        self.assertNotIn("[N]", out)
        self.assertEqual(sessions(session, "gym"), [(0, 7), (3, 17), (4, 7)])

    def test_moving_the_first_session_past_the_others_still_moves_only_one(self):
        # the copy numbers shift (wednesday becomes #1), but the grid must show
        # one moved session and the others must stay where they were.
        session = self.planned()
        out = handle(session, "move gym from monday 7am to saturday 5pm")
        self.assertEqual(out.count("[M] gym"), 1)
        self.assertEqual(sessions(session, "gym"), [(2, 7), (4, 7), (5, 17)])
        self.assertEqual(session.result.cost, 3 + 1)     # the move, plus fri/sat back-to-back

    def test_the_session_is_named_by_its_place_not_its_number(self):
        session = self.planned()
        handle(session, "move gym from friday 7am to friday 5pm")
        self.assertEqual(sessions(session, "gym"), [(0, 7), (2, 7), (4, 17)])
        out = handle(session, "move gym from friday 5pm to friday 7pm")
        self.assertEqual(sessions(session, "gym"), [(0, 7), (2, 7), (4, 19)])
        self.assertEqual(out.count("[M] gym"), 1)

    def test_other_sessions_keep_their_moves_through_a_chain_of_moves(self):
        session = self.planned()
        handle(session, "move gym from monday 7am to saturday 5pm")
        handle(session, "move gym from wednesday 7am to thursday 7am")
        self.assertEqual(sessions(session, "gym"), [(3, 7), (4, 7), (5, 17)])
        handle(session, "move gym from saturday 5pm to sunday 5pm")
        self.assertEqual(sessions(session, "gym"), [(3, 7), (4, 7), (6, 17)])
        slots_by_number = {pin.copy_index: pin.slots for pin in session.pins.values()}
        self.assertEqual(slots_by_number, {1: frozenset({to_slot(3, 7)}),
                                           3: frozenset({to_slot(6, 17)})})
        handle(session, "nothing after 9pm")                    # a later re-plan keeps them
        self.assertEqual(sessions(session, "gym"), [(3, 7), (4, 7), (6, 17)])

    def test_a_task_never_lands_twice_on_one_day(self):
        session = self.planned()
        before = snapshot(session)
        out = handle(session, "move gym from monday 7am to friday 5pm")
        self.assertIn("gym already has a session on Friday", out)
        self.assertEqual(snapshot(session), before)

    def test_changing_the_count_forgets_the_old_moves(self):
        session = self.planned()
        handle(session, "move gym from wednesday 7am to thursday 5pm")
        self.assertEqual(len(session.pins), 1)
        handle(session, "gym 2 times")
        self.assertEqual(session.pins, {})

    def test_the_move_target_must_be_free(self):
        session = self.planned()
        handle(session, "i have class on tuesday at 12pm")
        handle(session, "nothing thursday")
        before = snapshot(session)
        out = handle(session, "move gym from monday 7am to tuesday 12pm")
        self.assertIn("Tuesday 12pm is taken by class (fixed).", out)
        out = handle(session, "move gym from monday 7am to thursday 12pm")
        self.assertIn("Thursday 12pm is blocked", out)
        self.assertEqual(snapshot(session), before)

    def test_moving_onto_another_tasks_slot_makes_that_task_move_too(self):
        session = Session()
        handle(session, "nothing weekdays, nothing weekend afternoon, nothing weekend evening")
        handle(session, "nothing sunday")                       # only saturday morning is open
        handle(session, "gym, study")
        (gym_at,) = sessions(session, "gym")
        (study_at,) = sessions(session, "study")
        out = handle(session, f"move gym from saturday {gym_at[1]}am to saturday {study_at[1]}am")
        self.assertEqual(sessions(session, "gym"), [study_at])
        self.assertEqual(out.count("[M] gym"), 1)
        self.assertEqual(out.count("[M] study"), 1)             # study was displaced
        self.assertIn("cost: 6", out)                           # 3 for each of the two sessions


class TestAStarMatchesUcsOnTheMoveWeeks(unittest.TestCase):
    # runs the lines in one session, solving each plan with A* and again with UCS.
    def solve_both(self, lines):
        pairs = []

        def both(problem, h, node_limit=200_000):
            a = real_astar(problem, h, node_limit)
            u = real_astar(problem, zero_heuristic, node_limit)
            pairs.append((a.status, a.cost, u.status, u.cost))
            return a

        session = Session()
        with mock.patch("planner.astar", side_effect=both):
            for line in lines:
                handle(session, line)
        return pairs

    def test_every_move_week(self):
        weeks = {
            "fixed event moved onto a gym session": [
                "i have geometry class on monday at 9am for 2 hours",
                "gym 3 times, gym preferably mornings",
                "move geometry class from monday 9am to wednesday 7am"],
            "fixed event moved to free time": [
                "i have geometry class on monday at 9am for 2 hours", "gym 3 times",
                "move geometry class from monday 9am to tuesday 3pm"],
            "one of three gym sessions": [
                "gym 3 times, gym preferably mornings",
                "move gym from wednesday 7am to thursday 5pm"],
            "first gym session past the others": [
                "gym 3 times", "move gym from monday 7am to saturday 5pm"],
            "a chain of moves": [
                "gym 3 times, study 2 times", "move gym from monday 7am to saturday 5pm",
                "move gym from wednesday 7am to thursday 7am", "not tuesday morning"],
            "short form, one session": [
                "study, gym 2 times", "move study to tuesday 12pm"],
        }
        for name, lines in weeks.items():
            with self.subTest(week=name):
                pairs = self.solve_both(lines)
                self.assertTrue(pairs)
                for a_status, a_cost, u_status, u_cost in pairs:
                    self.assertEqual((a_status, a_cost), (u_status, u_cost))
                self.assertEqual(pairs[-1][0], "ok")


if __name__ == "__main__":
    unittest.main()
