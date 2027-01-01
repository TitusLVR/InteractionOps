"""Headless tests of the Selection Sets booleans, called like the panel buttons (invoke with and without Shift).

Run with an isolated user resource folder (the script refuses the real one, see ``_isolation.py``):
``BLENDER_USER_RESOURCES="$TEMP/iops_blender_res" blender --background --factory-startup --python-exit-code 1
--python <this>``.
"""

import os
import sys
import traceback
from types import SimpleNamespace

import bmesh
import bpy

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


def boolean(name, mode, shift):
    from InteractionOps.operators.mesh_selection_sets import IOPS_OT_SSBool as cls
    op = SimpleNamespace(set_name=name, mode=mode, into_set=False, _OPS=cls._OPS, report=lambda kinds, text: None)
    op.execute = lambda context: cls.execute(op, context)
    return cls.invoke(op, bpy.context, SimpleNamespace(shift=shift))


def faces(bm):
    return {f.index for f in bm.faces if f.select}


def select_faces(ob, indices):
    bm = bmesh.from_edit_mesh(ob.data)
    for seq in (bm.verts, bm.edges, bm.faces):
        for e in seq:
            e.select = False
    for f in bm.faces:
        if f.index in indices:
            f.select = True
    bm.select_flush_mode()
    bmesh.update_edit_mesh(ob.data)


def test_subtract_in_edit_mode():
    """Shift: the selection is taken out of the set; without it, the set out of the selection."""
    from InteractionOps.operators.mesh_selection_sets import bm_set_membership
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=3, y_subdivisions=3)
    ob = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_mode(type="FACE")
    select_faces(ob, {0, 1, 2, 3})
    bpy.ops.iops.ss_new(set_name="Bolts")
    select_faces(ob, {2, 3, 4})
    assert boolean("Bolts", "SUBTRACT", shift=True) == {"FINISHED"}
    bm = bmesh.from_edit_mesh(ob.data)
    assert bm_set_membership(bm, "Bolts") == {"F": {0, 1}}, bm_set_membership(bm, "Bolts")
    assert faces(bm) == {2, 3, 4}, "the selection itself must stay"
    select_faces(ob, {1, 2, 3, 4})
    boolean("Bolts", "SUBTRACT", shift=False)
    bm = bmesh.from_edit_mesh(ob.data)
    assert bm_set_membership(bm, "Bolts") == {"F": {0, 1}} and faces(bm) == {2, 3, 4}, faces(bm)
    bpy.ops.object.mode_set(mode="OBJECT")


def test_subtract_in_object_mode():
    from InteractionOps.operators.mesh_selection_sets import scene_membership
    obs = [bpy.data.objects.new(n, None) for n in "ABC"]
    for ob in obs:
        bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.ops.iops.ss_new(set_name="Objects")
    obs[0].select_set(False)
    boolean("Objects", "SUBTRACT", shift=True)
    assert scene_membership(bpy.context.scene, "Objects") == {"A"}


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
