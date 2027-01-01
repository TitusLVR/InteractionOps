"""Headless tests of the Radial Array operator (iops.object_radial_array): execute() from properties,
locked clones, the redo path after a driven modal run (baked cursor / axis), Match and Replace redo.
Run from the repo root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_radial_array.py

The modal is driven with fake events on a real operator instance: the class's execute is swapped
for a probe while bpy.ops calls it (the same trick as test_hud_more_options.py). The HUD, the
viewport preview drawing, mouse drags and the redo panel UI itself are not covered.

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import math
import os
import sys
import time
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _isolation import require_isolated_user_resources  # noqa: E402

ADDON = "InteractionOps"
OP = "iops.object_radial_array"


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


def op_module():
    from InteractionOps.operators import object_radial_array
    return object_radial_array


def op_class():
    return op_module().IOPS_OT_Object_Radial_Array


# ----------------------------------------------------------------------
# fixtures
# ----------------------------------------------------------------------
def reset():
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    cursor = bpy.context.scene.cursor
    cursor.location = (0.0, 0.0, 0.0)
    cursor.rotation_mode = "XYZ"
    cursor.rotation_euler = (0.0, 0.0, 0.0)


def cube(name, location=(2.0, 0.0, 0.0), size=0.5, subdivisions=0):
    data = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    if subdivisions:
        bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=subdivisions, use_grid_fill=True)
    bm.to_mesh(data)
    bm.free()
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    return ob


def select(*objs, active=None):
    bpy.context.view_layer.update()
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob in objs)
    bpy.context.view_layer.objects.active = active or (objs[0] if objs else None)
    bpy.context.view_layer.update()


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    return {"window": win, "area": area, "region": region}


def run(**props):
    """bpy.ops call of the operator's execute inside a 3D View context."""
    with bpy.context.temp_override(**view3d()):
        return bpy.ops.iops.object_radial_array("EXEC_DEFAULT", **props)


def array_objects():
    """Objects inside every _RadialArray_ collection, by name."""
    out = {}
    for coll in bpy.data.collections:
        if coll.name.startswith("_RadialArray_"):
            for ob in coll.objects:
                out[ob.name] = ob
    return out


def clones():
    return [ob for ob in array_objects().values() if ob.type == "MESH"]


def positions(objs):
    return sorted((round(o.matrix_world.translation.x, 4), round(o.matrix_world.translation.y, 4),
                   round(o.matrix_world.translation.z, 4)) for o in objs)


def remove_arrays():
    """What undo does before a redo: drop everything the last run created."""
    for ob in list(array_objects().values()):
        bpy.data.objects.remove(ob)
    for coll in list(bpy.data.collections):
        if coll.name.startswith("_RadialArray_"):
            bpy.data.collections.remove(coll)


class FakeEvent:
    """Just enough of a wmEvent for the modal: unknown attributes read as 0 / False."""

    def __init__(self, type, value="PRESS", **kw):
        self.type = type
        self.value = value
        self.__dict__.update(kw)

    def __getattr__(self, name):
        return 0


def drive_modal(events, setup=None, expect_error=False):
    """Start the modal on a real instance (invoke without the draw handlers); `setup(op, context)`
    runs first, standing in for the remembered properties Blender applies. Feed `events`,
    return {"result", "props" (as_keywords at the end), "op state"}."""
    cls = op_class()
    original = cls.__dict__["execute"]
    out = {}

    def probe(self, context):
        try:
            if setup is not None:
                setup(self, context)       # what Blender re-applies from the last run
            error = self._begin(context)   # invoke up to the overlays and handlers
            if expect_error:
                out["begin_error"] = error
                return {"CANCELLED"}
            assert error is None, error
            self._build_overlays(context.region)
            self._last_event = None
            result = None
            for ev in events:
                if callable(ev):
                    ev(self, context)
                    continue
                result = self.modal(context, ev)
                if result & {"FINISHED", "CANCELLED"}:
                    break
            out["result"] = result
            # copies: the array values are live references into an operator that is freed next
            out["props"] = {k: (v if isinstance(v, (str, int, float, bool)) else tuple(v))
                            for k, v in self.as_keywords().items()}
            out["locked"] = set(self.locked_slots)
            out["light_mode"] = self.light_mode
            out["cache_sizes"] = sorted(len(g.verts) for g in self._ghost_geoms.values())
            out.update(getattr(self, "_test_out", {}))
        except Exception:
            out["error"] = traceback.format_exc()
        return {"FINISHED"}

    cls.execute = probe
    try:
        run()
    finally:
        cls.execute = original
    assert "error" not in out, out.get("error")
    return out


def key(k, **kw):
    return FakeEvent(k, **kw)


# ----------------------------------------------------------------------
# tests
# ----------------------------------------------------------------------
def test_properties_and_skip_save():
    rna = bpy.ops.iops.object_radial_array.get_rna_type()
    props = {p.identifier: p for p in rna.properties}
    remembered = ("count", "pivot_mode", "clone_mode", "arc_mode", "axis_mode", "align_mode",
                  "source_mode", "skip_mode", "skip_first", "end_inclusive", "local_rot_step")
    per_run = ("local_rot", "use_radius", "radius", "use_arc_apex", "arc_apex", "axis_offset",
               "pool_seed", "match_active", "locked_slots_data", "baked_pivot", "baked_axis",
               "baked_cursor", "is_baked")
    for name in remembered:
        assert name in props, name
        assert not props[name].is_skip_save, f"{name} must be remembered"
    for name in per_run:
        assert name in props, name
        assert props[name].is_skip_save, f"{name} must not carry over"
    for name in ("locked_slots_data", "baked_pivot", "baked_axis", "baked_cursor", "is_baked"):
        assert props[name].is_hidden, f"{name} must be hidden"
    assert props["arc_mode"].enum_items.keys() == ["FULL", "180", "90", "45", "CURSOR"]
    assert props["count"].hard_min == 2 and props["count"].hard_max == 1024


def test_execute_full_circle():
    reset()
    src = cube("Src")
    select(src)
    res = run(count=6, pivot_mode="CURSOR", axis_mode="GZ")
    assert res == {"FINISHED"}, res
    got = clones()
    assert len(got) == 5, [o.name for o in got]
    for o in got:
        r = o.matrix_world.translation.to_2d().length
        assert abs(r - 2.0) < 1e-4, r
        assert o.data is not src.data, "Duplicate must copy the mesh"
    angles = sorted(round(math.degrees(math.atan2(o.matrix_world.translation.y,
                                                  o.matrix_world.translation.x)) % 360) for o in got)
    assert angles == [60, 120, 180, 240, 300], angles


def test_execute_locked_slots_and_arc():
    reset()
    src = cube("Src")
    select(src)
    run(count=6, pivot_mode="CURSOR", axis_mode="GZ", locked_slots_data="1,3")
    assert len(clones()) == 3, len(clones())
    reset()
    src = cube("Src")
    select(src)
    run(count=3, pivot_mode="CURSOR", axis_mode="GZ", arc_mode="180", clone_mode="INSTANCE")
    got = clones()
    assert positions(got) == [(-2.0, 0.0, 0.0), (0.0, 2.0, 0.0)], positions(got)
    assert all(o.data is src.data for o in got), "Linked clones share the mesh"


def test_execute_radius_offset_local_rotation():
    reset()
    src = cube("Src")
    select(src)
    run(count=4, pivot_mode="CURSOR", axis_mode="GZ", use_radius=True, radius=3.0, axis_offset=1.0,
        local_rot=(0.0, 0.0, math.radians(90.0)))
    got = clones()
    assert positions(got) == [(-3.0, 0.0, 1.0), (0.0, -3.0, 1.0), (0.0, 3.0, 1.0)], positions(got)


def _modal_then_redo(events, setup=None, between=None):
    """Drive the modal to confirm, keep the result, undo it by hand, re-run execute with the
    confirmed properties (what the redo panel does) and return both results."""
    cursor = bpy.context.scene.cursor
    cursor_before = cursor.matrix.copy()
    out = drive_modal(events, setup)
    assert out["result"] == {"FINISHED"}, out["result"]
    first = positions(clones())
    rots = sorted(tuple(round(v, 4) for v in o.matrix_world.to_euler()) for o in clones())
    remove_arrays()
    cursor.matrix = cursor_before          # redo's undo puts the cursor back
    if between is not None:
        between()
    return out, first, rots


def test_modal_confirm_then_redo_same_result():
    reset()
    src = cube("Src")
    select(src)

    def move_cursor(op, context):          # what C + LMB does mid-modal
        context.scene.cursor.location = (0.5, 0.0, 0.0)
        context.scene.cursor.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        op._resolve_pivot(context)
        op._dirty = True

    events = [key("EQUAL"), key("EQUAL"), key("W"), move_cursor, key("F"), key("RET")]
    out, first, rots = _modal_then_redo(events)
    kw = out["props"]
    assert kw["count"] == 8 and kw["arc_mode"] == "180" and kw["end_inclusive"] is False, kw
    assert kw["is_baked"] is True
    assert len(first) == 7, first
    select(src)
    res = run(**kw)
    assert res == {"FINISHED"}, res
    assert positions(clones()) == first, (positions(clones()), first)
    rots2 = sorted(tuple(round(v, 4) for v in o.matrix_world.to_euler()) for o in clones())
    assert rots2 == rots
    cur = bpy.context.scene.cursor
    assert (cur.location - Vector((0.5, 0.0, 0.0))).length < 1e-5, "redo restores the baked cursor"


def test_modal_locks_and_view_axis_redo():
    reset()
    src = cube("Src")
    select(src)

    def lock(op, context):
        op.locked_slots = {2, 4}

    def view_axis(op, context):
        # V reads the view; the baked axis must replay without a view
        op.axis_mode = "VIEW"
        op._cached_axis_vec = Vector((0.0, 0.0, 1.0))
        op._axis_baked = True
        op._resolve_pivot(context)

    events = [view_axis, lock, key("RET")]
    out, first, _rots = _modal_then_redo(events)
    kw = out["props"]
    assert kw["locked_slots_data"] == "2,4", kw["locked_slots_data"]
    assert kw["axis_mode"] == "VIEW"
    assert len(first) == 3, first
    select(src)
    run(**kw)
    assert positions(clones()) == first, (positions(clones()), first)


def test_modal_undo_redo_history():
    reset()
    src = cube("Src")
    select(src)
    out = drive_modal([key("EQUAL"), key("EQUAL"), key("Z", ctrl=True), key("RET")])
    assert out["props"]["count"] == 7, out["props"]["count"]
    remove_arrays()
    select(src)
    out = drive_modal([key("W"), key("B"), key("RET")])
    assert out["props"]["arc_mode"] == "FULL" and out["props"]["count"] == 6


def test_match_redo():
    reset()
    a = cube("A", location=(2.0, 0.1, 0.0))
    b = cube("B", location=(-0.5, 1.5, 0.0))
    select(a, b, active=a)
    res = run(count=4, pivot_mode="CURSOR", axis_mode="GZ", source_mode="POOL", match_active=True)
    assert res == {"FINISHED"}, res
    assert not clones(), "Match creates no clones"
    # slot 0 is the active itself; B snaps to slot 1, a quarter turn further on the same ring
    assert (a.location - Vector((2.0, 0.1, 0.0))).length < 1e-3, a.location
    expect = Matrix.Rotation(math.radians(90.0), 3, "Z") @ Vector((2.0, 0.1, 0.0))
    assert (b.location - expect).length < 1e-3, (b.location, expect)


def test_replace_redo():
    reset()
    a = cube("A", location=(2.0, 0.0, 0.0))
    b = cube("B", location=(0.0, 0.0, 3.0))
    select(a, b, active=a)
    res = run(count=4, pivot_mode="CURSOR", axis_mode="GZ", source_mode="POOL", clone_mode="REPLACE")
    assert res == {"FINISHED"}, res
    assert (b.matrix_world.translation - Vector((0.0, 2.0, 0.0))).length < 1e-3, b.location
    assert len(clones()) == 2, len(clones())


def _replace_scene(tilted, children):
    """A and B off the pivot (A active), optionally with a child of A and a rotated, scaled A."""
    reset()
    a = cube("A", location=(1.2, 0.5, 0.3))
    b = cube("B", location=(1.9, 0.4, 0.0))
    if tilted:
        a.rotation_euler = (0.3, -0.4, 0.9)
        a.scale = (1.0, 2.0, 0.5)
    if children:
        bpy.context.view_layer.update()
        c = cube("C", location=(0.0, 0.0, 0.6))
        c.parent = a
    bpy.context.scene.cursor.location = (-0.4, -0.7, 0.1)
    select(a, b, active=a)
    return [ob for ob in bpy.data.objects if ob.type == "MESH"]


def _rounded(objs):
    bpy.context.view_layer.update()
    return sorted(tuple(round(v, 3) + 0.0 for row in ob.matrix_world for v in row) for ob in objs)


def test_replace_lands_on_the_same_slots_as_duplicate():
    """Replace = the sources in slot 0 plus linked copies in the other slots: the same places as
    Duplicate with Start Point, whatever the other settings are."""
    variants = {
        "plain": {},
        "radius": {"use_radius": True, "radius": 2.5},
        "axis offset": {"axis_offset": 0.7},
        "half circle": {"arc_mode": "180"},
        "active to cursor": {"arc_mode": "CURSOR", "pivot_mode": "ACTIVE"},
        "median": {"pivot_mode": "MEDIAN_CURSOR"},
        "local rotation": {"local_rot": (0.2, 0.5, -0.3)},
        "random": {"align_mode": "RANDOM_ALL"},
        "rotate": {"align_mode": "ROTATE"},
        "start point": {"skip_first": True},
        "locked": {"locked_slots_data": "2,3", "is_baked": True, "baked_axis": (0.0, 0.0, 1.0)},
    }
    bad = []
    for name, extra in variants.items():
        for source in ("GROUP", "ACTIVE", "HIERARCHY"):
            for tilted in (False, True):
                kw = {"count": 5, "pivot_mode": "CURSOR", "axis_mode": "GZ", "source_mode": source, **extra}
                children = source == "HIERARCHY"
                _replace_scene(tilted, children)
                assert run(**{**kw, "clone_mode": "DUPLICATE", "skip_first": True}) == {"FINISHED"}, name
                want = _rounded(clones())
                sources = _replace_scene(tilted, children)
                moved = [ob for ob in sources if source == "GROUP" or ob.name != "B"]
                assert run(**{**kw, "clone_mode": "REPLACE"}) == {"FINISHED"}, name
                got = _rounded(moved + clones())
                if got != want:
                    bad.append((name, source, "tilted" if tilted else "straight", len(got), len(want)))
    assert not bad, "\n".join(str(b) for b in bad)


def test_replace_pool_overflow_and_locked():
    """Pool: each source takes its slot, the rest are copies of the untouched sources."""
    for extra in ({}, {"local_rot": (0.2, 0.5, -0.3), "align_mode": "ROTATE"}, {"use_radius": True, "radius": 2.5},
                  {"locked_slots_data": "1,3", "is_baked": True, "baked_axis": (0.0, 0.0, 1.0)}):
        kw = {"count": 6, "pivot_mode": "CURSOR", "axis_mode": "GZ", "source_mode": "POOL", **extra}
        _replace_scene(True, False)
        assert run(**{**kw, "clone_mode": "DUPLICATE"}) == {"FINISHED"}
        want = _rounded(clones())
        a, b = _replace_scene(True, False)
        before = _rounded([b])
        assert run(**{**kw, "clone_mode": "REPLACE"}) == {"FINISHED"}
        locked = "locked_slots_data" in extra
        if locked:
            assert _rounded([b]) == before, "the source of a locked slot stays where it is"
        assert _rounded(([a] if locked else [a, b]) + clones()) == want, extra


def prefs():
    return bpy.context.preferences.addons[ADDON].preferences


def test_remembered_settings_sanitised():
    reset()
    src = cube("Src")
    select(src)
    assert prefs().radial_array_remember_settings is True
    bpy.context.scene.cursor.location = src.location      # Active to Cursor arc is degenerate

    def remembered(op, context):
        op.count = 9
        op.pivot_mode = "ACTIVE"
        op.axis_mode = "CZ"
        op.arc_mode = "CURSOR"
        op.align_mode = "ROTATE"

    out = drive_modal([key("RET")], setup=remembered)
    kw = out["props"]
    assert kw["count"] == 9 and kw["align_mode"] == "ROTATE", kw
    assert kw["axis_mode"] == "LZ", "a cursor axis moves into the Active pivot's frame"
    assert kw["arc_mode"] == "FULL", "a degenerate Active to Cursor arc falls back to 360"
    remove_arrays()

    def normal(op, context):
        op.pivot_mode = "ACTIVE_CURSOR"
        op.axis_mode = "NORMAL"

    select(src)
    out = drive_modal([key("RET")], setup=normal)
    assert out["props"]["axis_mode"] == "CZ", out["props"]["axis_mode"]
    remove_arrays()


def test_remember_off_resets():
    reset()
    src = cube("Src")
    select(src)
    prefs().radial_array_remember_settings = False
    try:
        def remembered(op, context):
            op.count = 9
            op.arc_mode = "90"
            op.clone_mode = "INSTANCE"

        out = drive_modal([key("RET")], setup=remembered)
    finally:
        prefs().radial_array_remember_settings = True
    kw = out["props"]
    assert (kw["count"], kw["arc_mode"], kw["clone_mode"]) == (6, "FULL", "DUPLICATE"), kw


def test_preferences_saved_section():
    from InteractionOps.prefs.iops_prefs import get_iops_prefs
    prefs().radial_array_remember_settings = False
    try:
        section = get_iops_prefs()["RADIAL_ARRAY"]
        assert section["radial_array_remember_settings"] is False, section
    finally:
        prefs().radial_array_remember_settings = True


def grid(name, segments=388, location=(2.0, 0.0, 0.0)):
    """A flat grid of segments**2 quads (388 -> 150,544 polygons)."""
    data = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=segments, y_segments=segments, size=0.5)
    bm.to_mesh(data)
    bm.free()
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    return ob


def test_box_geometry_faces_outward():
    reset()
    ob = cube("Box", location=(0.0, 0.0, 0.0), size=1.0)
    bpy.context.view_layer.update()
    from InteractionOps.utils import preview_geom
    from mathutils import Vector
    arr_v, arr_t, arr_e = preview_geom.object_arrays(ob, box=True)
    verts = [Vector(v) for v in arr_v]
    tris = [tuple(int(i) for i in t) for t in arr_t]
    edges = [tuple(int(i) for i in e) for e in arr_e]
    assert len(verts) == 8 and len(edges) == 12 and len(tris) == 12
    for a, b, c in tris:
        n = (verts[b] - verts[a]).cross(verts[c] - verts[a])
        centroid = (verts[a] + verts[b] + verts[c]) / 3.0
        assert n.dot(centroid) > 0, "box triangle wound inward"
    for a, b in edges:
        assert abs((verts[a] - verts[b]).length - 1.0) < 1e-6, "box edge is not a cube side"


def test_light_mode_heavy_source():
    reset()
    src = grid("Heavy")
    select(src)
    assert prefs().radial_array_heavy_polygons == 50000
    timing = {}

    def count_12(op, context):
        op.count = 12
        op._dirty = True

    def time_preview(op, context):
        mod = op_module()
        t0 = time.perf_counter()
        for i in range(20):                 # every hover change rebuilds the preview
            op._hover_slot = 1 + i % 11
            op._dirty = True
            mod._build_ghost_segments(op, context)
        timing["preview"] = (time.perf_counter() - t0) / 20
        t0 = time.perf_counter()
        op._rebuild_sources(context)
        timing["sources"] = time.perf_counter() - t0
        ghosts = mod._build_ghost_segments(op, context)
        placed = ghosts[0] + ghosts[2] + ghosts[3]      # normal + hovered + locked
        op._test_out = {"ghosts": len(placed),
                        "boxes": all(g.is_box and len(g) == 12 for g, _m, _r in placed),
                        "label": op._clone_label()}

    out = drive_modal([count_12, time_preview, key("RET")])
    print(f"    150,544 polygons x 12: preview rebuild {timing['preview'] * 1000:.2f} ms, "
          f"source scan {timing['sources'] * 1000:.2f} ms")
    assert out["light_mode"] is True
    assert out["cache_sizes"] == [8], out["cache_sizes"]
    assert out["ghosts"] == 11 and out["boxes"], (out["ghosts"], out["boxes"])
    assert timing["preview"] < 0.05, timing
    assert timing["sources"] < 0.5, timing
    assert out["label"] == "Linked (heavy source, 150,544 polygons)", out["label"]
    kw = out["props"]
    assert kw["clone_mode"] == "DUPLICATE", "light mode must not change the remembered clone type"
    assert kw["light_mode"] is True and kw["source_polygons"] == 150544, kw
    got = clones()
    assert len(got) == 11 and all(o.data is src.data for o in got), "light mode makes linked clones"
    # redo: the property decides, with or without light mode
    remove_arrays()
    select(src)
    run(**kw)
    assert len(clones()) == 11 and all(o.data is src.data for o in clones())
    remove_arrays()
    select(src)
    run(**dict(kw, light_mode=False, count=3))
    assert len(clones()) == 2 and all(o.data is not src.data for o in clones())


def test_light_mode_d_makes_full_copies():
    reset()
    src = grid("Heavy", segments=300)          # 90,000 polygons
    select(src)

    def copied(op, context):
        op._test_out = {"copied": op._copied_polygons()}

    out = drive_modal([copied, key("D"), key("RET")])
    assert out["light_mode"] is False
    assert out["copied"] == 450000, out["copied"]     # the figure the D warning states
    assert out["props"]["clone_mode"] == "DUPLICATE"
    assert out["cache_sizes"] == [8], "the preview stays a bounding box"
    got = clones()
    assert len(got) == 5 and all(o.data is not src.data for o in got)


def test_heavy_instance_keeps_full_copies():
    """An Empty instancing a heavy collection weighs only on the preview: its
    copies share the collection, so light mode (linked clones) stays off and
    the mesh beside it is still copied in full; the preview turns to boxes."""
    reset()
    src = cube("Small", location=(2.0, 0.0, 0.0), size=1.0)
    heavy = grid("HeavyLib")
    lib = bpy.data.collections.new("Lib")
    lib.objects.link(heavy)
    bpy.context.scene.collection.objects.unlink(heavy)
    inst = bpy.data.objects.new("Inst", None)
    inst.instance_type = "COLLECTION"
    inst.instance_collection = lib
    inst.location = (2.0, 2.0, 0.0)
    bpy.context.scene.collection.objects.link(inst)
    select(src, inst, active=src)
    out = drive_modal([key("RET")])
    assert out["light_mode"] is False, "an instanced collection must not switch to linked clones"
    assert out["props"]["source_polygons"] == 6, out["props"]["source_polygons"]
    assert out["cache_sizes"] == [8, 8], out["cache_sizes"]
    copies = [o for o in clones() if o.type == "MESH"]
    assert copies and all(o.data is not src.data for o in copies), "the mesh is copied in full"


def test_median_cursor_pivot():
    """Median-Cursor: center and axis from the 3D cursor, the circle plane
    lifted to the median of the selected origins, and the ring runs through
    that median instead of the active object: radius, slot 0 and a dragged
    radius all refer to it. Q cycles Active-Cursor -> Median-Cursor."""
    reset()
    a = cube("A", location=(3.0, 0.0, 0.0))
    b = cube("B", location=(0.0, 3.0, 2.0))
    c = cube("C", location=(-3.0, 0.0, 7.0))
    select(a, b, c, active=a)
    bpy.context.scene.cursor.location = (1.0, 1.0, 0.0)
    bpy.context.scene.cursor.rotation_euler = (0.0, 0.0, 0.0)
    median = Vector((0.0, 1.0, 3.0))
    pivot = Vector((1.0, 1.0, 3.0))
    mod = op_module()

    def setup(op, context):
        op.pivot_mode = "ACTIVE_CURSOR"
        op.axis_mode = "CZ"
        op.source_mode = "GROUP"
        op.align_mode = "ALIGN"
        op.count = 4

    def read(op, context):
        axis = Vector((0.0, 0.0, 1.0))
        op._test_out = {"pivot": tuple(round(x, 5) for x in op.pivot_co),
                        "mode": op.pivot_mode,
                        "radius": mod._natural_radius(op),
                        "start": mod._arc_effective_start(op, axis)}
        op.radius_override = 10.0
        op._dirty = True

    try:
        out = drive_modal([key("Q"), read, key("RET")], setup=setup)
        assert out["mode"] == "MEDIAN_CURSOR", out["mode"]
        assert out["pivot"] == tuple(pivot), out["pivot"]
        assert out["props"]["pivot_mode"] == "MEDIAN_CURSOR", out["props"]["pivot_mode"]
        assert abs(out["radius"] - (median - pivot).length) < 1e-5, out["radius"]
        assert abs(out["start"] - math.pi) < 1e-5, out["start"]      # median sits at -X of the pivot
        made = [o for o in clones() if o.name.startswith("A.")]
        assert made, "no clones of the active"
        for clone in made:
            delta = clone.matrix_world @ a.matrix_world.inverted()
            moved = delta @ median
            planar = (moved - pivot)
            planar.z = 0.0
            assert abs(planar.length - 10.0) < 1e-4, (clone.name, planar.length)
    finally:
        bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
        remove_arrays()


def test_group_align_keeps_layout():
    """Group + Align with differently rotated collection instancers: every
    slot is a rigid copy of the whole selection (the active object's axes are
    not re-aimed, which would swing the others), and the preview ghosts sit
    exactly where the clones land."""
    reset()
    lib = bpy.data.collections.new("Lib")
    for name, loc in (("LibA", (0.0, 0.0, 0.0)), ("LibB", (1.0, 0.3, 0.0))):
        ob = cube(name, location=loc)
        bpy.context.scene.collection.objects.unlink(ob)
        lib.objects.link(ob)
    layout = (((-2.15, 5.96, -2.8), (1.57, 0.66, 1.57)), ((-1.39, 5.96, -2.8), (-1.57, 0.66, 1.57)),
              ((-1.39, 5.96, 2.13), (-1.57, -0.66, 1.57)), ((-2.15, 5.96, 2.12), (1.57, -0.66, 1.57)))
    objs = []
    for i, (loc, rot) in enumerate(layout):
        e = bpy.data.objects.new(f"Inst{i}", None)
        e.instance_type = "COLLECTION"
        e.instance_collection = lib
        e.location = loc
        e.rotation_euler = rot
        bpy.context.scene.collection.objects.link(e)
        objs.append(e)
    bpy.context.scene.cursor.location = (-1.8, -0.6, -70.0)
    select(*objs, active=objs[1])
    bpy.context.view_layer.update()
    orig = {o.name: o.matrix_world.copy() for o in objs}
    mod = op_module()
    seen = {}

    def setup(op, context):
        op.source_mode = "GROUP"
        op.pivot_mode = "ACTIVE_CURSOR"
        op.axis_mode = "CZ"
        op.align_mode = "ALIGN"
        op.count = 4

    def grab(op, context):
        ghosts = mod._build_ghost_segments(op, context)
        seen["ghost"] = [m.translation.copy() for _g, m, _r in ghosts[0] + ghosts[2] + ghosts[3]]

    try:
        drive_modal([grab, key("RET")], setup=setup)
    finally:
        bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    made = [o for o in array_objects().values() if o.type == "EMPTY" and o.instance_collection is lib]
    assert len(made) == 12, len(made)
    for clone in (o for o in made if o.name.startswith("Inst1")):
        delta = clone.matrix_world @ orig["Inst1"].inverted()
        tilt = (delta.to_3x3() @ Vector((0.0, 0.0, 1.0)) - Vector((0.0, 0.0, 1.0))).length
        assert tilt < 1e-4, f"{clone.name}: the group is tilted off the array axis ({tilt:.3f})"
        for name, mw in orig.items():
            want = delta @ mw
            best = min((want.translation - o.matrix_world.translation).length for o in made)
            assert best < 1e-4, (clone.name, name, best)
    real = sorted(tuple(round(x, 4) for x in o.matrix_world.translation) for o in made)
    ghost = sorted(tuple(round(x, 4) for x in t) for t in seen["ghost"])
    assert real == ghost, (real[:3], ghost[:3])
    remove_arrays()


def test_light_mode_threshold_off():
    reset()
    src = grid("Heavy", segments=300)
    select(src)
    prefs().radial_array_heavy_polygons = 0
    try:
        out = drive_modal([key("RET")])
    finally:
        prefs().radial_array_heavy_polygons = 50000
    assert out["light_mode"] is False
    assert out["cache_sizes"] == [len(src.data.vertices)]
    assert all(o.data is not src.data for o in clones())


def array_empties():
    return [o for o in bpy.data.objects
            if o.type == "EMPTY" and o.iops_radial_array.params]


def make_array(**props):
    reset()
    src = cube("Src")
    select(src)
    args = {"count": 6, "pivot_mode": "CURSOR", "axis_mode": "GZ"}
    args.update(props)
    assert run(**args) == {"FINISHED"}
    return src


def test_array_empty_layout():
    import json
    src = make_array(axis_offset=0.5)
    empties = array_empties()
    assert len(empties) == 1, empties
    empty = empties[0]
    assert empty.name == "RadialArray_Src"
    assert [c.name for c in empty.users_collection] == ["_RadialArray_Src"]
    assert (empty.matrix_world.translation - Vector((0.0, 0.0, 0.5))).length < 1e-5
    z = empty.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))
    assert (z - Vector((0.0, 0.0, 1.0))).length < 1e-5, z
    got = clones()
    assert len(got) == 5
    assert all(o.parent is empty and o.iops_radial_array.is_clone for o in got)
    assert positions(got) == positions_on_ring(2.0, 0.5, [60, 120, 180, 240, 300])
    data = json.loads(empty.iops_radial_array.params)
    assert data["version"] == 1 and data["props"]["count"] == 6, data
    assert "is_baked" not in data["props"] and "edit_target" not in data["props"]
    assert [i.obj for i in empty.iops_radial_array.sources] == [src]
    assert not src.iops_radial_array.is_clone and not src.iops_radial_array.params


def positions_on_ring(radius, z, degrees, center=(0.0, 0.0)):
    return sorted((round(center[0] + radius * math.cos(math.radians(d)), 4),
                   round(center[1] + radius * math.sin(math.radians(d)), 4), round(z, 4))
                  for d in degrees)


def test_reedit_rebuilds_under_same_empty():
    src = make_array(axis_offset=0.5)
    empty = array_empties()[0]
    empty.location.x += 10.0                    # the user moves the array
    bpy.context.view_layer.update()
    for o in clones():
        o["old_clone"] = True                   # names are reused, so tag the old ones
    assert len(bpy.data.meshes) == 6
    keeper = bpy.data.objects.new("HandParented", None)
    bpy.context.scene.collection.objects.link(keeper)
    keeper.parent = empty
    a_clone = next(iter(clones()))
    select(a_clone)                              # re-edit from a clone
    out = drive_modal([key("EQUAL"), key("RET")])
    kw = out["props"]
    assert kw["edit_target"] == empty.name and kw["pivot_mode"] == "EMPTY" and kw["axis_mode"] == "NORMAL", kw
    assert kw["count"] == 7
    assert array_empties() == [empty], "the edit reuses the Empty"
    got = clones()
    assert len(got) == 6 and not any("old_clone" in o for o in got), "old clones replaced"
    assert not any("old_clone" in o for o in bpy.data.objects), "old clones deleted"
    assert len(bpy.data.meshes) == 7, "orphaned mesh copies removed (source + 6 copies)"
    assert keeper.name in bpy.data.objects and keeper.parent is empty, "hand-parented objects stay"
    # pivot from the moved Empty (offset kept): ring of radius 8 around (10, 0)
    for o in got:
        d = (o.matrix_world.translation - Vector((10.0, 0.0, 0.5))).length
        assert abs(d - 8.0) < 1e-3, d
    assert (empty.matrix_world.translation - Vector((10.0, 0.0, 0.5))).length < 1e-4
    assert all(o.parent is empty for o in got)
    assert src.select_get() is False and got[0].select_get() in (True, False)

    # the redo panel on the edited array: execute with edit_target reuses the Empty
    select(got[0])
    assert run(**dict(kw, count=4)) == {"FINISHED"}
    assert array_empties() == [empty]
    assert len(clones()) == 3 and all(o.parent is empty for o in clones())


def test_reedit_cursor_arc_keeps_its_end_point():
    reset()
    src = cube("Src")
    bpy.context.scene.cursor.location = (0.0, 2.0, 0.0)
    select(src)
    run(count=3, pivot_mode="CURSOR", axis_mode="GZ", arc_mode="CURSOR")
    before = positions(clones())
    assert len(before) == 2, before
    empty = array_empties()[0]
    bpy.context.scene.cursor.location = (5.0, 5.0, 0.0)   # the cursor moves on
    select(empty)
    out = drive_modal([key("RET")])
    assert out["props"]["use_arc_end"] is True
    assert positions(clones()) == before, (positions(clones()), before)


def test_reedit_cancel_unhides():
    make_array()
    empty = array_empties()[0]
    names = sorted(o.name for o in clones())
    select(empty)
    seen = {}

    def hidden(op, context):
        seen["hidden"] = all(not bpy.data.objects[n].visible_get() for n in names)

    out = drive_modal([hidden, key("ESC")])
    assert out["result"] == {"CANCELLED"}
    assert seen["hidden"], "old clones hidden during the edit"
    assert sorted(o.name for o in clones()) == names
    assert all(bpy.data.objects[n].visible_get() for n in names), "cancel shows them again"


def test_reedit_deleted_source_refused():
    src = make_array()
    empty = array_empties()[0]
    bpy.data.objects.remove(src)
    select(empty)
    out = drive_modal([], expect_error=True)
    assert out["begin_error"] and "deleted" in out["begin_error"], out


def test_reedit_d_skips_replace_and_match_refused():
    make_array(clone_mode="INSTANCE")
    empty = array_empties()[0]
    select(empty)
    out = drive_modal([key("D"), key("A"), key("RET")])
    kw = out["props"]
    assert kw["clone_mode"] == "DUPLICATE", "Linked -> Duplicate: Replace is skipped"
    assert kw["match_active"] is False
    assert array_empties() == [empty]


def test_replace_and_match_make_no_empty():
    reset()
    a = cube("A", location=(2.0, 0.0, 0.0))
    b = cube("B", location=(0.0, 0.0, 3.0))
    select(a, b, active=a)
    run(count=4, pivot_mode="CURSOR", axis_mode="GZ", source_mode="POOL", clone_mode="REPLACE")
    assert not array_empties()
    reset()
    a = cube("A", location=(2.0, 0.1, 0.0))
    select(a)
    run(count=4, pivot_mode="CURSOR", axis_mode="GZ", match_active=True)
    assert not array_empties()


def test_remembered_empty_pivot_falls_back():
    reset()
    src = cube("Src")
    select(src)

    def remembered(op, context):
        op.pivot_mode = "EMPTY"
        op.axis_mode = "NORMAL"

    out = drive_modal([key("RET")], setup=remembered)
    assert out["props"]["pivot_mode"] == "ACTIVE_CURSOR" and out["props"]["axis_mode"] == "CZ", out["props"]
    assert array_empties(), "a fresh array gets an Empty"


def empty_of(source):
    return next(e for e in array_empties()
                if [i.obj for i in e.iops_radial_array.sources] == [source])


def test_reedit_never_deletes_a_copied_clone_used_as_source():
    src_a = make_array()
    clone_a = clones()[0]
    copy = clone_a.copy()                       # Shift+D of a clone keeps the clone flag
    bpy.context.scene.collection.objects.link(copy)
    mw = clone_a.matrix_world.copy()
    copy.parent = None
    copy.matrix_world = mw
    copy.location.z += 5.0
    assert copy.iops_radial_array.is_clone
    select(copy)
    assert run(count=4, pivot_mode="CURSOR", axis_mode="GZ") == {"FINISHED"}
    assert not copy.iops_radial_array.is_clone, "a stored source is no clone"
    empty_b = empty_of(copy)
    mw = copy.matrix_world.copy()
    copy.parent = empty_b                       # the user parents the source to Empty B
    copy.matrix_world = mw
    copy.iops_radial_array.is_clone = True      # and the flag comes back somehow
    bpy.context.view_layer.update()
    select(empty_b)
    out = drive_modal([key("RET")])
    assert out["result"] == {"FINISHED"}
    assert copy.name in bpy.data.objects, "the source survived the re-edit"
    kids = [o for o in empty_b.children if o is not copy]
    assert len(kids) == 3 and all(o.iops_radial_array.is_clone for o in kids), kids
    assert empty_of(src_a) is not None and len(empty_of(src_a).children) == 5


def test_reedit_keeps_a_nested_array():
    src_b = make_array(count=4)
    empty_b = array_empties()[0]
    host = sorted(empty_b.children, key=lambda o: o.name)[0]
    other = cube("Other", location=(0.0, 0.0, 6.0))
    bpy.context.scene.cursor.location = (0.0, 0.0, 4.0)
    select(other)
    assert run(count=3, pivot_mode="CURSOR", axis_mode="GZ") == {"FINISHED"}
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    empty_a = empty_of(other)
    mw = empty_a.matrix_world.copy()
    empty_a.parent = host                       # array A nested under a clone of B
    empty_a.matrix_world = mw
    bpy.context.view_layer.update()
    a_clones = [o.name for o in empty_a.children]
    assert len(a_clones) == 2
    select(empty_b)
    drive_modal([key("RET")])
    assert empty_a.name in bpy.data.objects
    assert sorted(o.name for o in empty_a.children) == sorted(a_clones), "array A keeps its clones"
    assert (empty_a.matrix_world.translation - mw.translation).length < 1e-5, "and its place"
    assert len(empty_of(src_b).children) == 3


def test_reedit_undo_after_reset_keeps_the_axis():
    make_array(axis_mode="GX")
    empty = array_empties()[0]
    select(empty)
    seen = {}

    def axis(op, context):
        seen["axis"] = op_module()._resolve_axis(op, context).copy()
        seen["mode"] = op.axis_mode

    drive_modal([key("B"), key("Z", ctrl=True), axis, key("ESC")])
    assert seen["mode"] == "NORMAL"
    assert (seen["axis"] - Vector((1.0, 0.0, 0.0))).length < 1e-5, seen["axis"]


def test_light_mode_d_is_undoable():
    reset()
    src = grid("Heavy", segments=300)
    select(src)
    out = drive_modal([key("D"), key("Z", ctrl=True), key("RET")])
    assert out["light_mode"] is True, "Ctrl+Z brings light mode back"
    assert all(o.data is src.data for o in clones())


def test_replace_is_not_remembered():
    reset()
    src = cube("Src")
    select(src)

    def remembered(op, context):
        op.clone_mode = "REPLACE"

    out = drive_modal([key("RET")], setup=remembered)
    assert out["props"]["clone_mode"] == "DUPLICATE"
    assert (src.location - Vector((2.0, 0.0, 0.0))).length < 1e-6


def test_reedit_all_locked_is_refused():
    make_array()
    empty = array_empties()[0]
    names = sorted(o.name for o in empty.children)
    select(empty)
    out = drive_modal([key("M"), key("RET"), key("ESC")])
    assert out["result"] == {"CANCELLED"}, "Enter with every clone locked keeps the modal"
    assert sorted(o.name for o in empty.children) == names
    assert all(o.visible_get() for o in empty.children)
    kw = out["props"]
    select(empty)
    assert run(**dict(kw, locked_slots_data="1,2,3,4,5")) == {"CANCELLED"}
    assert sorted(o.name for o in empty.children) == names


def test_reedit_follows_empty_axis_not_spin():
    make_array()
    empty = array_empties()[0]
    empty.rotation_euler = (math.radians(90.0), 0.0, 0.0)   # Z now along -Y
    bpy.context.view_layer.update()
    select(empty)
    drive_modal([key("RET")])
    for o in clones():
        assert abs(o.matrix_world.translation.y) < 1e-4, "ring lies in the plane normal to the Empty's Z"


def test_unregister_is_clean():
    bpy.ops.preferences.addon_disable(module=ADDON)
    assert not hasattr(bpy.types.Object, "iops_radial_array")
    enable_addon()
    assert hasattr(bpy.types.Object, "iops_radial_array")


TESTS = [
    test_properties_and_skip_save,
    test_execute_full_circle,
    test_execute_locked_slots_and_arc,
    test_execute_radius_offset_local_rotation,
    test_modal_confirm_then_redo_same_result,
    test_modal_locks_and_view_axis_redo,
    test_modal_undo_redo_history,
    test_match_redo,
    test_replace_redo,
    test_replace_lands_on_the_same_slots_as_duplicate,
    test_replace_pool_overflow_and_locked,
    test_remembered_settings_sanitised,
    test_remember_off_resets,
    test_preferences_saved_section,
    test_box_geometry_faces_outward,
    test_light_mode_heavy_source,
    test_light_mode_d_makes_full_copies,
    test_light_mode_threshold_off,
    test_array_empty_layout,
    test_reedit_rebuilds_under_same_empty,
    test_reedit_cursor_arc_keeps_its_end_point,
    test_reedit_cancel_unhides,
    test_reedit_deleted_source_refused,
    test_reedit_d_skips_replace_and_match_refused,
    test_replace_and_match_make_no_empty,
    test_remembered_empty_pivot_falls_back,
    test_reedit_never_deletes_a_copied_clone_used_as_source,
    test_reedit_keeps_a_nested_array,
    test_reedit_undo_after_reset_keeps_the_axis,
    test_light_mode_d_is_undoable,
    test_replace_is_not_remembered,
    test_reedit_all_locked_is_refused,
    test_reedit_follows_empty_axis_not_spin,
    test_heavy_instance_keeps_full_copies,
    test_median_cursor_pivot,
    test_group_align_keeps_layout,
    test_unregister_is_clean,
]


def main():
    require_isolated_user_resources()
    enable_addon()
    # preferences a previous run saved into the scratch user folder must not leak in
    prefs().radial_array_remember_settings = True
    prefs().radial_array_heavy_polygons = 50000
    failed = 0
    for test in TESTS:
        try:
            test()
            print("PASS", test.__name__)
        except Exception:
            failed += 1
            print("FAIL", test.__name__)
            traceback.print_exc()
    print(f"{len(TESTS) - failed}/{len(TESTS)} passed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
