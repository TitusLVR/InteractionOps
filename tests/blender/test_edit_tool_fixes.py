"""Headless test of small Edit Mode operators: Z Ops Equalize / Line Up on
closed loops, Mouseover Fill Select (sharp edges, hidden faces) and Align
Origin to Normal (active face). Run from the repo root via:

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_edit_tool_fixes.py

The click of Mouseover Fill Select needs a drawn viewport, so a stand-in
selects the face "under the mouse" instead.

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


# --- helpers ---------------------------------------------------------------------

def edit_mesh(points, edges=(), faces=(), mode="FACE", matrix=None):
    """A new mesh object in Edit Mode with nothing selected; returns (object, its BMesh)."""
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for coll in (bpy.data.objects, bpy.data.meshes):
        for block in list(coll):
            coll.remove(block)
    me = bpy.data.meshes.new("M")
    me.from_pydata(points, edges, faces)
    obj = bpy.data.objects.new("M", me)
    if matrix is not None:
        obj.matrix_world = matrix
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = tuple(mode == m for m in ("VERT", "EDGE", "FACE"))
    bpy.ops.mesh.select_all(action='DESELECT')
    return obj, edit_bm(obj)


def edit_bm(obj):
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    return bm


def ring(angles, center=(3.0, 2.0, 1.0), radius=2.0):
    points = [(center[0] + radius * math.cos(a), center[1] + radius * math.sin(a), center[2]) for a in angles]
    obj, bm = edit_mesh(points, edges=[(i, (i + 1) % len(points)) for i in range(len(points))], mode="EDGE")
    for e in bm.edges:
        e.select_set(True)
    return obj, [Vector(p) for p in points]


def moved(obj, points):
    return max((v.co - p).length for v, p in zip(edit_bm(obj).verts, points))


def strip(n=6):
    """n unit quads in a row along X; face i spans x in [i, i + 1]."""
    points = [(float(x), float(y), 0.0) for y in (0, 1) for x in range(n + 1)]
    return points, [(x, x + 1, x + n + 2, x + n + 1) for x in range(n)]


def fill(obj, under_mouse):
    """Mouseover Fill Select with face ``under_mouse`` under the cursor."""
    from InteractionOps.operators import mouseover_fill_select as mod

    def click(extend, location):
        face = edit_bm(obj).faces[under_mouse]
        assert not face.hide, "the click cannot hit a hidden face"
        face.select_set(True)

    ops = SimpleNamespace(mesh=bpy.ops.mesh, view3d=SimpleNamespace(select=click))
    mod.bpy = SimpleNamespace(ops=ops, context=bpy.context)
    try:
        event = SimpleNamespace(mouse_region_x=0, mouse_region_y=0)
        assert mod.IOPS_MouseoverFillSelect.invoke(SimpleNamespace(), bpy.context, event) == {'FINISHED'}
    finally:
        mod.bpy = bpy
    bm = edit_bm(obj)
    return [f.index for f in bm.faces if f.select], [f.index for f in bm.faces if f.hide]


# --- Z Ops -------------------------------------------------------------------------

def test_even_circle_stays_in_place():
    for op in (bpy.ops.iops.z_eq_edges, bpy.ops.iops.z_line_up_edges):
        for n in (4, 7, 12):
            obj, points = ring([2 * math.pi * i / n for i in range(n)])
            for _ in range(5):
                assert op() == {'FINISHED'}
            assert moved(obj, points) < 1e-5, (op.idname(), n, moved(obj, points))


def test_equalized_loop_is_a_circle_and_then_stays():
    obj, points = ring([0.0, 0.3, 0.8, 1.7, 2.9, 3.3, 4.6, 5.5])
    bpy.ops.iops.z_eq_edges()
    cos = [v.co.copy() for v in edit_bm(obj).verts]
    lengths = [(a - b).length for a, b in zip(cos, cos[1:] + cos[:1])]
    assert max(lengths) - min(lengths) < 1e-5, lengths
    center = sum(points, Vector()) / len(points)
    assert (sum(cos, Vector()) / len(cos) - center).length < 1e-5
    for _ in range(5):
        bpy.ops.iops.z_eq_edges()
    assert moved(obj, cos) < 1e-5, moved(obj, cos)


UNEVEN = [0.0, 0.3, 0.8, 1.7, 2.9, 3.3, 4.6, 5.5]


def gaps(points):
    return [(b - a).length for a, b in zip(points, points[1:] + points[:1])]


def line_up(obj, runs=1):
    for _ in range(runs):
        assert bpy.ops.iops.z_line_up_edges() == {'FINISHED'}
    return [v.co.copy() for v in edit_bm(obj).verts]


def test_line_up_leaves_any_circle_in_place():
    dense = [0.05 * i for i in range(20)] + [2.5, 4.0]
    half = [math.pi * i / 9 for i in range(10)]         # the closing edge is the diameter
    less = [0.9 * math.pi * i / 9 for i in range(10)]   # the center is outside the loop
    for angles in (UNEVEN, dense, half, less, [-a for a in UNEVEN]):
        obj, points = ring(angles)
        line_up(obj, 20)
        assert moved(obj, points) < 1e-4, (angles, moved(obj, points))


def test_line_up_makes_a_circle_with_the_same_spacing():
    obj, _ = ring(UNEVEN)
    start = []
    for i, v in enumerate(edit_bm(obj).verts):
        v.co += Vector((0.15 * math.sin(5 * i), 0.12 * math.cos(3 * i), 0.1 * math.sin(7 * i)))
        start.append(v.co.copy())
    cos = line_up(obj)
    # a circle: one plane, one distance from the center
    nrm = (cos[2] - cos[0]).cross(cos[5] - cos[0]).normalized()
    assert max(abs((c - cos[0]).dot(nrm)) for c in cos) < 1e-5
    a, b = cos[2] - cos[0], cos[5] - cos[0]
    n = a.cross(b)
    center = cos[0] + (n.cross(a) * b.length_squared + b.cross(n) * a.length_squared) / (2 * n.length_squared)
    radii = [(c - center).length for c in cos]
    assert max(radii) - min(radii) < 1e-4, radii
    assert abs(radii[0] - 2.0) < 0.2, radii[0]
    # the spacing keeps its ratios, the loop keeps its place
    ratios = [new / old for new, old in zip(gaps(cos), gaps(start))]
    assert max(ratios) / min(ratios) < 1.0001, ratios
    assert (sum(cos, Vector()) - sum(start, Vector())).length / len(cos) < 1e-5
    assert max((c - s).length for c, s in zip(cos, start)) < 0.5
    # no drift on the next runs
    line_up(obj, 20)
    assert moved(obj, cos) < 1e-4, moved(obj, cos)


def test_line_up_on_a_loop_without_area_changes_nothing():
    points = [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (3.0, 0.0, 0.0), (2.0, 0.0, 0.0)]
    obj, bm = edit_mesh(points, edges=[(0, 1), (1, 2), (2, 3), (3, 0)], mode="EDGE")
    for e in bm.edges:
        e.select_set(True)
    line_up(obj)
    assert moved(obj, [Vector(p) for p in points]) < 1e-6


def test_open_chains_as_before():
    points = [(0.0, 0.0, 0.0), (1.0, 1.0, 0.0), (2.0, 1.0, 0.0), (6.0, 0.0, 0.0)]
    for op, xs in ((bpy.ops.iops.z_eq_edges, (0.0, 2.0, 4.0, 6.0)), (bpy.ops.iops.z_line_up_edges, None)):
        obj, bm = edit_mesh(points, edges=[(0, 1), (1, 2), (2, 3)], mode="EDGE")
        for e in bm.edges:
            e.select_set(True)
        op()
        cos = [v.co.copy() for v in edit_bm(obj).verts]
        if xs is None:
            lens = [(Vector(b) - Vector(a)).length for a, b in zip(points, points[1:])]
            xs = [6.0 * sum(lens[:i]) / sum(lens) for i in range(4)]
        assert all((co - Vector((x, 0.0, 0.0))).length < 1e-5 for co, x in zip(cos, xs)), cos


# --- Mouseover Fill Select -----------------------------------------------------------

def test_fill_stops_at_selected_faces():
    obj, bm = edit_mesh(*strip()[:1], faces=strip()[1])
    bm.faces[3].select_set(True)
    assert fill(obj, 0) == ([0, 1, 2, 3], [])


def test_fill_stops_at_sharp_edges():
    obj, bm = edit_mesh(*strip()[:1], faces=strip()[1])
    shared = next(e for e in bm.faces[3].edges if e in bm.faces[4].edges[:])
    shared.smooth = False
    assert fill(obj, 0) == ([0, 1, 2, 3], [])


def test_fill_keeps_hidden_faces_hidden():
    for mode in ("FACE", "VERT"):
        obj, bm = edit_mesh(*strip(9)[:1], faces=strip(9)[1], mode=mode)
        bm.faces[2].hide_set(True)              # between the cursor and the selected face
        bm.faces[8].hide_set(True)
        bm.faces[5].select_set(True)
        hidden = [[e.hide for e in seq] for seq in (bm.verts, bm.edges, bm.faces)]
        got = fill(obj, 0)
        assert {0, 5} <= set(got[0]) and got[1] == [2, 8], (mode, got)
        assert mode == "VERT" or got[0] == [0, 1, 5], got
        bm = edit_bm(obj)
        assert [[e.hide for e in seq] for seq in (bm.verts, bm.edges, bm.faces)] == hidden, mode
        assert not any(e.hide and e.select for seq in (bm.verts, bm.edges, bm.faces) for e in seq), mode


def test_fill_leaves_the_other_edit_objects_as_they_were():
    obj, _bm = edit_mesh(*strip()[:1], faces=strip()[1])
    bpy.ops.object.mode_set(mode='OBJECT')
    other = bpy.data.objects.new("Other", obj.data.copy())
    bpy.context.scene.collection.objects.link(other)
    other.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bm = edit_bm(other)
    bm.faces[1].select_set(True)
    bm.faces[4].hide_set(True)
    assert fill(obj, 0) == (list(range(6)), [])
    bm = edit_bm(other)
    assert [f.index for f in bm.faces if f.select] == [1] and [f.index for f in bm.faces if f.hide] == [4]


# --- Align Origin to Normal ------------------------------------------------------------

def align(selected, active):
    """Run the tool on a turned box lid; returns (object, world vertices before, face middle)."""
    points = [(0, 0, 0), (4, 0, 0), (4, 2, 0), (0, 2, 0), (0, 0, 3), (4, 0, 3), (4, 2, 3), (0, 2, 3)]
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    matrix = Matrix.Translation((5.0, -1.0, 2.0)) @ Matrix.Rotation(0.6, 4, 'X')
    obj, bm = edit_mesh(points, faces=faces, matrix=matrix)
    for i in selected:
        bm.faces[i].select_set(True)
    bm.faces.active = None if active is None else bm.faces[active]
    bmesh.update_edit_mesh(obj.data)
    world = [matrix @ Vector(p) for p in points]
    middle = None if active is None else sum((world[i] for i in faces[active]), Vector()) / 4
    window = bpy.context.window
    area = next(a for a in window.screen.areas if a.type == 'VIEW_3D')
    region = next(r for r in area.regions if r.type == 'WINDOW')
    bpy.context.scene.cursor.location = (9.0, 9.0, 9.0)
    with bpy.context.temp_override(window=window, area=area, region=region):
        result = bpy.ops.iops.mesh_align_origin_to_normal()
    bpy.context.view_layer.update()
    return obj, world, middle, result


def test_origin_goes_to_the_active_face():
    for selected in ((3,), (1, 2, 3)):
        obj, world, middle, result = align(selected, 3)
        assert result == {'FINISHED'}
        assert (obj.matrix_world.translation - middle).length < 1e-4, (selected, obj.matrix_world.translation, middle)
        assert (bpy.context.scene.cursor.location - middle).length < 1e-4, selected
        z = obj.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))
        assert (z.normalized() - Vector((1.0, 0.0, 0.0))).length < 1e-4, z
        assert all((obj.matrix_world @ v.co - p).length < 1e-4 for v, p in zip(obj.data.vertices, world)), selected


def test_no_active_face_is_reported():
    obj, world, _middle, result = align((), None)
    assert result == {'CANCELLED'}, result
    assert obj.mode == 'EDIT'
    assert (bpy.context.scene.cursor.location - Vector((9.0, 9.0, 9.0))).length < 1e-6
    assert all((obj.matrix_world @ v.co - p).length < 1e-5 for v, p in zip(edit_bm(obj).verts, world))


TESTS = [
    test_even_circle_stays_in_place,
    test_equalized_loop_is_a_circle_and_then_stays,
    test_line_up_leaves_any_circle_in_place,
    test_line_up_makes_a_circle_with_the_same_spacing,
    test_line_up_on_a_loop_without_area_changes_nothing,
    test_open_chains_as_before,
    test_fill_stops_at_selected_faces,
    test_fill_stops_at_sharp_edges,
    test_fill_keeps_hidden_faces_hidden,
    test_fill_leaves_the_other_edit_objects_as_they_were,
    test_origin_goes_to_the_active_face,
    test_no_active_face_is_reported,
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
