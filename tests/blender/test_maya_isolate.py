"""Headless tests of Maya Isolate (iops.view3d_maya_isolate): a second run brings back what the first one hid.
Run from the repo root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_maya_isolate.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import os
import sys
import traceback

import bmesh
import bpy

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


def grid(name, n=4):
    ob = box(name)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=n, y_segments=n, size=1)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def faces(ob):
    bm = bmesh.from_edit_mesh(ob.data)
    bm.faces.ensure_lookup_table()
    return bm.faces


def hidden(ob):
    return {f.index for f in faces(ob) if f.hide}


def pick(ob, *indices):
    bpy.ops.mesh.select_all(action="DESELECT")
    for i in indices:
        faces(ob)[i].select_set(True)
    bmesh.update_edit_mesh(ob.data)


def start(*objs):
    select(*objs)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    bpy.ops.mesh.reveal(select=False)


def isolate():
    return run("view3d_maya_isolate")


def local_view():
    with view3d():
        return bpy.context.space_data.local_view is not None


def consistent(ob):
    """A visible face has visible edges and vertices."""
    return all(not x.hide for f in faces(ob) if not f.hide for x in (*f.verts, *f.edges))


def leave():
    if local_view():
        with view3d():
            bpy.ops.view3d.localview(frame_selected=False)


def test_second_run_brings_back_only_its_own_faces():
    ob = grid("Grid")
    start(ob)
    pick(ob, 0, 1)
    bpy.ops.mesh.hide(unselected=False)                     # the user hides two
    state = [[x.hide for x in seq] for seq in (bmesh.from_edit_mesh(ob.data).verts,
                                               bmesh.from_edit_mesh(ob.data).edges, faces(ob))]
    pick(ob, 10)
    isolate()
    assert local_view() and hidden(ob) == set(range(16)) - {10}, hidden(ob)
    isolate()
    assert not local_view() and hidden(ob) == {0, 1}, hidden(ob)
    bm = bmesh.from_edit_mesh(ob.data)
    assert [[x.hide for x in seq] for seq in (bm.verts, bm.edges, bm.faces)] == state
    assert [f.index for f in faces(ob) if f.select] == [10]
    bpy.ops.object.mode_set(mode="OBJECT")
    assert not [a.name for a in ob.data.attributes if "iops" in a.name]


def test_edits_while_isolated():
    ob = grid("Grid")
    start(ob)
    pick(ob, 0)
    bpy.ops.mesh.hide(unselected=False)
    pick(ob, 9, 10)
    isolate()
    pick(ob, 10)
    bpy.ops.mesh.extrude_region_move(TRANSFORM_OT_translate={"value": (0, 0, 1)})
    with_sides = len(faces(ob))
    pick(ob, 9)
    bpy.ops.mesh.hide(unselected=False)                     # hidden by the user while isolated
    isolate()
    assert with_sides == 20 and len(hidden(ob)) == 2, hidden(ob)
    assert consistent(ob)


def test_two_meshes_in_edit_mode():
    a, b = grid("A"), grid("B")
    start(a, b)
    pick(a, 3)
    isolate()
    assert len(hidden(a)) == 15 and len(hidden(b)) == 16
    isolate()
    assert not hidden(a) and not hidden(b)


def test_isolate_again_after_leaving_by_hand():
    ob = grid("Grid")
    start(ob)
    pick(ob, 5, 6)
    isolate()
    leave()                                                 # Numpad /, the faces stay hidden
    pick(ob, 5)
    isolate()
    assert hidden(ob) == set(range(16)) - {5}
    isolate()
    assert not local_view() and not hidden(ob), hidden(ob)


def test_object_mode_toggles_local_view():
    ob = grid("Grid")
    select(ob)
    isolate()
    assert local_view()
    isolate()
    assert not local_view()


def test_faces_of_an_object_isolated_before():
    ob = grid("Grid")
    select(ob)
    isolate()                                               # Object Mode: the object alone
    with view3d():
        bpy.ops.object.mode_set(mode="EDIT")
    pick(ob, 5)
    isolate()
    assert local_view() and len(hidden(ob)) == 15
    isolate()
    assert not local_view() and not hidden(ob)


def test_poll_without_area_or_active():
    from InteractionOps.operators.maya_isolate import IOPS_OT_MayaIsolate as cls
    ob = grid("Grid")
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
