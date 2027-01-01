"""Ctrl+Z inside a modal tool, against a model of Blender's undo stack."""
from utils.undo_history import UndoHistory


class History(UndoHistory):
    def __init__(self, mesh):
        super().__init__("Tool")
        self._push_step = mesh.push
        self._undo_step = mesh.undo


class Mesh:
    """A mesh state with an undo stack that works like Blender's: a step is a
    copy of the state, undo goes to the step before the active one."""

    def __init__(self, state=""):
        self.state, self.version = state, 0
        self.steps, self.active = ["object mode", state], 1
        self.history = History(self)

    def push(self, message):
        self.steps = self.steps[:self.active + 1] + [self.state]
        self.active += 1

    def undo(self):
        if not self.active:
            return False
        self.active -= 1
        self.state = self.steps[self.active]
        return True

    def change(self, text):
        self.state += text
        self.version += 1

    def cut(self, name, done=True):
        self.history.before(self.version)
        self.version += 1
        if done:
            self.state += name
            self.history.done()

    def ctrl_z(self):
        undone = self.history.undo(self.version)
        if undone:
            self.version += 1
            self.history.mark_saved(self.version)
        return undone


def test_every_undo_takes_back_one_cut():
    m = Mesh()
    for name in "abc":
        m.cut(name)
    states = []
    while m.ctrl_z():
        states.append(m.state)
    assert states == ["ab", "a", ""]


def test_undo_stops_at_the_start_of_the_tool():
    m = Mesh()
    assert not m.ctrl_z()
    m.cut("a")
    assert m.ctrl_z() and not m.ctrl_z()
    assert m.state == ""


def test_undo_after_undo_and_a_new_cut():
    m = Mesh()
    m.cut("a")
    m.cut("b")
    m.ctrl_z()
    m.cut("c")
    assert m.ctrl_z() and m.state == "a"
    assert m.ctrl_z() and m.state == ""


def test_selection_made_in_the_tool_survives_undo_of_the_next_cut():
    m = Mesh()
    m.change("+")
    m.cut("a")
    assert m.ctrl_z() and m.state == "+"
    m.cut("b")
    m.ctrl_z()
    m.change("-")
    m.cut("c")
    assert m.ctrl_z() and m.state == "+-"


def test_selection_between_an_undo_and_a_cut():
    m = Mesh()
    m.cut("a")
    m.cut("b")
    m.ctrl_z()
    m.change("+")
    m.cut("c")
    assert m.ctrl_z() and m.state == "a+"
    assert m.ctrl_z() and m.state == ""


def test_a_cut_that_did_nothing_is_not_an_undo():
    m = Mesh()
    m.cut("a")
    m.cut("x", done=False)
    assert m.ctrl_z() and m.state == ""


def test_leaving_keeps_the_last_cut_as_its_own_step():
    m = Mesh()
    m.cut("a")
    m.cut("b")
    m.history.close(m.version)
    assert m.undo() and m.state == "a"


def test_leaving_without_a_cut_adds_no_step():
    m = Mesh()
    m.change("+")
    m.history.close(m.version)
    assert m.active == 1
