"""Ctrl+Z inside a modal tool: one press takes back one edit, and never goes
past the start of the tool.

Blender's undo goes to the step before the active one, so the state has to be
in a step of its own both before an edit and before an undo. `version` is any
value that changes with the edited data; a state that is in a step already is
not stored twice.

    self._history = UndoHistory("Cursor Bisect")      # invoke
    self._history.before(version)                     # before an edit
    self._history.done()                              # the edit went through
    if self._history.undo(version):                   # Ctrl+Z
        version += 1
        self._history.mark_saved(version)
    self._history.close(version)                      # Esc that keeps the edits
"""


class UndoHistory:
    def __init__(self, name: str):
        self._name = name
        self._pos = 0           # steps stored by this run, up to the active one
        self._edits = []        # the position before each edit
        self._saved = None      # version held by the active step

    def _push_step(self, message):
        import bpy
        bpy.ops.ed.undo_push(message=message)

    def _undo_step(self) -> bool:
        import bpy
        return 'FINISHED' in bpy.ops.ed.undo()

    def _save(self, version):
        if version != self._saved:
            self._push_step(self._name if self._edits else f"Start {self._name}")
            self._pos += 1
            self._saved = version

    def mark_saved(self, version):
        self._saved = version

    def before(self, version):
        self._save(version)

    def done(self):
        self._edits.append(self._pos)

    def undo(self, version) -> bool:
        """Take back the last edit; False when this run has none left."""
        if not self._edits:
            return False
        self._save(version)
        target = self._edits.pop()
        while self._pos > target and self._undo_step():
            self._pos -= 1
        return True

    def close(self, version):
        """Leaving without a step from Blender (an operator that returns
        CANCELLED gets none)."""
        if self._edits:
            self._save(version)
