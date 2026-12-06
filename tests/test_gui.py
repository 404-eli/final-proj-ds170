"""tests for gui.py (run: python -m unittest tests.test_gui).

these build the real window (hidden) and drive it the way a user would: put
text in the box, press send, then read the colors and texts of the widgets.
they are skipped when tkinter cannot open a display.
"""

import tkinter as tk
import unittest

import gui
from gui import COLORS, ERROR_COLOR, App
from model import DAY_NAMES, to_slot

DEMO = ["i have class on monday at 9am for 2 hours",
        "study preferably mornings, gym preferably afternoons",
        "gym, study for 2 hours, nothing after 9pm",
        "gym 3 times",
        "move gym from monday 12pm to tuesday 12pm"]


class GuiCase(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display available for tkinter")
        self.root.withdraw()
        self.app = App(self.root)
        self.addCleanup(self.root.destroy)

    # type a request into the box and press send.
    def send(self, line):
        self.app.entry.delete(0, "end")
        self.app.entry.insert(0, line)
        self.app.send()

    def color(self, day, hour):
        return self.app.cells[to_slot(day, hour)].cget("bg")

    def text(self, day, hour):
        return self.app.cells[to_slot(day, hour)].cget("text")

    def understood(self):
        return self.app.understood.get("1.0", "end").strip()

    def status(self):
        return self.app.status.cget("text")

    def is_error(self):
        return str(self.app.status.cget("fg")) == ERROR_COLOR


class TestWindow(GuiCase):
    def test_starts_with_an_empty_105_cell_grid(self):
        self.assertEqual(len(self.app.cells), 7 * 15)
        self.assertTrue(all(c.cget("bg") == "white" and c.cget("text") == ""
                            for c in self.app.cells.values()))
        self.assertEqual(len(DAY_NAMES), 7)

    def test_return_key_is_bound_to_send(self):
        self.assertTrue(self.app.entry.bind("<Return>"))

    def test_legend_colors_are_all_different(self):
        self.assertEqual(len(set(COLORS.values()) | {"white"}), len(COLORS) + 1)


class TestDemoInputs(GuiCase):
    def test_fixed_event_is_grey_with_zero_cost(self):
        self.send(DEMO[0])
        self.assertEqual((self.color(0, 9), self.text(0, 9)), (COLORS["[F]"], "class"))
        self.assertEqual(self.color(0, 10), COLORS["[F]"])         # 2 hours long
        self.assertEqual(self.color(0, 11), "white")
        self.assertIn("cost: 0   nodes expanded: 0", self.status())
        self.assertFalse(self.is_error())
        self.assertIn("fixed event: class", self.understood())
        self.assertEqual(self.app.entry.get(), "")                  # cleared on success

    def test_preferences_alone_place_nothing(self):
        self.send(DEMO[0])
        self.send(DEMO[1])
        self.assertIn("preference: study preferably", self.understood())
        self.assertIn("preference: gym preferably", self.understood())
        placed = [c for c in self.app.cells.values() if c.cget("bg") != "white"]
        self.assertEqual(len(placed), 2)                            # only the class

    def test_new_tasks_are_green_and_the_9pm_row_is_blocked(self):
        for line in DEMO[:3]:
            self.send(line)
        for hour in (7, 8):
            self.assertEqual((self.color(0, hour), self.text(0, hour)),
                             (COLORS["[N]"], "study"))
        self.assertEqual((self.color(0, 12), self.text(0, 12)), (COLORS["[N]"], "gym"))
        for day in range(7):
            self.assertEqual((self.color(day, 21), self.text(day, 21)), (COLORS["x"], "x"))
            self.assertEqual(self.color(day, 20), "white")          # 8pm is not blocked
        self.assertIn("cost: 0   nodes expanded: 2", self.status())

    def test_gym_3_times_keeps_old_cells_blue_and_adds_green_ones(self):
        for line in DEMO[:4]:
            self.send(line)
        self.assertEqual(self.color(0, 12), COLORS[""])             # did not move
        self.assertEqual(self.color(0, 7), COLORS[""])              # study did not move
        self.assertEqual(self.color(2, 12), COLORS["[N]"])          # Wed
        self.assertEqual(self.color(4, 12), COLORS["[N]"])          # Fri
        self.assertEqual(self.color(0, 9), COLORS["[F]"])
        self.assertIn("cost: 0   nodes expanded: 4", self.status())
        self.assertIn("flexible task: gym, 3 times", self.understood())

    def test_move_turns_one_cell_orange(self):
        for line in DEMO:
            self.send(line)
        self.assertEqual((self.color(1, 12), self.text(1, 12)), (COLORS["[M]"], "gym"))
        orange = [c for c in self.app.cells.values() if c.cget("bg") == COLORS["[M]"]]
        self.assertEqual(len(orange), 1)
        self.assertEqual(self.color(0, 12), "white")                # Monday's session left
        self.assertIn("cost: 4", self.status())
        self.assertIn("move: gym from Mon 12pm to Tue 12pm", self.understood())


class TestMovedFixedEvent(GuiCase):
    def test_a_moved_fixed_event_is_orange_and_turns_grey_again_next_request(self):
        self.send("i have geometry class on monday at 9am for 2 hours")
        self.send("move geometry class from monday 9am to tuesday 3pm")
        self.assertEqual((self.color(1, 15), self.text(1, 15)), (COLORS["[M]"], "geometry c"))
        self.assertEqual(self.color(0, 9), "white")
        self.assertIn("move: geometry class from Mon 9am to Tue 3pm", self.understood())
        self.send("gym")
        self.assertEqual(self.color(1, 15), COLORS["[F]"])

    def test_refusing_a_block_on_a_fixed_event_is_red_and_changes_nothing(self):
        self.send("i have geometry class on monday at 9am for 2 hours")
        self.send("not monday morning")
        self.assertTrue(self.is_error())
        self.assertIn("geometry class is fixed", self.status())
        self.assertEqual(self.color(0, 9), COLORS["[F]"])
        self.assertEqual(self.color(0, 8), "white")


class TestErrors(GuiCase):
    def setUp(self):
        super().setUp()
        self.send("gym 3 times")
        self.before = {s: (c.cget("bg"), c.cget("text")) for s, c in self.app.cells.items()}

    def grid(self):
        return {s: (c.cget("bg"), c.cget("text")) for s, c in self.app.cells.items()}

    def test_parse_error_is_red_with_the_hint_and_keeps_the_text(self):
        self.send("gym move tuesday 12pm")
        self.assertTrue(self.is_error())
        self.assertIn("Did you mean", self.status())
        self.assertIn("move geometry class from monday 9am to tuesday 3pm", self.status())
        self.assertEqual(self.app.entry.get(), "gym move tuesday 12pm")
        self.assertEqual(self.grid(), self.before)

    def test_impossible_week_is_red_and_the_grid_is_unchanged(self):
        self.send("gym 8 times")
        self.assertTrue(self.is_error())
        self.assertIn("no schedule can satisfy", self.status())
        self.assertEqual(self.grid(), self.before)

    def test_unknown_task_to_move_is_red(self):
        self.send("move study to tuesday 12pm")
        self.assertTrue(self.is_error())
        self.assertIn("there is no task called 'study'", self.status())
        self.assertEqual(self.grid(), self.before)

    def test_search_limit_is_red(self):
        original = gui.plan
        gui.plan = lambda session, line: original(session, line, node_limit=1)
        self.addCleanup(setattr, gui, "plan", original)
        self.send("study 2 times, read 2 times")
        self.assertTrue(self.is_error())
        self.assertIn("search limit reached", self.status())
        self.assertEqual(self.grid(), self.before)

    def test_next_good_request_turns_the_status_black_again(self):
        self.send("gym 8 times")
        self.send("study")
        self.assertFalse(self.is_error())
        self.assertIn("cost:", self.status())


class TestButtons(GuiCase):
    def test_reset_clears_the_grid_and_the_rules(self):
        self.send("gym 3 times")
        self.app.reset()
        self.assertTrue(all(c.cget("bg") == "white" for c in self.app.cells.values()))
        self.assertEqual(self.understood(), "")
        self.assertEqual(self.app.session.tasks, {})
        self.send("study")                                          # works again from scratch
        self.assertEqual(self.color(0, 7), COLORS["[N]"])

    def test_help_window_shows_the_pattern_table(self):
        self.app.show_help()
        window = next(w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel))
        text = next(w for w in window.winfo_children() if isinstance(w, tk.Text))
        content = text.get("1.0", "end")
        self.assertIn("move geometry class from monday 9am to tuesday 3pm", content)
        self.assertIn("gym 3 times, nothing after 9pm", content)
        self.assertNotIn("commands:", content)


if __name__ == "__main__":
    unittest.main()
