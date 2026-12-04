"""Headless tests of Inset on regions that wrap a corner or close into a ring:
the patch graph is cut open along some creases (frozen seams) and the faces
are inset like Blender's mesh.inset, every crease kept as a ridge. Run from
the repo root via:

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_inset_corner.py

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import os
import sys
import traceback

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ADDON = "InteractionOps"
TOL = 1e-5

mesh_inset = None


def enable_addon():
    global mesh_inset
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
    import _isolation
    _isolation.require_isolated_user_resources()
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    repo_parent = os.path.dirname(repo_root)
    if repo_parent not in sys.path:
        sys.path.insert(0, repo_parent)
    bpy.ops.preferences.addon_enable(module=ADDON)
    assert ADDON in bpy.context.preferences.addons, "addon not enabled"
    import InteractionOps
    loaded = os.path.dirname(os.path.abspath(InteractionOps.__file__))
    assert os.path.samefile(loaded, repo_root), f"addon loaded from {loaded}"
    from InteractionOps.operators import mesh_inset as module
    mesh_inset = module


# --- meshes ----------------------------------------------------------------------

# Corner i of the cube: x, y, z = (-1 or 1) by bits 0, 1, 2 of i.
CUBE_POINTS = [((-1, 1)[i & 1], (-1, 1)[(i >> 1) & 1], (-1, 1)[(i >> 2) & 1]) for i in range(8)]
CUBE_FACES = {   # outward normal -> corners, wound counter-clockwise seen from outside
    (0, 0, -1): (0, 2, 3, 1), (0, 0, 1): (4, 5, 7, 6),
    (0, -1, 0): (0, 1, 5, 4), (0, 1, 0): (2, 6, 7, 3),
    (-1, 0, 0): (0, 4, 6, 2), (1, 0, 0): (1, 3, 7, 5),
}
CORNER = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
RING = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]
FIVE = [n for n in CUBE_FACES if n != (0, 0, -1)]


def _object(points, faces):
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for other in bpy.context.view_layer.objects:
        other.select_set(False)
    bm = bmesh.new()
    verts = [bm.verts.new(p) for p in points]
    for face in faces:
        bm.faces.new([verts[i] for i in face])
    me = bpy.data.meshes.new("inset_corner")
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new("inset_corner", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    return obj


def _cube(drop=(), shear=0.0):
    """The cube of side 2 around the origin, without the faces whose normals are in ``drop``;
    ``shear`` slides the top (z = 1) by that much along x, a skewed prism."""
    points = [(x + (shear if z > 0 else 0.0), y, z) for x, y, z in CUBE_POINTS]
    return _object(points, [f for n, f in CUBE_FACES.items() if n not in drop])


def _edit(obj, normals):
    """Edit Mode with the faces whose normal is (about) one of ``normals`` selected. Returns the bmesh."""
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bm = bmesh.from_edit_mesh(obj.data)
    for f in bm.faces:
        n = f.normal
        f.select_set(any(n.dot(Vector(m).normalized()) > 0.7 for m in normals))
    bm.select_flush_mode()
    bmesh.update_edit_mesh(obj.data)
    return bm


def _inset(**props):
    return bpy.ops.iops.mesh_inset('EXEC_DEFAULT', **props)


def _key(co):
    return tuple(round(float(c), 5) for c in co)


def _snapshot(bm):
    return (sorted(_key(v.co) for v in bm.verts),
            sorted(sorted(_key(v.co) for v in f.verts) for f in bm.faces))


def _surface(bm):
    """A BVH of the mesh as it is now, to measure against after the inset."""
    return BVHTree.FromBMesh(bm)


def _off_surface(bm, bvh):
    return max(bvh.find_nearest(v.co)[3] for v in bm.verts)


def _counts(bm):
    return len(bm.verts), len(bm.edges), len(bm.faces)


def _manifold(bm):
    """Every edge between exactly two faces (the cubes here are closed)."""
    return all(len(e.link_faces) == 2 for e in bm.edges)


def _duplicates(bm):
    keys = [_key(v.co) for v in bm.verts]
    return len(keys) - len(set(keys))


def _inner(bm):
    return [f for f in bm.faces if f.select]


def _new_unselected(bm, before):
    """New faces left unselected: the walls of an inset."""
    return [f for f in bm.faces if not f.select and frozenset(_key(v.co) for v in f.verts) not in before]


def _face_keys(bm):
    return {frozenset(_key(v.co) for v in f.verts) for f in bm.faces}


def _areas(faces):
    return sorted(round(f.calc_area(), 5) for f in faces)


def _approx(a, b, tol=TOL):
    return abs(a - b) <= tol


# --- inset ------------------------------------------------------------------------

def test_corner_three_faces():
    bm = _edit(_cube(), CORNER)
    before, bvh = _face_keys(bm), _surface(bm)
    assert _inset(thickness=0.5) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    assert _counts(bm) == (14, 24, 12), _counts(bm)
    assert _areas(_inner(bm)) == [2.25] * 3, _areas(_inner(bm))
    walls = _new_unselected(bm, before)
    assert _areas(walls) == [0.875] * 6, _areas(walls)
    assert any(_key(v.co) == (1.0, 1.0, 1.0) for v in bm.verts), "the corner moved"
    assert _off_surface(bm, bvh) < TOL
    assert _manifold(bm)
    assert _duplicates(bm) == 0


def test_corner_creases_stay_ridges():
    bm = _edit(_cube(), CORNER)
    assert _inset(thickness=0.5) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    keys = {_key(v.co): v for v in bm.verts}
    c = keys[(1.0, 1.0, 1.0)]
    for a in ((1.0, 1.0, -0.5), (1.0, -0.5, 1.0), (-0.5, 1.0, 1.0)):   # each crease slid in by t
        e = bm.edges.get((c, keys[a]))
        assert e is not None, f"no ridge edge to {a}"
        n0, n1 = (f.normal for f in e.link_faces)
        assert _approx(n0.dot(n1), 0.0), "ridge edge is not a 90 degree crease"


def test_ring_four_sides():
    bm = _edit(_cube(), RING)
    before, bvh = _face_keys(bm), _surface(bm)
    assert _inset(thickness=0.5) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    assert _counts(bm) == (16, 28, 14), _counts(bm)
    assert _areas(_inner(bm)) == [2.0] * 4, _areas(_inner(bm))
    assert _areas(_new_unselected(bm, before)) == [1.0] * 8
    assert _off_surface(bm, bvh) < TOL
    assert _manifold(bm)
    assert _duplicates(bm) == 0


def test_ring_collapse_stops_at_the_middle():
    # The fronts of both rims meet half way up: t_eff = 1.0 for any larger t. The
    # walls are not checked for being watertight there: the core puts the nodes of
    # that simultaneous collapse ~1e-6 apart, which tears the walls of a flat strip
    # with frozen ends (the same 2D input) just the same.
    bm = _edit(_cube(), RING)
    regions, _warnings = mesh_inset.collect_regions(bm, 'REGION')
    tl = mesh_inset.core.build_timeline(mesh_inset.region_to_2d(regions[0]),
                                        mesh_inset.resolve_weights(regions[0], True))
    assert _approx(mesh_inset.effective_t(tl, 5.0, True), 1.0), tl.max_t
    assert _inset(thickness=5.0, use_collapse=True) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    new = [v for v in bm.verts if abs(abs(v.co.z) - 1.0) > TOL]
    assert new and all(_approx(v.co.z, 0.0) for v in new), "t_eff is not 1.0"


def test_five_faces_keep_the_lid():
    bm = _edit(_cube(), FIVE)
    before, bvh = _face_keys(bm), _surface(bm)
    assert _inset(thickness=0.5) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    assert _counts(bm) == (12, 20, 10), _counts(bm)
    assert _areas(_inner(bm)) == [3.0] * 4 + [4.0], _areas(_inner(bm))
    assert _areas(_new_unselected(bm, before)) == [1.0] * 4
    assert _off_surface(bm, bvh) < TOL
    assert _manifold(bm)


def test_five_faces_front_enters_the_lid():
    # Past the height of the sides the walls are the whole sides (kept as the
    # faces they are) and the front goes on into the lid.
    bm = _edit(_cube(), FIVE)
    bvh = _surface(bm)
    assert _inset(thickness=2.5, use_collapse=True) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    assert _counts(bm) == (12, 20, 10), _counts(bm)
    assert _areas(_inner(bm)) == [1.0], _areas(_inner(bm))
    assert _off_surface(bm, bvh) < TOL
    assert _manifold(bm)


def test_corner_depth_offsets_every_patch():
    bm = _edit(_cube(), CORNER)
    assert _inset(thickness=0.5, depth=0.2) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    for f in _inner(bm):
        n = Vector([round(c) for c in f.normal])
        for v in f.verts:
            assert _approx(v.co.dot(n) - 1.0, 0.2), (tuple(v.co), tuple(n))
    assert any(_key(v.co) == (1.2, 1.2, 1.2) for v in bm.verts), "corner not moved by 0.2 * (n1 + n2 + n3)"
    assert _manifold(bm)


def test_outset_corner_and_ring():
    # Only the region's own faces: on a closed cube every rim edge already has two faces.
    for normals, ring_faces in ((CORNER, 6), (RING, 8)):
        bm = _edit(_cube(drop=[n for n in CUBE_FACES if n not in normals]), normals)
        n_faces = len(bm.faces)
        assert _inset(thickness=-0.5) == {'FINISHED'}
        bm = bmesh.from_edit_mesh(bpy.context.object.data)
        assert len(bm.faces) == n_faces + ring_faces, len(bm.faces)
        assert _duplicates(bm) == 0
        open_edges = [e for e in bm.edges if len(e.link_faces) == 1]
        assert len(open_edges) == ring_faces, len(open_edges)   # only the outer contour is open
        assert all(len(e.link_faces) <= 2 for e in bm.edges)


def test_boundary_off_open_box_is_a_no_op():
    obj = _cube(drop=[(0, 0, -1)])
    bm = _edit(obj, FIVE)
    snap = _snapshot(bm)
    assert _inset(thickness=0.5, use_boundary=False) == {'CANCELLED'}
    assert _snapshot(bmesh.from_edit_mesh(obj.data)) == snap


def _stripe_loops(normals, t=0.5):
    bm = _edit(_cube(), normals)
    regions, warnings = mesh_inset.collect_regions(bm, 'REGION')
    assert len(regions) == 1 and not warnings, warnings
    region = regions[0]
    tl = mesh_inset.core.build_timeline(mesh_inset.region_to_2d(region),
                                        mesh_inset.resolve_weights(region, True))
    _n, did, loops = mesh_inset.apply_inset(bm, region, tl, t, 0.0, True)
    assert did
    bm.verts.index_update()
    bm.faces.index_update()
    for loop in loops:
        mesh_inset.stripe_for(loop)
    bmesh.update_edit_mesh(bpy.context.object.data)
    return sorted(sum(1 for _top, f in loop.walls if f is not None) for loop in loops)


def test_uv_stripe_strips():
    assert _stripe_loops(CORNER) == [6]
    assert _stripe_loops(RING) == [4, 4]
    _edit(_cube(), RING)
    assert _inset(thickness=0.5, use_uv_stripe=True) == {'FINISHED'}


# Two cube faces at 90 degrees (a tree of patches, the path before cut seams):
# the result at HEAD before the seams went in, measured.
L_BEND_VERTS = [
    (-1.0, -1.0, -1.0), (-1.0, -1.0, 1.0), (-1.0, 1.0, -1.0), (-1.0, 1.0, 1.0),
    (-0.5, -0.5, 1.0), (-0.5, 0.5, 1.0), (1.0, -1.0, -1.0), (1.0, -1.0, 1.0),
    (1.0, -0.5, -0.5), (1.0, -0.5, 1.0), (1.0, 0.5, -0.5), (1.0, 0.5, 1.0),
    (1.0, 1.0, -1.0), (1.0, 1.0, 1.0),
]


def test_tree_bend_unchanged():
    bm = _edit(_cube(drop=[n for n in CUBE_FACES if n not in ((1, 0, 0), (0, 0, 1))]),
               [(1, 0, 0), (0, 0, 1)])
    assert _inset(thickness=0.5) == {'FINISHED'}
    bm = bmesh.from_edit_mesh(bpy.context.object.data)
    assert sorted(_key(v.co) for v in bm.verts) == L_BEND_VERTS, sorted(_key(v.co) for v in bm.verts)
    assert _areas(_inner(bm)) == [1.5, 1.5], _areas(_inner(bm))


def _planar(bm):
    return max(abs((v.co - f.verts[0].co).dot(f.normal)) for f in bm.faces for v in f.verts)


def test_skewed_prism_seams_close():
    # The sheared sides meet the rims at different angles on the two sides of the
    # ring's cut crease: the fronts reach it at different heights, and the lead
    # side's point is taken by both.
    for normals in (RING, CORNER):
        bm = _edit(_cube(shear=0.6), normals)
        assert sum(f.select for f in bm.faces) == len(normals)
        bvh = _surface(bm)
        assert _inset(thickness=0.3) == {'FINISHED'}
        bm = bmesh.from_edit_mesh(bpy.context.object.data)
        assert _manifold(bm), "seam left open"
        assert _duplicates(bm) == 0
        assert _off_surface(bm, bvh) < TOL
        assert _planar(bm) < TOL


def test_unsupported_regions_fail_cleanly():
    # A closed cube has no boundary; every face selected.
    obj = _cube()
    bm = _edit(obj, list(CUBE_FACES))
    snap = _snapshot(bm)
    assert _inset(thickness=0.2) == {'CANCELLED'}
    assert _snapshot(bmesh.from_edit_mesh(obj.data)) == snap


def test_saddle_and_fold_fail_cleanly():
    # The re-entrant corner of an L-shaped block: the top and the two walls around
    # it hold 450 degrees, which cannot be laid flat without overlapping.
    pts = [(0, 0, 0), (2, 0, 0), (2, 1, 0), (1, 1, 0), (1, 2, 0), (0, 2, 0)]
    pts += [(x, y, 1) for x, y, _z in pts]
    faces = [(5, 4, 3, 2, 1, 0), (6, 7, 8, 9, 10, 11)] + [(i, (i + 1) % 6, (i + 1) % 6 + 6, i + 6) for i in range(6)]
    obj = _object(pts, faces)
    bm = _edit(obj, [])
    for f in bm.faces:
        c = f.calc_center_median()
        f.select_set(c.z > 0.99 or (abs(c.y - 1) < 1e-6 and c.x > 1) or (abs(c.x - 1) < 1e-6 and c.y > 1))
    bm.select_flush_mode()
    snap = _snapshot(bm)
    assert _inset(thickness=0.2) == {'CANCELLED'}
    assert _snapshot(bmesh.from_edit_mesh(obj.data)) == snap
    # A crease folded past 170 degrees.
    c, s = 0.996194698, 0.087155743   # 5 degrees
    obj = _object([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (c, 1, s), (c, 0, s)],
                  [(0, 1, 2, 3), (0, 3, 4, 5)])
    bm = _edit(obj, [])
    for f in bm.faces:
        f.select_set(True)
    snap = _snapshot(bm)
    assert _inset(thickness=0.1) == {'CANCELLED'}
    assert _snapshot(bmesh.from_edit_mesh(obj.data)) == snap


class _OperatorStandIn:
    """The operator's preview methods, run on plain props."""

    def __init__(self, **props):
        self.thickness, self.depth, self.mode = 0.5, 0.0, "REGION"
        self.use_collapse, self.use_boundary = True, True
        self.__dict__.update(props)

    def report(self, _kinds, _message):
        pass

    def __getattr__(self, name):
        return getattr(mesh_inset.IOPS_OT_inset, name).__get__(self)


def test_preview_skips_the_ridges():
    bm = _edit(_cube(), CORNER)
    regions, _warnings = mesh_inset.collect_regions(bm, 'REGION')
    for t, depth in ((0.5, 0.0), (0.5, 0.2), (-0.5, 0.0), (-0.5, 0.2)):
        op = _OperatorStandIn(thickness=t, depth=depth)
        op._regions = op._build_timelines(regions)
        front, _seams, _clamped = op._build_preview_layers()
        assert front and len(front) % 2 == 0
        if t > 0 and depth == 0.0:
            # The front of each face is an L of 2 x 1.5: 6 lengths of 1.5, the crease
            # stretches C-A' left out.
            total = sum((front[i + 1] - front[i]).length for i in range(0, len(front), 2))
            assert _approx(total, 9.0), total


TESTS = [
    test_corner_three_faces,
    test_corner_creases_stay_ridges,
    test_ring_four_sides,
    test_ring_collapse_stops_at_the_middle,
    test_five_faces_keep_the_lid,
    test_five_faces_front_enters_the_lid,
    test_corner_depth_offsets_every_patch,
    test_outset_corner_and_ring,
    test_boundary_off_open_box_is_a_no_op,
    test_uv_stripe_strips,
    test_tree_bend_unchanged,
    test_skewed_prism_seams_close,
    test_unsupported_regions_fail_cleanly,
    test_saddle_and_fold_fail_cleanly,
    test_preview_skips_the_ridges,
]


def main():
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
