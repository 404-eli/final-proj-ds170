"""tests for the window-only parts of help_text.py (run: python -m unittest tests.test_help_text).

the command-line help (pattern_help, help_text) must not change; test_main.py
covers it. these check the extra pieces the window uses.
"""

import unittest

from help_text import (BLANK, CANNOT_UNDERSTAND, EXAMPLES, FIXED_VS_FLEXIBLE,
                       HELP_EXAMPLES, LIMITS, NOTES, PATTERNS, TEMPLATES,
                       help_text, panel_text, pattern_help, window_help)
from parser.parser import parse
from planner import Session, plan


class TestWindowHelp(unittest.TestCase):
    def test_every_pattern_has_two_examples_and_the_first_is_the_table_one(self):
        self.assertEqual(set(HELP_EXAMPLES), {key for key, _, _ in PATTERNS})
        for key, _, _ in PATTERNS:
            self.assertEqual(len(HELP_EXAMPLES[key]), 2, key)
            self.assertEqual(HELP_EXAMPLES[key][0], EXAMPLES[key])

    def test_every_help_example_parses(self):
        for key, examples in HELP_EXAMPLES.items():
            for example in examples:
                with self.subTest(example=example):
                    self.assertTrue(parse(example))

    def test_every_help_example_plans_after_a_class_and_gym_are_in(self):
        for key, examples in HELP_EXAMPLES.items():
            for example in examples:
                with self.subTest(example=example):
                    session = Session()
                    plan(session, "i have geometry class on monday at 9am for 2 hours")
                    plan(session, "gym 3 times, study, gym preferably mornings")
                    self.assertIn(plan(session, example).kind, ("ok", "refused"))

    def test_window_help_has_every_section(self):
        text = window_help()
        for key, what, _ in PATTERNS:
            self.assertIn(what, text)
            for example in HELP_EXAMPLES[key]:
                self.assertIn(example, text)
        for part in (*NOTES, *FIXED_VS_FLEXIBLE, *LIMITS, *CANNOT_UNDERSTAND):
            self.assertIn(part, text)
        self.assertNotIn("commands:", text)

    def test_panel_text_has_one_example_per_pattern_and_the_notes(self):
        text = panel_text()
        for _, what, examples in PATTERNS:
            self.assertIn(what, text)
            self.assertIn(examples[0], text)
        for note in NOTES:
            self.assertIn(note, text)


class TestTemplates(unittest.TestCase):
    def test_templates_have_blanks_and_fill_into_sentences_that_parse(self):
        fills = {"fixed": ["geometry", "monday", "9am", "2"],
                 "task": ["gym", "3", "2"],
                 "move": ["gym", "friday", "7am", "friday", "5pm"]}
        for key, template in TEMPLATES.items():
            with self.subTest(key=key):
                self.assertEqual(template.count(BLANK), len(fills[key]))
                sentence = template
                for word in fills[key]:
                    sentence = sentence.replace(BLANK, word, 1)
                self.assertTrue(parse(sentence), sentence)

    def test_a_template_with_its_blanks_still_in_it_is_not_a_valid_request(self):
        # the window does not send these (it says to fill the blanks first),
        # and even if one got through the parser would reject it.
        for key, template in TEMPLATES.items():
            with self.subTest(key=key):
                self.assertEqual(plan(Session(), template).kind, "parse_error")


class TestCommandLineHelpIsUnchanged(unittest.TestCase):
    def test_help_text_is_the_table_notes_and_commands_only(self):
        self.assertEqual(help_text(), pattern_help() + "\n\ncommands: show, reset, help, quit")
        self.assertNotIn("what AteSked can't understand", help_text())
        for _, _, examples in PATTERNS:
            self.assertIn(", ".join(examples), pattern_help())


if __name__ == "__main__":
    unittest.main()
