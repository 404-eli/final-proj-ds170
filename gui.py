"""atesked window: the same planner as main.py, inside a small tkinter window.

run from the project root using python gui.py:
- top: a text box with Send (enter also sends), Reset, and Help buttons, a one line "try this" hint under it, and three template buttons that only fill the text box with a sentence to complete.
- left: the "how to talk to atesked" panel (always visible).
- middle: the week as a grid, 7 days x 15 hours, with a color legend.
- right: the rules understood from the last request.
- bottom: cost, nodes expanded, and runtime, or the error message in red.

this file only handles drawing things. planning goes through planner.plan(), the exact same function the command line uses, so the parser and search stay untouched.
"""

import re
import tkinter as tk

from display import BLOCKED_MARK, build_marks, render_stats
from help_text import (BLANK, EXAMPLES, PATTERNS, TEMPLATES, panel_text,
                       window_help)
from model import DAY_NAMES, FIRST_HOUR, HOURS_PER_DAY, NUM_DAYS, hour_label, to_slot
from planner import Session, plan

# cell colors by mark (the marks are the ones the text grid prints).
# an empty cell stays white; a task that didnt move is pale blue so it still stands out from an empty slot.
WHITE = "white"
COLORS = {
    "[F]": "#c8c8c8",         # fixed event: grey.
    "[N]": "#a6dba6",         # new: green.
    "[M]": "#ffbf6b",         # moved: orange.
    "":    "#cfe3f7",         # placed and unchanged: pale blue.
    BLOCKED_MARK: "#f6b8b8",  # blocked: light red.
}
LEGEND = [("fixed", "[F]"), ("new", "[N]"), ("moved", "[M]"),
          ("unchanged", ""), ("blocked", BLOCKED_MARK)]
LOCK = "\U0001F512"    # shows up in front of the name of a fixed event.
ERROR_COLOR = "#c00000"
HINT_COLOR = "#555555"
CELL_CHARS = 11        # width of one grid cell, in characters.
NAME_CHARS = 10        # longest name shown in a cell (a fixed event also shows the lock).

# the template buttons: (button text, key in help_text.TEMPLATES).
TEMPLATE_BUTTONS = [("+ Fixed event", "fixed"), ("+ Flexible task", "task"),
                    ("Move", "move")]
# the "try this" hint cycles through one example of every pattern after each good request.
HINTS = [EXAMPLES[key] for key, _, _ in PATTERNS]


# the main window. one Session holds the rules between requests, just like in main.py.
class App:
    # builds every widget once; the grid labels get saved in self.cells so we can recolor them after each request instead of rebuilding everything from scratch.
    def __init__(self, root, session=None):
        self.root = root
        self.session = session or Session()
        self.hint_index = 0
        root.title("AteSked")

        self.build_top(root)

        middle = tk.Frame(root, padx=6)
        middle.pack(fill="both", expand=True)
        self.build_help_panel(middle)
        week = tk.Frame(middle)
        week.pack(side="left", padx=(8, 0))
        self.cells = self.build_grid(week)
        self.build_legend(week)

        side = tk.LabelFrame(middle, text="Understood", padx=4, pady=4)
        side.pack(side="left", fill="both", expand=True, padx=(8, 0))
        self.understood = tk.Text(side, width=28, height=16, wrap="word", state="disabled")
        self.understood.pack(fill="both", expand=True)

        self.status = tk.Label(root, text="type a request above, or press Help.",
                               anchor="w", justify="left", padx=6, pady=6, wraplength=1100)
        self.status.pack(fill="x")
        self.set_hint(HINTS[0])
        self.draw_grid()

    # builds the text box with Send / Reset / Help, the hint under it, and the template buttons.
    def build_top(self, root):
        top = tk.Frame(root, padx=6, pady=6)
        top.pack(fill="x")
        self.entry = tk.Entry(top, width=60)
        self.entry.pack(side="left", fill="x", expand=True)
        self.entry.bind("<Return>", self.send)
        self.entry.bind("<Tab>", self.next_blank)
        self.entry.focus_set()
        tk.Button(top, text="Send", command=self.send).pack(side="left", padx=(6, 0))
        tk.Button(top, text="Reset", command=self.reset).pack(side="left", padx=(6, 0))
        tk.Button(top, text="Help", command=self.show_help).pack(side="left", padx=(6, 0))

        self.hint = tk.Label(root, anchor="w", padx=6, fg=HINT_COLOR)
        self.hint.pack(fill="x")

        templates = tk.Frame(root, padx=6, pady=4)
        templates.pack(fill="x")
        tk.Label(templates, text="fill in a sentence:").pack(side="left")
        for text, key in TEMPLATE_BUTTONS:
            tk.Button(templates, text=text,
                      command=lambda k=key: self.fill_template(k)).pack(side="left", padx=(6, 0))

    # builds the "how to talk to atesked" panel on the left: always visible and read only.
    def build_help_panel(self, parent):
        panel = tk.LabelFrame(parent, text="How to talk to AteSked", padx=4, pady=4)
        panel.pack(side="left", fill="y")
        text = tk.Text(panel, width=38, height=16, wrap="word", padx=4, pady=4)
        text.insert("1.0", panel_text())
        text.config(state="disabled")
        text.pack(fill="both", expand=True)
        self.help_panel = text

    # builds the 7 x 15 grid of labels, with day names on top and hours on the left. returns {slot: label} so a slot number finds its cell directly.
    def build_grid(self, parent):
        for day in range(NUM_DAYS):
            tk.Label(parent, text=DAY_NAMES[day], font=("TkDefaultFont", 9, "bold")
                     ).grid(row=0, column=day + 1)
        cells = {}
        for row in range(HOURS_PER_DAY):
            hour = FIRST_HOUR + row
            tk.Label(parent, text=hour_label(hour), width=5, anchor="e"
                     ).grid(row=row + 1, column=0)
            for day in range(NUM_DAYS):
                label = tk.Label(parent, width=CELL_CHARS, bg=WHITE, relief="ridge", bd=1)
                label.grid(row=row + 1, column=day + 1)
                cells[to_slot(day, hour)] = label
        return cells

    # draws a row of small colored boxes under the grid showing what each color means.
    def build_legend(self, parent):
        legend = tk.Frame(parent, pady=6)
        legend.grid(row=HOURS_PER_DAY + 1, column=0, columnspan=NUM_DAYS + 1, sticky="w")
        tk.Label(legend, text="legend:").pack(side="left")
        for text, mark in LEGEND:
            if mark == "[F]":
                text = f"{LOCK} {text}"
            tk.Label(legend, text=text, bg=COLORS[mark], relief="ridge", bd=1,
                     padx=6).pack(side="left", padx=3)
        tk.Label(legend, text="empty", bg=WHITE, relief="ridge", bd=1,
                 padx=6).pack(side="left", padx=3)

    # recolors every cell from the session's current plan.
    # build_marks gives {slot: (mark, name)} for the occupied slots, the exact same data the text grid uses; any slot not in it stays empty.
    # a fixed event (grey) gets a lock icon right in front of its name.
    def draw_grid(self):
        session = self.session
        marks = build_marks(session.fixed_events, session.blocks,
                            session.schedule or {}, session.previous, session.moved_events)
        for slot, label in self.cells.items():
            if slot not in marks:
                label.config(text="", bg=WHITE)
                continue
            mark, name = marks[slot]
            if mark == BLOCKED_MARK:
                text = BLOCKED_MARK
            elif mark == "[F]":
                text = f"{LOCK} {name[:NAME_CHARS - 2]}"
            else:
                text = name[:NAME_CHARS]
            label.config(text=text, bg=COLORS[mark])

    # replaces the text in the "understood" panel (one line per rule).
    def set_understood(self, lines):
        self.understood.config(state="normal")
        self.understood.delete("1.0", "end")
        self.understood.insert("1.0", "\n".join(lines))
        self.understood.config(state="disabled")

    # shows the status line; errors turn red, normal stats stay black.
    # newlines get turned into spaces so a long message wraps inside one label.
    def set_status(self, text, error=False):
        self.status.config(text=" ".join(text.split("\n")),
                           fg=ERROR_COLOR if error else "black")

    # updates the one-line hint right under the text box.
    def set_hint(self, example):
        self.hint.config(text=f"Try this: {example}")

    # after a parse error, grabs the parser's "Did you mean: ...?" line and makes it the new hint.
    def hint_from_error(self, message):
        found = re.search(r"Did you mean: (.*)\?", message)
        if found:
            self.set_hint(found.group(1))

    # drops a template sentence into the text box and highlights its first blank.
    # nothing gets sent yet: the user fills in the blanks and hits Send.
    def fill_template(self, key):
        self.entry.delete(0, "end")
        self.entry.insert(0, TEMPLATES[key])
        self.select_blank(0)

    # highlights the first blank at or after position start; returns false when none are left.
    def select_blank(self, start):
        at = self.entry.get().find(BLANK, start)
        if at < 0:
            return False
        self.entry.focus_set()
        self.entry.selection_range(at, at + len(BLANK))
        self.entry.icursor(at + len(BLANK))
        return True

    # pressing Tab jumps straight to the next blank; with no blanks left it moves focus normally.
    def next_blank(self, event=None):
        if self.select_blank(self.entry.index("insert")):
            return "break"
        return None

    # sends whatever is in the text box. the search can take a second, so the status line says "planning..." first. on success the box clears out; on any failure it keeps the text so you can fix it. a sentence that still has blanks wont get sent.
    def send(self, event=None):
        line = self.entry.get().strip()
        if not line:
            return
        if BLANK in line:
            self.set_status(f"fill in the blanks ({BLANK}) first, then press Send.", error=True)
            self.select_blank(0)
            return
        self.set_status("planning...")
        self.root.update_idletasks()
        outcome = plan(self.session, line)
        self.set_understood(outcome.understood or ["(nothing understood)"])
        if outcome.kind == "ok":
            self.entry.delete(0, "end")
            self.set_status(render_stats(self.session.result))
            self.hint_index = (self.hint_index + 1) % len(HINTS)
            self.set_hint(HINTS[self.hint_index])
        elif outcome.kind == "parse_error":
            self.set_status("sorry, I could not understand that. " + outcome.message,
                            error=True)
            self.hint_from_error(outcome.message)
        else:
            self.set_status(outcome.message, error=True)
        self.draw_grid()

    # wipes every rule clean, just like the "reset" command does.
    def reset(self):
        self.session.__init__()
        self.set_understood([])
        self.set_status("all rules cleared.")
        self.hint_index = 0
        self.set_hint(HINTS[0])
        self.draw_grid()

    # pops up a separate window with the full rules: every pattern with two examples, fixed vs flexible, the 7am-10pm limit, and what it cant understand.
    def show_help(self):
        window = tk.Toplevel(self.root)
        window.title("AteSked help")
        scroll = tk.Scrollbar(window)
        text = tk.Text(window, width=90, height=34, wrap="word", padx=8, pady=8,
                       yscrollcommand=scroll.set)
        scroll.config(command=text.yview)
        text.insert("1.0", window_help())
        text.config(state="disabled")
        scroll.pack(side="right", fill="y")
        text.pack(side="left", fill="both", expand=True)


def main():
    root = tk.Tk()
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()