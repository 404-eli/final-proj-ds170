"""tests for parser/parser.py (run from project root: python -m unittest tests.test_parser)."""

import unittest

from help_text import PATTERNS
from model import (Block, FixedEvent, Move, Pin, Preference, Reject, Task,
                   hour_range, to_slot)
from parser.parser import ParseError, RuleError, parse
from tests.parser_cases import CASES

DAYS = range(7)


# slots for hours [start, end) on every day of the week.
def every_day(start, end):
    return frozenset().union(*(hour_range(d, start, end) for d in DAYS))


class TestTasks(unittest.TestCase):
    def test_defaults(self):
        self.assertEqual(parse("gym"), [Task("gym", 1, 1)])

    def test_count(self):
        self.assertEqual(parse("gym three times"), [Task("gym", 1, 3)])
        self.assertEqual(parse("gym 3 times"), [Task("gym", 1, 3)])

    def test_duration(self):
        self.assertEqual(parse("study for 2 hours"), [Task("study", 2, 1)])
        self.assertEqual(parse("study for 1 hour"), [Task("study", 1, 1)])

    def test_count_and_duration(self):
        self.assertEqual(parse("study two times for three hours"), [Task("study", 3, 2)])

    def test_multi_word_name(self):
        self.assertEqual(parse("study group 2 times"), [Task("study group", 1, 2)])

    def test_name_may_start_with_do(self):
        self.assertEqual(parse("do laundry"), [Task("do laundry", 1, 1)])


class TestBlocksAndRejects(unittest.TestCase):
    def test_nothing_after(self):
        self.assertEqual(parse("nothing after 9pm"), [Block(every_day(21, 22))])

    def test_no_before(self):
        self.assertEqual(parse("no before 9am"), [Block(every_day(7, 9))])

    def test_whole_day_and_part(self):
        self.assertEqual(parse("free sunday"), [Block(hour_range(6, 7, 22))])
        self.assertEqual(parse("no friday evening"), [Block(hour_range(4, 17, 22))])

    def test_day_with_bound(self):
        self.assertEqual(parse("nothing tuesday after 6pm"), [Block(hour_range(1, 18, 22))])

    def test_part_alone_is_every_day(self):
        self.assertEqual(parse("no mornings"), [Block(every_day(7, 12))])

    def test_group_days(self):
        weekend = hour_range(5, 7, 22) | hour_range(6, 7, 22)
        self.assertEqual(parse("nothing weekend"), [Block(weekend)])
        weekday_mornings = frozenset().union(*(hour_range(d, 7, 12) for d in range(5)))
        self.assertEqual(parse("no weekdays morning"), [Block(weekday_mornings)])

    def test_do_not_schedule_anything(self):
        self.assertEqual(parse("do not schedule anything after 9pm"),
                         [Block(every_day(21, 22))])

    def test_reject(self):
        self.assertEqual(parse("not tuesday morning"), [Reject(hour_range(1, 7, 12))])

    def test_rounded_time(self):
        self.assertEqual(parse("nothing after 8:30pm"), [Block(every_day(21, 22))])


class TestPreferencesAndFixed(unittest.TestCase):
    def test_preference(self):
        self.assertEqual(parse("gym preferably mornings"),
                         [Preference("gym", every_day(7, 12), 2)])

    def test_preference_with_day(self):
        self.assertEqual(parse("study preferably monday afternoon"),
                         [Preference("study", hour_range(0, 12, 17), 2)])

    def test_fixed_event(self):
        got = parse("i have class on monday at 9am for 2 hours")
        self.assertEqual(got, [FixedEvent("class", [to_slot(0, 9), to_slot(0, 10)])])

    def test_fixed_default_duration(self):
        self.assertEqual(parse("I have lab on Wed at 1pm"),
                         [FixedEvent("lab", [to_slot(2, 13)])])

    def test_fixed_on_several_days(self):
        got = parse("i have standup on weekdays at 9am")
        self.assertEqual(got, [FixedEvent("standup", [to_slot(d, 9) for d in range(5)])])


class TestRequests(unittest.TestCase):
    def test_example_request(self):
        got = parse("gym three times, nothing after 9pm, gym preferably mornings")
        self.assertEqual(got, [Task("gym", 1, 3), Block(every_day(21, 22)),
                               Preference("gym", every_day(7, 12), 2)])

    def test_and_separator(self):
        self.assertEqual(parse("gym and study"), [Task("gym"), Task("study")])

    def test_mixed_case_and_punctuation(self):
        self.assertEqual(parse("Gym 2 Times, Not Tuesday Morning!"),
                         [Task("gym", 1, 2), Reject(hour_range(1, 7, 12))])


class TestErrors(unittest.TestCase):
    # parse the text, expect a ParseError, and return it for inspection.
    def fail(self, text):
        with self.assertRaises(ParseError) as caught:
            parse(text)
        return caught.exception

    def test_error_names_the_token(self):
        err = self.fail("gym 3 hours")
        self.assertEqual(err.token.text, "hours")
        self.assertIn("'hours'", str(err))
        self.assertIn("position 6", str(err))

    def test_end_of_input_errors(self):
        for text in ["", "gym,", "gym and", "nothing", "gym preferably",
                     "gym three", "gym for", "not", "i have class on monday at"]:
            with self.subTest(text=text):
                self.assertIsNone(self.fail(text).token)

    def test_cannot_start_a_clause(self):
        for text in ["9pm", "monday", "after 9pm", "morning", "before"]:
            with self.subTest(text=text):
                self.assertEqual(self.fail(text).token.text, text)

    def test_bad_time_expressions(self):
        self.assertEqual(self.fail("nothing gym").token.text, "gym")
        self.assertEqual(self.fail("nothing after gym").token.text, "gym")
        self.assertEqual(self.fail("nothing after 9").token.text, "9")

    def test_leftover_tokens(self):
        self.assertEqual(self.fail("nothing after 9pm gym").token.text, "gym")
        self.assertEqual(self.fail("gym 3 times 4").token.text, "4")

    def test_fixed_event_must_follow_the_grammar(self):
        self.assertEqual(self.fail("i have class monday at 9am").token.text, "monday")
        self.assertEqual(self.fail("i class on monday at 9am").token.text, "class")
        self.assertEqual(self.fail("i have class on monday at 9").token.text, "9")

    def test_fixed_event_must_fit_the_grid(self):
        self.assertEqual(self.fail("i have class on monday at 6am").token.text, "6am")
        self.assertEqual(self.fail("i have class on monday at 9pm for 2 hours").token.text, "2")
        self.assertEqual(self.fail("i have class on monday at 10pm").token.text, "10pm")
        self.assertIsInstance(self.fail("i have class on monday at 6am"), RuleError)

    def test_separator_without_clause(self):
        self.assertEqual(self.fail("gym, , study").token.text, ",")

    def test_two_days_need_a_separator(self):
        self.assertEqual(self.fail("nothing monday tuesday").token.text, "tuesday")

    def test_do_not_schedule_must_be_complete(self):
        self.assertEqual(self.fail("do not schedule after 9pm").token.text, "not")


class TestMove(unittest.TestCase):
    def test_both_word_orders_and_both_time_spellings(self):
        expected = [Pin("gym", None, [to_slot(1, 12)])]
        for text in ["move gym to tuesday 12pm", "move gym to tuesday 12 pm",
                     "gym move to tuesday 12pm", "gym move to tuesday 12 pm",
                     "Move Gym To Tue 12PM"]:
            with self.subTest(text=text):
                self.assertEqual(parse(text), expected)

    def test_part_of_day_gives_every_slot_in_it(self):
        self.assertEqual(parse("move gym to friday evening"),
                         [Pin("gym", None, hour_range(4, 17, 22))])

    def test_move_in_a_longer_request(self):
        self.assertEqual(parse("study 2 times and move gym to monday 8am, nothing after 9pm"),
                         [Task("study", 1, 2), Pin("gym", None, [to_slot(0, 8)]),
                          Block(every_day(21, 22))])

    def test_move_errors_name_the_token(self):
        for text, bad in [("move gym tuesday 12pm", "tuesday"), ("move gym to 12pm", "12pm"),
                          ("move gym to weekend 12pm", "weekend"),
                          ("move gym to tuesday 10pm", "10pm"),
                          ("move gym to tuesday gym", "gym")]:
            with self.subTest(text=text):
                with self.assertRaises(ParseError) as caught:
                    parse(text)
                self.assertEqual(caught.exception.token.text, bad)


class TestNamedFixedEvents(unittest.TestCase):
    def test_multi_word_name_with_class_in_it(self):
        self.assertEqual(parse("i have geometry class on monday at 9am for 2 hours"),
                         [FixedEvent("geometry class", [to_slot(0, 9), to_slot(0, 10)])])

    def test_class_is_optional(self):
        self.assertEqual(parse("i have org meeting on friday at 3pm"),
                         [FixedEvent("org meeting", [to_slot(4, 15)])])

    def test_both_time_spellings(self):
        self.assertEqual(parse("i have lab on friday at 12 pm"), parse("i have lab on friday at 12pm"))

    def test_a_comma_before_for_stays_in_the_clause(self):
        self.assertEqual(parse("i have lab on friday at 3pm, for 2 hours"),
                         [FixedEvent("lab", [to_slot(4, 15), to_slot(4, 16)])])
        self.assertEqual(parse("gym 3 times, for 2 hours"), [Task("gym", 2, 3)])
        self.assertEqual(parse("gym, for 2 hours, nothing after 9pm"),
                         [Task("gym", 2, 1), Block(every_day(21, 22))])

    def test_a_comma_before_anything_else_still_starts_a_new_clause(self):
        self.assertEqual(parse("gym, study"), [Task("gym", 1, 1), Task("study", 1, 1)])

    def test_not_with_a_day_and_a_time_is_a_reject(self):
        self.assertEqual(parse("not tuesday 3pm"), [Reject([to_slot(1, 15)])])
        self.assertEqual(parse("nothing weekdays 9am"),
                         [Block(frozenset(to_slot(d, 9) for d in range(5)))])

    def test_not_gives_a_reject_and_nothing_gives_a_block(self):
        self.assertIsInstance(parse("not tuesday morning")[0], Reject)
        self.assertNotIsInstance(parse("nothing tuesday morning")[0], Reject)
        self.assertIsInstance(parse("not tuesday morning")[0], Block)     # a kind of block


class TestTimeLimitMessages(unittest.TestCase):
    def message(self, text):
        with self.assertRaises(RuleError) as caught:
            parse(text)
        return str(caught.exception)

    def test_event_ending_after_ten_pm(self):
        self.assertEqual(self.message("i have geometry class on monday at 9pm for 2 hours"),
                         "geometry class would end at 11pm; the day ends at 10pm.")
        self.assertEqual(self.message("i have lab on friday at 10pm"),
                         "lab would end at 11pm; the day ends at 10pm.")

    def test_event_starting_before_seven_am(self):
        self.assertEqual(self.message("i have lab on friday at 6am"), "the day starts at 7am.")

    def test_move_targets_use_the_same_words(self):
        self.assertEqual(self.message("move gym from monday 9am to tuesday 5am"),
                         "the day starts at 7am.")
        self.assertEqual(self.message("move gym from monday 9am to friday 9pm for 2 hours"),
                         "gym would end at 11pm; the day ends at 10pm.")
        self.assertEqual(self.message("move gym to tuesday 6am"), "the day starts at 7am.")

    def test_these_messages_have_no_could_not_parse_and_no_hint(self):
        text = self.message("i have geometry class on monday at 9pm for 2 hours")
        self.assertNotIn("could not parse", text)
        self.assertNotIn("Did you mean", text)

    def test_a_long_event_ending_next_day_says_so(self):
        self.assertIn("the next day", self.message("i have lab on friday at 9pm for 10 hours"))


class TestFullMove(unittest.TestCase):
    def test_without_and_with_a_length(self):
        self.assertEqual(parse("move geometry class from monday 9am to tuesday 3pm"),
                         [Move("geometry class", 0, 9, 1, 15, None)])
        self.assertEqual(parse("move geometry class from monday 9am to tuesday 3pm for 3 hours"),
                         [Move("geometry class", 0, 9, 1, 15, 3)])

    def test_comma_before_for_and_12_pm(self):
        self.assertEqual(parse("move lab from friday 12 pm to saturday 12pm, for 2 hours"),
                         [Move("lab", 4, 12, 5, 12, 2)])

    def test_the_move_can_share_a_request(self):
        self.assertEqual(parse("move gym from monday 7am to sunday 9pm, nothing after 9pm"),
                         [Move("gym", 0, 7, 6, 21, None), Block(every_day(21, 22))])

    def test_errors_name_the_token(self):
        for text, bad in [("move gym tuesday 3pm", "tuesday"),
                          ("move gym from monday 9am to tuesday", None),
                          ("move gym from monday to tuesday 3pm", "to"),
                          ("move gym from weekdays 9am to tuesday 3pm", "weekdays"),
                          ("gym move from monday 9am to tuesday 3pm", "from")]:
            with self.subTest(text=text):
                with self.assertRaises(ParseError) as caught:
                    parse(text)
                token = caught.exception.token
                self.assertEqual(token.text if token else None, bad)

    def test_a_move_with_no_from_suggests_the_full_form(self):
        with self.assertRaises(ParseError) as caught:
            parse("move geometry class tuesday 3pm")
        self.assertIn("expected 'from' or 'to'", str(caught.exception))
        self.assertIn("move geometry class from monday 9am to tuesday 3pm", str(caught.exception))


class TestDidYouMean(unittest.TestCase):
    # the full text of the error for a sentence that must fail.
    def message(self, text):
        with self.assertRaises(ParseError) as caught:
            parse(text)
        return str(caught.exception)

    def test_position_info_is_kept_and_one_line_is_added(self):
        lines = self.message("gym tuesday").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("could not parse at 'tuesday' (position 4)", lines[0])
        self.assertTrue(lines[1].startswith("Did you mean:"))

    def test_after_a_name_it_offers_task_preference_and_move(self):
        text = self.message("gym tuesday")
        for example in ["gym 3 times", "gym preferably mornings",
                        "move geometry class from monday 9am to tuesday 3pm"]:
            self.assertIn(f'"{example}"', text)

    def test_the_old_failing_sentence_now_works_and_a_near_miss_suggests_move(self):
        self.assertEqual(parse("gym move to tuesday 12 pm"),
                         [Pin("gym", None, [to_slot(1, 12)])])
        self.assertIn('Did you mean: "move geometry class from monday 9am to tuesday 3pm"?',
                      self.message("gym move tuesday 12pm"))

    def test_each_clause_suggests_its_own_pattern(self):
        for text, example in [("nothing gym", "nothing after 9pm"),
                              ("not gym", "not tuesday morning"),
                              ("i have class monday at 9am",
                               "i have geometry class on monday at 9am for 2 hours"),
                              ("gym preferably", "gym preferably mornings"),
                              ("move gym to", "move geometry class from monday 9am to tuesday 3pm")]:
            with self.subTest(text=text):
                self.assertIn(f'Did you mean: "{example}"?', self.message(text))

    def test_every_example_in_the_help_table_is_a_sentence_the_parser_accepts(self):
        for _, _, examples in PATTERNS:
            for example in examples:
                with self.subTest(example=example):
                    self.assertTrue(parse(example))


class TestCaseList(unittest.TestCase):
    # every sentence in parser_cases.py: expected rules, or rejection.
    def test_cases(self):
        self.assertGreaterEqual(len(CASES), 15)
        self.assertGreaterEqual(sum(1 for _, rules in CASES if rules is None), 3)
        for text, expected in CASES:
            with self.subTest(text=text):
                if expected is None:
                    with self.assertRaises(ParseError):
                        parse(text)
                else:
                    self.assertEqual(parse(text), expected)


if __name__ == "__main__":
    unittest.main()
