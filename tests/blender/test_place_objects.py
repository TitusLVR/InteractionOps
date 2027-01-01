"""Headless tests of the operators that place objects: Align Between Two, Visual Origin (F1), Align to Face,
KitBash Grid (Objects mode), Grid from Active and Object Replace.
Run from the repo root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_place_objects.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import math
import os
import sys
import traceback
from types import SimpleNamespace

import bmesh
import bpy
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _isolation import require_isolated_user_resources  # noqa: E402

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


def reset():
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def box(name, lo=(-0.5, -0.5, -0.5), hi=(0.5, 0.5, 0.5), location=(0, 0, 0), parent=None):
    data = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = [b if c > 0 else a for a, b, c in zip(lo, hi, v.co)]
    bm.to_mesh(data)
    bm.free()
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = location
    ob.parent = parent
    return ob


def update():
    bpy.context.view_layer.update()


def select(*objs):
    """Select these, the first one is active."""
    update()
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob in objs)
    bpy.context.view_layer.objects.active = objs[0]
    update()


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    region = next(r for r in area.regions if r.type == "WINDOW")
    return bpy.context.temp_override(window=win, area=area, region=region)


def run(name, **props):
    with view3d():
        result = getattr(bpy.ops.iops, name)("EXEC_DEFAULT", **props)
    update()
    return result


def close(a, b, eps=1e-4):
    return all(abs(x - y) <= eps for x, y in zip(a, b))


def same_matrix(a, b, eps=1e-4):
    return all(close(r, s, eps) for r, s in zip(a, b))


def empty(name, location=(0, 0, 0), rotation=(0, 0, 0), scale=(1, 1, 1), parent=None):
    ob = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler, ob.scale, ob.parent = location, rotation, scale, parent
    return ob


def moved_root(name="Root", scale=2.0):
    return empty(name, (5, -3, 1), (0, 0, 0.6), (scale,) * 3)


def pos(ob):
    return ob.matrix_world.translation


def borrow(cls, **state):
    """Plain object with the methods of an operator class."""
    op = type("Op", (), {k: v for k, v in vars(cls).items() if not k.startswith("__")})()
    op.report = lambda *a: None
    for k, v in state.items():
        setattr(op, k, v)
    return op


# --- Align Between Two ----------------------------------------------------------------------

def test_between_count_zero():
    a, b = box("A"), box("B", location=(4, 0, 0))
    select(a, b)
    n = len(bpy.data.collections)
    assert run("object_align_between_two", count=0, select_duplicated=True) == {"FINISHED"}
    assert len(bpy.data.objects) == 2 and len(bpy.data.collections) == n
    assert a.select_get() and b.select_get()


def test_between_places_and_selects():
    a, b = box("A"), box("B", location=(4, 0, 0))
    select(a, b)
    run("object_align_between_two", count=3)
    new = [o for o in bpy.data.objects if o not in (a, b)]
    assert sorted(round(pos(o).x, 4) for o in new) == [1, 2, 3]
    assert all(o.select_get() for o in new) and not a.select_get()


def test_between_panel_draws_existing_properties():
    from InteractionOps.operators.align_between_two import IOPS_OT_Align_between_two as cls
    drawn = []
    col = SimpleNamespace(prop=lambda op, name: drawn.append(name), separator=lambda: None)
    op = SimpleNamespace(layout=SimpleNamespace(column=lambda align: col))
    cls.draw(op, bpy.context)
    known = {p.identifier for p in bpy.ops.iops.object_align_between_two.get_rna_type().properties}
    assert drawn and set(drawn) <= known, set(drawn) - known


# --- Visual Origin --------------------------------------------------------------------------

def test_visual_origin_f1_keeps_the_active_object():
    from InteractionOps.operators.object_visual_origin import IOPS_OT_VisualOrigin as cls
    obs = [box(n, location=(3 * i, 0, 0)) for i, n in enumerate("ABC")]
    for active in obs:
        select(active, *obs)
        op = borrow(cls)
        with view3d():
            op.getBBOX_from_selected(bpy.context)
        assert bpy.context.view_layer.objects.active == active, active.name
        assert all(o.select_get() for o in obs)
        size = op.vp_group.bound_box
        assert close(size[0], (-0.5, -0.5, -0.5)) and close(size[6], (6.5, 0.5, 0.5)), list(map(tuple, size))
        bpy.data.objects.remove(op.vp_group)


# --- Align to Face --------------------------------------------------------------------------

def face_op(ob):
    """Start the modal on the top face of a box. Returns (send, op)."""
    from InteractionOps.operators.object_align_to_face import IOPS_OT_AlignObjectToFace as cls
    select(ob)
    bpy.ops.object.mode_set(mode="EDIT")
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.active = max(bm.faces, key=lambda f: f.calc_center_median().z)
    op = borrow(cls, loc=[0.0, 0.0, 0.0])
    area = SimpleNamespace(type="VIEW_3D", tag_redraw=lambda: None)

    def call(method, type="NONE", value="PRESS", shift=False):
        with view3d():
            ctx = SimpleNamespace(
                object=ob, area=area, region=bpy.context.region, view_layer=bpy.context.view_layer,
                preferences=bpy.context.preferences,
                window_manager=SimpleNamespace(modal_handler_add=lambda op: None))
            event = SimpleNamespace(type=type, value=value, shift=shift, ctrl=False, alt=False, oskey=False,
                                    mouse_x=0, mouse_y=0, mouse_region_x=0, mouse_region_y=0)
            result = getattr(op, method)(ctx, event)
        update()
        return result
    call("invoke")
    return lambda *a, **k: call("modal", *a, **k), op


def test_face_nudge_starts_where_the_object_is():
    for parented in (False, True):
        reset()
        ob = box("Part", location=(1, 2, 3), parent=moved_root() if parented else None)
        ob.rotation_euler = (0.3, 0.2, 0.1)
        ob.scale = (1, 2, 3)
        update()
        before = ob.matrix_world.copy()
        send, op = face_op(ob)
        for axis, i in (("X", 0), ("Y", 1), ("Z", 2)):
            start = pos(ob).copy()
            send(axis, shift=True)
            assert close(pos(ob), start), (axis, pos(ob), start)
            send("WHEELUPMOUSE", shift=True)
            send("WHEELUPMOUSE", shift=True)
            send("WHEELDOWNMOUSE", shift=True)
            start[i] += 0.5
            assert close(pos(ob), start), (axis, pos(ob), start)
        # the highlighted edge goes with the object
        ends = [ob.matrix_world @ v.co for v in ob.data.vertices]
        assert all(any(close(p, e) for e in ends) for p in op.edge_co), op.edge_co
        send("X")
        assert close(pos(ob), start), "a turn after the nudge keeps the place"
        assert send("ESC") == {"CANCELLED"}
        assert same_matrix(ob.matrix_world, before)


def test_face_turns_parented_object_in_place():
    ob = box("Part", location=(1, 2, 3), parent=moved_root())
    ob.scale = (1, 2, 3)
    update()
    start, size = pos(ob).copy(), ob.matrix_world.to_scale()
    send, _op = face_op(ob)
    for key in ("Z", "Y", "X"):
        send(key)
        assert close(pos(ob), start), (key, pos(ob), start)
        assert close(ob.matrix_world.to_scale(), size), (key, ob.matrix_world.to_scale(), size)
        n = (ob.matrix_world.to_3x3() @ Vector((0, 0, 1))).normalized()
        assert abs(n["XYZ".index(key)]) > 0.9999, (key, n)


# --- KitBash Grid ---------------------------------------------------------------------------

def check_line(obs):
    """The world boxes of the objects stand in a row along X, 0.1 apart."""
    boxes = []
    for ob in obs:
        xs = [(ob.matrix_world @ v.co).x for v in ob.data.vertices]
        boxes.append((min(xs), max(xs), ob.name))
    boxes.sort()
    for a, b in zip(boxes, boxes[1:]):
        assert abs(b[0] - a[1] - 0.1) < 1e-3, boxes


def test_kitbash_parented_parts_stand_in_line():
    root = moved_root()
    plain = box("Plain")
    parts = [box(f"Part {i}", location=(i, i, i), parent=root) for i in range(3)]
    parts[1].scale = (1.5, 1.5, 1.5)
    select(plain, *parts)
    run("object_kitbash_grid", arrange_mode="LINEAR")
    check_line([plain, *parts])
    assert all(abs(pos(o).y) < 1e-3 and abs(pos(o).z) < 1e-3 for o in parts), [tuple(pos(o)) for o in parts]


def test_kitbash_parent_and_child_both_selected():
    for sort in ("NAME", "NAME_INV"):
        reset()
        a = box("A", location=(3, 3, 0))
        b = box("B", location=(1, 1, 1), parent=a)
        c = box("C", location=(1, 1, 1), parent=b)
        loose = box("Loose", location=(0, 0, 2), parent=a)        # not selected: goes with its parent
        select(a, b, c)
        run("object_kitbash_grid", arrange_mode="LINEAR", sort_by=sort)
        check_line([a, b, c])
        assert all(abs(pos(o).y - 3) < 1e-3 and abs(pos(o).z) < 1e-3 for o in (a, b, c)), sort
        assert close(pos(loose) - pos(a), (0, 0, 2)), sort


def test_kitbash_center_as_group_moves_each_part_once():
    for names in (("A", "B"), ("B", "A")):
        reset()
        parent = box(names[0], location=(3, 3, 0))
        child = box(names[1], location=(2, 0, 0), parent=parent)
        select(parent, child)
        run("object_kitbash_grid", arrange_mode="CENTER", center_as_group=True, sort_by="NAME")
        assert close(pos(parent), (-1, 0, 0)) and close(pos(child), (1, 0, 0)), (pos(parent), pos(child))


def test_kitbash_empties():
    for parented in (False, True):
        reset()
        root = moved_root() if parented else None
        groups = []
        for i in range(2):
            e = empty(f"Group {i}", (i, i, i), parent=root)
            box(f"Mesh {i}", parent=e)
            groups.append(e)
        inner = empty("Inner", (1, 0, 0), parent=groups[1])          # part of Group 1, selected too
        box("Inner mesh", parent=inner)
        select(*groups, inner)
        keep = inner.matrix_local.copy()
        run("object_kitbash_grid", arrange_mode="LINEAR")
        assert all(abs(pos(e).z) < 1e-4 for e in groups), [tuple(pos(e)) for e in groups]
        assert same_matrix(inner.matrix_local, keep)
        xs = []
        for e in groups:
            meshes = [o for o in e.children_recursive if o.type == "MESH"]
            x = [(o.matrix_world @ v.co).x for o in meshes for v in o.data.vertices]
            xs.append((min(x), max(x)))
        xs.sort()
        assert abs(xs[1][0] - xs[0][1] - 0.1) < 1e-3, xs


# --- Grid from Active -----------------------------------------------------------------------

def test_grid_flat_active_keeps_that_axis():
    plate = box("Plate", (-1, -0.5, 0), (1, 0.5, 0))
    part = box("Part", location=(2.2, 0.9, 0.37))
    select(plate, part)
    run("object_to_grid_from_active")
    assert close(pos(part), (2, 1, 0.37)), pos(part)


def test_grid_keeps_parent_scale_and_the_active():
    plate = box("Cell", (-1, -0.5, -0.5), (1, 0.5, 0.5), (1, 2, 0), parent=moved_root("Other", 1.5))
    plate.rotation_euler.z = math.radians(20)
    plate.scale = (-1, 1, 2)
    root = moved_root()
    part = box("Part", parent=root)
    part.scale = (0.5, 3, 0.25)
    mirrored = box("Mirrored")
    mirrored.scale = (1, -2, 1)
    update()
    home = plate.matrix_world.copy()
    channels = [tuple(v) for v in (plate.location, plate.rotation_euler, plate.scale)]
    frame = Matrix.LocRotScale(home.translation, (Matrix.Rotation(0.6 + math.radians(20), 3, "Z")), None)
    size = Vector((3, 1.5, 3))
    for ob, cell in ((part, (1, 2, -1)), (mirrored, (-2, 0, 1))):
        m = ob.matrix_world.copy()
        m.translation = frame @ (Vector(cell) * size + Vector((0.2, -0.3, 0.1)))
        ob.matrix_world = m
    part.scale = (0.5, 3, 0.25)
    mirrored.scale = (1, -2, 1)
    select(plate, part, mirrored)
    run("object_to_grid_from_active")
    assert plate.parent and [tuple(v) for v in (plate.location, plate.rotation_euler, plate.scale)] == channels
    assert same_matrix(plate.matrix_world, home, 0)
    assert part.parent == root and close(part.scale, (0.5, 3, 0.25)), (part.parent, part.scale)
    assert mirrored.parent is None and close(mirrored.scale, (1, -2, 1)), mirrored.scale
    for ob, cell, signs in ((part, (1, 2, -1), (1, 1, 1)), (mirrored, (-2, 0, 1), (1, -1, 1))):
        assert close(pos(ob), frame @ (Vector(cell) * size), 1e-3), (ob.name, pos(ob))
        for i in range(3):
            got = ob.matrix_world.to_3x3().col[i].normalized() * signs[i]
            assert close(got, frame.to_3x3().col[i], 1e-3), (ob.name, i, got)


def test_grid_leaves_objects_on_the_grid_alone():
    cell = box("Cell", location=(0.1, 0.2, 0.3))
    cell.rotation_euler.z = 0.5
    update()
    there = box("There", location=cell.matrix_world @ Vector((3, 2, 1)))
    there.rotation_euler = (0.4, 0.5, 0.6)
    select(cell, there)
    before = there.matrix_world.copy()
    run("object_to_grid_from_active")
    assert same_matrix(there.matrix_world, before, 0)


def test_grid_parent_and_child_both_selected():
    cell = box("Cell")
    a = box("A", location=(2.2, 0, 0))
    b = box("B", location=(0.8, 3.1, 0), parent=a)           # world (3, 3.1, 0)
    c = box("C", location=(1, -0.1, 0), parent=b)            # world (4, 3, 0): on the grid already
    select(cell, c, b, a)
    run("object_to_grid_from_active")
    got = [tuple(round(x, 4) for x in pos(o)) for o in (a, b, c)]
    assert got == [(2, 0, 0), (3, 3, 0), (4, 3, 0)], got
    assert b.parent == a and c.parent == b


# --- Object Replace -------------------------------------------------------------------------

def test_replace_does_not_hang_on_the_parent_of_the_source():
    target_root = empty("Target root", (0, 7, 0), (0, 0.4, 0), (3, 3, 3))
    source = box("Source", location=(1, 1, 1), parent=moved_root())
    free = box("Free", location=(4, 0, 0))
    free.rotation_euler.z = 0.3
    child = box("Child", location=(0, 1, 0), parent=target_root)
    select(source, free, child)
    want = [free.matrix_world.copy(), child.matrix_world.copy()]
    run("object_replace", mode="ADD")
    new = [o for o in bpy.data.objects if o.name.startswith("Source.")]
    assert len(new) == 2
    for ob, m, parent in zip(new, want, (None, target_root)):
        got = next(o for o in new if close(pos(o), m.translation))
        assert same_matrix(got.matrix_world, m), (ob.name, got.matrix_world, m)
        assert got.parent == parent, (ob.name, got.parent)


def test_replace_from_stored_places():
    from InteractionOps.operators.object_replace import serialize_matrices
    source = box("Source", location=(1, 1, 1), parent=moved_root())
    select(source)
    place = Matrix.Translation((4, 5, 6)) @ Matrix.Rotation(0.3, 4, "Z")
    run("object_replace", mode="ADD", stored_matrices=serialize_matrices([place]))
    new = next(o for o in bpy.data.objects if o.name == "Source.001")
    assert new.parent is None and same_matrix(new.matrix_world, place), (new.parent, new.matrix_world)


def test_replace_group_under_a_moved_parent():
    root = empty("Group", (1, 1, 0), (0, 0, 0), (1, 1, 1))
    root.parent = box("Carrier", location=(5, 0, 2))
    source = box("Source", parent=root)
    target = box("Target", location=(4, 6, 1))
    bpy.context.view_layer.update()
    select(source, target)
    want = target.matrix_world.copy()
    run("object_replace", mode="ADD", use_groups=True)
    new = next(o for o in bpy.data.objects if o.name == "Group.001")
    assert new.parent is None and same_matrix(new.matrix_world, want), (new.parent, new.matrix_world)


def main():
    require_isolated_user_resources()
    enable_addon()
    tests = [(n, f) for n, f in globals().items() if n.startswith("test_")]
    failed = 0
    for name, test in tests:
        try:
            reset()
            test()
            print("PASS", name)
        except Exception:
            failed += 1
            print("FAIL", name)
            traceback.print_exc()
    print(f"{len(tests) - failed}/{len(tests)} passed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
