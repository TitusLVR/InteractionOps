"""Headless test of Vert Fuse's apply step: every candidate the preview counts
is welded, at the point the preview shows. Run from the repo root via:

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_vert_fuse.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import itertools
import os
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _isolation import require_isolated_user_resources  # noqa: E402

ADDON = "InteractionOps"
POSITIONS = ("PROJECT", "VERT", "MID")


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

def edit(points, faces, movers):
    if bpy.context.object and bpy.context.object.mode != 'OBJECT':
        bpy.ops.object.mode_set(mode='OBJECT')
    for block in list(bpy.data.objects):
        bpy.data.objects.remove(block)
    me = bpy.data.meshes.new("M")
    me.from_pydata(points, [], faces)
    assert not me.validate()
    obj = bpy.data.objects.new("M", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.context.tool_settings.mesh_select_mode = (True, False, False)
    bpy.ops.mesh.select_all(action='DESELECT')
    bm = bmesh.from_edit_mesh(me)
    bm.verts.ensure_lookup_table()
    for i in movers:
        bm.verts[i].select_set(True)
    return obj


def fuse(obj, position, tolerance=0.1):
    assert bpy.ops.iops.mesh_vert_fuse(
        merge_position=position, tolerance=tolerance, interactive=False) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    return bm


def at(bm, co):
    found = [v for v in bm.verts if (v.co - Vector(co)).length < 1e-5]
    assert len(found) == 1, (tuple(co), [tuple(v.co) for v in bm.verts])
    return found[0]


def check_line(bm, points):
    """The points are one vertex each, joined in a row by edges with a face on both sides."""
    verts = [at(bm, p) for p in points]
    for a, b in zip(verts, verts[1:]):
        e = bm.edges.get((a, b))
        assert e is not None and len(e.link_faces) == 2, (tuple(a.co), tuple(b.co))


def expected(x, gap, position):
    return (x, {"PROJECT": 0.0, "VERT": gap, "MID": gap / 2}[position], 0.0)


def plates(xs, gaps, order):
    """A wide quad below y = 0 and, above its top edge, a row of plates whose inner
    corners (the movers) lie at ``xs``, ``gaps`` off the edge. ``order``: the order
    the inner corners are created in, which is the order they are fused in."""
    n = len(xs)
    points = [(0, -1, 0), (4, -1, 0), (4, 0, 0), (0, 0, 0)] + [(xs[i], gaps[i], 0) for i in order]
    low = [3] + [4 + order.index(i) for i in range(n)] + [2]
    top = len(points)
    points += [(x, 1, 0) for x in (0, *xs, 4)]
    faces = [(0, 1, 2, 3)] + [(low[i], low[i + 1], top + i + 1, top + i) for i in range(n + 1)]
    return points, faces, list(range(4, 4 + n))


# --- tests -----------------------------------------------------------------------

def test_every_vertex_on_one_edge_in_any_order():
    gaps = (0.05, -0.05, 0.08)
    for n, position in itertools.product((1, 2, 3), POSITIONS):
        for order in itertools.permutations(range(n)):
            xs = (0.7, 2.0, 2.6)[:n]
            bm = fuse(edit(*plates(xs, gaps, list(order))), position)
            row = [expected(x, g, position) for x, g in zip(xs, gaps)]
            check_line(bm, [(0, 0, 0), *row, (4, 0, 0)])
            assert sorted(tuple(round(c, 5) for c in v.co) for v in bm.verts if v.select) == \
                sorted(tuple(round(c, 5) for c in p) for p in row), (position, order)
            assert len(bm.faces) == n + 2 and not [e for e in bm.edges if not e.link_faces]


def test_close_vertices_that_lean_apart():
    # Fused to their own places these two bend the edge far more than the tolerance allows for a straight one.
    for order in ([0, 1], [1, 0]):
        bm = fuse(edit(*plates((2.0, 2.15), (0.09, -0.09), order)), "VERT")
        check_line(bm, [(0, 0, 0), (2.0, 0.09, 0), (2.15, -0.09, 0), (4, 0, 0)])


def test_targets_in_a_chain_of_edges():
    # Two wide quads below share the vertex at x = 4; three separate plates lie above them.
    points = [(0, -1, 0), (4, -1, 0), (8, -1, 0), (8, 0, 0), (4, 0, 0), (0, 0, 0)]
    faces = [(0, 1, 4, 5), (1, 2, 3, 4)]
    xs, gap = (1.0, 2.5, 5.0, 6.0, 7.5), 0.04
    base = len(points)
    points += [(x, gap, 0) for x in xs] + [(x, 1, 0) for x in xs]
    faces += [(base + i, base + i + 1, base + i + 6, base + i + 5) for i in (0, 2, 3)]
    for position in POSITIONS:
        bm = fuse(edit(points, faces, range(base, base + 5)), position)
        row = [expected(x, gap, position) for x in xs]
        line = [(0, 0, 0), *row[:2], (4, 0, 0), *row[2:], (8, 0, 0)]
        verts = [at(bm, p) for p in line]
        for a, b in zip(verts, verts[1:]):
            assert bm.edges.get((a, b)) is not None, (position, tuple(a.co), tuple(b.co))
        assert len(bm.verts) == len(points) and sum(v.select for v in bm.verts) == 5


def test_two_vertices_at_one_place():
    # Separate plates meet at x = 2: both corners there go into the edge, as one vertex.
    points = [(0, -1, 0), (4, -1, 0), (4, 0, 0), (0, 0, 0),
              (1, .05, 0), (2, .05, 0), (2, 1, 0), (1, 1, 0), (2, .05, 0), (3, .05, 0), (3, 1, 0), (2, 1, 0)]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (8, 9, 10, 11)]
    for position in POSITIONS:
        bm = fuse(edit(points, faces, (4, 5, 8, 9)), position)
        check_line(bm, [expected(x, 0.05, position) for x in (1, 2, 3)])
        assert len(at(bm, expected(2, 0.05, position)).link_faces) == 3


def test_edges_that_are_targets_and_movers():
    # The corners of each strip lie on the other strip's border edge.
    points = [(0, -1, 0), (3, -1, 0), (3, 0, 0), (0, 0, 0), (1, .03, 0), (4, .03, 0), (4, 1, 0), (1, 1, 0)]
    for movers in ((2, 4), (4, 2)):
        bm = fuse(edit(points, [(0, 1, 2, 3), (4, 5, 6, 7)], movers), "PROJECT")
        check_line(bm, [(1, 0, 0), (3, .03, 0)])
        assert len(bm.verts) == 8 and len(bm.faces) == 2


TESTS = [
    test_every_vertex_on_one_edge_in_any_order,
    test_close_vertices_that_lean_apart,
    test_targets_in_a_chain_of_edges,
    test_two_vertices_at_one_place,
    test_edges_that_are_targets_and_movers,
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
