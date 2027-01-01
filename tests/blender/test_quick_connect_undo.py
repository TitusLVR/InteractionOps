"""Headless test of Esc / Space in Quick Connect against Blender's real undo
stack. Run from the repo root via:

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_quick_connect_undo.py

The connections are made by the operator's own methods on a stand-in object;
the key presses go through modal().

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import os
import sys
import traceback
from types import SimpleNamespace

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
    import InteractionOps
    loaded = os.path.dirname(os.path.abspath(InteractionOps.__file__))
    assert os.path.samefile(loaded, repo_root), f"addon loaded from {loaded}"


# --- helpers ---------------------------------------------------------------------

def state():
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    return ([tuple(round(c, 5) for c in v.co) for v in bm.verts],
            sorted(tuple(sorted(v.index for v in e.verts)) for e in bm.edges),
            sorted(tuple(sorted(v.index for v in f.verts)) for f in bm.faces),
            [v.index for v in bm.verts if v.select])


def start_mesh():
    """Three quads in a row; the edit before the tool lifts vertex 0."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for block in list(bpy.data.objects):
        bpy.data.objects.remove(block)
    me = bpy.data.meshes.new("M")
    me.from_pydata([(float(x), float(y), 0.0) for y in (0, 1) for x in range(4)], [],
                   [(x, x + 1, x + 5, x + 4) for x in range(3)])
    obj = bpy.data.objects.new("M", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.ed.undo_push(message="New mesh")
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.ed.undo_push(message="Edit Mode")
    bm = bmesh.from_edit_mesh(me)
    bm.verts.ensure_lookup_table()
    bm.verts[0].co.z = 0.5
    bm.verts[0].select_set(True)
    bmesh.update_edit_mesh(me)
    bpy.ops.ed.undo_push(message="Earlier edit")
    return state()


def start_tool():
    from InteractionOps.operators import mesh_quick_connect as mod

    class Op:
        pass
    for k, v in vars(mod.IOPS_OT_Mesh_Quick_Connect).items():
        if not k.startswith('__'):
            setattr(Op, k, v)
    op = Op()
    op.reports = []
    op.report = lambda _kind, text: op.reports.append(text)
    op._build_overlays = op.update_points = op.remove_handler = lambda *_a: None
    op.update_status_bar = lambda *_a: None
    add, mod.safe_handler_add = mod.safe_handler_add, lambda *_a, **_k: None
    try:
        assert op.invoke(context(), event('NONE')) == {'RUNNING_MODAL'}
    finally:
        mod.safe_handler_add = add
        mod._ACTIVE_HANDLES.clear()
    return op


def context():
    c = bpy.context
    return SimpleNamespace(
        area=SimpleNamespace(tag_redraw=lambda: None, type='VIEW_3D'), region=None, mode=c.mode,
        object=c.object, active_object=c.object, edit_object=c.edit_object, scene=c.scene,
        workspace=SimpleNamespace(status_text_set=lambda _t: None),
        preferences=SimpleNamespace(addons={}),
        window_manager=SimpleNamespace(modal_handler_add=lambda _op: None))


def event(kind, value='PRESS'):
    return SimpleNamespace(type=kind, value=value, mouse_region_x=0, mouse_region_y=0, mouse_x=0, mouse_y=0,
                           shift=False, ctrl=False, alt=False, oskey=False)


def connect(op, a, b):
    op.start_vert_index, op.end_vert_index = a, b
    n = len(state()[1])
    op.connect_verts(context())
    assert len(state()[1]) == n + 1, op.reports
    op.start_vert_index = op.end_vert_index = -1


def split(op, a, b, start):
    bm = bmesh.from_edit_mesh(bpy.context.edit_object.data)
    bm.verts.ensure_lookup_table()
    edge = bm.edges.get((bm.verts[a], bm.verts[b]))
    bm.edges.index_update()
    op.preview_edge_index = edge.index
    op.preview_edge_point_3d = Vector((edge.verts[0].co + edge.verts[1].co) / 2)
    op.start_vert_index = start
    n = len(state()[0])
    op.execute_edge_split(context())
    assert len(state()[0]) == n + 1, op.reports


def leave(op, key):
    return op.modal(context(), event(key))


# --- tests -----------------------------------------------------------------------

def test_esc_without_connections():
    before = start_mesh()
    assert leave(start_tool(), 'ESC') == {'CANCELLED'}
    assert state() == before


def test_esc_after_one_and_several_connections():
    for pairs in ([(0, 5)], [(0, 5), (1, 6)], [(0, 5), (1, 6), (2, 7)]):
        before = start_mesh()
        op = start_tool()
        for a, b in pairs:
            connect(op, a, b)
        assert leave(op, 'ESC') == {'CANCELLED'}
        assert state() == before, (pairs, state(), before)
        bpy.ops.ed.undo()                       # the earlier edit is still there to undo
        bpy.ops.ed.undo()
        assert state()[0][0] == (0.0, 0.0, 0.0), pairs


def test_esc_after_edge_splits():
    for splits in ([(4, 5, -1)], [(4, 5, 0)], [(4, 5, 0), (5, 6, 1), (6, 7, 2)]):  # -1: no start vertex to connect
        before = start_mesh()
        op = start_tool()
        for a, b, start in splits:
            split(op, a, b, start)
        assert leave(op, 'RIGHTMOUSE') == {'CANCELLED'}
        assert state() == before, splits


def test_finish_keeps_the_connections_and_undo_takes_them_back_one_by_one():
    before = start_mesh()
    op = start_tool()
    connect(op, 0, 5)
    one = state()
    connect(op, 1, 6)
    two = state()
    assert leave(op, 'SPACE') == {'FINISHED'}
    assert state() == two
    bpy.ops.ed.undo()
    assert state()[:3] == one[:3]
    bpy.ops.ed.undo()
    assert state() == before


TESTS = [
    test_esc_without_connections,
    test_esc_after_one_and_several_connections,
    test_esc_after_edge_splits,
    test_finish_keeps_the_connections_and_undo_takes_them_back_one_by_one,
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
