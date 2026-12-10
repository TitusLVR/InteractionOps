"""Preview geometry of objects as numpy arrays, for ui/draw/ghost: whatever
an object draws in the viewport — its mesh (modifiers included), the meshes of
a collection it instances (nested instances included), and geometry-nodes,
vertex or face instances — or several objects merged into one local space (a
clone subtree, an Aligner rig).

With a depsgraph, geometry is read from `depsgraph.object_instances`, i.e.
exactly what Blender draws: an object owns its own evaluated mesh and every
instance it generates. Without one (tests, fallbacks) meshes and collection
instancers are walked by hand from the original data.

Arrays are ``(verts float32 (N, 3), tris uint32 (M, 3), edges uint32 (K, 2))``.
Meshes are read through the depsgraph when one is given (what the viewport
shows, modifiers included), else from the original data.
"""
import numpy as np
from mathutils import Matrix, Vector

_MAX_DEPTH = 8

# Corners in Object.bound_box order; quads wound counter-clockwise from outside.
_BOX_EDGES = np.array(((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
                       (0, 4), (1, 5), (2, 6), (3, 7)), dtype=np.uint32)
_BOX_QUADS = ((0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (3, 2, 6, 7), (0, 3, 7, 4), (1, 5, 6, 2))
_BOX_TRIS = np.array([t for a, b, c, d in _BOX_QUADS for t in ((a, b, c), (a, c, d))],
                     dtype=np.uint32)

_EMPTY = (np.empty((0, 3), np.float32), np.empty((0, 3), np.uint32),
          np.empty((0, 2), np.uint32))


def is_collection_instancer(obj):
    return (obj is not None and obj.type == "EMPTY"
            and obj.instance_type == "COLLECTION"
            and obj.instance_collection is not None)


def _visible_members(coll):
    """Objects a collection instance draws: its own and its child
    collections' objects, skipping collections and objects disabled in
    viewports (as Blender's instancing does), each object once."""
    seen = set()
    stack = [coll]
    while stack:
        c = stack.pop()
        for member in c.objects:
            if member.hide_viewport or member.name_full in seen:
                continue
            seen.add(member.name_full)
            yield member
        stack.extend(ch for ch in c.children if not ch.hide_viewport)


def instanced_meshes(obj, _depth=0):
    """[(mesh_obj, matrix relative to obj)] for every mesh the collection
    instance on `obj` draws, nested collection instances included."""
    if _depth > _MAX_DEPTH or not is_collection_instancer(obj):
        return []
    coll = obj.instance_collection
    offset = Matrix.Translation(-Vector(coll.instance_offset))
    out = []
    for member in _visible_members(coll):
        rel = offset @ member.matrix_world
        if member.type == "MESH" and member.data is not None:
            out.append((member, rel))
        elif is_collection_instancer(member):
            out.extend((m, rel @ r) for m, r in instanced_meshes(member, _depth + 1))
    return out


def preview_polygons(obj):
    """Polygons the object draws: its mesh, or every mesh of its instance."""
    if obj.type == "MESH" and obj.data is not None:
        return len(obj.data.polygons)
    return sum(len(m.data.polygons) for m, _ in instanced_meshes(obj))


def _mesh_of(obj, depsgraph):
    if depsgraph is not None:
        try:
            me = obj.evaluated_get(depsgraph).data
            if me is not None:
                return me
        except (ReferenceError, RuntimeError):
            pass
    return obj.data


def mesh_arrays(obj, depsgraph=None):
    """Arrays of one mesh object in its local space."""
    return _read_mesh(_mesh_of(obj, depsgraph))


def _read_mesh(me):
    nv = len(me.vertices)
    if not nv:
        return _EMPTY
    verts = np.empty(nv * 3, dtype=np.float32)
    me.vertices.foreach_get("co", verts)
    if not len(me.loop_triangles) and len(me.polygons):
        try:
            me.calc_loop_triangles()
        except RuntimeError:
            pass
    nt = len(me.loop_triangles)
    tris = np.empty(nt * 3, dtype=np.uint32)
    if nt:
        me.loop_triangles.foreach_get("vertices", tris)
    ne = len(me.edges)
    edges = np.empty(ne * 2, dtype=np.uint32)
    if ne:
        me.edges.foreach_get("vertices", edges)
    return verts.reshape(-1, 3), tris.reshape(-1, 3), edges.reshape(-1, 2)


def box_arrays(verts):
    """Bounding box of `verts` as arrays; None for no vertices."""
    if not len(verts):
        return None
    lo, hi = verts.min(axis=0), verts.max(axis=0)
    corners = np.array([(lo[0], lo[1], lo[2]), (lo[0], lo[1], hi[2]), (lo[0], hi[1], hi[2]),
                        (lo[0], hi[1], lo[2]), (hi[0], lo[1], lo[2]), (hi[0], lo[1], hi[2]),
                        (hi[0], hi[1], hi[2]), (hi[0], hi[1], lo[2])], dtype=np.float32)
    return corners, _BOX_TRIS.copy(), _BOX_EDGES.copy()


def _transform(verts, matrix):
    m = np.array(matrix, dtype=np.float32)
    return verts @ m[:3, :3].T + m[:3, 3]


def _placed(arrs, matrix):
    """`arrs` moved by `matrix`; a mirroring matrix also reverses the
    triangle winding, so the outside stays front-facing in the new space
    (ghost.draw culls by the winding of the whole bake)."""
    v, t, e = arrs
    if matrix.to_3x3().determinant() < 0.0:
        t = t[:, [0, 2, 1]]
    return _transform(v, matrix), t, e


def _merge(parts):
    """Concatenate [(verts, tris, edges)] with the indices offset."""
    parts = [p for p in parts if p is not None and len(p[0])]
    if not parts:
        return None
    vs, ts, es, base = [], [], [], 0
    for v, t, e in parts:
        vs.append(v)
        ts.append(t + base)
        es.append(e + base)
        base += len(v)
    return (np.concatenate(vs), np.concatenate(ts).astype(np.uint32),
            np.concatenate(es).astype(np.uint32))


def object_arrays(obj, depsgraph=None, box=False):
    """Arrays of a mesh object or a collection instancer in the object's local
    space; None when it draws no mesh. `box` gives its bounding box instead."""
    if obj.type == "MESH" and obj.data is not None:
        arrs = mesh_arrays(obj, depsgraph)
    elif is_collection_instancer(obj):
        arrs = _merge([_placed(mesh_arrays(m, depsgraph), rel)
                       for m, rel in instanced_meshes(obj)])
    else:
        return None
    if arrs is None or not len(arrs[0]):
        return None
    return box_arrays(arrs[0]) if box else arrs


def _owner(inst):
    """The original object an entry of depsgraph.object_instances belongs to:
    the instancer for an instance, the object itself otherwise."""
    if inst.is_instance and inst.parent is not None:
        return inst.parent.original
    return inst.object.original


def _drawn_parts(depsgraph, owners):
    """{owner: [(arrays in world space)]} for every mesh the depsgraph draws
    for one of `owners` (an object's evaluated mesh, collection / geometry
    nodes / vertex / face instances). Meshes shared by many instances are read
    once."""
    want = {o.as_pointer(): o for o in owners}
    parts = {o: [] for o in owners}
    meshes = {}
    for inst in depsgraph.object_instances:
        try:
            ob = inst.object
            if ob.type != "MESH":
                continue
            owner = want.get(_owner(inst).as_pointer())
            if owner is None:
                continue
            me = ob.data
            if me is None:
                continue
            key = me.as_pointer()
            arrs = meshes.get(key)
            if arrs is None:
                arrs = meshes[key] = _read_mesh(me)
            if len(arrs[0]):
                parts[owner].append(_placed(arrs, inst.matrix_world.copy()))
        except (ReferenceError, AttributeError, RuntimeError):
            continue
    return parts


def merged_groups(groups, depsgraph=None, box=False):
    """Bake several groups in one pass: `groups` is {key: (objs, space_inv)},
    the result {key: arrays or None}. Each object's geometry goes into its
    group's space (`space_inv @ world`; pass the inverse of the root's
    matrix_world to bake a subtree in root-local space). With `box`, each
    object contributes its own bounding box (in its local axes)."""
    if depsgraph is None:
        return {k: _merged_by_hand(objs, space_inv, box) for k, (objs, space_inv) in groups.items()}
    owners = {o for objs, _ in groups.values() for o in objs}
    drawn = _drawn_parts(depsgraph, owners)
    out = {}
    for key, (objs, space_inv) in groups.items():
        parts = []
        for obj in objs:
            world = _merge(drawn.get(obj, ()))
            if world is None:
                continue
            try:
                if box:
                    mw = obj.matrix_world
                    local = _transform(world[0], mw.inverted_safe())
                    parts.append(_placed(box_arrays(local), space_inv @ mw))
                else:
                    parts.append(_placed(world, space_inv))
            except (ReferenceError, AttributeError):
                continue
        out[key] = _merge(parts)
    return out


def merged_arrays(objs, space_inv, depsgraph=None, box=False):
    """One group of `merged_groups`: the arrays of `objs` merged into the
    space `space_inv` maps world into; None when nothing draws."""
    return merged_groups({0: (objs, space_inv)}, depsgraph, box)[0]


def _merged_by_hand(objs, space_inv, box):
    """merged_arrays without a depsgraph: original meshes and collection
    instancers only."""
    parts = []
    for obj in objs:
        try:
            arrs = object_arrays(obj, None, box=box)
            if arrs is None:
                continue
            parts.append(_placed(arrs, space_inv @ obj.matrix_world))
        except (ReferenceError, AttributeError):
            continue
    return _merge(parts)
