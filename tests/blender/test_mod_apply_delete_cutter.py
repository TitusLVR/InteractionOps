"""Headless tests of applying Boolean modifiers with cutter deletion
(Modifiers panel grid Ctrl+Shift, stack row Ctrl+Shift / Ctrl+Shift+Alt):
the cutter is deleted, a cutter another host still uses is kept, a
collection operand is emptied and removed, a child of a cutter keeps its
world position, and the default apply keeps the cutter. Run from the repo
root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_mod_apply_delete_cutter.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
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


# ----------------------------------------------------------------------
# fixtures
# ----------------------------------------------------------------------
def reset():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)


def cube(name, location=(0, 0, 0), size=2.0, collection=None):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    (collection or bpy.context.scene.collection).objects.link(ob)
    return ob


def boolean(host, cutter=None, collection=None, name="Boolean"):
    md = host.modifiers.new(name, "BOOLEAN")
    md.solver = "EXACT"
    if collection is not None:
        md.operand_type = "COLLECTION"
        md.collection = collection
    else:
        md.object = cutter
    return md


def select(*objs, active=None):
    bpy.context.view_layer.update()
    for ob in bpy.context.scene.objects:
        ob.select_set(False)
    for ob in objs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = active or objs[0]
    bpy.context.view_layer.update()


def alive(name):
    return name in bpy.data.objects


# ----------------------------------------------------------------------
# tests
# ----------------------------------------------------------------------
def test_grid_apply_deletes_cutter():
    reset()
    host = cube("Host")
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(host, cutter)
    select(host)
    verts = len(host.data.vertices)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert not host.modifiers, "modifier not applied"
    assert len(host.data.vertices) != verts, "boolean had no effect"
    assert not alive("Cutter"), "cutter not deleted"
    assert "Cutter" not in bpy.data.meshes, "orphan cutter mesh left"


def test_grid_default_apply_keeps_cutter():
    reset()
    host = cube("Host")
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(host, cutter)
    select(host)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY")
    assert not host.modifiers
    assert alive("Cutter"), "default apply deleted the cutter"


def test_stack_default_apply_keeps_cutter():
    reset()
    host = cube("Host")
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(host, cutter)
    select(host)
    # Ctrl alone or Shift alone does nothing extra
    bpy.ops.iops.mod_stack_action(index=0, action="APPLY", ctrl=True)
    assert not host.modifiers
    assert alive("Cutter"), "Ctrl apply deleted the cutter"


def test_stack_ctrl_shift_active_only_then_deletes():
    reset()
    host = cube("Host")
    other = cube("Other", location=(5, 0, 0))
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(host, cutter)
    boolean(other, cutter)  # same name+type, but no Alt: active only
    select(host, other, cutter, active=host)
    bpy.ops.iops.mod_stack_action(index=0, action="APPLY",
                                  ctrl=True, shift=True)
    assert not host.modifiers
    assert len(other.modifiers) == 1, "Ctrl+Shift applied beyond active"
    assert alive("Cutter"), "cutter still used by Other was deleted"
    select(other)
    bpy.ops.iops.mod_stack_action(index=0, action="APPLY",
                                  ctrl=True, shift=True)
    assert not other.modifiers
    assert not alive("Cutter"), "unused cutter not deleted"


def test_shared_cutter_kept_then_deleted():
    reset()
    h1 = cube("H1")
    h2 = cube("H2", location=(5, 0, 0))
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(h1, cutter)
    boolean(h2, cutter)
    select(h1)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert alive("Cutter"), "shared cutter deleted while H2 uses it"
    select(h2)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert not alive("Cutter"), "cutter not deleted once unused"


def test_selected_host_and_cutter_both_applied():
    reset()
    host = cube("Host")
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(host, cutter)
    select(host, cutter, active=host)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert not alive("Cutter"), "selected cutter not deleted"
    assert alive("Host")


def test_collection_operand_removed():
    reset()
    host = cube("Host")
    coll = bpy.data.collections.new("Cutters")
    bpy.context.scene.collection.children.link(coll)
    cube("CA", location=(1, 1, 1), collection=coll)
    cube("CB", location=(-1, -1, -1), collection=coll)
    boolean(host, collection=coll)
    select(host)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert not alive("CA") and not alive("CB"), "collection cutters left"
    assert "Cutters" not in bpy.data.collections, "empty collection left"


def test_collection_operand_still_used_is_kept():
    reset()
    h1 = cube("H1")
    h2 = cube("H2", location=(5, 0, 0))
    coll = bpy.data.collections.new("Cutters")
    bpy.context.scene.collection.children.link(coll)
    cube("CA", location=(1, 1, 1), collection=coll)
    boolean(h1, collection=coll)
    boolean(h2, collection=coll)
    select(h1)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert alive("CA"), "collection member used by H2 deleted"
    assert "Cutters" in bpy.data.collections


def test_child_of_cutter_keeps_world_position():
    reset()
    host = cube("Host")
    cutter = cube("Cutter", location=(1, 1, 1))
    child = cube("Child", location=(3, 0, 0), size=0.5)
    child.parent = cutter  # parent inverse identity: child offset by cutter
    bpy.context.view_layer.update()
    before = child.matrix_world.translation.copy()
    assert (before - Vector((4, 1, 1))).length < 1e-5, before
    boolean(host, cutter)
    select(host)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert not alive("Cutter")
    assert alive("Child"), "child deleted with cutter"
    assert child.parent is None
    bpy.context.view_layer.update()
    after = child.matrix_world.translation
    assert (after - before).length < 1e-5, (before, after)


def test_stack_ctrl_shift_alt_up_to_deletes_every_applied_cutter():
    reset()
    host = cube("Host")
    other = cube("Other", location=(5, 0, 0))
    c1 = cube("C1", location=(1, 1, 1))
    c2 = cube("C2", location=(-1, -1, -1))
    c3 = cube("C3", location=(6, 1, 1))
    boolean(host, c1, name="B1")
    boolean(host, c2, name="B2")
    boolean(host, c3, name="Late")   # below the clicked row: stays
    boolean(other, c3, name="B2")    # matches by name+type on Other
    select(host, other, active=host)
    bpy.ops.iops.mod_stack_action(index=1, action="APPLY",
                                  ctrl=True, shift=True, alt=True)
    assert [m.name for m in host.modifiers] == ["Late"]
    assert not other.modifiers
    assert not alive("C1") and not alive("C2"), "applied cutters left"
    assert alive("C3"), "cutter still used by Host 'Late' deleted"


def test_failed_apply_contributes_no_cutter():
    reset()
    host = cube("Host")
    cutter = cube("Cutter", location=(1, 1, 1))
    boolean(host, cutter)
    host.shape_key_add(name="Basis")  # shape keys: object is skipped
    select(host)
    bpy.ops.iops.mod_grid_click(mod_type="BOOLEAN", mode="APPLY",
                                delete_cutters=True)
    assert host.modifiers, "modifier applied despite shape keys"
    assert alive("Cutter"), "cutter of an unapplied Boolean deleted"


TESTS = [
    test_grid_apply_deletes_cutter,
    test_grid_default_apply_keeps_cutter,
    test_stack_default_apply_keeps_cutter,
    test_stack_ctrl_shift_active_only_then_deletes,
    test_shared_cutter_kept_then_deleted,
    test_selected_host_and_cutter_both_applied,
    test_collection_operand_removed,
    test_collection_operand_still_used_is_kept,
    test_child_of_cutter_keeps_world_position,
    test_stack_ctrl_shift_alt_up_to_deletes_every_applied_cutter,
    test_failed_apply_contributes_no_cutter,
]


def main():
    require_isolated_user_resources()
    enable_addon()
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
