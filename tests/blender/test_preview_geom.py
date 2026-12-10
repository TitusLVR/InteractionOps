"""Headless tests of the clone-preview geometry (utils/preview_geom.py) that
the ghost previews (ui/draw/ghost) draw: collection instancers (nested
instances, instance offset, hidden members), the bounding box of a heavy
instance, a subtree baked in its root's space, and GhostGeom's arrays.
Run from the repo root with isolated user folders (see tests/blender/_isolation.py):

    blender --background --factory-startup --python-exit-code 1 --python tests/blender/test_preview_geom.py

The GPU drawing itself (batches, fill, culling of mirrored instances,
silhouette outline) is not covered: background mode has no GPU context.

Not collected by pytest (tests/conftest.py ignores tests/blender).
"""
import os
import sys
import traceback

import bpy
import numpy as np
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


def reset():
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for coll in list(bpy.data.collections):
        bpy.data.collections.remove(coll)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)


def cube_obj(name, location, size=1.0):
    """A cube object (8 verts, 12 edges, 6 quads) of edge `size`."""
    h = size / 2.0
    verts = [(-h, -h, -h), (-h, -h, h), (-h, h, h), (-h, h, -h),
             (h, -h, -h), (h, -h, h), (h, h, h), (h, h, -h)]
    faces = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    return ob


def instancer(name, coll, location=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = coll
    ob.location = location
    bpy.context.scene.collection.objects.link(ob)
    return ob


def pg():
    from InteractionOps.utils import preview_geom
    return preview_geom


def scene():
    """Collection A: cube at (2,0,0) + an instancer of collection B, at
    (0,3,0); B: a cube at (0,0,1) and a hidden cube. A's instance offset is
    (1,0,0). Returns the instancer of A at (10,0,0)."""
    b = bpy.data.collections.new("B")
    b.objects.link(cube_obj("B_cube", (0, 0, 1)))
    hidden = cube_obj("B_hidden", (0, 0, 5))
    hidden.hide_viewport = True
    b.objects.link(hidden)
    a = bpy.data.collections.new("A")
    a.instance_offset = (1, 0, 0)
    a.objects.link(cube_obj("A_cube", (2, 0, 0)))
    nested = bpy.data.objects.new("A_nested", None)
    nested.instance_type = "COLLECTION"
    nested.instance_collection = b
    nested.location = (0, 3, 0)
    a.objects.link(nested)
    return instancer("Inst", a, (10, 0, 0))


def _bounds(verts):
    return Vector(verts.min(axis=0)), Vector(verts.max(axis=0))


def test_instance_collects_nested_meshes():
    inst = scene()
    bpy.context.view_layer.update()
    pairs = pg().instanced_meshes(inst)
    names = sorted(m.name for m, _ in pairs)
    assert names == ["A_cube", "B_cube"], names
    rel = {m.name: r.translation for m, r in pairs}
    # relative to the instancer: minus the instance offset (1,0,0)
    assert (rel["A_cube"] - Vector((1, 0, 0))).length < 1e-6, rel["A_cube"]
    assert (rel["B_cube"] - Vector((-1, 3, 1))).length < 1e-6, rel["B_cube"]
    verts, tris, edges = pg().object_arrays(inst, bpy.context.evaluated_depsgraph_get())
    assert (len(verts), len(edges), len(tris)) == (16, 24, 24), (len(verts), len(edges), len(tris))
    assert int(edges.max()) == 15 and int(tris.max()) == 15
    lo, hi = _bounds(verts)
    assert (lo - Vector((-1.5, -0.5, -0.5))).length < 1e-6, lo
    assert (hi - Vector((1.5, 3.5, 1.5))).length < 1e-6, hi
    assert pg().preview_polygons(inst) == 12


def test_heavy_instance_is_one_box():
    inst = scene()
    bpy.context.view_layer.update()
    verts, tris, edges = pg().object_arrays(inst, box=True)
    assert (len(verts), len(edges), len(tris)) == (8, 12, 12)
    lo, hi = _bounds(verts)
    assert (lo - Vector((-1.5, -0.5, -0.5))).length < 1e-6, lo
    assert (hi - Vector((1.5, 3.5, 1.5))).length < 1e-6, hi


def test_plain_mesh_and_other_types():
    ob = cube_obj("Solo", (0, 0, 0))
    bpy.context.scene.collection.objects.link(ob)
    assert len(pg().object_arrays(ob)[0]) == 8
    empty = bpy.data.objects.new("Plain", None)
    assert pg().object_arrays(empty) is None
    assert pg().instanced_meshes(empty) == []


def test_subtree_bakes_in_root_space():
    """A root + child + instancer subtree merges into the root's local space:
    placing the bake by the root's matrix_world gives the world geometry."""
    root = cube_obj("Root", (5, 0, 0))
    bpy.context.scene.collection.objects.link(root)
    root.rotation_euler = (0, 0, 1.0)
    child = cube_obj("Child", (0, 0, 0))
    bpy.context.scene.collection.objects.link(child)
    child.parent = root
    child.location = (0, 2, 0)
    inst = scene()
    inst.parent = root
    bpy.context.view_layer.update()
    objs = [root, child, inst]
    verts, tris, edges = pg().merged_arrays(objs, root.matrix_world.inverted())
    assert len(verts) == 8 + 8 + 16 and int(tris.max()) == len(verts) - 1
    world = [root.matrix_world @ Vector(v) for v in verts]
    expect = [o.matrix_world @ Vector(v) for o in (root, child)
              for v in pg().object_arrays(o)[0]]
    expect += [inst.matrix_world @ Vector(v) for v in pg().object_arrays(inst)[0]]
    worst = max((a - b).length for a, b in zip(world, expect, strict=True))
    assert worst < 1e-4, worst
    boxes = pg().merged_arrays(objs, root.matrix_world.inverted(), box=True)
    assert len(boxes[0]) == 24 and len(boxes[1]) == 36


def test_mirrored_member_keeps_outside_winding():
    """A child mirrored against its root bakes with reversed winding, so its
    triangles still face out in root space (ghost.draw culls back faces)."""
    root = cube_obj("Root", (0, 0, 0))
    bpy.context.scene.collection.objects.link(root)
    child = cube_obj("Mirrored", (0, 0, 0))
    bpy.context.scene.collection.objects.link(child)
    child.parent = root
    child.location = (4, 0, 0)
    child.scale = (-1, 1, 1)
    bpy.context.view_layer.update()
    verts, tris, _edges = pg().merged_arrays([root, child], root.matrix_world.inverted())
    for part, center in ((tris[:12], Vector((0, 0, 0))), (tris[12:], Vector((4, 0, 0)))):
        for a, b, c in part:
            va, vb, vc = (Vector(verts[i]) for i in (a, b, c))
            n = (vb - va).cross(vc - va)
            assert n.dot((va + vb + vc) / 3.0 - center) > 0, "triangle faces inward"


def test_hidden_child_collection_is_skipped():
    """A child collection disabled in viewports is not instanced by Blender,
    so the ghost leaves it out too."""
    inst = scene()
    hidden = bpy.data.collections.new("HiddenChild")
    hidden.hide_viewport = True
    hidden.objects.link(cube_obj("In_hidden", (0, 0, 9)))
    inst.instance_collection.children.link(hidden)
    bpy.context.view_layer.update()
    names = sorted(m.name for m, _ in pg().instanced_meshes(inst))
    assert names == ["A_cube", "B_cube"], names


def _gn_scatter(name, location):
    """A 4-vertex grid whose Geometry Nodes put a 1 m cube on every point."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [], [])
    ob = bpy.data.objects.new(name, me)
    ob.location = location
    bpy.context.scene.collection.objects.link(ob)
    tree = bpy.data.node_groups.new(name + "_GN", "GeometryNodeTree")
    tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    nodes, links = tree.nodes, tree.links
    gin = nodes.new("NodeGroupInput")
    gout = nodes.new("NodeGroupOutput")
    inst = nodes.new("GeometryNodeInstanceOnPoints")
    cube = nodes.new("GeometryNodeMeshCube")
    links.new(gin.outputs[0], inst.inputs["Points"])
    links.new(cube.outputs[0], inst.inputs["Instance"])
    links.new(inst.outputs[0], gout.inputs[0])
    mod = ob.modifiers.new("GN", "NODES")
    mod.node_group = tree
    return ob


def test_geometry_nodes_instances():
    ob = _gn_scatter("Scatter", (3, 0, 0))
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    verts, tris, edges = pg().merged_arrays([ob], ob.matrix_world.inverted(), dg)
    assert (len(verts), len(tris), len(edges)) == (32, 48, 48), (len(verts), len(tris), len(edges))
    lo, hi = _bounds(verts)
    assert (lo - Vector((-2.5, -2.5, -0.5))).length < 1e-5, lo
    assert (hi - Vector((2.5, 2.5, 0.5))).length < 1e-5, hi
    boxes = pg().merged_arrays([ob], ob.matrix_world.inverted(), dg, box=True)
    assert len(boxes[0]) == 8 and (Vector(boxes[0].min(axis=0)) - lo).length < 1e-5


def test_vertex_instancing():
    parent = cube_obj("VertParent", (0, 0, 0))
    bpy.context.scene.collection.objects.link(parent)
    parent.instance_type = "VERTS"
    child = cube_obj("VertChild", (0, 0, 0), size=0.2)
    bpy.context.scene.collection.objects.link(child)
    child.parent = parent
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    # the parent's own cube + its child at each of the 8 corners
    verts, _tris, _edges = pg().merged_arrays([parent], Matrix(), dg)
    assert len(verts) == 8 + 8 * 8, len(verts)


def test_depsgraph_matches_hand_walk_for_collections():
    inst = scene()
    bpy.context.view_layer.update()
    space = inst.matrix_world.inverted()
    by_dg = pg().merged_arrays([inst], space, bpy.context.evaluated_depsgraph_get())
    by_hand = pg().merged_arrays([inst], space)
    assert len(by_dg[0]) == len(by_hand[0]) == 16
    assert (_bounds(by_dg[0])[0] - _bounds(by_hand[0])[0]).length < 1e-5
    assert (_bounds(by_dg[0])[1] - _bounds(by_hand[0])[1]).length < 1e-5


def test_ghost_geom_holds_arrays():
    from InteractionOps.ui.draw import ghost
    verts, tris, edges = pg().object_arrays(cube_obj("G", (0, 0, 0)))
    g = ghost.GhostGeom(verts, tris, edges, is_box=True)
    assert len(g) == 12 and g.verts.dtype == np.float32 and g.tris.dtype == np.uint32
    assert g.edges.shape == (12, 2) and g.is_box


TESTS = [
    test_instance_collects_nested_meshes,
    test_heavy_instance_is_one_box,
    test_plain_mesh_and_other_types,
    test_subtree_bakes_in_root_space,
    test_mirrored_member_keeps_outside_winding,
    test_hidden_child_collection_is_skipped,
    test_geometry_nodes_instances,
    test_vertex_instancing,
    test_depsgraph_matches_hand_walk_for_collections,
    test_ghost_geom_holds_arrays,
]


def main():
    require_isolated_user_resources()
    enable_addon()
    failed = 0
    for t in TESTS:
        reset()
        try:
            t()
            print("PASS", t.__name__)
        except Exception:
            failed += 1
            print("FAIL", t.__name__)
            traceback.print_exc()
    print(f"{len(TESTS) - failed}/{len(TESTS)} passed")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
