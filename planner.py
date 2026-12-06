"""the planning step for atesked, shared by main.py (terminal) and gui.py (window).

plan(session, line) takes one typed request, updates the session if the request
can be applied, and returns an Outcome describing what happened. it prints
nothing, so each front end can show the result its own way.

two kinds of items
------------------
    fixed event    has a name, a day, a start time and a length. the search never
                   moves it. only a move request changes it.
    flexible task  has a name, a length and a count. the search chooses where each
                   session goes and may move it when the plan is re-made.
"""

from dataclasses import dataclass, field

from display import describe_rule, describe_slots, render_stats
from model import (DAY_FULL, Block, FixedEvent, Move, Pin, Preference, Task,
                   day_of, from_slot, hour_label, to_slot)
from parser.parser import ParseError, RuleError, day_limit_message, parse
from search.astar import astar
from search.heuristic import make_heuristic
from search.problem import NODE_LIMIT, build_problem


# everything the planner remembers between requests.
# tasks is a dict by name, so asking for "gym" again replaces the old gym
# request instead of adding a second one. schedule is the current plan
# ({copy: start_slot}) and previous is the plan before the latest request; the
# grid compares the two to mark moved and new items. pins holds the moves of
# single sessions, keyed by (task name, copy number). moved_events lists the
# fixed events the latest request moved, so the grid can mark them [M].
@dataclass
class Session:
    tasks: dict = field(default_factory=dict)
    fixed_events: list = field(default_factory=list)
    blocks: list = field(default_factory=list)
    preferences: list = field(default_factory=list)
    pins: dict = field(default_factory=dict)
    moved_events: list = field(default_factory=list)
    schedule: dict = None
    previous: dict = None
    result: object = None


# what plan() found out about one request, as data, so the command line and
# the gui can each present it their own way.
#   kind        "ok" (applied), "parse_error" (not understood) or "refused"
#               (understood, but not applied)
#   understood  one labelled sentence per parsed rule, empty when parsing failed
#   message     why the request failed (empty when kind is "ok"); for a parse
#               error this is the parser's own message with its "did you mean" hint
@dataclass
class Outcome:
    kind: str
    understood: list = field(default_factory=list)
    message: str = ""


# raised inside plan() when a rule cannot be applied; the text is shown to the user.
class Refusal(Exception):
    pass


# ------------------------------------------------------------------ wording

# a slot as "Tuesday 3pm", for messages.
def when(slot):
    day, hour = from_slot(slot)
    return f"{DAY_FULL[day]} {hour_label(hour)}"


# a slot as "tuesday 3pm", the way the user would type it.
def typed(slot):
    return when(slot).lower()


# the first slot of a fixed event on the same day as `slot`.
def run_start(event, slot):
    return min(s for s in event.slots if day_of(s) == day_of(slot))


# the sentence that tells the user how to change a fixed event, with the
# "from" part filled in from where the event is now.
def fixed_message(event, slot):
    return (f"{event.name} is fixed. To change it, type: "
            f"move {event.name} from {typed(run_start(event, slot))} to <day> <time>")


# ----------------------------------------------------------- the working copy

# a copy of the session's rules that one request changes. the session itself is
# only touched when the whole request has been planned, so a request that fails
# (clash, impossible week, search limit) leaves nothing half-updated.
#   layout   {task name: its sessions as (slot now, slot in the old plan) pairs,
#            sorted by slot now}. copies of a task are numbered in day order, so
#            the nth pair is copy n.
#   relaid   names of tasks whose layout a move changed
@dataclass
class Draft:
    tasks: dict
    fixed: list
    blocks: list
    prefs: list
    pins: dict
    layout: dict
    moved: list = field(default_factory=list)
    relaid: set = field(default_factory=set)

    @classmethod
    def of(cls, session):
        layout = {}
        for copy, start in (session.schedule or {}).items():
            layout.setdefault(copy.task_name, []).append((start, start))
        return cls(dict(session.tasks), list(session.fixed_events), list(session.blocks),
                   list(session.preferences), dict(session.pins),
                   {name: sorted(pairs) for name, pairs in layout.items()})

    # the slots a task's sessions have now, in copy order.
    def starts(self, name):
        return [now for now, _ in self.layout.get(name, [])]

    # the old schedule the search should compare with. copies are kept in day
    # order, so moving one session can change the copy numbers of the others.
    # for a task that was moved, the old schedule is rebuilt in the new copy
    # order, each copy holding the slot its session came from. so the move
    # penalty is charged to the session that was moved, and to any session the
    # re-plan then displaces, but not to the ones that simply changed number.
    def old_schedule(self, session):
        if session.schedule is None:
            return None
        old = dict(session.schedule)
        for copy in old:
            if copy.task_name in self.relaid:
                old[copy] = self.layout[copy.task_name][copy.number - 1][1]
        return old


# ------------------------------------------------------------ applying rules

# add one parsed rule to the draft, or raise Refusal saying why not.
def apply_rule(draft, rule):
    if isinstance(rule, Task):
        add_task(draft, rule)
    elif isinstance(rule, FixedEvent):
        add_fixed_event(draft, rule)
    elif isinstance(rule, Block):                    # also Reject, which is a Block
        add_block(draft, rule)
    elif isinstance(rule, Preference):
        if rule not in draft.prefs:
            draft.prefs.append(rule)
    elif isinstance(rule, Pin):
        add_short_move(draft, rule)
    elif isinstance(rule, Move):
        apply_move(draft, rule)


# a task replaces an earlier task with the same name. if its count or length
# changed, the copy numbers no longer mean the same sessions, so its old moves
# are dropped.
def add_task(draft, task):
    old = draft.tasks.get(task.name)
    if old is not None and (old.count, old.duration) != (task.count, task.duration):
        draft.pins = {key: pin for key, pin in draft.pins.items() if key[0] != task.name}
    draft.tasks[task.name] = task


# a fixed event may not overlap another fixed event: the clash is named. the
# same event typed twice is just ignored. two events may share a name (a class
# on monday and another on wednesday).
def add_fixed_event(draft, event):
    if event in draft.fixed:
        return
    for other in draft.fixed:
        shared = event.slots & other.slots
        if shared:
            raise Refusal(f"{event.name} overlaps {other.name} (fixed) on "
                          f"{when(min(shared))}.")
    draft.fixed.append(event)


# a block or reject may not cover a fixed event. the message says how to move
# the event first. an identical block already there is not added twice.
def add_block(draft, block):
    for event in draft.fixed:
        shared = block.slots & event.slots
        if shared:
            raise Refusal(fixed_message(event, min(shared)))
    if block not in draft.blocks:
        draft.blocks.append(block)


# the short form "move gym to tuesday 12pm" works for a task with one session.
# a task with several sessions needs the full form to say which one; a fixed
# event needs the full form too.
def add_short_move(draft, pin):
    name = pin.task_name
    task = draft.tasks.get(name)
    if task is None:
        for event in draft.fixed:
            if event.name == name:
                raise Refusal(fixed_message(event, min(event.slots)))
        raise Refusal(f"there is no task called '{name}' to move. add it first "
                      f"(for example: {name} 3 times).")
    if task.count > 1:
        sessions = draft.starts(name)
        example = typed(sessions[0]) if sessions else "<day> <time>"
        raise Refusal(f"{name} has {task.count} sessions, so say which one to move: "
                      f"move {name} from {example} to <day> <time>")
    draft.pins[(name, 1)] = Pin(name, 1, pin.slots)


# the slot for a (day, hour), or None if that hour is not on the 7am-10pm grid.
def slot_or_none(day, hour):
    try:
        return to_slot(day, hour)
    except ValueError:
        return None


# "move X from <day> <time> to <day> <time> [for n hours]".
# step 1 finds the item called X that covers the "from" time: a fixed event
# first, then a session of a flexible task. none found -> "There's no X on
# Monday at 9am."
def apply_move(draft, move):
    start = slot_or_none(move.from_day, move.from_hour)
    if start is not None:
        for event in draft.fixed:
            if event.name == move.name and start in event.slots:
                return move_fixed_event(draft, event, move)
        task = draft.tasks.get(move.name)
        if task is not None:
            for session_start in draft.starts(move.name):
                if session_start <= start < session_start + task.duration:
                    return move_task_session(draft, task, session_start, move)
    raise Refusal(f"There's no {move.name} on {DAY_FULL[move.from_day]} at "
                  f"{hour_label(move.from_hour)}.")


# the target slots of a move must be free: not blocked, not another fixed
# event's. `own` are the slots the moving item itself leaves, which do not count.
# the fixed-event clash is reported first, in the plan's wording.
def check_target(draft, slots, own=()):
    for slot in sorted(slots):
        for event in draft.fixed:
            if slot in event.slots and slot not in own:
                raise Refusal(f"{when(slot)} is taken by {event.name} (fixed).")
        for block in draft.blocks:
            if slot in block.slots:
                raise Refusal(f"{when(slot)} is blocked: nothing can be scheduled then.")


# move a fixed event (or one day of it) to a new time. its length is kept unless
# "for n hours" is given. the event's slots are changed directly, then the
# flexible tasks are re-planned around it, so any session in the way moves.
# an event that spans several days moves only the day named in "from"; the
# other days stay as a separate event with the same name.
def move_fixed_event(draft, event, move):
    day_slots = {s for s in event.slots if day_of(s) == move.from_day}
    duration = move.duration or len(day_slots)
    problem = day_limit_message(move.name, move.to_hour, duration)
    if problem:
        raise Refusal(problem)
    target = {to_slot(move.to_day, hour) for hour in range(move.to_hour, move.to_hour + duration)}
    check_target(draft, target, own=day_slots)
    rest = event.slots - day_slots
    moved = FixedEvent(event.name, target)
    position = draft.fixed.index(event)
    if rest:
        draft.fixed[position] = FixedEvent(event.name, rest)
        draft.fixed.append(moved)
    else:
        draft.fixed[position] = moved
    draft.moved = [e for e in draft.moved if e != event] + [moved]


# move one session of a flexible task: add a Pin for exactly that session at its
# new place, then the search re-plans with everything else kept where it was.
# a task has one length for all its sessions, so a different "for n hours" is
# refused. a session may not share a day with another session of the same task.
# copies are kept in day order, so the moved session may get a new copy number;
# the other pins of the task are renumbered to follow their sessions.
def move_task_session(draft, task, session_start, move):
    name = task.name
    if move.duration is not None and move.duration != task.duration:
        raise Refusal(f"{name} is a flexible task, so all its sessions are "
                      f"{task.duration} hour(s) long. To change that, type: "
                      f"{name} for {move.duration} hours")
    problem = day_limit_message(name, move.to_hour, task.duration)
    if problem:
        raise Refusal(problem)
    target = to_slot(move.to_day, move.to_hour)
    check_target(draft, range(target, target + task.duration))
    pairs = draft.layout[name]
    sessions = [now for now, _ in pairs]
    origin = next(before for now, before in pairs if now == session_start)
    others = [pair for pair in pairs if pair[0] != session_start]
    if any(day_of(now) == move.to_day for now, _ in others):
        raise Refusal(f"{name} already has a session on {DAY_FULL[move.to_day]}; "
                      "a task is placed at most once a day.")

    new_pairs = sorted(others + [(target, origin)])
    new_layout = [now for now, _ in new_pairs]
    pins = {}
    for (pinned_name, number), pin in draft.pins.items():
        if pinned_name != name:
            pins[(pinned_name, number)] = pin
        elif number - 1 < len(sessions) and sessions[number - 1] != session_start \
                and sessions[number - 1] in new_layout:
            rank = new_layout.index(sessions[number - 1]) + 1
            pins[(name, rank)] = Pin(name, rank, pin.slots)
    rank = new_layout.index(target) + 1
    pins[(name, rank)] = Pin(name, rank, {target})
    draft.pins = pins
    draft.layout[name] = new_pairs
    draft.relaid.add(name)


# ----------------------------------------------------------------- plan()

# a refused outcome: the reason, then the reassurance that nothing changed.
def refuse(understood, text):
    return Outcome("refused", understood, text + "\nnothing was changed.")


# plan one request sentence. it does no printing. steps:
#   1. parse it. a ParseError gives a "parse_error" outcome. a RuleError (for
#      example an event that would end after 10pm) is refused with its own words.
#   2. add the rules to a draft, one by one. a rule that cannot be applied (a
#      clash with a fixed event, a move with nothing to move...) is refused.
#   3. build the search problem and run a*, passing the old schedule so the
#      move penalty applies. if some task has no legal slot at all, skip the search.
#      a pinned time that is blocked, taken, or too late for the task gets its
#      own message.
#   4. "ok": keep the draft and the new schedule in the session (session.result
#      holds the stats). "impossible" or "limit": explain, and leave everything
#      as it was so the user can try a different request.
def plan(session, line, node_limit=NODE_LIMIT):
    try:
        rules = parse(line)
    except RuleError as error:
        return Outcome("refused", [], error.message)
    except ParseError as error:
        return Outcome("parse_error", [], str(error))

    understood = [describe_rule(r) for r in rules]
    draft = Draft.of(session)
    try:
        for rule in rules:
            apply_rule(draft, rule)
    except Refusal as refusal:
        return refuse(understood, str(refusal))

    problem = build_problem(list(draft.tasks.values()), draft.fixed, draft.blocks,
                            draft.prefs, old_schedule=draft.old_schedule(session),
                            pins=list(draft.pins.values()))
    if problem.blocked_pins:
        pin = problem.blocked_pins[0]
        return refuse(understood, f"{pin.task_name} cannot go at "
                      f"{describe_slots(pin.slots)}: that time is blocked, taken by a "
                      "fixed event, or too late in the day for the session to fit.")

    if problem.impossible:
        result = None
    else:
        try:
            result = astar(problem, make_heuristic(problem), node_limit)
        except KeyboardInterrupt:
            return refuse(understood, "search cancelled.")

    if result is None or result.status == "impossible":
        return refuse(understood, "no schedule can satisfy these rules together, so "
                      "I did not apply this request.")
    if result.status == "limit":
        return refuse(understood, render_stats(result) +
                      "\nthis request was not applied.")

    session.tasks, session.fixed_events = draft.tasks, draft.fixed
    session.blocks, session.preferences, session.pins = draft.blocks, draft.prefs, draft.pins
    session.moved_events = draft.moved
    session.previous, session.schedule, session.result = session.schedule, result.schedule, result
    return Outcome("ok", understood)
