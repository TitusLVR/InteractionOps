"""Headless tests of Drop It! (iops.object_drop_it): alignment, scale, offset and lowest face.
Run from the repo root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_drop_it.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import math
import os
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector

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


SLOPE = math.radians(30)


def ground(angle=0.0):
    """A big plane through the world origin, tilted around Y. Returns its normal."""
    ob = box("Ground", (-20, -20, 0), (20, 20, 0))
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20)
    bm.to_mesh(ob.data)
    bm.free()
    ob.rotation_euler.y = angle
    return Vector((math.sin(angle), 0, math.cos(angle)))


def drop(ob, **props):
    select(ob)
    props.setdefault("use_local_z", False)
    return run("object_drop_it", **props)


def test_flat_ground_changes_the_height_only():
    for method in ("NORMAL_ONLY", "PROJECT"):
        for mirror in (1, -1):
            reset()
            ground()
            ob = box("Part", location=(1, 2, 5))
            ob.rotation_euler.z = math.radians(35)
            ob.scale = (mirror, 2, 3)
            update()
            want = ob.matrix_world.copy()
            want.translation = (1, 2, 0)
            drop(ob, alignment_method=method)
            assert close(ob.scale, (mirror, 2, 3)), (method, ob.scale)
            assert same_matrix(ob.matrix_world, want), (method, mirror, ob.matrix_world)


def test_every_method_puts_own_z_on_the_normal():
    for method in ("NORMAL_ONLY", "PROJECT", "TRACK_TO"):
        reset()
        normal = ground(SLOPE)
        ob = box("Part", location=(1, 0, 5))
        ob.rotation_euler = (0.2, 0.1, 0.6)
        ob.scale = (1, 2, 3)
        drop(ob, alignment_method=method)
        m = ob.matrix_world.to_3x3()
        assert close(m.col[2].normalized(), normal), (method, m.col[2], normal)
        assert m.determinant() > 0 and close(ob.scale, (1, 2, 3)), (method, ob.scale)
        assert abs(ob.matrix_world.translation.dot(normal)) < 1e-4, method


def test_scaled_part_under_a_scaled_parent():
    normal = ground(SLOPE)
    root = bpy.data.objects.new("Root", None)
    bpy.context.scene.collection.objects.link(root)
    root.location, root.scale, root.rotation_euler = (3, 1, 0), (2, 2, 2), (0, 0, 0.7)
    ob = box("Part", location=(0, 0, 3), parent=root)
    ob.scale = (0.5, 1, 1)
    drop(ob, drop_it_offset=(0, 0, 0.5))
    assert close(ob.scale, (0.5, 1, 1)), ob.scale
    assert close(ob.matrix_world.to_scale(), (1, 2, 2)), ob.matrix_world.to_scale()
    assert close(ob.matrix_world.to_3x3().col[2].normalized(), normal)
    assert abs((ob.matrix_world.translation - Vector((0, 0, 0.5))).dot(normal)) < 1e-4


def test_align_off_keeps_rotation_and_scale():
    ground(SLOPE)
    ob = box("Part", location=(0, 0, 5))
    ob.rotation_euler, ob.scale = (0.3, 0.2, 0.5), (2, 3, 0.5)
    update()
    want = ob.matrix_world.copy()
    want.translation = (0, 0, 0)
    drop(ob, drop_it_align_to_surf=False)
    assert same_matrix(ob.matrix_world, want), (ob.scale, ob.matrix_world)


def test_offset_is_in_world_units_and_axes():
    for align in (True, False):
        reset()
        ground(SLOPE)
        ob = box("Part", location=(0, 0, 5))
        ob.scale = (4, 4, 4)
        drop(ob, drop_it_align_to_surf=align, drop_it_offset=(0.1, 0.2, 0.5))
        assert close(ob.matrix_world.translation, (0.1, 0.2, 0.5)), (align, ob.matrix_world.translation)


def test_lowest_face_ends_on_the_surface():
    for method in ("NORMAL_ONLY", "PROJECT", "TRACK_TO"):
        for angle in (0.0, SLOPE):
            reset()
            normal = ground(angle)
            # wide and low: on the slope its downhill side is lower in world Z than its base
            ob = box("Part", (-3, -3, -0.5), (3, 3, 0.7), (1, 1, 9))
            ob.scale = (1, 1, 2)
            drop(ob, alignment_method=method, respect_lowest_face=True)
            depth = [(ob.matrix_world @ v.co).dot(normal) for v in ob.data.vertices]
            assert abs(min(depth)) < 1e-4, (method, angle, min(depth))
            if not angle:
                assert close(ob.location, (1, 1, 1)), (method, ob.location)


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
