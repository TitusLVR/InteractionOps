# Operator demo videos

A story in `stories/<name>.py` drives the real operator in a real Blender window with simulated input.

    python make.py <name> --draft 20    # storyboard only, about 15 s
    python make.py <name>               # out/<name>.mp4 + poster + steps, and a check sheet
    python to_site.py <name>            # compress into docs/video/ops

On the page: `<div class="iops-demo" data-demo="<name>"></div>`, or `"a:Tab title, b:Tab title"`.

## Rules for a story
- **Length** 15-22 s, 5-8 steps. The whole thing loops on the page.
- **Show what is special**: after the basic use, go for the modes, modifier keys and an unusual case. Two stories for one
  operator when it has two different uses, never to repeat the same thing on another model.
- **Scene**: a small, believable hard-surface part, not a bare cube. It stands on the grid (`LIFT`), never through it.
  Colors from `kit.py`. `hide_cursor()` when the 3D cursor plays no part.
- **Framing** with `rec.look`: the model is large, left of the center; the HUD sits at the right edge and the
  help hint at the left, and neither may cover the model. Key caps are drawn at the bottom center.
- **Pointer**: place `rec.mouse` first thing in `play`, move calmly (0.5-1.0 s), stop 0.3 s before a click.
  World points through `rec.point`, never fixed pixels.
- **Time to read**: 0.5-0.9 s after every change, 0.7 s on the final result. End on the result, often with a slow orbit
  (`rec.orbit`), after the tool is closed.
- **Steps**: `rec.step(title, text, keys)`. Title up to 30 characters, text one or two short plain sentences about what
  happens and why it is useful, keys as on the docs page. English, no exclamation marks.
- **Start**: `rec.run("iops.xxx", "iOps Pie › Name")`. The label says how the docs page tells to start it: a real default
  hotkey, or the menu path. Never invent a hotkey.
- **META**: `op`, `title`, `poster` (0..1, the moment of the poster: the clearest picture, no half-done state).
- Facts come from the operator's code and its page in `docs/operators`. What the video shows must be the operator's
  own result. If the result looks wrong, it can be a bug in the add-on: do not hide it in the story, report it.

`stories/kit.py` has the scene helpers, `recorder.py` the input (`move`, `click`, `press`/`release`, `key`, `wheel`,
`rmb`, `type`, `orbit`, `wait`). Good models: `cursor_bisect_angles`, `hinge`, `radial_array`, `three_point_bridge`.
Blender runs with empty user folders, so the real setup is never touched.

## Recorder notes
- Tools without a HUD: `align_between_two.py` has helpers for Blender's real Adjust Last Operation panel (`panel_on`,
  `call`, `widget`, `select`). Redo needs `bpy.ops.ed.undo_push` after a selection made by the script.
- `rec.mods` only sets the modifier flags of an event. Blender's own gizmos want a real `LEFT_CTRL` press.
- Typed numbers do not reach Blender's own transforms (move, extrude); move the mouse there.
- Tooltips can pop up in a full recording: `preferences.view.show_tooltips = False` in `scene()`.
