"""Headless tests of small UV tools: the rotation step of Visual UV, Smooth Marked of UV Shortest Mark, clicks in
Drag Snap UV, and the selection after UV Channel Hop. The modals run on a stand-in with fake events.

Run with an isolated user resource folder (the script refuses the real one, see ``_isolation.py``):
``BLENDER_USER_RESOURCES="$TEMP/iops_blender_res" blender --background --factory-startup --python-exit-code 1
--python <this>``.
"""

import math
import os
import sys
import traceback
from collections import Counter
from types import SimpleNamespace

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _isolation import require_isolated_user_resources  # noqa: E402

require_isolated_user_resources()

ADDON = "InteractionOps"


def enable_addon():
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    repo_parent = os.path.dirname(repo_root)
    if repo_parent not in sys.path:
        sys.path.insert(0, repo_parent)
    bpy.ops.preferences.addon_enable(module=ADDON)
    assert ADDON in bpy.context.preferences.addons, "addon not enabled"
    import InteractionOps
    loaded = os.path.dirname(os.path.abspath(InteractionOps.__file__))
    assert os.path.samefile(loaded, repo_root), f"addon loaded from {loaded}"


def stand_in(cls, **values):
    """An instance of a plain class with the methods and class attributes of operator `cls`."""
    body = {k: v for k, v in vars(cls).items() if not k.startswith("__") and k != "bl_rna"}
    body["report"] = lambda self, kinds, message: None
    op = type("StandIn", (), body)()
    for k, v in values.items():
        setattr(op, k, v)
    return op


def event(kind, value="PRESS", x=0, y=0, ctrl=False, alt=False, shift=False):
    return SimpleNamespace(type=kind, value=value, mouse_x=x, mouse_y=y, mouse_region_x=x, mouse_region_y=y,
                           ctrl=ctrl, alt=alt, shift=shift, oskey=False)


NO_PREFS = SimpleNamespace(addons={}, inputs=bpy.context.preferences.inputs)


# --- Visual UV ----------------------------------------------------------------------------------------------------

def test_visual_uv_ctrl_wheel_sets_the_rotation_step():
    from InteractionOps.operators import mesh_visual_uv as module
    ctx = SimpleNamespace(area=None, preferences=NO_PREFS)
    for state in (module.STATE_ROTATE, module.STATE_HANDLE_ROTATE):
        op = stand_in(module.IOPS_OT_MeshVisualUV, state=state, rotation_step_idx=2, _uv_mode=False, _press=None,
                      _event_mouse=lambda ev: (0, 0), _wrap_cursor=lambda c, x, y: (x, y),
                      _apply_rotate=lambda *a: None)
        assert op.modal(ctx, event("WHEELUPMOUSE", ctrl=True)) == {"RUNNING_MODAL"}
        assert op.rotation_step_idx == 3
        op.modal(ctx, event("WHEELDOWNMOUSE", ctrl=True))
        assert op.rotation_step_idx == 2
        assert op.modal(ctx, event("WHEELUPMOUSE")) == {"PASS_THROUGH"}, "plain wheel must navigate"
        assert op.rotation_step_idx == 2
    op.state = module.STATE_GRAB
    assert op.modal(ctx, event("WHEELUPMOUSE", ctrl=True)) == {"PASS_THROUGH"}


# --- UV Shortest Mark ---------------------------------------------------------------------------------------------

def sphere(segments, rings):
    """Sphere of quads with a pole fan, always in the same element order."""
    bm = bmesh.new()
    rows = [[bm.verts.new((math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
             for b in (2 * math.pi * i / segments for i in range(segments))]
            for a in (math.pi * k / rings for k in range(1, rings))]
    for r0, r1 in zip(rows, rows[1:]):
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((r0[i], r1[i], r1[j], r0[j]))
    for row, z in ((rows[0], 1), (rows[-1], -1)):
        pole = bm.verts.new((0, 0, z))
        for i in range(segments):
            bm.faces.new((row[i], row[(i + 1) % segments], pole))
    bm.normal_update()
    return bm


def outline(bm, center, radius):
    """Edges around the faces within `radius` of `center`."""
    inside = {f for f in bm.faces if (f.calc_center_median() - center).length < radius}
    return {e for e in bm.edges if sum(f in inside for f in e.link_faces) == 1}


def smoothed(bm, marks, iterations):
    from InteractionOps.operators.mesh_uv_shortest_mark import IOPS_OT_Mesh_UV_Shortest_Mark
    for e in bm.edges:
        e.seam = e in marks
    for seq in (bm.verts, bm.edges, bm.faces):
        seq.index_update()
        seq.ensure_lookup_table()
    op = stand_in(IOPS_OT_Mesh_UV_Shortest_Mark, _smooth_iterations=iterations)
    op._cache_layers(bm)
    op._ensure_graph_cache(bm)
    return op._smooth_marked_compute(bm)


def degrees(bm, edges):
    return Counter(v.index for i in edges for v in bm.edges[i].verts)


def test_smooth_marked_keeps_closed_marks_closed():
    shorter = 0
    for segments, rings in ((24, 12), (48, 24)):
        for lat in (35, 60, 90):
            for radius in (0.45, 0.7, 0.9):
                a = math.radians(lat)
                center = Vector((math.sin(a), 0, math.cos(a)))
                for iterations in (1, 3, 20):
                    bm = sphere(segments, rings)
                    marks = outline(bm, center, radius)
                    new, old = smoothed(bm, marks, iterations)
                    what = (segments, lat, radius, iterations, len(new), len(old))
                    assert len(new) >= 3 and set(degrees(bm, new).values()) == {2}, what
                    shorter += len(new) < len(old)
                    bm.free()
    assert shorter, "nothing was smoothed at all"


def test_smooth_marked_keeps_two_halves_apart():
    """Seams that end on both tips of a closed mark split it in two halves. The shortest route of both is the
    equator between the tips: they must not end up on it together."""
    segments, rings = 48, 24
    bm = sphere(segments, rings)
    bm.verts.ensure_lookup_table()
    equator = rings // 2 - 1

    def path(*points):
        vs = [bm.verts[row * segments + i] for row, i in points]
        return {bm.edges.get(pair) for pair in zip(vs, vs[1:])}

    marks = path(*((equator, i) for i in range(5, 11))) | path(*((equator, i) for i in range(14, 20)))
    for row in (equator - 1, equator + 1):
        marks |= path((equator, 10), *((row, i) for i in range(10, 15)), (equator, 14))
    for iterations in (1, 20):
        new, old = smoothed(bm, marks, iterations)
        got, want = (sorted(n for n in degrees(bm, es).values() if n != 2) for es in (new, old))
        assert got == want == [1, 1, 3, 3], (iterations, got, want)
    bm.free()


# --- Drag Snap UV -------------------------------------------------------------------------------------------------

class DragSnap:
    """Drag Snap UV over four UV points, 100 px per UV unit; `moved` is the offset it applied, None before."""

    POINTS = ((0, 0), (1, 0), (1, 1), (0, 1))

    def __init__(self):
        from InteractionOps.operators.drag_snap_uv import IOPS_OT_DragSnapUV
        self.moved = None
        self.ctx = SimpleNamespace(
            area=SimpleNamespace(tag_redraw=lambda: None), preferences=NO_PREFS,
            region=SimpleNamespace(view2d=SimpleNamespace(region_to_view=lambda x, y: (x / 100, y / 100))))
        self.op = stand_in(IOPS_OT_DragSnapUV, x=True, y=True, kd=self, execute=self.execute)

    def find(self, co):
        co = Vector(co)
        return min((Vector((*p, 0)) for p in self.POINTS), key=lambda p: (p - co).length), 0, 0

    def execute(self, context):
        self.moved = tuple(self.op.snap(self.op.x, self.op.y))

    def send(self, kind, x, y, value="PRESS", **kw):
        return self.op.modal(self.ctx, event(kind, value, x, y, **kw))

    def path(self, *points):
        for x, y in points:
            result = self.send("MOUSEMOVE", x, y, "NOTHING")
        return result


def test_drag_snap_uv_click_click_with_a_shaky_hand():
    for shake in ((), ((3, 2),), ((3, 2), (1, 4), (2, 2))):
        tool = DragSnap()
        tool.path((2, 2))
        tool.send("LEFTMOUSE", 2, 2)
        tool.path(*shake) if shake else None
        x, y = shake[-1] if shake else (2, 2)
        assert tool.send("LEFTMOUSE", x, y, "RELEASE") == {"RUNNING_MODAL"}, shake
        assert tool.moved is None
        tool.path((50, 3), (97, 4))
        assert tool.send("LEFTMOUSE", 97, 4) == {"FINISHED"}
        assert tool.moved == (1, 0, 0), tool.moved


def test_drag_snap_uv_shake_between_two_points():
    """A press right between two points: 1 px changes the nearest one, which is still a click, not a drag."""
    tool = DragSnap()
    tool.path((49, 0))
    tool.send("LEFTMOUSE", 49, 0)
    tool.path((51, 0))
    assert tool.send("LEFTMOUSE", 51, 0, "RELEASE") == {"RUNNING_MODAL"}
    tool.path((98, 98))
    assert tool.send("LEFTMOUSE", 98, 98) == {"FINISHED"}
    assert tool.moved == (1, 1, 0), tool.moved


def test_drag_snap_uv_press_drag_release():
    tool = DragSnap()
    tool.path((2, 2))
    tool.send("LEFTMOUSE", 2, 2)
    tool.path((40, 40), (99, 98))
    assert tool.send("LEFTMOUSE", 99, 98, "RELEASE") == {"FINISHED"}
    assert tool.moved == (1, 1, 0), tool.moved


# --- UV Channel Hop -----------------------------------------------------------------------------------------------

def uv_grid():
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=4, y_subdivisions=4)
    ob = bpy.context.object
    ob.data.uv_layers.new(name="Second")
    ob.data.uv_layers.active_index = 0
    return ob


def selection(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    active = bm.select_history.active
    return ([[e.index for e in seq if e.select] for seq in (bm.verts, bm.edges, bm.faces)],
            tuple(bpy.context.tool_settings.mesh_select_mode), active and (type(active).__name__, active.index))


def test_channel_hop_keeps_the_selection():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    for mode, seq, picks in (("VERT", "verts", (0, 7)), ("EDGE", "edges", (1, 12)), ("FACE", "faces", (2, 5)),
                             ("VERT", "verts", ())):
        for mark_seam in (True, False):
            ob = uv_grid()
            bpy.ops.object.mode_set(mode="EDIT")
            bpy.ops.mesh.select_mode(type=mode)
            bpy.ops.mesh.select_all(action="DESELECT")
            bm = bmesh.from_edit_mesh(ob.data)
            elements = getattr(bm, seq)
            elements.ensure_lookup_table()
            for i in picks:
                elements[i].select = True
                bm.select_history.add(elements[i])
            bmesh.update_edit_mesh(ob.data)
            before = selection(ob)
            with bpy.context.temp_override(window=win, area=area, region=region):
                assert bpy.ops.iops.mesh_uv_channel_hop("EXEC_DEFAULT", mark_seam=mark_seam) == {"FINISHED"}
            assert ob.data.uv_layers.active_index == 1
            assert selection(ob) == before, (mode, mark_seam, before, selection(ob))


def main():
    enable_addon()
    failed = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            fn()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    print(f"{failed} failed")
    sys.stdout.flush()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
