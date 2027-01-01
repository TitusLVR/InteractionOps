"""Headless tests of Change Scale (iops.object_change_scale) and Object Normalize (iops.object_normalize).
Run from the repo root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_object_scale.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import math
import os
import sys
import traceback

import bmesh
import bpy
from mathutils import Euler, Vector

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


def look(ob):
    """World position of every vertex, and which way the faces look."""
    m = ob.matrix_world
    n = m.to_3x3().inverted().transposed()
    return ([m @ v.co for v in ob.data.vertices], [(n @ p.normal).normalized() for p in ob.data.polygons])


def same_look(a, b, eps=1e-4):
    return all(close(p, q, eps) for x, y in zip(a, b) for p, q in zip(x, y))


def change_scale(*objs, scale):
    """Run it on a stand-in that keeps the reports; returns them."""
    from InteractionOps.operators.object_change_scale import IOPS_OT_ChangeScale as cls
    op = type("Op", (), {k: v for k, v in vars(cls).items() if not k.startswith("__")})()
    messages = []
    op.scale, op.report = Vector(scale), lambda kind, text: messages.append((kind, text))
    select(*objs)
    with view3d():
        assert op.execute(bpy.context) == {"FINISHED"}
    update()
    return messages


def warnings(messages):
    return [text for kind, text in messages if kind == {"WARNING"}]


# --- Change Scale ---------------------------------------------------------------------------

def test_scale_single_object():
    ob = box("Part", location=(1, 2, 3))
    ob.scale, ob.rotation_euler = (2, 3, 4), (0.1, 0.2, 0.3)
    update()
    before = look(ob)
    messages = change_scale(ob, scale=(100, 100, 100))
    assert tuple(ob.scale) == (100, 100, 100) and same_look(look(ob), before)
    assert not warnings(messages), messages


def test_scale_mirrored_object_keeps_its_faces():
    ob = box("Part")
    ob.scale = (-2, 1, 1)
    select(ob)
    before = look(ob)
    run("object_change_scale", scale=(1, 1, 1))
    assert tuple(ob.scale) == (1, 1, 1) and same_look(look(ob), before)


def test_scale_linked_copies():
    a = box("A")
    others = []
    for i, scale in enumerate(((2, 2, 2), (4, 2, 1), (3, 3, 3))):
        ob = a.copy()
        ob.name = f"Copy {i}"
        bpy.context.scene.collection.objects.link(ob)
        ob.location, ob.scale = (5 * i + 5, 0, 0), scale
        others.append(ob)
    a.scale = (2, 2, 2)
    same, other, unselected = others
    update()
    before = [look(o) for o in (a, *others)]
    messages = change_scale(a, same, other, scale=(1, 1, 1))
    for ob, want in zip((a, *others), before):
        assert same_look(look(ob), want), (ob.name, tuple(ob.scale))
    assert tuple(a.scale) == (1, 1, 1) and tuple(same.scale) == (1, 1, 1)
    assert close(other.scale, (2, 1, 0.5)) and close(unselected.scale, (1.5, 1.5, 1.5))
    text = " ".join(warnings(messages))
    assert other.name in text and same.name not in text and unselected.name not in text, messages


def test_scale_zero_axis():
    a = box("A")
    flat = a.copy()
    flat.name = "Flat"
    bpy.context.scene.collection.objects.link(flat)
    a.scale, flat.scale = (2, 2, 2), (2, 2, 0)
    update()
    for active in (flat, a):
        before = [[m @ v.co for v in o.data.vertices] for o in (a, flat) for m in (o.matrix_world,)]
        change_scale(active, *(o for o in (a, flat) if o != active), scale=(1, 1, 1))
        after = [[m @ v.co for v in o.data.vertices] for o in (a, flat) for m in (o.matrix_world,)]
        assert all(close(p, q) for x, y in zip(before, after) for p, q in zip(x, y)), active.name


def test_scale_leaves_children_alone():
    parent = box("Parent", location=(1, 2, 3))
    parent.scale, parent.rotation_euler = (2, 1, 0.5), (0.1, 0.2, 0.3)
    twin = parent.copy()
    bpy.context.scene.collection.objects.link(twin)
    twin.location.x = 9
    kids = [box("Child", location=(1, 0, 0), parent=parent), box("Twin child", location=(0, 1, 0), parent=twin)]
    kids.append(box("Grandchild", location=(0, 0, 2), parent=kids[0]))
    both = box("Selected child", location=(0, 2, 0), parent=parent)
    both.scale = (3, 3, 3)
    hung = box("On a vertex", location=(0, 0, 1), parent=parent)
    hung.parent_type = "VERTEX"
    kids[0].rotation_euler = (0.5, 0.6, 0.7)            # with the stretched parent: a sheared child
    kids += [both, hung]
    update()
    before = [look(o) for o in kids]
    channels = [tuple(kids[0].location), tuple(kids[0].scale)]
    change_scale(parent, both, scale=(10, 20, 30))
    for ob, want in zip(kids, before):
        assert same_look(look(ob), want, 1e-3), ob.name
    assert close(parent.scale, (10, 20, 30)) and close(both.scale, (10, 20, 30))
    assert [tuple(kids[0].location), tuple(kids[0].scale)] == channels


def test_scale_shape_keys():
    ob = box("Part")
    ob.scale = (2, 2, 2)
    ob.shape_key_add(name="Basis")
    key = ob.shape_key_add(name="Key")
    key.data[0].co.x -= 1
    change_scale(ob, scale=(1, 1, 1))
    got = [abs(k.data[0].co.x) for k in ob.data.shape_keys.key_blocks]
    assert close(got, (1, 3)), got


# --- Object Normalize -----------------------------------------------------------------------

def test_normalize_rounds():
    ob = box("Part", location=(1.99999, 0.123456, 3))
    ob.rotation_euler = (math.radians(89.99999), 0, 0)
    ob.scale = (1.0049, 2.0001, 0.5)
    select(ob)
    run("object_normalize")
    assert close(ob.location, (2, 0.12, 3), 1e-6)
    assert abs(math.degrees(ob.rotation_euler.x) - 90) < 1e-4
    assert close(ob.dimensions, (1, 2, 0.5), 1e-5), ob.dimensions


def test_normalize_small_part_keeps_its_size():
    ob = box("Screw", (-0.002, -0.5, 0), (0.002, 0.5, 0))           # 0.004 x 1 x 0
    ob.scale = (1, 1.001, 1)
    select(ob)
    run("object_normalize")
    assert close(ob.dimensions, (0.004, 1, 0), 1e-6) and close(ob.scale, (1, 1, 1), 1e-6), (ob.dimensions, ob.scale)


def test_normalize_other_rotation_modes():
    want = Euler([math.radians(a) for a in (90, 12.35, -45)])
    off = Euler([math.radians(a) for a in (89.9991, 12.3512, -45.0021)]).to_quaternion()
    for mode in ("QUATERNION", "AXIS_ANGLE"):
        reset()
        ob = box("Part")
        ob.rotation_mode = mode
        if mode == "QUATERNION":
            ob.rotation_quaternion = off
        else:
            axis, angle = off.to_axis_angle()
            ob.rotation_axis_angle = (angle, *axis)
        select(ob)
        run("object_normalize", rotation=False)
        assert same_matrix(ob.matrix_world.to_3x3(), off.to_matrix(), 1e-6)
        run("object_normalize")
        assert ob.rotation_mode == mode
        assert same_matrix(ob.matrix_world.to_3x3(), want.to_matrix(), 2e-6), mode


def test_normalize_label_and_poll():
    props = bpy.ops.iops.object_normalize.get_rna_type().properties
    assert props["dimensions"].name == "Trim dimension", props["dimensions"].name
    from InteractionOps.operators.object_normalize import IOPS_OT_object_normalize as cls
    ob = box("Part")
    select(ob)
    with view3d():
        assert cls.poll(bpy.context)
        bpy.context.view_layer.objects.active = None
        assert not cls.poll(bpy.context)
    with bpy.context.temp_override(area=None):
        assert not cls.poll(bpy.context)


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
