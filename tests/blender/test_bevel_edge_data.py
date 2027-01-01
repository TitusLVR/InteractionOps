"""Headless test of Bevel Edge Data Fix: collapsing with UV projection on
marks the same seams as without it, and the projected UVs are the source's.
Run from the repo root via:

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_bevel_edge_data.py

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
    import InteractionOps
    loaded = os.path.dirname(os.path.abspath(InteractionOps.__file__))
    assert os.path.samefile(loaded, repo_root), f"addon loaded from {loaded}"


# --- helpers ---------------------------------------------------------------------

def cube(uncut=()):
    """A beveled 2 m cube with the cross UV layout and a seam on every island
    border but the edges in ``uncut`` ((vertex, vertex) of the source)."""
    for block in list(bpy.data.objects):
        bpy.data.objects.remove(block)
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=(1.0, 2.0, 3.0))
    obj = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.seams_from_islands(mark_seams=True, mark_sharp=False)
    bpy.ops.object.mode_set(mode='OBJECT')
    for e in obj.data.edges:
        if tuple(sorted(e.vertices)) in uncut:
            e.use_seam = False
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width, mod.segments, mod.profile = 0.2, 2, 1.0
    return obj


def bracket():
    """An L-shaped bracket (concave n-gon ends), every edge a seam, beveled by angle."""
    profile = [(-0.6, 0), (0.6, 0), (0.6, 0.34), (-0.05, 0.34), (-0.2, 0.55), (-0.2, 1.15), (-0.6, 1.15)]
    n = len(profile)
    me = bpy.data.meshes.new("Bracket")
    me.from_pydata([(x, y, z) for y in (-0.45, 0.45) for x, z in profile], [],
                   [tuple(range(n)), tuple(reversed(range(n, 2 * n)))]
                   + [(i, i + n, (i + 1) % n + n, (i + 1) % n) for i in range(n)])
    obj = bpy.data.objects.new("Bracket", me)
    bpy.context.scene.collection.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.cube_project(cube_size=1.0)
    bpy.ops.object.mode_set(mode='OBJECT')
    for e in me.edges:
        e.use_seam = True
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width, mod.segments, mod.profile, mod.limit_method = 0.075, 2, 1.0, 'ANGLE'
    return obj


def source_uvs(obj):
    """Per cube face: (normal, corner, the two edges from it, their UVs)."""
    me = obj.data
    uv = me.uv_layers.active.data
    out = []
    for p in me.polygons:
        co = [me.vertices[i].co.copy() for i in p.vertices]
        t = [uv[i].uv.copy() for i in p.loop_indices]
        out.append((p.normal.copy(), co[0], co[1] - co[0], co[3] - co[0], t[0], t[1] - t[0], t[3] - t[0]))
    return out


def seams(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    found = {frozenset(tuple(round(c, 4) for c in v.co) for v in e.verts) for e in bm.edges if e.seam}
    total = len(bm.edges)
    bm.free()
    return found, total


def collapse(obj, **props):
    bpy.ops.object.select_all(action='DESELECT')
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    assert bpy.ops.iops.bevel_edge_data_fix(collapse=True, **props) == {'FINISHED'}
    assert not obj.modifiers and f"{obj.name}_pre_bevel" not in bpy.data.objects
    return obj


def uv_errors(obj, source):
    """Distance of each corner's UV from the UV of that point on the cube face its polygon lies on."""
    me = obj.data
    uv = me.uv_layers["UVMap"].data
    out = []
    for p in me.polygons:
        face = max(source, key=lambda f: f[0].dot(p.normal))
        assert face[0].dot(p.normal) > 0.999, p.normal
        _n, at, u, v, t0, tu, tv = face
        for li in p.loop_indices:
            d = me.vertices[me.loops[li].vertex_index].co - at
            want = t0 + tu * (d.dot(u) / u.length_squared) + tv * (d.dot(v) / v.length_squared)
            out.append((uv[li].uv - want).length)
    return out


# --- tests -----------------------------------------------------------------------

def test_uv_projection_keeps_the_seams():
    for make in (cube, bracket):
        plain, total = seams(collapse(make(), unwrap=False))
        projected, _ = seams(collapse(make(), unwrap=True))
        assert 0 < len(plain) < total
        assert projected == plain, (make.__name__, len(projected), len(plain), total)


def test_projected_uvs_are_the_source_uvs():
    obj = cube()
    source = source_uvs(obj)
    errors = uv_errors(collapse(obj, unwrap=True, pin_unwrap=False), source)
    assert max(errors) < 1e-4, max(errors)
    plain = cube()
    plain_errors = uv_errors(collapse(plain, unwrap=False, pin_unwrap=False), source)
    assert len(plain_errors) == len(errors)


def test_island_border_without_a_seam_is_projected_on_its_own_side():
    probe = cube()
    edges = [tuple(sorted(e.vertices)) for e in probe.data.edges if e.use_seam]
    obj = cube(uncut=edges)                      # the islands stay apart, no edge says so
    source = source_uvs(obj)
    errors = uv_errors(collapse(obj, unwrap=True, pin_unwrap=False), source)
    assert max(errors) < 1e-4, max(errors)


def test_group_of_an_older_version_is_not_reused():
    from InteractionOps.operators import bevel_edge_data as mod
    for ng in list(bpy.data.node_groups):
        bpy.data.node_groups.remove(ng)
    old = bpy.data.node_groups.new(mod.RESTORE_GROUP_NAME, 'GeometryNodeTree')
    ng = mod.ensure_restore_group()
    assert ng != old and ng.name.startswith(mod.RESTORE_GROUP_NAME)
    assert mod.ensure_restore_group() == ng


TESTS = [
    test_uv_projection_keeps_the_seams,
    test_projected_uvs_are_the_source_uvs,
    test_island_border_without_a_seam_is_projected_on_its_own_side,
    test_group_of_an_older_version_is_not_reused,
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
