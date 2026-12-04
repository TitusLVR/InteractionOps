"""Inset — bmesh bridge over the pure 2D wavefront core.

The heavy lifting (simplified straight skeleton / weighted wavefront) lives in
``utils/inset_core.py`` and knows nothing about bpy. This module is the
bridge:

1. group the selected faces into regions (connected components, or one region
   per face in INDIVIDUAL mode),
2. extract each region's boundary loops keeping the region on the left,
3. fit a plane, project the loops to 2D (outer loop CCW when viewed down the
   region normal — the winding the core requires),
4. run the core timeline and rebuild geometry at the requested thickness:
   one wall face per original boundary edge, the region's interior kept
   wherever the wavefront has not reached it yet (faces the front cuts
   through are clipped against it), and an ngon fill only where the front
   consumed the interior outright.

Curved regions are handled approximately by design: new verts are pulled back
onto the original surface with a BVH nearest-point query. A region bent at
sharp crease edges (two faces at a cube corner) is split into near-planar
patches that are unfolded about the straight crease lines into one 2D plane
(``_unfold_patches``); new points lift back through the frame of the patch
they fall in, and every new polygon is cut along the unfolded creases so the
ridge edge is kept. A region that wraps a corner or closes into a ring (three
faces at a cube corner, the sides of a box) is first cut open along some
creases: each cut edge appears twice in the unfolded outline as a frozen
(weight 0) seam, the fronts slide along it, and the two images of every point
on it share one vert again (``_SeamWelder``).

UV Stripe (``uv_stripe_bridge``) can unwrap the walls of each boundary loop
(the new ring for an outset) as one straight, even UV strip.
"""
import math
from collections import Counter
from dataclasses import dataclass, field

import bpy
import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import tessellate_polygon
from bpy.props import FloatProperty, BoolProperty, EnumProperty

from ..utils import inset_core as core
from ..utils import uv_stripe_core
from . import uv_stripe_bridge
from ..ui.draw import primitives as draw, Role
from ..ui.draw import safe_handler_add, safe_handler_remove
from ..ui.hud import HUDOverlay, HUDParam, build_help, capture_event


EPS = 1e-9
# Same threshold core.sanitize_loops uses to merge near-duplicate points.
MIN_EDGE_2D = 1e-6
# Rounding used to weld skeleton nodes shared by several walls.
WELD_DIGITS = 6
# A region edge whose two faces' normals differ by more than CREASE_ANGLE splits
# the region into near-planar patches that are unfolded about it (``_unfold_patches``).
# A bend that cannot be unfolded falls back to the one fitted plane while every
# crease stays below HARD_CREASE; a sharper one skips the region. A crease past
# MAX_CREASE folds the region back over itself.
CREASE_ANGLE = math.radians(30.0)
HARD_CREASE = math.radians(60.0)
MAX_CREASE = math.radians(170.0)

DIGIT_TYPES = {
    "ZERO": "0", "ONE": "1", "TWO": "2", "THREE": "3", "FOUR": "4",
    "FIVE": "5", "SIX": "6", "SEVEN": "7", "EIGHT": "8", "NINE": "9",
    "NUMPAD_0": "0", "NUMPAD_1": "1", "NUMPAD_2": "2", "NUMPAD_3": "3",
    "NUMPAD_4": "4", "NUMPAD_5": "5", "NUMPAD_6": "6", "NUMPAD_7": "7",
    "NUMPAD_8": "8", "NUMPAD_9": "9",
}


_ACTIVE_HANDLES = set()


def _purge_handles():
    """Remove any stale draw handlers left behind by a previous reload."""
    while _ACTIVE_HANDLES:
        h = _ACTIVE_HANDLES.pop()
        try:
            safe_handler_remove(h, bpy.types.SpaceView3D, "WINDOW")
        except (ValueError, RuntimeError):
            pass


class RegionError(Exception):
    """Raised when a selection cannot be turned into a usable region."""


class Region:
    """Everything the bridge needs to know about one inset region."""

    __slots__ = ("faces", "loops3d", "plane_origin", "basis", "weights",
                 "loops2d", "edge_orig_verts", "edge_orig_faces", "bvh",
                 "patches", "face_patch", "vert_2d", "hinges", "hinge_of_edge",
                 "hinge_tol", "bvh2d", "bvh2d_faces", "corner_2d", "edge_2d",
                 "seams", "seam_edges", "pinned", "stripe_groups", "seam_lead",
                 "seam_ends")

    def __init__(self, faces):
        self.faces = list(faces)
        self.loops3d = []          # list[list[BMVert]] — region on the left
        self.plane_origin = Vector((0.0, 0.0, 0.0))
        self.basis = (Vector((1.0, 0.0, 0.0)),
                      Vector((0.0, 1.0, 0.0)),
                      Vector((0.0, 0.0, 1.0)))
        self.weights = []          # weights[li][i] — weight of edge i->i+1
        self.loops2d = []          # list[list[(x, y)]]
        self.edge_orig_verts = []  # core edge id -> (BMVert a, BMVert b)
        # core edge id -> the region BMFace that owned that boundary edge.
        # Source of material_index / loop data for the wall built on it.
        self.edge_orig_faces = []
        self.bvh = None
        # Bent regions (``_unfold_patches``): the near-planar patches with their
        # frames, each region face's patch index, every region vert's unfolded 2D
        # position, and the hinges as (A2, B2, patch_a, patch_b) -- the unfolded
        # crease line from A2 to B2 between parent patch_a and child patch_b.
        # A planar or smoothly curved region has one patch and no hinges.
        self.patches = []
        self.face_patch = {}
        self.vert_2d = {}
        self.hinges = []
        self.hinge_of_edge = {}    # frozenset((BMVert, BMVert)) -> hinge index
        self.hinge_tol = MIN_EDGE_2D
        self.bvh2d = None          # the unfolded faces at z = 0
        self.bvh2d_faces = []      # bvh2d polygon index -> region BMFace
        # Every region vert's image per patch it belongs to, (patch, BMVert) -> 2D.
        # A vert on a cut crease (a seam) has one image per side; ``vert_2d``
        # keeps the first one.
        self.corner_2d = {}
        self.edge_2d = []          # core edge id -> (2D of its start, 2D of its end)
        # A region that wraps a corner or closes into a ring is cut open along
        # some creases (``_unfold_patches``): every cut edge shows up twice in
        # the unfolded outline, once per side, as a frozen (weight 0) edge.
        # ``seams`` holds one (P0, P1, own patch, mate patch, cut id) per image,
        # P0 always the image of the cut edge's verts[0] so the distance from
        # P0 names the same 3D point on both images. ``seam_edges`` are their
        # core edge ids, ``pinned`` the outline verts inside the 3D boundary
        # (a cut crease's inner end) with the patches around them,
        # ``stripe_groups`` the core edge ids of each true 3D boundary loop and
        # ``seam_lead`` the side whose seam vert wins a stitch, per cut id.
        self.seams = []
        self.seam_edges = set()
        self.pinned = []
        self.stripe_groups = []
        self.seam_lead = {}
        self.seam_ends = {}        # cut id -> (verts[0], verts[1]) of the cut edge


class _Patch:
    """One near-planar piece of a bent region and its fold-flat frame.

    3D -> 2D: ``O2 + X2 * ((q - o3) . e1) + Y2 * ((q - o3) . e2)``; ``lift``
    is its inverse onto the patch plane. ``normal`` is the patch's side of
    the region (the depth direction).
    """

    __slots__ = ("faces", "o3", "e1", "e2", "O2", "X2", "Y2", "normal")

    def __init__(self, faces, o3, e1, e2, O2, X2, Y2, normal):
        self.faces = faces
        self.o3, self.e1, self.e2 = o3, e1, e2
        self.O2, self.X2, self.Y2 = O2, X2, Y2
        self.normal = normal

    def project(self, co):
        d = co - self.o3
        a, b = d.dot(self.e1), d.dot(self.e2)
        return (self.O2[0] + self.X2[0] * a + self.Y2[0] * b,
                self.O2[1] + self.X2[1] * a + self.Y2[1] * b)

    def lift(self, p2d):
        dx, dy = p2d[0] - self.O2[0], p2d[1] - self.O2[1]
        a = dx * self.X2[0] + dy * self.X2[1]
        b = dx * self.Y2[0] + dy * self.Y2[1]
        return self.o3 + self.e1 * a + self.e2 * b

    def mirror(self):
        """Mirror the 2D image across the x axis (the outer-loop winding flip)."""
        self.O2 = (self.O2[0], -self.O2[1])
        self.X2 = (self.X2[0], -self.X2[1])
        self.Y2 = (self.Y2[0], -self.Y2[1])
        self.normal = -self.normal


class _UnfoldError(Exception):
    """The patches of a bent region cannot be laid flat about straight hinges."""


# --------------------------------------------------------------------------
# Region collection
# --------------------------------------------------------------------------


def collect_regions(bm, mode):
    """Group selected faces into regions. Unusable groups are skipped.

    Returns ``(regions, warnings)`` so the caller can report per-region
    failures without aborting the whole operation.
    """
    sel = [f for f in bm.faces if f.select and not f.hide]
    if mode == 'INDIVIDUAL':
        groups = [[f] for f in sel]
    else:
        groups, seen = [], set()
        for f in sel:
            if f in seen:
                continue
            stack, comp = [f], []
            seen.add(f)
            while stack:
                cur = stack.pop()
                comp.append(cur)
                for e in cur.edges:
                    for lf in e.link_faces:
                        if lf.select and not lf.hide and lf not in seen:
                            seen.add(lf)
                            stack.append(lf)
            groups.append(comp)

    regions, warnings = [], []
    for g in groups:
        try:
            regions.append(_build_region(g))
        except RegionError as ex:
            warnings.append(str(ex))
    return regions, warnings


def _boundary_loops(faces):
    """Boundary loops of a face set, oriented with the region on the left.

    A face's own loops run CCW around its normal, so the region is on the
    left of ``loop.vert -> loop.link_loop_next.vert``. Following that
    direction gives a CCW outer loop and CW hole loops.

    Returns ``(loops3d, borders, owners)``, all three parallel per vertex:
    ``borders[li][i]`` flags an open mesh border, ``owners[li][i]`` is the
    region face that owns the *outgoing* boundary edge of ``loops3d[li][i]``.
    """
    fset = set(faces)
    nxt = {}
    border = {}
    owner = {}
    for f in faces:
        for loop in f.loops:
            e = loop.edge
            if sum(1 for lf in e.link_faces if lf in fset) != 1:
                continue
            a, b = loop.vert, loop.link_loop_next.vert
            if a in nxt:
                raise RegionError("non-manifold boundary junction")
            nxt[a] = b
            # True for an open mesh border (the region edge has no
            # neighbouring face at all).
            border[a] = len(e.link_faces) == 1
            owner[a] = f

    loops3d, borders, owners = [], [], []
    while nxt:
        start = next(iter(nxt))
        loop = []
        flags = []
        srcs = []
        cur = start
        while True:
            if cur not in nxt:
                raise RegionError("open/non-manifold boundary")
            nx = nxt.pop(cur)
            loop.append(cur)
            flags.append(border[cur])
            srcs.append(owner[cur])
            cur = nx
            if cur is start:
                break
        if len(loop) < 3:
            raise RegionError("boundary loop shorter than 3 verts")
        loops3d.append(loop)
        borders.append(flags)
        owners.append(srcs)
    if not loops3d:
        raise RegionError("no boundary edges")
    return loops3d, borders, owners


def _fit_plane(faces):
    """Area-weighted average normal + centroid of the region."""
    n = Vector((0.0, 0.0, 0.0))
    c = Vector((0.0, 0.0, 0.0))
    total = 0.0
    for f in faces:
        a = f.calc_area()
        n += f.normal * a
        c += f.calc_center_median() * a
        total += a
    if total <= EPS or n.length <= EPS:
        raise RegionError("degenerate region (zero area)")
    return c / total, (n / total).normalized()


def _make_basis(normal, loops3d):
    """Orthonormal right-handed (u, v, n) with u along the first long edge."""
    u = None
    for loop in loops3d:
        for i, a in enumerate(loop):
            d = loop[(i + 1) % len(loop)].co - a.co
            d -= normal * d.dot(normal)
            if d.length > 1e-6:
                u = d.normalized()
                break
        if u is not None:
            break
    if u is None:
        raise RegionError("degenerate region (no usable edge)")
    v = normal.cross(u).normalized()   # u x v == normal
    return u, v, normal


def _check_planar_enough(faces, normal):
    """Reject regions whose projection onto their own plane folds over.

    The whole wavefront runs in 2D on the fitted plane, and it assumes the
    projected boundary loops are simple. A face whose normal has a
    non-positive dot with the region normal projects with reversed
    orientation — the outline is guaranteed to self-intersect, and the core
    then leaves immortal fronts behind and reports a bogus ``max_t``. In
    practice this fires once the selection's normals sweep past ~180°
    (wrap-around selections, flipped faces); gentler bends project
    injectively per-face and stay on the documented approximate-curved
    path. Degenerate faces have a zero normal and no say either way, so
    they are skipped rather than allowed to poison the whole region.
    Non-reversing overlaps (helical strips) are caught separately by the
    loop-simplicity check in ``_build_region``.
    """
    for f in faces:
        if f.normal.length_squared > 0.0 and f.normal.dot(normal) <= 0.0:
            raise RegionError("region folds relative to its plane")


def _segments_cross(p1, p2, p3, p4):
    """True when open segments (p1,p2) and (p3,p4) properly cross."""
    d1 = _signed_area([p3, p4, p1])
    d2 = _signed_area([p3, p4, p2])
    d3 = _signed_area([p1, p2, p3])
    d4 = _signed_area([p1, p2, p4])
    return ((d1 > 0.0) != (d2 > 0.0)) and ((d3 > 0.0) != (d4 > 0.0))


def _check_loops_simple(loops2d):
    """Reject projections whose boundary outline self-intersects.

    The fold check above only catches orientation reversal; a helical or
    spiralling selection projects every face right side up yet still lays
    the outline over itself. The core cannot survive that input, so test
    every pair of boundary segments (skipping same-loop neighbours, which
    legitimately share an endpoint) before feeding it to the skeleton.
    O(n²) over boundary segments — invoke-time only, n is small.
    """
    segs = []
    for li, loop in enumerate(loops2d):
        n = len(loop)
        for i in range(n):
            segs.append((li, i, n, loop[i], loop[(i + 1) % n]))
    for a in range(len(segs)):
        la, ia, na, a1, a2 = segs[a]
        for b in range(a + 1, len(segs)):
            lb, ib, nb, b1, b2 = segs[b]
            if la == lb and (ib == (ia + 1) % na or ia == (ib + 1) % nb):
                continue
            if _segments_cross(a1, a2, b1, b2):
                raise RegionError(
                    "boundary projects to a self-intersecting outline")


def _find_patches(faces):
    """Split a region into near-planar patches at its crease edges.

    A crease is an edge with exactly two region faces whose normals differ by
    more than ``CREASE_ANGLE``; the patches are the face groups flood-filled
    across every other edge. Returns ``(patches, face_patch, creases)`` where
    ``creases`` holds ``(edge, face_a, face_b, angle)`` for the creases between
    two different patches (one inside a patch is no hinge and is dropped).
    Raises RegionError for a crease past ``MAX_CREASE``.
    """
    fset = set(faces)
    creases = []
    crease_edges = set()
    for f in faces:
        for e in f.edges:
            if e in crease_edges:
                continue
            lf = [g for g in e.link_faces if g in fset]
            if len(lf) != 2:
                continue
            na, nb = lf[0].normal, lf[1].normal
            if na.length_squared <= 0.0 or nb.length_squared <= 0.0:
                continue
            ang = na.angle(nb, 0.0)
            if ang > CREASE_ANGLE:
                if ang > MAX_CREASE:
                    raise RegionError("region folds")
                crease_edges.add(e)
                creases.append((e, lf[0], lf[1], ang))
    face_patch = {}
    patches = []
    for f in faces:
        if f in face_patch:
            continue
        pid = len(patches)
        comp, stack = [], [f]
        face_patch[f] = pid
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for e in cur.edges:
                if e in crease_edges:
                    continue
                for g in e.link_faces:
                    if g in fset and g not in face_patch:
                        face_patch[g] = pid
                        stack.append(g)
        patches.append(comp)
    creases = [c for c in creases if face_patch[c[1]] != face_patch[c[2]]]
    return patches, face_patch, creases


def _unfold_patches(faces, patches, face_patch, creases, loops3d, allow_cuts=False):
    """Lay the patches of a bent region flat about their straight crease lines.

    The patch graph (patches joined by their shared creases) must be a tree;
    every hinge -- all crease edges a patch pair shares -- must be straight
    and both its faces must wind consistently across it. The largest patch
    keeps the fitted plane and basis of a planar region; every other patch
    is rotated about its hinge into its parent's plane. Returns
    ``(frames, vert_2d, hinges, cuts)`` before the winding flip: ``frames`` is
    a list of ``_Patch`` parallel to ``patches``, ``vert_2d`` maps every region
    vert to 2D, ``hinges`` holds ``(BMVert p0, BMVert p1, parent, child)`` and
    ``cuts`` the crease edges cut open as ``(edge, face_a, face_b)``.

    ``allow_cuts`` lets a graph with cycles (a corner, a ring) through: it is
    cut down to a spanning tree (``_spanning_pairs``) and the creases of the
    cut pairs are returned in ``cuts``; without it ``cuts`` is always empty.
    Raises ``_UnfoldError`` when the bend cannot be laid flat that way and
    RegionError when a patch folds over its own plane.
    """
    pairs = {}
    for e, fa, fb, _ang in creases:
        pa, pb = face_patch[fa], face_patch[fb]
        pairs.setdefault((min(pa, pb), max(pa, pb)), []).append((e, fa, fb))
    if not allow_cuts and len(pairs) != len(patches) - 1:
        raise _UnfoldError("cyclic patch graph")

    lines = {}
    bent_lines = set()   # pairs whose crease is not one straight line
    for key, items in pairs.items():
        verts = []
        for e, fa, fb in items:
            la = next(lp for lp in fa.loops if lp.edge is e)
            lb = next(lp for lp in fb.loops if lp.edge is e)
            if la.vert is lb.vert:
                raise _UnfoldError("inconsistent winding across a crease")
            for vt in e.verts:
                if vt not in verts:
                    verts.append(vt)
        p0, p1, best = None, None, -1.0
        for i, a in enumerate(verts):
            for b in verts[i + 1:]:
                d2 = (b.co - a.co).length_squared
                if d2 > best:
                    p0, p1, best = a, b, d2
        length = math.sqrt(best) if best > 0.0 else 0.0
        if length <= 1e-9:
            raise _UnfoldError("zero-length hinge")
        d = (p1.co - p0.co) / length
        for vt in verts:
            r = vt.co - p0.co
            if (r - d * r.dot(d)).length > 1e-4 * length:
                if not allow_cuts:
                    raise _UnfoldError("hinge not straight")
                bent_lines.add(key)
                break
        lines[key] = (p0, p1, d)

    cuts = []
    if allow_cuts:
        kept = _spanning_pairs(pairs, lines, bent_lines, len(patches), loops3d)
        cuts = [item for key in sorted(pairs) if key not in kept for item in pairs[key]]
        pairs = {key: pairs[key] for key in kept}

    adj = {}
    for a, b in pairs:
        adj.setdefault(a, []).append(b)
        adj.setdefault(b, []).append(a)
    area = [sum(f.calc_area() for f in pf) for pf in patches]
    root = max(range(len(patches)), key=lambda i: area[i])

    origin, normal = _fit_plane(patches[root])
    _check_planar_enough(patches[root], normal)
    u, v, n = _make_basis(normal, loops3d)
    frames = [None] * len(patches)
    frames[root] = _Patch(patches[root], origin, u, v, (0.0, 0.0),
                          (1.0, 0.0), (0.0, 1.0), n)
    order = [root]
    hinges = []
    k = 0
    while k < len(order):
        parent = order[k]
        k += 1
        for child in adj.get(parent, ()):
            if frames[child] is not None:
                continue
            p0, p1, d = lines[(min(parent, child), max(parent, child))]
            pf = frames[parent]
            P0 = pf.project(p0.co)
            P1 = pf.project(p1.co)
            dx, dy = P1[0] - P0[0], P1[1] - P0[1]
            dl = math.hypot(dx, dy)
            if dl <= 1e-12:
                raise _UnfoldError("hinge degenerates in the parent plane")
            D = (dx / dl, dy / dl)
            _c, nc = _fit_plane(patches[child])
            _check_planar_enough(patches[child], nc)
            nco = nc - d * nc.dot(d)
            if nco.length <= 1e-9:
                raise _UnfoldError("patch normal along its hinge")
            nco.normalize()
            s_c = nco.cross(d)
            frames[child] = _Patch(patches[child], p0.co.copy(), d.copy(), s_c,
                                   P0, D, (-D[1], D[0]), nco)
            order.append(child)
            hinges.append((p0, p1, parent, child))
    if len(order) != len(patches):
        raise _UnfoldError("disconnected patch graph")

    vert_2d = {}
    for pid in order:
        fr = frames[pid]
        for f in patches[pid]:
            for vt in f.verts:
                if vt not in vert_2d:
                    vert_2d[vt] = fr.project(vt.co)
    return frames, vert_2d, hinges, cuts


def _spanning_pairs(pairs, lines, bent_lines, n_patches, loops3d):
    """The patch pairs kept as hinges when a cyclic patch graph is cut open.

    Kruskal over the pairs: a pair whose crease is not straight cannot be a
    hinge and is always cut; of the rest, the creases that stay clear of the
    region's 3D boundary are kept first, then the longer ones. A crease cut
    where it ends on the boundary leaves a seam that mirrors the two sides
    there (5 faces of a box keep the lid edges and cut the 4 vertical ones).
    Raises ``_UnfoldError`` when the kept pairs do not join every patch.
    """
    boundary = {vt for loop in loops3d for vt in loop}

    def rank(key):
        touches = any(vt in boundary for e, _fa, _fb in pairs[key] for vt in e.verts)
        p0, p1, _d = lines[key]
        return (touches, -(p1.co - p0.co).length, key)

    parent = list(range(n_patches))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    kept = set()
    for key in sorted((k for k in pairs if k not in bent_lines), key=rank):
        ra, rb = find(key[0]), find(key[1])
        if ra != rb:
            parent[ra] = rb
            kept.add(key)
    if len(kept) != n_patches - 1:
        raise _UnfoldError("disconnected patch graph")
    return kept


def _outline_loops(faces, face_patch, corner_2d, cut_edges):
    """Boundary loops of a region cut open along ``cut_edges``, in 2D.

    The outline is made of the region's boundary edges and both sides of
    every cut edge, each taken in its own face's patch image and chained by
    the 2D position of the images (a vert on a seam has one per side). The
    face loops keep the region on the left, as in ``_boundary_loops``.

    Returns ``(loops, pts, borders, owners, cuts)`` parallel per vertex: the
    BMVerts (a seam vert repeats, once per image), their 2D images, the open
    mesh border flag and the owner face of the outgoing edge, and the cut id
    of the outgoing edge (None for a boundary edge). Raises RegionError when
    two images start an outline edge at the same point (the unfold laps over
    itself) or the outline does not close.
    """
    fset = set(faces)
    nxt = {}

    def key(p):
        return (round(p[0], WELD_DIGITS), round(p[1], WELD_DIGITS))

    for f in faces:
        pid = face_patch[f]
        for lp in f.loops:
            e = lp.edge
            cut = cut_edges.get(e)
            if cut is None and sum(1 for lf in e.link_faces if lf in fset) != 1:
                continue
            a, b = lp.vert, lp.link_loop_next.vert
            pa, pb = corner_2d[(pid, a)], corner_2d[(pid, b)]
            ka = key(pa)
            if ka in nxt:
                raise RegionError("unfolds over itself")
            nxt[ka] = (key(pb), a, pa, cut is None and len(e.link_faces) == 1, f, cut)

    loops, pts, borders, owners, cuts = [], [], [], [], []
    while nxt:
        start = next(iter(nxt))
        lv, lp2, lb, lo, lc = [], [], [], [], []
        cur = start
        while True:
            if cur not in nxt:
                raise RegionError("open/non-manifold boundary")
            kb, vt, p, border, owner, cut = nxt.pop(cur)
            lv.append(vt)
            lp2.append(p)
            lb.append(border)
            lo.append(owner)
            lc.append(cut)
            cur = kb
            if cur == start:
                break
        if len(lv) < 3:
            raise RegionError("boundary loop shorter than 3 verts")
        loops.append(lv)
        pts.append(lp2)
        borders.append(lb)
        owners.append(lo)
        cuts.append(lc)
    if not loops:
        raise RegionError("no boundary edges")
    return loops, pts, borders, owners, cuts


def _build_bvh2d(region):
    """The unfolded region faces at z = 0, for 2D -> patch lookups.

    A cut-open region gives a seam vert one image per side, so its faces are
    indexed by (patch, vert) there."""
    verts, polys, owners = [], [], []
    index = {}
    cut = bool(region.seams)
    for f in region.faces:
        poly = []
        pid = region.face_patch[f] if cut else None
        for vt in f.verts:
            k = (pid, vt) if cut else vt
            i = index.get(k)
            if i is None:
                i = len(verts)
                index[k] = i
                p = region.corner_2d[k] if cut else region.vert_2d[vt]
                verts.append(Vector((p[0], p[1], 0.0)))
            poly.append(i)
        if len(poly) >= 3:
            polys.append(tuple(poly))
            owners.append(f)
    region.bvh2d = BVHTree.FromPolygons(verts, polys, all_triangles=False, epsilon=0.0)
    region.bvh2d_faces = owners


def _build_region(faces):
    region = Region(faces)
    loops3d, borders, owners = _boundary_loops(faces)
    patches, face_patch, creases = _find_patches(faces)
    unfold = None
    if len(patches) > 1:
        try:
            unfold = _unfold_patches(faces, patches, face_patch, creases, loops3d)
        except _UnfoldError:
            if max(c[3] for c in creases) < HARD_CREASE:
                unfold = None   # gentle enough for the one fitted plane, as before
            else:
                # A corner or a ring: cut the patch graph open along some
                # creases and unfold the rest (``_build_cut_region``).
                try:
                    unfold = _unfold_patches(faces, patches, face_patch, creases,
                                             loops3d, allow_cuts=True)
                except _UnfoldError:
                    raise RegionError("bends around a corner; inset the sides separately")

    # Per boundary loop, per vertex: (BMVert, 2D, weight, owner face, cut id).
    src_loops = None
    if unfold is not None and unfold[3]:
        src_loops = _build_cut_region(region, faces, loops3d, patches, face_patch,
                                      creases, unfold)
    elif unfold is None:
        origin, normal = _fit_plane(faces)
        # Checked against the *fitted* normal, before the winding flip below:
        # that is the axis the loops are projected along, and it is the one the
        # face normals are aligned with by construction for a sane region.
        _check_planar_enough(faces, normal)
        u, v, n = _make_basis(normal, loops3d)

        def project(vt):
            d = vt.co - origin
            return (d.dot(u), d.dot(v))

        # Winding check: the outer loop (largest |signed area|) must be CCW when
        # viewed down +n. Flipping v flips every signed area and the handedness,
        # so the basis normal flips with it and holes stay CW.
        areas = [_signed_area([project(vt) for vt in loop])
                 for loop in loops3d]
        outer = max(range(len(areas)), key=lambda i: abs(areas[i]))
        if areas[outer] < 0.0:
            v = -v
            n = -n

        region.plane_origin = origin
        region.basis = (u, v, n)
        for f in faces:
            for vt in f.verts:
                if vt not in region.vert_2d:
                    region.vert_2d[vt] = project(vt)
    else:
        frames, vert_2d, hinge_verts, _cuts = unfold
        # Same winding rule as the planar path, over the unfolded outline:
        # mirroring the 2D plane flips every patch frame (and its normal).
        areas = [_signed_area([vert_2d[vt] for vt in loop]) for loop in loops3d]
        outer = max(range(len(areas)), key=lambda i: abs(areas[i]))
        if areas[outer] < 0.0:
            for fr in frames:
                fr.mirror()
            vert_2d = {vt: (p[0], -p[1]) for vt, p in vert_2d.items()}
        root = frames[hinge_verts[0][2]] if hinge_verts else frames[0]
        u, v, n = root.e1, root.e2, root.normal
        if root.Y2[1] < 0.0:
            v = -v
        region.plane_origin = root.o3
        region.basis = (u, v, n)
        region.patches = frames
        region.face_patch = face_patch
        region.vert_2d = vert_2d
        for p0, p1, pa, pb in hinge_verts:
            h = len(region.hinges)
            region.hinges.append((vert_2d[p0], vert_2d[p1], pa, pb))
            for e, fa, fb, _ang in creases:
                if {face_patch[fa], face_patch[fb]} == {pa, pb}:
                    region.hinge_of_edge[frozenset(e.verts)] = h
        region.corner_2d = {(face_patch[f], vt): vert_2d[vt] for f in faces for vt in f.verts}

    if src_loops is None:
        src_loops = [
            [(vt, region.vert_2d[vt], 1.0 if not is_border else None, src, None)   # None: resolved by caller flag
             for vt, is_border, src in zip(loop, flags, srcs)]
            for loop, flags, srcs in zip(loops3d, borders, owners)]

    # Pre-filter the 3D loops exactly the way core.sanitize_loops filters the
    # 2D ones, so core edge id j maps 1:1 onto (loop3d[j], loop3d[j+1]).
    edge_cut = []   # core edge id -> cut id of a seam edge, else None
    for items in src_loops:
        pts2d, verts, ws, fs, cs = [], [], [], [], []
        for vt, p, w, src, cut in items:
            if pts2d and _dist2d(p, pts2d[-1]) < MIN_EDGE_2D:
                # This vert is merged into the previous kept one; the edge
                # that physically survives is *this* vert's outgoing edge,
                # so carry its weight (and its owner face) forward -- mirrors
                # sanitize_loops.
                if ws:
                    ws[-1] = w
                    fs[-1] = src
                    cs[-1] = cut
                continue
            pts2d.append(p)
            verts.append(vt)
            ws.append(w)
            fs.append(src)
            cs.append(cut)
        if len(pts2d) > 1 and _dist2d(pts2d[0], pts2d[-1]) < MIN_EDGE_2D:
            pts2d.pop()
            verts.pop()
            ws.pop()
            fs.pop()
            cs.pop()
        if len(pts2d) < 3:
            raise RegionError("degenerate boundary loop")
        region.loops2d.append(pts2d)
        region.loops3d.append(verts)
        region.weights.append(ws)
        for i, vt in enumerate(verts):
            k = (i + 1) % len(verts)
            region.edge_orig_verts.append((vt, verts[k]))
            region.edge_orig_faces.append(fs[i])
            region.edge_2d.append((pts2d[i], pts2d[k]))
            edge_cut.append(cs[i])

    _check_loops_simple(region.loops2d)
    region.bvh = _build_bvh(faces)
    if any(c is not None for c in edge_cut):
        _finish_cut_region(region, loops3d, unfold[3], edge_cut)
    if region.hinges:
        lo = [min(p[i] for loop in region.loops2d for p in loop) for i in (0, 1)]
        hi = [max(p[i] for loop in region.loops2d for p in loop) for i in (0, 1)]
        region.hinge_tol = max(MIN_EDGE_2D, 1e-5 * _dist2d(lo, hi))
        _build_bvh2d(region)
    return region


def _build_cut_region(region, faces, loops3d, patches, face_patch, creases, unfold):
    """Frames, images and outline of a region unfolded with cut creases.

    Every vert gets one image per patch it belongs to (``corner_2d``); images
    of one vert within a hair of each other are made bit-identical, so the
    outline chains and the welds key on them exactly. The outline
    (``_outline_loops``) runs along the boundary and both sides of every cut
    edge; its largest loop decides the winding flip as in the tree path.
    Fills the region's frames, images and hinges and returns the outline as
    ``_build_region``'s per-vertex source loops, a seam edge frozen at the
    literal weight 0.0 (``resolve_weights`` only resolves the None ones).
    """
    frames, _vert_2d, hinge_verts, cuts = unfold
    root_id = hinge_verts[0][2] if hinge_verts else 0
    order = [root_id] + [h[3] for h in hinge_verts]
    raw = []
    for pid in order:
        fr = frames[pid]
        for f in patches[pid]:
            for vt in f.verts:
                raw.append((pid, vt, fr.project(vt.co)))
    lo = [min(p[i] for _pid, _vt, p in raw) for i in (0, 1)]
    hi = [max(p[i] for _pid, _vt, p in raw) for i in (0, 1)]
    tol = max(1e-12, 1e-7 * _dist2d(lo, hi))
    reps, corner_2d = {}, {}
    for pid, vt, p in raw:
        if (pid, vt) in corner_2d:
            continue
        same = reps.setdefault(vt, [])
        for q in same:
            if _dist2d(p, q) <= tol:
                p = q
                break
        else:
            same.append(p)
        corner_2d[(pid, vt)] = p

    cut_edges = {e: k for k, (e, _fa, _fb) in enumerate(cuts)}
    loops, pts, borders, owners, cut_ids = _outline_loops(faces, face_patch, corner_2d, cut_edges)
    areas = [_signed_area(p) for p in pts]
    outer = max(range(len(areas)), key=lambda i: abs(areas[i]))
    if areas[outer] < 0.0:
        for fr in frames:
            fr.mirror()
        corner_2d = {k: (p[0], -p[1]) for k, p in corner_2d.items()}
        pts = [[(p[0], -p[1]) for p in loop] for loop in pts]
    vert_2d = {}
    for pid in order:
        for f in patches[pid]:
            for vt in f.verts:
                vert_2d.setdefault(vt, corner_2d[(pid, vt)])

    root = frames[root_id]
    u, v, n = root.e1, root.e2, root.normal
    if root.Y2[1] < 0.0:
        v = -v
    region.plane_origin = root.o3
    region.basis = (u, v, n)
    region.patches = frames
    region.face_patch = face_patch
    region.vert_2d = vert_2d
    region.corner_2d = corner_2d
    cut_set = set(cut_edges)
    for p0, p1, pa, pb in hinge_verts:
        h = len(region.hinges)
        region.hinges.append((corner_2d[(pa, p0)], corner_2d[(pa, p1)], pa, pb))
        for e, fa, fb, _ang in creases:
            if e not in cut_set and {face_patch[fa], face_patch[fb]} == {pa, pb}:
                region.hinge_of_edge[frozenset(e.verts)] = h
    return [
        [(vt, p, 0.0 if cut is not None else (None if border else 1.0), src, cut)
         for vt, p, border, src, cut in zip(lv, lp, lb, lo, lc)]
        for lv, lp, lb, lo, lc in zip(loops, pts, borders, owners, cut_ids)]


def _finish_cut_region(region, loops3d, cuts, edge_cut):
    """The seam bookkeeping of a cut-open region, once its core edges exist.

    ``loops3d`` are the true 3D boundary loops, ``cuts`` the cut edges as
    ``(edge, face_a, face_b)`` and ``edge_cut`` the cut id per core edge.
    """
    face_patch = region.face_patch
    for j, cut in enumerate(edge_cut):
        if cut is None:
            continue
        e, fa, fb = cuts[cut]
        own_f = region.edge_orig_faces[j]
        own = face_patch[own_f]
        mate = face_patch[fb if own_f is fa else fa]
        p0, p1 = region.edge_2d[j]
        if region.edge_orig_verts[j][0] is not e.verts[0]:
            p0, p1 = p1, p0
        region.seams.append((p0, p1, own, mate, cut))
        region.seam_edges.add(j)
        region.seam_ends[cut] = (e.verts[0], e.verts[1])

    boundary = {vt for loop in loops3d for vt in loop}
    fset = set(region.faces)
    seen = set()
    for loop in region.loops3d:
        for vt in loop:
            if vt in boundary or vt in seen:
                continue
            seen.add(vt)
            pats = []
            for f in vt.link_faces:
                if f in fset and face_patch[f] not in pats:
                    pats.append(face_patch[f])
            region.pinned.append((vt, pats))

    # The true 3D loops: chain the non-seam edges end to start (a manifold
    # boundary vert starts exactly one boundary edge).
    by_start = {}
    for j, (a, _b) in enumerate(region.edge_orig_verts):
        if j not in region.seam_edges:
            by_start.setdefault(a, j)
    done = set()
    for j in range(len(region.edge_orig_verts)):
        if j in region.seam_edges or j in done:
            continue
        group, k = [], j
        while k is not None and k not in done:
            done.add(k)
            group.append(k)
            k = by_start.get(region.edge_orig_verts[k][1])
        region.stripe_groups.append(group)

    # Lead side per cut: where a seam meets the boundary, the side with the
    # smaller angle between the seam and the boundary edge; its front reaches
    # the crease farthest along (t / sin(angle)), the true intersection.
    angle = {}
    base = 0
    for loop2d in region.loops2d:
        n = len(loop2d)
        for i in range(n):
            j_out, j_in = base + i, base + (i - 1) % n
            vt = region.edge_orig_verts[j_out][0]
            s_out, s_in = j_out in region.seam_edges, j_in in region.seam_edges
            if vt not in boundary or s_out == s_in:
                continue
            js = j_out if s_out else j_in
            p_prev, p, p_next = loop2d[i - 1], loop2d[i], loop2d[(i + 1) % n]
            dix, diy = p[0] - p_prev[0], p[1] - p_prev[1]
            dox, doy = p_next[0] - p[0], p_next[1] - p[1]
            turn = math.atan2(dix * doy - diy * dox, dix * dox + diy * doy)
            side = face_patch[region.edge_orig_faces[js]]
            per = angle.setdefault(edge_cut[js], {})
            per[side] = min(per.get(side, math.pi), math.pi - turn)
        base += n
    for cut in range(len(cuts)):
        per = angle.get(cut)
        if per:
            region.seam_lead[cut] = min(sorted(per), key=lambda s: per[s])
        else:
            sides = [sm[2] for sm in region.seams if sm[4] == cut]
            if sides:
                region.seam_lead[cut] = min(sides)


def _signed_area(pts):
    s = 0.0
    for i, p in enumerate(pts):
        q = pts[(i + 1) % len(pts)]
        s += p[0] * q[1] - q[0] * p[1]
    return 0.5 * s


def _dist2d(a, b):
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _build_bvh(faces):
    """Snapshot the region surface so it survives deleting the faces."""
    index = {}
    verts, polys = [], []
    for f in faces:
        poly = []
        for vt in f.verts:
            i = index.get(vt)
            if i is None:
                i = len(verts)
                index[vt] = i
                verts.append(vt.co.copy())
            poly.append(i)
        if len(poly) >= 3:
            polys.append(tuple(poly))
    if not polys:
        raise RegionError("degenerate region (no faces)")
    return BVHTree.FromPolygons(verts, polys, all_triangles=False, epsilon=0.0)


def resolve_weights(region, use_boundary):
    """Turn the ``None`` placeholders into concrete edge weights.

    ``None`` marks an open mesh border edge: frozen (0.0) when
    ``use_boundary`` is False, normal (1.0) otherwise.
    """
    border_w = 1.0 if use_boundary else 0.0
    return [[border_w if w is None else w for w in ws] for ws in region.weights]


# --------------------------------------------------------------------------
# 2D <-> 3D
# --------------------------------------------------------------------------


def region_to_2d(region):
    return region.loops2d


def project_to_2d(region, vert):
    """Region BMVert -> its (u, v) position in the region's (unfolded) 2D plane."""
    return region.vert_2d[vert]


def _bvh2d_face(region, p2d):
    """The region face whose unfolded image is nearest to ``p2d``."""
    hit = region.bvh2d.find_nearest(Vector((p2d[0], p2d[1], 0.0)))
    if hit is None or hit[2] is None:
        return region.bvh2d_faces[0]
    return region.bvh2d_faces[hit[2]]


def _on_hinge(p, hinge, tol):
    """Is 2D point ``p`` on the hinge segment (A, B) within ``tol``?"""
    A, B = hinge[0], hinge[1]
    dx, dy = B[0] - A[0], B[1] - A[1]
    L = math.hypot(dx, dy)
    if L <= EPS:
        return False
    rx, ry = p[0] - A[0], p[1] - A[1]
    if abs(rx * dy - ry * dx) / L > tol:
        return False
    w = (rx * dx + ry * dy) / L
    return -tol <= w <= L + tol


def _patch_index_at(region, p2d, hinges=None):
    """Patch whose frame lifts ``p2d``: a point on a hinge always takes the
    hinge's parent patch, so it lifts identically from both of its sides."""
    for h in (region.hinges if hinges is None else hinges):
        if _on_hinge(p2d, h, region.hinge_tol):
            return h[2]
    return region.face_patch[_bvh2d_face(region, p2d)]


def lift_to_3d(region, p2d, hinges=None):
    if not region.hinges:
        u, v, _ = region.basis
        return region.plane_origin + u * p2d[0] + v * p2d[1]
    return region.patches[_patch_index_at(region, p2d, hinges)].lift(p2d)


def _depth_vec(region, p2d, depth, hinges=None, seams=None):
    """Offset of a new inner point at ``p2d`` for ``depth``.

    The region normal on a planar or smooth region; on a bent one the
    normal of the patch the point falls in, and on hinges and seams the
    miter that keeps the point ``depth`` away from every patch plane it
    touches (``_miter``).
    """
    if not region.hinges:
        return region.basis[2] * depth
    tol = region.hinge_tol
    pats = []
    for h in (region.hinges if hinges is None else hinges):
        if _on_hinge(p2d, h, tol):
            for pid in (h[2], h[3]):
                if pid not in pats:
                    pats.append(pid)
    for sm in (region.seams if seams is None else seams):
        if _on_hinge(p2d, sm, tol):
            for pid in (sm[2], sm[3]):
                if pid not in pats:
                    pats.append(pid)
    if not pats:
        pats = [region.face_patch[_bvh2d_face(region, p2d)]]
    return _miter([region.patches[pid].normal for pid in pats], depth)


def _miter(normals, depth):
    """The offset ``x`` with ``n . x == depth`` for every patch normal ``n``.

    One normal: along it. Two: the miter in their common plane. Three or
    more: the least-squares solve of ``N x = depth`` (exact for three
    independent normals, a cube corner), the mean normal when it is singular.
    """
    if len(normals) == 1:
        return normals[0] * depth
    if len(normals) == 2:
        na, nb = normals
        return (na + nb) * (depth / (1.0 + na.dot(nb)))
    m = Matrix(((0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0)))
    b = Vector((0.0, 0.0, 0.0))
    for nrm in normals:
        for r in range(3):
            for c in range(3):
                m[r][c] += nrm[r] * nrm[c]
        b += nrm
    if abs(m.determinant()) > 1e-9:
        return (m.inverted() @ b) * depth
    mean = b / len(normals)
    if mean.length <= EPS:
        return normals[0] * depth
    return mean.normalized() * depth


def _seam_param(seam, p2d):
    """Distance of ``p2d`` along seam image ``seam`` from its P0."""
    P0, P1 = seam[0], seam[1]
    dx, dy = P1[0] - P0[0], P1[1] - P0[1]
    L = math.hypot(dx, dy)
    if L <= EPS:
        return 0.0
    return ((p2d[0] - P0[0]) * dx + (p2d[1] - P0[1]) * dy) / L


def _seam_hit(region, seams, p2d):
    """``(cut id, own patch, distance from P0)`` of the first seam image under
    ``p2d``, or None. The distance names the same 3D point on every image of
    one cut edge."""
    for sm in seams:
        if _on_hinge(p2d, sm, region.hinge_tol):
            return sm[4], sm[2], _seam_param(sm, p2d)
    return None


class _SeamWelder:
    """One vert per point of a cut crease, shared by both of its sides.

    A point on a seam has one 2D image per side of the cut, and the two sides
    only meet again through the verts they share along the crease. Before
    any face is built, the points the faces will ask for (``points``) are
    sorted into stations along each crease: a side's points pair up by rank
    with the other side's when both have as many (the symmetric case, where
    they coincide, and the asymmetric one, where the lead side's position --
    the true front/crease intersection, ``Region.seam_lead`` -- wins), else
    every point is a station of its own. ``vert`` hands out a station's vert,
    made on first use; ``fill`` puts the stations a face edge along the
    crease passes over into that face, so both sides hold every crease vert
    and the seam closes without a gap.
    """

    def __init__(self, region, seams, points, seeded, key_of, new_vert):
        self.seams = seams
        self.region = region
        self.tol = region.hinge_tol
        self.new_vert = new_vert
        self.stations = {}   # cut id -> [[distance, 2D, BMVert or None]]
        self.alias = {}      # (cut id, side) -> [(that side's distance, station index)]
        self.crease_s = {}   # BMVert -> {cut id: distance along the crease}
        for orig, sm in zip(region.seams, seams):
            cut = sm[4]
            for vt, P in zip(region.seam_ends[cut], (orig[0], orig[1])):
                self.crease_s.setdefault(vt, {}).setdefault(cut, _seam_param(sm, P))
        per = {}
        for p in points:
            if key_of(p) in seeded:
                continue
            hit = _seam_hit(region, seams, p)
            if hit is None:
                continue
            cut, side, s = hit
            got = per.setdefault(cut, {}).setdefault(side, [])
            if all(abs(s - q) > self.tol for q, _p in got):
                got.append((s, p))
        for cut, sides in per.items():
            names = sorted({sm[2] for sm in seams if sm[4] == cut})
            lead = region.seam_lead.get(cut, names[0])
            lists = {sd: sorted(sides.get(sd, ()), key=lambda r: r[0]) for sd in names}
            st = self.stations.setdefault(cut, [])
            other = [sd for sd in names if sd != lead]
            if len(names) == 2 and len(lists[lead]) == len(lists[other[0]]):
                for (s, p), (s2, _p2) in zip(lists[lead], lists[other[0]]):
                    self.alias.setdefault((cut, lead), []).append((s, len(st)))
                    self.alias.setdefault((cut, other[0]), []).append((s2, len(st)))
                    st.append([s, p, None])
                continue
            for sd in [lead] + other:
                for s, p in lists[sd]:
                    k = next((i for i, rec in enumerate(st) if abs(rec[0] - s) <= self.tol), None)
                    if k is None:
                        k = len(st)
                        st.append([s, p, None])
                    self.alias.setdefault((cut, sd), []).append((s, k))

    def _station_vert(self, cut, k):
        rec = self.stations[cut][k]
        if rec[2] is None or not rec[2].is_valid:
            rec[2] = self.new_vert(rec[1])
            self.crease_s.setdefault(rec[2], {})[cut] = rec[0]
        return rec[2]

    def vert(self, p2d):
        """The station vert at ``p2d``, or None when it is on no seam."""
        hit = _seam_hit(self.region, self.seams, p2d)
        if hit is None:
            return None
        cut, side, s = hit
        for s2, k in self.alias.get((cut, side), ()):
            if abs(s2 - s) <= self.tol:
                return self._station_vert(cut, k)
        st = self.stations.setdefault(cut, [])   # a point nobody planned for
        self.alias.setdefault((cut, side), []).append((s, len(st)))
        st.append([s, p2d, None])
        return self._station_vert(cut, len(st) - 1)

    def fill(self, poly):
        """``poly`` with the stations between two of its crease verts put in."""
        if not self.stations:
            return poly
        out, n, tol = [], len(poly), self.tol
        for i in range(n):
            a, b = poly[i], poly[(i + 1) % n]
            out.append(a)
            sa, sb = self.crease_s.get(a), self.crease_s.get(b)
            if not sa or not sb:
                continue
            for cut, s_a in sa.items():
                s_b = sb.get(cut)
                if s_b is None:
                    continue
                lo, hi = min(s_a, s_b) + tol, max(s_a, s_b) - tol
                st = self.stations.get(cut, ())
                mids = sorted((k for k, rec in enumerate(st) if lo < rec[0] < hi),
                              key=lambda k: st[k][0], reverse=s_a > s_b)
                out.extend(self._station_vert(cut, k) for k in mids)
        return out


def _on_seam_segment(region, p, q, seams=None):
    """Do ``p`` and ``q`` both lie on one seam image (a stretch of the crease)?"""
    for sm in (region.seams if seams is None else seams):
        if _on_hinge(p, sm, region.hinge_tol) and _on_hinge(q, sm, region.hinge_tol):
            return True
    return False


def _lift_outset(region, p2d, hinges, seams):
    """``lift_to_3d`` for an outset point: one on an extended seam lifts through
    its own side's frame, along the crease line run on past its end."""
    for P0, P1, own, _mate, _cut in seams:
        if _on_hinge(p2d, (P0, P1), region.hinge_tol):
            return region.patches[own].lift(p2d)
    return lift_to_3d(region, p2d, hinges)


def _hinge_cross(hinge, p, q, tol):
    """Where open segment p-q properly crosses the hinge segment, or None.

    The endpoints are rounded to the weld grid and ordered canonically first,
    so the two polygons sharing an edge get bit-identical crossings (and
    therefore the same weld key). An endpoint within ``tol`` of the hinge
    line is no crossing: the polygon already has its vertex there.
    """
    p = (round(p[0], WELD_DIGITS), round(p[1], WELD_DIGITS))
    q = (round(q[0], WELD_DIGITS), round(q[1], WELD_DIGITS))
    if q < p:
        p, q = q, p
    A, B = hinge[0], hinge[1]
    dx, dy = B[0] - A[0], B[1] - A[1]
    L = math.hypot(dx, dy)
    if L <= EPS:
        return None
    sp = ((p[0] - A[0]) * dy - (p[1] - A[1]) * dx) / L
    sq = ((q[0] - A[0]) * dy - (q[1] - A[1]) * dx) / L
    if abs(sp) <= tol or abs(sq) <= tol or (sp > 0.0) == (sq > 0.0):
        return None
    s = sp / (sp - sq)
    x = (p[0] + (q[0] - p[0]) * s, p[1] + (q[1] - p[1]) * s)
    w = ((x[0] - A[0]) * dx + (x[1] - A[1]) * dy) / L
    if w < -tol or w > L + tol:
        return None
    return x


def _insert_hinge_points(region, pts, closed=True, hinges=None):
    """Add a point wherever a segment of polyline ``pts`` crosses a hinge.

    Returns ``(out, origin)``: the new point list and, per point, its index
    in ``pts`` or None for an inserted crossing.
    """
    hs = region.hinges if hinges is None else hinges
    n = len(pts)
    m = n if closed else n - 1
    out, origin = [], []
    for i in range(n):
        out.append(pts[i])
        origin.append(i)
        if i >= m or not hs:
            continue
        p, q = pts[i], pts[(i + 1) % n]
        dx, dy = q[0] - p[0], q[1] - p[1]
        hits = []
        for h in hs:
            x = _hinge_cross(h, p, q, region.hinge_tol)
            if x is not None:
                hits.append(((x[0] - p[0]) * dx + (x[1] - p[1]) * dy, x))
        hits.sort()
        for _s, x in hits:
            out.append(x)
            origin.append(None)
    return out, origin


def _strictly_inside(pts, p, tol):
    """Inside the polygon and farther than ``tol`` from its outline."""
    if not _point_in_poly(pts, p):
        return False
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        u = 0.0 if L2 <= EPS * EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        if _dist2d(p, (a[0] + dx * u, a[1] + dy * u)) <= tol:
            return False
    return True


def _split_at_hinges(region, pts, hinges=None):
    """Cut polygon ``pts`` (crossings already inserted) along the hinges.

    A chord runs between two on-hinge vertices that follow each other along
    the hinge, are not neighbours on the outline and whose midpoint lies
    inside the polygon (or that nearly coincide, a pinch). Vertices on the
    cut go to both pieces. Returns the
    pieces as index lists into ``pts``, the whole polygon when nothing cuts.
    """
    hs = region.hinges if hinges is None else hinges
    tol = region.hinge_tol
    done, todo = [], [list(range(len(pts)))]
    guard = 4 * len(pts) + 8
    while todo:
        idx = todo.pop()
        cut = None
        if guard > 0 and len(idx) > 3:
            poly = [pts[k] for k in idx]
            m = len(idx)
            for h in hs:
                A, B = h[0], h[1]
                dx, dy = B[0] - A[0], B[1] - A[1]
                on = sorted(((poly[i][0] - A[0]) * dx + (poly[i][1] - A[1]) * dy, i)
                            for i in range(m) if _on_hinge(poly[i], h, tol))
                for (_s0, i), (_s1, j) in zip(on, on[1:]):
                    i, j = min(i, j), max(i, j)
                    if j - i in (1, m - 1):
                        continue
                    # Two outline verts that (nearly) meet on the hinge pinch
                    # the polygon there -- a sliver cap just short of
                    # collapse: cut it, there is no inside to test.
                    mid = (0.5 * (poly[i][0] + poly[j][0]), 0.5 * (poly[i][1] + poly[j][1]))
                    if _dist2d(poly[i], poly[j]) <= tol or _strictly_inside(poly, mid, tol):
                        cut = (i, j)
                        break
                if cut is not None:
                    break
        if cut is None:
            done.append(idx)
            continue
        guard -= 1
        i, j = cut
        todo.append(idx[i:j + 1])
        todo.append(idx[j:] + idx[:i + 1])
    done.reverse()
    return done


def surface_snap(region, co3d):
    """Pull a lifted point back onto the original region surface."""
    if region.bvh is None:
        return co3d
    hit = region.bvh.find_nearest(co3d)
    if hit is None or hit[0] is None:
        return co3d
    return hit[0].copy()


# --------------------------------------------------------------------------
# Geometry construction
# --------------------------------------------------------------------------


def _is_sliver(verts):
    """True for a polygon with no meaningful area (collinear points).

    A frozen boundary edge (weight 0, ``use_boundary=False``) does not move,
    yet the interior wavefront can still drop a skeleton node onto its line.
    The resulting "wall" is then three collinear points. The test is scale
    free: area normalised by squared perimeter, which is ~0.048 for an
    equilateral triangle and 0 for a degenerate one.
    """
    n = Vector((0.0, 0.0, 0.0))
    perim = 0.0
    o = verts[0].co
    for i, vt in enumerate(verts):
        nxt = verts[(i + 1) % len(verts)]
        n += (vt.co - o).cross(nxt.co - o)
        perim += (nxt.co - vt.co).length
    if perim <= EPS:
        return True
    return 0.5 * n.length <= 1e-7 * perim * perim


def clamp_cap(tl):
    """Largest thickness a no-collapse inset may use on this timeline.

    Stop just shy of the first event: exactly at ``first_event_t`` the
    colliding front verts are already dead, so ``front_at()`` would come back
    empty and the region would collapse -- the opposite of what "no collapse"
    promises. Shared by ``effective_t``, the HUD readout and the preview so
    all three agree on where the clamp sits.
    """
    return tl.first_event_t * (1.0 - 1e-6)


def effective_t(tl, t, use_collapse):
    """Clamp the requested thickness to what this timeline can deliver.

    Shared by ``apply_inset`` and the modal preview so the wireframe the user
    drags always matches the geometry confirm produces.
    """
    if use_collapse:
        return min(t, tl.max_t)
    return min(t, clamp_cap(tl))


def _copy_face_attrs(face, src):
    """Give a freshly built face the material and loop data of ``src``.

    Native ``mesh.inset`` preserves both; without this every wall, cap and
    clipped face comes out on material slot 0 with zeroed UVs. ``src`` is the
    original region face the new one derives from (the face that owned the
    boundary edge for a wall, the clipped face's own original for a clip, a
    representative region face for a cap ngon).

    ``vert=False``: the vertex-level customdata layers belong to verts that
    may be shared with untouched geometry outside the region, so only the
    per-loop (UV, colour, ...) layers are interpolated.
    """
    if src is None or not src.is_valid:
        return
    face.material_index = src.material_index
    face.smooth = src.smooth
    try:
        face.copy_from_face_interp(src, False)
    except (RuntimeError, ValueError, TypeError):
        pass


def _apply_selection(inner, walls, select=(True, False)):
    """Leave the inner surface and the walls selected as ``select`` (inner, walls) says: by default the
    inner surface is and the walls are not.

    The default mirrors native ``mesh.inset``, which hands back the inner faces selected
    so the operation can be chained. The faces left out are cleared *first*: they share the
    front verts/edges with the others, so clearing them afterwards would
    strip the selection straight back off. An inner face never touches an
    original boundary vert (those are consumed by definition), so every wall
    keeps at least one unselected vert and no later select flush can resurrect
    it.
    """
    groups = sorted(zip(select, (inner, walls)), key=lambda pair: pair[0])   # the cleared ones first
    for chosen, faces in groups:
        for f in faces:
            if f.is_valid:
                f.select_set(bool(chosen))


def _point_in_poly(pts, p):
    """Even-odd ray cast; points exactly on an edge are unspecified."""
    inside = False
    n = len(pts)
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        if (a[1] > p[1]) != (b[1] > p[1]):
            x = a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1])
            if p[0] < x:
                inside = not inside
    return inside


def _nearest_on_loops(loops, p):
    """Closest point on a set of closed 2D polylines.

    Returns ``(loop_index, seg_index, u, point, distance)`` where ``u`` is
    the parameter along segment ``seg_index -> seg_index + 1``.
    """
    best = None
    for li, pts in enumerate(loops):
        n = len(pts)
        if n < 2:
            continue
        for i in range(n):
            a, b = pts[i], pts[(i + 1) % n]
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            if L2 < MIN_EDGE_2D * MIN_EDGE_2D:
                u = 0.0
            else:
                u = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2
                u = min(1.0, max(0.0, u))
            q = (a[0] + dx * u, a[1] + dy * u)
            d = _dist2d(p, q)
            if best is None or d < best[4]:
                best = (li, i, u, q, d)
    return best


class _Crossing:
    """One point where the front crosses an original interior edge."""

    __slots__ = ("p2d", "loop", "seg", "u", "splice")

    def __init__(self, p2d, loop, seg, u, splice):
        self.p2d = p2d
        self.loop = loop      # front loop index it was snapped onto
        self.seg = seg        # segment index within that loop
        self.u = u            # parameter along the segment
        self.splice = splice  # False when it landed on a front vert itself


def _front_span(front, ca, cb):
    """Front verts passed walking forward from crossing ``ca`` to ``cb``.

    Both the original faces and the front loops wind CCW around the region
    normal, and both keep the surviving material on the left, so a cut
    polygon traverses the front in the *same* direction as the front loop's
    own order. The front verts in between must be part of the cut polygon:
    the wall faces meet the front at them, and short-cutting them with a
    straight chord would tear the surface at every front corner.
    """
    if ca.loop != cb.loop:
        raise RuntimeError("chord spans two front loops")
    pts = front[ca.loop]
    n = len(pts)
    if ca.seg == cb.seg:
        if cb.u >= ca.u:
            return []
        raise RuntimeError("face encloses a whole front loop")
    out = []
    i = (ca.seg + 1) % n
    for _ in range(n):
        out.append(pts[i])
        if i == cb.seg:
            return out
        i = (i + 1) % n
    raise RuntimeError("front span walk failed")


class _ClipPlan:
    """Everything ``apply_inset`` needs to preserve the region's interior.

    Built before any bmesh mutation and fully validated, so a region that
    cannot be clipped consistently falls back to the plain ngon fill with
    the mesh still untouched.
    """

    __slots__ = ("kept", "clipped", "consumed", "survivors", "crossings",
                 "chains")

    def __init__(self):
        self.kept = []        # faces left exactly as they are
        # (face, entries) where an entry is ('v', BMVert) for a surviving
        # vert, ('x', weld key) for a front crossing, ('f', p2d) for a front
        # vert the cut polygon has to pass through.
        self.clipped = []
        self.consumed = []    # faces to delete (fully eaten + clipped ones)
        self.survivors = []   # interior verts that keep their position
        self.crossings = {}   # weld key -> _Crossing
        self.chains = {}      # edge id -> wall chain with crossings spliced in


def _clip_eligible(tl):
    """Interior clipping needs the plain unit-speed metric.

    ``boundary_distance`` measures the unweighted distance to the boundary,
    which only equals the wavefront arrival time when every edge moves at
    speed 1. With a frozen border (``use_boundary`` off, weight 0) the two
    disagree, so clipping is skipped and Task 6's ngon fill is used.
    """
    return all(abs(w - 1.0) <= 1e-12 for w in tl.edge_weight.values())


def _plan_interior_clip(region, tl, t_eff, chains, key_of):
    """Decide which region faces survive the front and how they are cut.

    Returns a validated ``_ClipPlan``, or None when nothing survives (the
    whole region was consumed -- Task 6's fill is exactly right then).
    Raises RuntimeError when the clip cannot be made watertight; the caller
    is expected to fall back.
    """
    loops2d = region.loops2d
    boundary = set()
    for loop in region.loops3d:
        boundary.update(loop)

    # Survival band. A vertex whose distance to the boundary is only a hair
    # above t_eff would spawn crossing points a hair away from *itself*:
    # coincident verts for any practical merge threshold. Treating the whole
    # band as consumed avoids that -- the crossings then land near a vertex
    # that is being deleted anyway. The band is relative to the region size
    # so it stays negligible at any scale.
    lo = [min(p[i] for loop in loops2d for p in loop) for i in (0, 1)]
    hi = [max(p[i] for loop in loops2d for p in loop) for i in (0, 1)]
    diag = _dist2d(lo, hi)
    tol = max(MIN_EDGE_2D, 1e-4 * diag)
    # One single iso-level for both the survival test and the crossing
    # bisection: mixing t_eff with a shifted test would leave edges whose
    # endpoints "disagree" about which side of the level they are on.
    level = t_eff + tol
    # Bucketed equivalent of ``core.boundary_distance(...) > level``; a dense
    # selection asks this thousands of times.
    lvl = core.BoundaryLevel(loops2d, level)
    survive = {}
    for f in region.faces:
        for vt in f.verts:
            if vt in survive:
                continue
            if vt in boundary:
                survive[vt] = False
                continue
            survive[vt] = lvl.beyond(project_to_2d(region, vt))

    plan = _ClipPlan()
    plan.survivors = [vt for vt, ok in survive.items() if ok]
    if not plan.survivors:
        return None

    front_vids = tl.front_at(t_eff)
    if not front_vids:
        raise RuntimeError("interior survives but the front is empty")
    front = [[tl.pos_at(vid, t_eff) for vid in loop] for loop in front_vids]

    cache = {}
    chords = []

    def crossing(a, b):
        """Weld key of the front crossing on edge a-b (memoised, symmetric)."""
        ck = (id(a), id(b)) if id(a) < id(b) else (id(b), id(a))
        hit = cache.get(ck)
        if hit is not None:
            return hit
        # Canonical direction so both incident faces get bit-identical
        # results out of the bisection.
        if id(a) > id(b):
            a, b = b, a
        pa = project_to_2d(region, a)
        pb = project_to_2d(region, b)
        ga = lvl.beyond(pa)
        if ga == lvl.beyond(pb):
            raise RuntimeError("edge does not straddle the front")
        # Bisect the piecewise-linear min-distance along the edge. 20 halvings
        # pin the level crossing down to ~1e-6 of the edge length.
        lo, hi = 0.0, 1.0
        for _ in range(20):
            mid = 0.5 * (lo + hi)
            pm = (pa[0] + (pb[0] - pa[0]) * mid, pa[1] + (pb[1] - pa[1]) * mid)
            if lvl.beyond(pm) == ga:
                lo = mid
            else:
                hi = mid
        s = 0.5 * (lo + hi)
        p = (pa[0] + (pb[0] - pa[0]) * s, pa[1] + (pb[1] - pa[1]) * s)

        # The distance iso-level and the straight-skeleton front agree
        # everywhere except around reflex corners, where the true offset is
        # a circular arc and the skeleton miters it. Snapping the crossing
        # onto the front polyline is what keeps the clipped faces, the walls
        # and the front welded into one watertight surface.
        near = _nearest_on_loops(front, p)
        if near is None:
            raise RuntimeError("no front polyline to snap to")
        li, si, u, q, dist = near
        # tol shows up here because the bisected level sits tol inside the
        # front by construction.
        if dist > tol + max(1e-4, 0.5 * t_eff):
            raise RuntimeError("front crossing too far off the front")
        pts = front[li]
        a2, b2 = pts[si], pts[(si + 1) % len(pts)]
        seg_len = _dist2d(a2, b2)
        splice = True
        # A crossing on a crease edge of a bent region is put exactly where
        # the front meets the hinge line (the same point the wall split
        # computes), so the ridge runs through it and no second vertex is
        # inserted a hair away from it.
        h = region.hinge_of_edge.get(frozenset((a, b))) if region.hinges else None
        if h is not None:
            x = _hinge_cross(region.hinges[h], a2, b2, region.hinge_tol)
            if x is not None and seg_len > EPS:
                q = x
                u = _dist2d(a2, x) / seg_len
        # Land it exactly on a front vert when it is within welding distance:
        # splitting a wall's top edge that close to its end would leave a
        # duplicate vert instead of a usable one.
        if u * seg_len <= tol:
            q, splice = a2, False
        elif (1.0 - u) * seg_len <= tol:
            q, splice = b2, False
            si = (si + 1) % len(pts)
            u = 0.0
        key = key_of(q)
        plan.crossings[key] = _Crossing(q, li, si, u, splice)
        cache[ck] = key
        return key

    for f in region.faces:
        vs = list(f.verts)
        flags = [survive[vt] for vt in vs]
        if all(flags):
            plan.kept.append(f)
            continue
        if not any(flags):
            plan.consumed.append(f)
            continue
        poly = []
        n = len(vs)
        for i in range(n):
            a, b = vs[i], vs[(i + 1) % n]
            if flags[i]:
                poly.append(("v", a))
            if flags[i] != flags[(i + 1) % n]:
                poly.append(("x", crossing(a, b)))
        if len(poly) < 3:
            raise RuntimeError("degenerate clipped face")
        # Every dead span collapses to a pair of neighbouring crossings in
        # the cut polygon -- that pair is one chord along the front, and the
        # front verts it passes are spliced back in.
        m = len(poly)
        walked = []
        for i in range(m):
            walked.append(poly[i])
            j = (i + 1) % m
            if poly[i][0] == "x" and poly[j][0] == "x":
                chords.append((poly[i][1], poly[j][1]))
                ca = plan.crossings[poly[i][1]]
                cb = plan.crossings[poly[j][1]]
                for p in _front_span(front, ca, cb):
                    walked.append(("f", p))
        poly = walked
        # Orientation guard. The crossings are allowed to be snapped a fair
        # way onto the front (see the tolerance above), and a bad snap could
        # in principle turn the cut polygon inside out or make it
        # self-intersect. The original faces project CCW onto the region
        # plane, so anything not strictly CCW here is wrong -- raise into the
        # per-region fallback rather than build it.
        cut_2d = []
        for kind, val in poly:
            if kind == "v":
                cut_2d.append(project_to_2d(region, val))
            elif kind == "x":
                cut_2d.append(plan.crossings[val].p2d)
            else:
                cut_2d.append(val)
        if _signed_area(cut_2d) <= 0.0:
            raise RuntimeError("clipped face lost its orientation")
        plan.clipped.append((f, poly))
        plan.consumed.append(f)

    # -- validation: the chords must close the front exactly -------------
    # Every crossing sits on an interior edge shared by two faces, so it
    # must be an endpoint of exactly two chords. A degree of 1 means the
    # front cut through a face whose every vertex was already consumed --
    # nothing would cover that stretch and the result would be a hole.
    deg = {}
    for ka, kb in chords:
        if ka == kb:
            raise RuntimeError("degenerate chord")
        deg[ka] = deg.get(ka, 0) + 1
        deg[kb] = deg.get(kb, 0) + 1
    if set(deg) != set(plan.crossings):
        raise RuntimeError("crossing not bounded by a chord")
    if any(d != 2 for d in deg.values()):
        raise RuntimeError("front not closed by the clipped faces")
    covered = {c.loop for c in plan.crossings.values()}
    if len(covered) != len(front):
        raise RuntimeError("front loop left uncovered")

    # -- splice the crossings into the wall chains -----------------------
    # A crossing that landed in the middle of a front segment splits the top
    # edge of that segment's wall face; without inserting it there the wall
    # keeps a T-junction against the clipped face.
    per_seg = {}
    for key, c in plan.crossings.items():
        if c.splice:
            per_seg.setdefault((c.loop, c.seg), []).append((c.u, c.p2d))
    for (li, si), items in per_seg.items():
        items.sort()
        pts = front[li]
        vids = front_vids[li]
        a2, b2 = pts[si], pts[(si + 1) % len(pts)]
        e = tl.verts[vids[si]].right_edge
        chain = chains.get(e)
        if not chain:
            raise RuntimeError("front segment has no wall chain")
        at = None
        for k in range(len(chain) - 1):
            if (_dist2d(chain[k], a2) <= MIN_EDGE_2D
                    and _dist2d(chain[k + 1], b2) <= MIN_EDGE_2D):
                at, forward = k, True
                break
            if (_dist2d(chain[k], b2) <= MIN_EDGE_2D
                    and _dist2d(chain[k + 1], a2) <= MIN_EDGE_2D):
                at, forward = k, False
                break
        if at is None:
            raise RuntimeError("front segment not found in its wall chain")
        ins = [p for _u, p in items] if forward else [p for _u, p in reversed(items)]
        chain[at + 1:at + 1] = ins
    plan.chains = chains
    return plan


def _bbox_2d(pts):
    return (min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts))


def _loop_encloses(outer, inner):
    """Is closed polyline ``inner`` nested inside closed polyline ``outer``?

    Voted over several of ``inner``'s verts instead of trusting one: a hole
    loop can touch its container (tangency at a pinch point), and
    ``_point_in_poly`` is undefined for a point exactly on an edge. The
    bounding box breaks a tie -- a nested loop's box is always inside the
    container's box, which is cheap and decides the tangent case.
    """
    votes_in = 0
    votes_out = 0
    n = len(inner)
    step = max(1, n // 8)
    for i in range(0, n, step):
        if _point_in_poly(outer, inner[i]):
            votes_in += 1
        else:
            votes_out += 1
    if votes_in != votes_out:
        return votes_in > votes_out
    ox0, oy0, ox1, oy1 = _bbox_2d(outer)
    ix0, iy0, ix1, iy1 = _bbox_2d(inner)
    return ox0 <= ix0 and oy0 <= iy0 and ix1 <= ox1 and iy1 <= oy1


def _fill_front_loops(front, emit, report=None):
    """Cap the front loops, keeping holes as holes.

    A front loop's winding tells what it bounds: the region-on-the-left
    convention makes outer loops CCW (positive signed area) and hole loops
    CW. A CW loop nested inside a CCW one is a genuine hole in the surviving
    material, so that pair is tessellated as a polygon-with-hole instead of
    being capped by two overlapping ngons (which is what a naive per-loop
    ngon fill produces).

    This is the *fallback* path, so it must never be the thing that raises:
    if the polygon-with-hole tessellation fails for a group, that group
    degrades to one plain ngon per loop -- pre-Task-11 behaviour.

    ``emit(pts2d)`` builds the face(s) of one 2D polygon and returns how many
    it made; every cap polygon, hole triangles included, goes through it.
    """
    areas = [_signed_area(pts) for pts in front]
    outers = [i for i, a in enumerate(areas) if a >= 0.0]
    holes = {}
    unhosted = []
    for h, a in enumerate(areas):
        if a >= 0.0:
            continue
        host = None
        for o in outers:
            if not _loop_encloses(front[o], front[h]):
                continue
            if host is None or areas[o] < areas[host]:
                host = o
        if host is None:
            # A CW loop bounds material on its *outside*; capping it (in
            # either winding) would fill the very area it is a hole in. With
            # no container to tessellate it against there is nothing safe to
            # build, so leave it alone.
            unhosted.append(h)
        else:
            holes.setdefault(host, []).append(h)
    if unhosted and report is not None:
        report({'WARNING'},
               "Inset: %d front hole loop(s) left unfilled"
               % len(unhosted))

    made = 0
    for o in outers:
        hs = holes.get(o, ())
        if not hs:
            made += emit(front[o])
            continue
        try:
            seqs = [[Vector((p[0], p[1], 0.0)) for p in front[o]]]
            flat = list(front[o])
            for h in hs:
                seqs.append([Vector((p[0], p[1], 0.0)) for p in front[h]])
                flat.extend(front[h])
            tris = [[flat[i] for i in tri] for tri in tessellate_polygon(seqs)]
            if not tris:
                raise RuntimeError("hole tessellation produced nothing")
        except Exception:
            if report is not None:
                report({'WARNING'},
                       "Inset: hole fill failed, ngon fill used")
            for li in (o,) + tuple(hs):
                made += emit(front[li])
            continue
        for pts in tris:
            if _signed_area(pts) < 0.0:
                pts.reverse()
            made += emit(pts)
    return made


def _piece_face(region, pts):
    """A region face of the patch a hinge-split piece lies in: the one under
    the piece's vertex farthest from every hinge (its other verts may sit on
    a hinge, where both patches meet)."""
    best, best_d = pts[0], -1.0
    for p in pts:
        d = min((_dist_to_segment(p, h[0], h[1]) for h in region.hinges), default=0.0)
        if d > best_d:
            best, best_d = p, d
    return _bvh2d_face(region, best)


def _dist_to_segment(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    u = 0.0 if L2 <= EPS * EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
    return _dist2d(p, (a[0] + dx * u, a[1] + dy * u))


def _build_split_wall(region, pts, fixed, top_range, bmvert, make, src, hinges=None):
    """Build one wall (or outset ring quad) of a bent region, cut at the hinges.

    ``pts`` is the wall polygon in 2D; ``fixed`` maps the indices of its two
    original boundary verts to their BMVerts, the rest go through ``bmvert``.
    Original indices ``top_range[0]..top_range[1]`` are the wall top, and so
    are the crossings inserted between them. ``make(poly, src)`` builds a
    face. The piece holding the original edge is the wall face, the others
    are returned as ``extras`` with the top verts they hold.

    Returns ``(face, extras, top, faces_made)``; ``top`` runs in ``pts`` order.
    """
    ins, origin = _insert_hinge_points(region, pts, hinges=hinges)
    verts = [fixed[o] if o in fixed else bmvert(p) for p, o in zip(ins, origin)]
    lo, hi = top_range
    top, last = [], None
    for k, o in enumerate(origin):
        if o is not None:
            last = o
            if lo <= o <= hi:
                top.append(verts[k])
        elif last is not None and lo <= last < hi:
            top.append(verts[k])
    at = [origin.index(o) for o in fixed]
    face, extras, count = None, [], 0
    for piece in _split_at_hinges(region, ins, hinges=hinges):
        poly = [verts[k] for k in piece]
        primary = face is None and all(k in piece for k in at)
        f = make(poly, src)
        if f is None:
            continue
        count += 1
        if primary:
            face = f
        else:
            held = set(poly)
            extras.append((f, [vt for vt in top if vt in held]))
    return face, extras, top, count


def apply_inset(bm, region, tl, t, depth, use_collapse, report=None, select=(True, False)):
    """Rebuild the region at thickness ``t``. Mutates ``bm``.

    Interior faces the front has not reached yet are preserved: their verts
    keep their original positions and the faces the front cuts through are
    clipped against it (see ``_plan_interior_clip``). If that cannot be done
    watertight the whole region degrades to the plain ngon fill and
    ``report`` is warned.

    Returns ``(faces_created, mutated, loops)``. ``mutated`` is False only when
    the effective thickness degenerated to zero and ``bm`` was left untouched.
    ``loops`` holds one ``StripeLoop`` per boundary loop, its walls for UV
    Stripe (``stripe_for``); its height is the slanted wall's,
    ``hypot(t_eff, depth)``.
    """
    t_eff = effective_t(tl, t, use_collapse)
    if t_eff <= EPS:
        return 0, False, []

    def key_of(p2d):
        return (round(p2d[0], WELD_DIGITS), round(p2d[1], WELD_DIGITS))

    # Seed the weld table with the original boundary verts. A front vert that
    # never moves (both incident edges frozen by use_boundary=False) sits
    # exactly on its original position, and must reuse the real BMVert rather
    # than spawn a coincident duplicate -- otherwise the wall face there is
    # zero-area and the inner ngon detaches from the border.
    made = {}
    for loop2d, loop3d in zip(region.loops2d, region.loops3d):
        for p2d, vt in zip(loop2d, loop3d):
            made.setdefault(key_of(p2d), vt)

    fresh = []   # only the verts this call created -- `depth` moves these
    fresh_2d = []  # parallel to `fresh`: each one's 2D position
    bent = bool(region.hinges)
    # cut id -> [distance along the crease, BMVert, sides that asked for it]:
    # the two images of a point on a cut crease weld into one vert here.
    def new_vert(p2d):
        vt = bm.verts.new(surface_snap(region, lift_to_3d(region, p2d)))
        fresh.append(vt)
        fresh_2d.append(p2d)
        return vt

    walls = tl.walls_at(t_eff)
    welder = None
    if region.seams:
        pts = [p for chain in walls.values() for p in chain]
        pts += [tl.pos_at(vid, t_eff) for loop in tl.front_at(t_eff) for vid in loop]
        welder = _SeamWelder(region, region.seams, pts, made, key_of, new_vert)

    def bmvert(p2d):
        key = key_of(p2d)
        vt = made.get(key)
        if vt is None:
            vt = welder.vert(p2d) if welder is not None else None
            if vt is None:
                vt = new_vert(p2d)
            made[key] = vt
        return vt

    wall_faces = []   # deselected at the end (native inset does the same)
    inner_faces = []  # the new inner surface -- left selected
    region_set = set(region.faces)
    reused = set()    # region faces a cap piece turned out to be, kept as they are

    def new_face(poly, src=None, bucket=None):
        if welder is not None:
            poly = welder.fill(poly)
        poly = [vt for i, vt in enumerate(poly) if vt not in poly[:i]]
        if len(poly) < 3 or _is_sliver(poly):
            return None
        try:
            f = bm.faces.new(poly)
        except ValueError:
            # A cap piece over exactly the verts of a region face (the lid of a
            # wrapped box), or a wall piece (a side of the box once the front
            # has climbed all of it), is that face: keep it instead of deleting it.
            f = bm.faces.get(poly)
            if bucket is not None and f in region_set and f not in reused:
                reused.add(f)
                bucket.append(f)
                return f
            return None
        _copy_face_attrs(f, src)
        if bucket is not None:
            bucket.append(f)
        return f

    chains = {j: list(walls.get(j, ())) for j in range(tl.edge_count)}

    # -- interior preservation plan (nothing is mutated yet) -------------
    plan = None
    if _clip_eligible(tl):
        try:
            plan = _plan_interior_clip(
                region, tl, t_eff,
                {j: list(c) for j, c in chains.items()}, key_of)
        except Exception:
            plan = None
            if report is not None:
                report({'WARNING'},
                       "Inset: interior clip failed, ngon fill used")
        if plan is not None:
            chains = plan.chains

    made_faces = 0
    # per edge: (its wall top from a3's side to b3's, its wall face or None,
    # the other pieces of a wall cut at a hinge as (face, their top verts))
    walls_built = []
    for j in range(tl.edge_count):
        a3, b3 = region.edge_orig_verts[j]
        src = region.edge_orig_faces[j]
        if not bent:
            chain = [bmvert(p) for p in chains.get(j, ())]
            face = new_face([a3, b3] + chain, src, wall_faces)
            if face is not None:
                made_faces += 1
            walls_built.append((chain[::-1], face, []))   # a chain runs from b3's side
            continue
        if j in region.seam_edges:
            # A cut crease: its two sides meet again along it, no wall.
            walls_built.append(([], None, []))
            continue
        # [a, b] + chain (from b's side) in 2D: the rung b -> chain[0], the
        # top along the chain, the rung chain[-1] -> a.
        pts = list(region.edge_2d[j]) + list(chains.get(j, ()))
        face, extras, top, n = _build_split_wall(
            region, pts, {0: a3, 1: b3}, (2, len(pts) - 1), bmvert,
            lambda poly, s: new_face(poly, s, wall_faces), src)
        made_faces += n
        walls_built.append((top[::-1], face, extras))

    if plan is None:
        front = [[tl.pos_at(vid, t_eff) for vid in loop]
                 for loop in tl.front_at(t_eff)]
        if front:
            if not bent:
                # No original face maps onto a cap ngon (the front consumed the
                # interior outright), so any region face is as good a donor as
                # another -- take the first for a stable, non-zeroed result.
                cap_src = region.faces[0] if region.faces else None

                def emit(pts):
                    return 1 if new_face([bmvert(p) for p in pts], cap_src, inner_faces) else 0
            else:
                # A bent region's cap is cut along every hinge, so the ridge
                # edge exists; each piece takes a face of its own patch as donor.
                def emit(pts):
                    ins, _origin = _insert_hinge_points(region, pts)
                    count = 0
                    for piece in _split_at_hinges(region, ins):
                        pp = [ins[k] for k in piece]
                        donor = _piece_face(region, pp)
                        count += 1 if new_face([bmvert(p) for p in pp], donor, inner_faces) else 0
                    return count
            made_faces += _fill_front_loops(front, emit, report)
    else:
        # The clipped faces' chords already close every front loop, so no
        # cap ngon is needed -- the preserved interior *is* the cap.
        lost = 0
        for _f, poly in plan.clipped:
            verts = []
            for kind, val in poly:
                if kind == "v":
                    verts.append(val)
                elif kind == "x":
                    verts.append(bmvert(plan.crossings[val].p2d))
                else:
                    verts.append(bmvert(val))
            # A clipped face is literally the surviving part of `_f`, so it
            # inherits that face's material and loop data exactly.
            n_ok = 1 if new_face(verts, _f, inner_faces) is not None else 0
            made_faces += n_ok
            lost += 1 - n_ok
        if lost and report is not None:
            report({'WARNING'},
                   "Inset: %d clipped face(s) dropped as degenerate"
                   % lost)

    if abs(depth) > 1e-9 and not bent:
        n = region.basis[2]
        # The preserved interior is part of the new inner surface, so it has
        # to travel with the fresh verts or the surface tears at the clip.
        for vt in fresh:
            vt.co += n * depth
        if plan is not None:
            for vt in plan.survivors:
                vt.co += n * depth
    elif abs(depth) > 1e-9:
        # Bent: each point moves along its own patch normal (a miter on a hinge).
        for vt, p2d in zip(fresh, fresh_2d):
            vt.co += _depth_vec(region, p2d, depth)
        if plan is not None:
            for vt in plan.survivors:
                vt.co += _depth_vec(region, region.vert_2d[vt], depth)
        # The inner end of a cut crease stays put in 2D, yet it is a corner
        # of the inner surface: it moves by the miter of the patches around it.
        for vt, pats in region.pinned:
            if vt.is_valid:
                vt.co += _miter([region.patches[pid].normal for pid in pats], depth)

    doomed = plan.consumed if plan is not None else region.faces
    if reused:
        doomed = [f for f in doomed if f not in reused]
    if doomed:
        bmesh.ops.delete(bm, geom=doomed, context='FACES')
    # A vert created for a wall that turned out degenerate would be left
    # dangling; drop the ones nothing ended up using. Preserved interior verts
    # go through the same sweep: if the clipped face that was supposed to hold
    # one got dropped as degenerate, it is loose now. They are safe to delete
    # because an interior vert of a region has no faces outside it by
    # definition -- that is what put it in `survivors` in the first place.
    loose = list(fresh)
    if plan is not None:
        loose.extend(plan.survivors)
    orphans = [vt for vt in loose if vt.is_valid and not vt.link_faces]
    if orphans:
        bmesh.ops.delete(bm, geom=orphans, context='VERTS')
    # Preserved interior faces are part of the new inner surface too, so they
    # stay selected alongside the freshly built caps/clips.
    if plan is not None:
        inner_faces.extend(plan.kept)
    _apply_selection(inner_faces, wall_faces, select)
    bm.normal_update()
    return made_faces, True, _stripe_loops(region, walls_built, math.hypot(t_eff, depth))


def _outset_positions(region, weights, t_abs):
    """Per-loop outward-displaced 2D positions at ``t_abs``.

    Naive dual of the wavefront math ``core.build_timeline`` uses at each
    vertex: same ``vertex_velocity(n_prev, n_next, w_prev, w_next)`` solve,
    but with both incident edge normals negated first (outward instead of
    inward), and no wavefront/events -- every vertex just moves straight out
    by its own velocity times ``t_abs``. That means it mirrors native
    mesh.inset's "outset" checkbox: no collapse handling, so a reflex corner
    or a large enough ``t_abs`` can make the outer contour self-intersect --
    acceptable and out of scope by design (task-10 brief).

    ``weights`` is the resolved per-loop weight list (see
    ``resolve_weights``); ``weights[li][i]`` is the weight of edge i->i+1,
    matching ``region.loops2d``/``region.weights``. Returns
    ``list[list[(x, y)]]`` parallel to ``region.loops2d``.
    """
    out = []
    for loop2d, ws in zip(region.loops2d, weights):
        n = len(loop2d)
        pts = []
        for i in range(n):
            p_prev, p, p_next = loop2d[i - 1], loop2d[i], loop2d[(i + 1) % n]
            n_prev = core.edge_normal(p_prev, p)
            n_next = core.edge_normal(p, p_next)
            w_prev, w_next = ws[i - 1], ws[i]
            v = core.vertex_velocity((-n_prev[0], -n_prev[1]),
                                      (-n_next[0], -n_next[1]),
                                      w_prev, w_next)
            pts.append((p[0] + v[0] * t_abs, p[1] + v[1] * t_abs))
        out.append(pts)
    return out


def _outset_hinges(region, outer_loops):
    """The region's hinges, each extended at both ends past the farthest any
    boundary vert moves out, so the outset ring is cut along them too."""
    grow = 0.0
    for loop2d, outer2d in zip(region.loops2d, outer_loops):
        for p, q in zip(loop2d, outer2d):
            grow = max(grow, _dist2d(p, q))
    ext = 2.0 * grow + region.hinge_tol
    out = []
    for A, B, pa, pb in region.hinges:
        L = _dist2d(A, B)
        if L <= EPS:
            out.append((A, B, pa, pb))
            continue
        dx, dy = (B[0] - A[0]) / L, (B[1] - A[1]) / L
        out.append(((A[0] - dx * ext, A[1] - dy * ext),
                    (B[0] + dx * ext, B[1] + dy * ext), pa, pb))
    return out


def _outset_seams(region, outer_loops):
    """The region's seams extended like ``_outset_hinges``: a boundary vert on
    a cut crease slides out along the crease line, past the seam's end."""
    grow = 0.0
    for loop2d, outer2d in zip(region.loops2d, outer_loops):
        for p, q in zip(loop2d, outer2d):
            grow = max(grow, _dist2d(p, q))
    ext = 2.0 * grow + region.hinge_tol
    out = []
    for A, B, own, mate, cut in region.seams:
        L = _dist2d(A, B)
        if L <= EPS:
            out.append((A, B, own, mate, cut))
            continue
        dx, dy = (B[0] - A[0]) / L, (B[1] - A[1]) / L
        out.append(((A[0] - dx * ext, A[1] - dy * ext),
                    (B[0] + dx * ext, B[1] + dy * ext), own, mate, cut))
    return out


def _apply_outset(bm, region, weights, t_abs, depth, select=(True, False)):
    """Build a naive outward offset of the region boundary. Mutates ``bm``.

    Unlike ``apply_inset`` the original region faces are left untouched --
    only an outer contour and the wall quads connecting it to the existing
    boundary are added. The outer verts are lifted to the region plane
    *without* a BVH surface snap: they lie outside the region by
    construction, so snapping them onto the region's own surface (the only
    thing the BVH knows about) would incorrectly pull them back toward the
    original boundary. This only matters for curved regions -- on a planar
    region lift_to_3d is exact either way.

    Returns ``(faces_created, mutated, loops)``, same convention as
    ``apply_inset``; a loop's walls are its ring faces, its height
    ``hypot(t_abs, depth)``.
    """
    if t_abs <= EPS:
        return 0, False, []

    def key_of(p2d):
        return (round(p2d[0], WELD_DIGITS), round(p2d[1], WELD_DIGITS))

    # Same weld-seeding trick as apply_inset: a boundary vert whose outward
    # velocity is zero (both incident edges frozen by use_boundary=False)
    # must land on its own original position and reuse the real BMVert
    # rather than spawn a coincident duplicate.
    made = {}
    for loop2d, loop3d in zip(region.loops2d, region.loops3d):
        for p2d, vt in zip(loop2d, loop3d):
            made.setdefault(key_of(p2d), vt)

    fresh = []   # only the verts this call created -- `depth` moves these
    fresh_2d = []
    outer_loops = _outset_positions(region, weights, t_abs)
    bent = bool(region.hinges)
    hinges = _outset_hinges(region, outer_loops) if bent else None
    seams = _outset_seams(region, outer_loops) if region.seams else []

    def new_vert(p2d):
        vt = bm.verts.new(_lift_outset(region, p2d, hinges, seams))
        fresh.append(vt)
        fresh_2d.append(p2d)
        return vt

    welder = None
    if seams:
        welder = _SeamWelder(region, seams, [p for loop in outer_loops for p in loop],
                             made, key_of, new_vert)

    def bmvert(p2d):
        key = key_of(p2d)
        vt = made.get(key)
        if vt is None:
            vt = welder.vert(p2d) if welder is not None else None
            if vt is None:
                vt = new_vert(p2d)
            made[key] = vt
        return vt

    ring_faces = []   # the new outer ring -- left selected

    def new_face(poly, src=None):
        if welder is not None:
            poly = welder.fill(poly)
        poly = [vt for i, vt in enumerate(poly) if vt not in poly[:i]]
        if len(poly) < 3 or _is_sliver(poly):
            return None
        try:
            f = bm.faces.new(poly)
        except ValueError:
            return None
        _copy_face_attrs(f, src)
        ring_faces.append(f)
        return f

    made_faces = 0
    # per edge: (its ring top from a3's side to b3's, its ring face or None, other pieces)
    walls_built = []
    base = 0   # core edge id of loop3d[0] -- ids run loop-major, in order
    for loop3d, loop2d, outer2d in zip(region.loops3d, region.loops2d, outer_loops):
        n = len(loop3d)
        outer3d = [bmvert(p) for p in outer2d]
        for i in range(n):
            a3, b3 = loop3d[i], loop3d[(i + 1) % n]
            oa, ob = outer3d[i], outer3d[(i + 1) % n]
            src = region.edge_orig_faces[base + i]
            if base + i in region.seam_edges:
                walls_built.append(([], None, []))   # a cut crease gets no ring quad
                continue
            if bent:
                # The ring quad, cut where a hinge (extended out past the
                # boundary) runs through it.
                pts = [loop2d[i], outer2d[i], outer2d[(i + 1) % n], loop2d[(i + 1) % n]]
                face, extras, top, k = _build_split_wall(
                    region, pts, {0: a3, 3: b3}, (1, 2), bmvert, new_face, src, hinges)
                made_faces += k
                walls_built.append((top, face, extras))
                continue
            # a -> oa -> ob -> b keeps the wall's winding consistent with
            # the (untouched) region faces it borders -- see task-10 report.
            face = new_face([a3, oa, ob, b3], src)
            if face is not None:
                made_faces += 1
            walls_built.append(([oa, ob], face, []))
        base += n

    if abs(depth) > 1e-9 and not bent:
        n_axis = region.basis[2]
        for vt in fresh:
            vt.co += n_axis * depth
    elif abs(depth) > 1e-9:
        for vt, p2d in zip(fresh, fresh_2d):
            vt.co += _depth_vec(region, p2d, depth, hinges, seams)

    orphans = [vt for vt in fresh if vt.is_valid and not vt.link_faces]
    if orphans:
        bmesh.ops.delete(bm, geom=orphans, context='VERTS')
    # Outset keeps the original faces: they are its inner surface, the new ring its walls.
    _apply_selection(region.faces, ring_faces, select)
    bm.normal_update()
    return made_faces, True, _stripe_loops(region, walls_built, math.hypot(t_abs, depth))


# --------------------------------------------------------------------------
# UV Stripe
# --------------------------------------------------------------------------


@dataclass
class StripeLoop:
    """One boundary loop's new walls (an outset's ring), held as BMesh elements for UV Stripe.

    ``near`` is the loop's original verts in loop order. ``walls`` holds, per
    loop edge ``near[i] -> near[i + 1]``, the wall top's verts from ``near[i]``'s
    side to ``near[i + 1]``'s and the wall face (None when it was dropped as
    degenerate). ``height`` is the strip's height in world units.

    Kept as elements, not ids: a later region's inset deletes and adds elements,
    so indices are only made current once every region is done (``stripe_for``).

    ``extra`` holds the other pieces of walls a bent region cut at a hinge, as
    ``(wall index, face, the wall top verts that face holds)``.
    """

    near: list
    walls: list
    height: float
    extra: list = field(default_factory=list)


def _stripe_loops(region, walls, height):
    """Split the walls built per core edge id into one ``StripeLoop`` per boundary loop.

    Edge ids run loop-major, in loop order (see ``_build_region``). ``walls``
    holds per edge ``(top, face, extras)``.

    A cut-open region has one 2D loop per outline, yet its walls belong to the
    true 3D boundary loops (a ring's outline holds both rims): there each
    ``Region.stripe_groups`` entry makes a loop of its own and the seam edges,
    which have no walls, drop out.
    """
    if region.seams:
        out = []
        for group in region.stripe_groups:
            part = [walls[j] for j in group]
            extra = [(i, f, top) for i, (_t, _f, ex) in enumerate(part) for f, top in ex]
            near = [region.edge_orig_verts[j][0] for j in group]
            out.append(StripeLoop(near, [(t, f) for t, f, _ex in part], height, extra))
        return out
    out, base = [], 0
    for loop3d in region.loops3d:
        part = walls[base:base + len(loop3d)]
        extra = [(i, f, top) for i, (_t, _f, ex) in enumerate(part) for f, top in ex]
        out.append(StripeLoop(list(loop3d), [(t, f) for t, f, _ex in part], height, extra))
        base += len(loop3d)
    return out


def stripe_for(loop):
    """The UV Stripe strip of one boundary loop's walls, with its faces by id.

    The loop's original verts are the near boundary (v = 0), closed. The wall
    tops concatenated in loop order are the far one (v = ``loop.height``):
    neighbouring walls share their meeting vertex, which is kept once, and the
    last wall's end closes the loop on the first one's start. Each wall's first
    top vertex makes a rung with the wall's first original vertex.

    A collapsed seam brings a vertex back onto the far boundary further round
    (the two sides of a ridge); each wall face's corner on such a vertex takes
    its own wall's occurrence (``corner_far``). A wall dropped as degenerate has
    no face here, and a top vertex no face kept is left out. The near and far
    loops are rotated so the rungs ascend along both
    (``uv_stripe_core.ascending_rungs``).

    Ids are ``BMVert.index`` and ``BMFace.index``, which must be current. Raises
    ``ValueError`` when the strip cannot be laid out; the layout is tried here,
    so ``uv_stripe_bridge.apply_stripes`` does not raise for it later.
    """
    if not all(v.is_valid for v in loop.near):
        raise ValueError("a boundary vertex of the walls was removed")
    far, rungs, corners = [], [], []   # corners: (wall face, [(top vertex, far index)])
    ats = {}   # wall index -> its at, for the other pieces of a wall cut at a hinge
    for i, (top, face) in enumerate(loop.walls):
        at = []
        for vt in top:
            if not vt.is_valid:   # held only by a wall dropped as degenerate
                continue
            if not far or far[-1] is not vt:
                far.append(vt)
            at.append((vt, len(far) - 1))
        if at:
            rungs.append((i, at[0][1]))
        ats[i] = at
        if face is not None:
            corners.append((face, at))
    for i, face, top in loop.extra:
        if face is not None and face.is_valid:
            held = set(top)
            corners.append((face, [(vt, k) for vt, k in ats.get(i, ()) if vt in held]))
    if len(far) > 1 and far[-1] is far[0]:
        far.pop()
        rungs = [(i, k % len(far)) for i, k in rungs]
        corners = [(face, [(vt, k % len(far)) for vt, k in at]) for face, at in corners]
    if not corners:
        raise ValueError("no wall faces")
    if not rungs:
        raise ValueError("the walls have no top")

    repeats = {vt for vt, n in Counter(far).items() if n > 1}
    corner_far = {}
    for face, at in corners:
        for vt, k in at:
            if vt in repeats:
                corner_far.setdefault((face.index, vt.index), k)
    faces = {face.index: face for face, _at in corners}
    verts = {v.index: tuple(v.co) for v in (*loop.near, *far)}
    verts.update((v.index, tuple(v.co)) for f in faces.values() for v in f.verts)
    strip = uv_stripe_core.Strip(
        verts=verts,
        faces={i: tuple(v.index for v in f.verts) for i, f in faces.items()},
        near=[v.index for v in loop.near],
        far=[v.index for v in far],
        rungs=rungs,
        closed=True,
        height=loop.height,
        corner_far=corner_far,
    )
    strip = uv_stripe_core.ascending_rungs(strip)
    if uv_stripe_core.strip_length(strip) <= EPS:  # raises ValueError for rungs out of order
        raise ValueError("the walls have no length")
    uv_stripe_core.stripe_uvs(strip)
    return strip, faces


# --------------------------------------------------------------------------
# Operator
# --------------------------------------------------------------------------


class IOPS_OT_inset(bpy.types.Operator):
    """Inset selected faces with a straight-skeleton wavefront"""

    bl_idname = "iops.mesh_inset"
    bl_label = "Inset"
    bl_description = (
        "Inset the selected faces by moving every boundary edge inward at "
        "the same speed. Unlike mesh.inset the result stays self-consistent "
        "past the point where the region starts to collapse: the wavefront "
        "topology changes and the medial skeleton is produced"
    )
    bl_options = {"REGISTER", "UNDO"}

    thickness: FloatProperty(
        name="Thickness",
        description=(
            "Inward offset distance of the region boundary. Negative "
            "values outset instead: boundary verts move outward and no "
            "wavefront/collapse handling applies"
        ),
        default=0.05,
        soft_min=-10.0,
        soft_max=10.0,
        step=1,
        precision=4,
        subtype="DISTANCE",
    )
    depth: FloatProperty(
        name="Depth",
        description="Offset of the new inner geometry along the region normal",
        default=0.0,
        soft_min=-10.0,
        soft_max=10.0,
        step=1,
        precision=4,
        subtype="DISTANCE",
    )
    mode: EnumProperty(
        name="Mode",
        description="How selected faces are grouped into inset regions",
        items=[
            ("REGION", "Region", "One inset per connected group of faces"),
            ("INDIVIDUAL", "Individual", "One inset per selected face"),
        ],
        default="REGION",
    )
    use_collapse: BoolProperty(
        name="Allow Collapse",
        description=(
            "Allow the thickness to run past the first wavefront event, "
            "collapsing the region down to its medial skeleton. When off, "
            "the thickness is clamped to the first event so the inset stays "
            "topologically identical to the original boundary"
        ),
        default=True,
    )
    use_boundary: BoolProperty(
        name="Boundary",
        description=(
            "Inset from open mesh borders too. When off, border edges stay "
            "in place and only interior boundary edges move"
        ),
        default=True,
    )
    use_uv_stripe: BoolProperty(
        name="UV Stripe",
        description=(
            "Unwrap the new walls between the original boundary and the new "
            "contour (the new ring for an outset) as one straight, even strip "
            "per boundary loop in the active UV map"
        ),
        default=False,
    )
    select_inner: BoolProperty(
        name="Select Inner Faces",
        description="Leave the inner faces selected after the inset (the original faces for an outset)",
        default=True,
    )
    select_walls: BoolProperty(
        name="Select Wall Faces",
        description=(
            "Leave the new walls between the original boundary and the new contour selected "
            "after the inset (the new ring for an outset)"
        ),
        default=False,
    )

    def draw(self, context):
        layout = self.layout
        layout.use_property_split = True
        layout.use_property_decorate = False
        for name in ("thickness", "depth", "mode", "use_collapse", "use_boundary", "use_uv_stripe"):
            layout.prop(self, name)
        row = layout.row(heading="Select", align=True)
        row.prop(self, "select_inner", text="Inner", toggle=True)
        row.prop(self, "select_walls", text="Walls", toggle=True)

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj is not None and obj.type == "MESH" and obj.mode == "EDIT"

    # ------------------------------------------------------------------
    # Modal lifecycle
    # ------------------------------------------------------------------

    def invoke(self, context, event):
        # Purge first, before any early bail: a handler leaked by a crashed
        # session must go even when this invoke turns out to have nothing to do.
        _purge_handles()

        obj = context.active_object
        me = obj.data
        bm = bmesh.from_edit_mesh(me)
        bm.faces.ensure_lookup_table()
        bm.normal_update()

        # Regions and timelines are built exactly once. Nothing between here
        # and confirm may call update_edit_mesh -- the cached Region objects
        # hold live BMVert references that a mesh update would invalidate.
        regions, warnings = collect_regions(bm, self.mode)
        for msg in warnings:
            self.report({'WARNING'}, "Inset: region skipped (%s)" % msg)
        self._regions = self._build_timelines(regions)
        if not self._regions:
            if not warnings:
                self.report({'WARNING'},
                            "Inset: no usable face selection")
            return {'CANCELLED'}

        self._obj = obj
        self._bm = bm

        # Sensitivity baseline: a quarter of the average boundary-edge length
        # per 100 px of horizontal mouse travel.
        total, count = 0.0, 0
        for region, _tl in self._regions:
            for loop in region.loops3d:
                for i, vt in enumerate(loop):
                    total += (loop[(i + 1) % len(loop)].co - vt.co).length
                    count += 1
        avg_L = total / count if count else 1.0
        self._pixel_to_t = max(avg_L * 0.25 / 100.0, 1e-6)

        self._mouse_start_x = event.mouse_region_x
        self._initial_thickness = self.thickness
        # Cancel snapshot. Distinct from _initial_thickness on purpose: that
        # one is a *drag anchor* and is re-anchored on the current value every
        # time Shift/Ctrl is released or numeric entry is cleared, so
        # restoring from it on ESC would hand back a mid-drag value. These two
        # are written once, here, and never touched again.
        self._cancel_thickness = self.thickness
        self._cancel_depth = self.depth
        self._cancel_mode = self.mode
        self._cancel_use_collapse = self.use_collapse
        self._cancel_use_boundary = self.use_boundary
        self._cancel_use_uv_stripe = self.use_uv_stripe
        # Shift-precision works off a second anchor captured at Shift-press,
        # so entering/leaving precise mode never jumps the value.
        self._shift_anchor_x = None
        self._shift_anchor_t = 0.0
        # Ctrl held: mouse X drives depth instead of thickness. Same
        # re-anchor trick as Shift so toggling Ctrl never jumps either value.
        self._ctrl_anchor_x = None
        self._ctrl_anchor_depth = 0.0
        # Depth's own Shift-precision anchor, independent of the thickness
        # one above -- mirrors _shift_anchor_x/_t so toggling Shift while
        # Ctrl is held re-anchors instead of re-multiplying the whole
        # accumulated delta by the new sensitivity.
        self._depth_shift_anchor_x = None
        self._depth_shift_anchor_v = 0.0
        # Numeric entry: digits/./-/Backspace build this; non-empty overrides
        # mouse-driven thickness (see _sync_typed_thickness).
        self._input_str = ""

        # Preview is cached in 3D and only re-projected per redraw -- see
        # _rebuild_preview.
        self._preview_segs = []
        self._seam_segs = []
        self._clamped = False
        self._preview_key = None
        self._rebuild_preview()

        self._build_overlays(context.region)
        self._last_event = capture_event(event, getattr(self, "_last_event", None))

        self._add_handlers(context)

        context.workspace.status_text_set(self._status_text())
        context.window_manager.modal_handler_add(self)
        if context.area:
            context.area.tag_redraw()
        return {'RUNNING_MODAL'}

    def _build_overlays(self, region):
        self._hud = HUDOverlay("inset")
        self._hud.title = "Inset"
        self._hud.bind_region(region)
        # Always: Thickness, Mode, Collapse, Boundary. Depth and UV Stripe only while they are in use.
        self._hud.add_param(HUDParam(
            "Thickness", self._hud_thickness, "float", fmt="{:.4f}"))
        self._hud.add_param(HUDParam("Mode (I)", lambda: self.mode, "enum"))
        self._hud.add_param(HUDParam(
            "Collapse (C)", lambda: self.use_collapse, "bool"))
        self._hud.add_param(HUDParam(
            "Boundary (B)", lambda: self.use_boundary, "bool"))
        self._hud.add_param(HUDParam(
            "Depth (Ctrl + Mouse)", lambda: self.depth, "float", fmt="{:.4f}",
            visible_getter=lambda: self.depth != 0.0))
        self._hud.add_param(HUDParam(
            "UV Stripe (U)", lambda: self.use_uv_stripe, "bool",
            visible_getter=lambda: self.use_uv_stripe))

        # Every key, hidden until H
        self._help = build_help("inset", [
            ("Inset", [
                ("Thickness", "Mouse"),
                ("Type the thickness", "Digits / Period / Minus / Backspace"),
                ("Precise thickness", "Shift"),
                ("Depth", "Ctrl + Mouse"),
            ]),
            ("Options", [
                ("Mode", "I"),
                ("Collapse", "C"),
                ("Boundary", "B"),
                ("UV Stripe", "U"),
            ]),
            ("General", [
                ("Confirm", "LMB / Enter"),
                ("Cancel", "Esc / RMB"),
            ]),
        ], region)

    def _build_timelines(self, regions):
        """Pair every usable region with its wavefront timeline.

        Kept separate from ``invoke`` so a later boundary-mode toggle can
        rebuild the timelines (the edge weights depend on ``use_boundary``)
        without re-collecting the regions.
        """
        out = []
        for region in regions:
            try:
                tl = core.build_timeline(
                    region_to_2d(region),
                    resolve_weights(region, self.use_boundary))
            except ValueError as ex:
                self.report({'WARNING'},
                            "Inset: region skipped (%s)" % ex)
                continue
            if tl.truncated:
                self.report({'WARNING'},
                            "Inset: wavefront truncated, result may be "
                            "incomplete")
            out.append((region, tl))
        return out

    def modal(self, context, event):
        try:
            return self._modal(context, event)
        except ReferenceError:
            # bmesh element invalidated mid-modal (undo, addon reload, or some
            # other op that freed the underlying data). Tear the draw handler
            # down so the viewport is not left with a dangling callback.
            self._finish(context)
            self.report({'WARNING'},
                        "Inset: bmesh data became invalid — cancelled")
            return {'CANCELLED'}
        except Exception:
            self._finish(context)
            raise

    def _modal(self, context, event):
        if context.area:
            context.area.tag_redraw()
        self._last_event = capture_event(event, getattr(self, "_last_event", None))

        try:
            theme_prefs = context.preferences.addons["InteractionOps"].preferences.iops_theme
        except (KeyError, AttributeError):
            theme_prefs = None
        if theme_prefs is not None:
            helpo = getattr(self, "_help", None)
            hud = getattr(self, "_hud", None)
            if helpo is not None and helpo.handle_drag_event(context, event, theme_prefs):
                return {'RUNNING_MODAL'}
            if hud is not None and hud.handle_drag_event(context, event, theme_prefs):
                return {'RUNNING_MODAL'}
            # H (iops.ui_help_toggle) lives here.
            if helpo is not None and helpo.handle_toggle_event(event, theme_prefs):
                return {'RUNNING_MODAL'}
            if hud is not None and hud.handle_param_toggle_event(event, theme_prefs):
                return {'RUNNING_MODAL'}

        if (event.type in {"MIDDLEMOUSE", "WHEELUPMOUSE", "WHEELDOWNMOUSE"}
                or event.type.startswith("NDOF")):
            return {'PASS_THROUGH'}

        if event.type == "MOUSEMOVE":
            if event.ctrl:
                self._update_depth(event)
            else:
                if self._ctrl_anchor_x is not None:
                    # Leaving depth mode: re-anchor the thickness baseline on
                    # the current mouse position/value, mirroring the Shift
                    # re-anchor above, so releasing Ctrl never snaps. Also
                    # drop depth's own Shift anchor so a later Ctrl-press
                    # doesn't resume it from a stale position.
                    self._ctrl_anchor_x = None
                    self._depth_shift_anchor_x = None
                    self._mouse_start_x = event.mouse_region_x
                    self._initial_thickness = self.thickness
                if not self._input_str:
                    self._update_thickness(event)
            self._rebuild_preview()
            context.workspace.status_text_set(self._status_text())
            return {'RUNNING_MODAL'}

        if event.value == "PRESS":
            if event.type in DIGIT_TYPES:
                self._input_str += DIGIT_TYPES[event.type]
                self._sync_typed_thickness()
                self._rebuild_preview()
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type in {"PERIOD", "NUMPAD_PERIOD"}:
                if "." not in self._input_str:
                    self._input_str += "."
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type in {"MINUS", "NUMPAD_MINUS"}:
                had_input = bool(self._input_str)
                if self._input_str.startswith("-"):
                    self._input_str = self._input_str[1:]
                else:
                    self._input_str = "-" + self._input_str
                self._sync_typed_thickness()
                if had_input and not self._input_str:
                    self._reanchor_thickness_mouse(event)
                self._rebuild_preview()
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type == "BACK_SPACE":
                had_input = bool(self._input_str)
                self._input_str = self._input_str[:-1]
                self._sync_typed_thickness()
                if had_input and not self._input_str:
                    self._reanchor_thickness_mouse(event)
                self._rebuild_preview()
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type == "I":
                self._toggle_mode()
                self._rebuild_preview()
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type == "C":
                self.use_collapse = not self.use_collapse
                self._rebuild_preview()
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type == "B":
                self._toggle_boundary()
                self._rebuild_preview()
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type == "U":  # applied on confirm; the preview does not change
                self.use_uv_stripe = not self.use_uv_stripe
                context.workspace.status_text_set(self._status_text())
                return {'RUNNING_MODAL'}

            if event.type in {"LEFTMOUSE", "RET", "NUMPAD_ENTER"}:
                self._finish(context)
                return self._run(context)

            if event.type in {"RIGHTMOUSE", "ESC"}:
                # Cancel means cancel: every prop the modal can touch goes
                # back to its invoke-time value, toggles included.
                self.thickness = self._cancel_thickness
                self.depth = self._cancel_depth
                self.mode = self._cancel_mode
                self.use_collapse = self._cancel_use_collapse
                self.use_boundary = self._cancel_use_boundary
                self.use_uv_stripe = self._cancel_use_uv_stripe
                self._finish(context)
                return {'CANCELLED'}

        return {'RUNNING_MODAL'}

    def _update_thickness(self, event):
        """Map horizontal mouse travel onto ``thickness``.

        Shift scales the delta accumulated *since Shift was pressed* by 0.1,
        so toggling precise mode never snaps the value.
        """
        if event.shift:
            if self._shift_anchor_x is None:
                self._shift_anchor_x = event.mouse_region_x
                self._shift_anchor_t = self.thickness
            delta = event.mouse_region_x - self._shift_anchor_x
            self.thickness = self._shift_anchor_t + delta * self._pixel_to_t * 0.1
            return
        if self._shift_anchor_x is not None:
            # Leaving precise mode: re-anchor the coarse baseline on the
            # current value instead of snapping back to the invoke-time one.
            self._shift_anchor_x = None
            self._mouse_start_x = event.mouse_region_x
            self._initial_thickness = self.thickness
            return
        delta = event.mouse_region_x - self._mouse_start_x
        self.thickness = self._initial_thickness + delta * self._pixel_to_t

    def _update_depth(self, event):
        """Map horizontal mouse travel onto ``depth`` while Ctrl is held.

        Anchored on the mouse position/depth at the moment Ctrl went down,
        exactly like ``_update_thickness`` is anchored on Shift-press: a
        second anchor (``_depth_shift_anchor_*``) is captured the instant
        Shift's state changes during the Ctrl-hold, so toggling Shift
        re-anchors the delta instead of re-multiplying the whole
        accumulated-since-Ctrl-press delta by the new sensitivity (which
        would jump depth ~10x on that frame).
        """
        if event.shift:
            if self._depth_shift_anchor_x is None:
                self._depth_shift_anchor_x = event.mouse_region_x
                self._depth_shift_anchor_v = self.depth
            delta = event.mouse_region_x - self._depth_shift_anchor_x
            self.depth = self._depth_shift_anchor_v + delta * self._pixel_to_t * 0.1
            return
        if self._depth_shift_anchor_x is not None:
            # Leaving precise mode: re-anchor the coarse (Ctrl) baseline on
            # the current value instead of snapping back to the
            # Ctrl-press-time one.
            self._depth_shift_anchor_x = None
            self._ctrl_anchor_x = event.mouse_region_x
            self._ctrl_anchor_depth = self.depth
            return
        if self._ctrl_anchor_x is None:
            self._ctrl_anchor_x = event.mouse_region_x
            self._ctrl_anchor_depth = self.depth
        delta = event.mouse_region_x - self._ctrl_anchor_x
        self.depth = self._ctrl_anchor_depth + delta * self._pixel_to_t

    def _sync_typed_thickness(self):
        """Push a valid numeric ``_input_str`` into ``self.thickness``.

        Silently ignored while the string is not yet a parseable float (e.g.
        just "-" or "."), so partial input never raises mid-typing.
        """
        if self._input_str and self._input_str not in ("-", "."):
            try:
                self.thickness = float(self._input_str)
            except ValueError:
                pass

    def _reanchor_thickness_mouse(self, event):
        """Re-anchor mouse-driven thickness on the here-and-now.

        Called whenever ``_input_str`` empties back out (Backspace or Minus
        clearing the last character). While numeric entry had focus the
        mouse baseline (``_mouse_start_x``/``_initial_thickness``) sat
        frozen at whatever it was when typing started; handing control back
        to it unchanged would apply however far the mouse drifted in the
        meantime as an instant jump. Re-anchoring on the current mouse
        position/value makes the handoff a no-op instead.
        """
        self._mouse_start_x = event.mouse_region_x
        self._initial_thickness = self.thickness

    def _toggle_mode(self):
        """Flip REGION<->INDIVIDUAL, rebuilding regions + timelines in place.

        Uses the same collection/timeline code path as ``invoke``. If the
        new mode yields no usable regions (e.g. an INDIVIDUAL selection that
        was only valid as one connected REGION), the mode reverts and a
        warning is reported instead of leaving the operator with an empty
        region list.
        """
        new_mode = "INDIVIDUAL" if self.mode == "REGION" else "REGION"
        regions, warnings = collect_regions(self._bm, new_mode)
        built = self._build_timelines(regions)
        for msg in warnings:
            self.report({'WARNING'}, "Inset: region skipped (%s)" % msg)
        if not built:
            self.report({'WARNING'},
                        "Inset: mode change left no usable regions "
                        "— reverted")
            return
        self.mode = new_mode
        self._regions = built
        self._preview_key = None

    def _toggle_boundary(self):
        """Flip ``use_boundary``, rebuilding timelines (weights depend on it).

        Mirrors ``_toggle_mode``'s revert-on-failure guard: rebuilding with
        the flipped flag can legitimately empty out ``_regions`` (e.g. a
        single triangle whose only non-border edges can't sustain a
        timeline once its border edges freeze), and committing that would
        permanently blank the preview for the rest of the session with no
        way back via B. So the flag only commits once the rebuild is
        confirmed non-empty; otherwise it reverts and reports a warning.
        """
        prev_use_boundary = self.use_boundary
        self.use_boundary = not prev_use_boundary
        regions = [region for region, _tl in self._regions]
        built = self._build_timelines(regions)
        if not built:
            self.use_boundary = prev_use_boundary
            self.report({'WARNING'},
                        "Inset: boundary toggle left no usable "
                        "regions — reverted")
            return
        self._regions = built
        self._preview_key = None

    def _add_handlers(self, context):
        """The two draw handlers: the preview on the mesh (POST_VIEW, tested against the scene's depth) and the
        HUD and help on top (POST_PIXEL); both tracked for the purge on reload."""
        self._handle_view = safe_handler_add(
            bpy.types.SpaceView3D, self._draw_view_callback, (context,), "WINDOW", "POST_VIEW")
        _ACTIVE_HANDLES.add(self._handle_view)
        self._handle = safe_handler_add(
            bpy.types.SpaceView3D, self._draw_callback, (context,),
            "WINDOW", "POST_PIXEL", tick=True)
        _ACTIVE_HANDLES.add(self._handle)

    def _remove_handlers(self):
        for name in ("_handle_view", "_handle"):
            h = getattr(self, name, None)
            if h is None:
                continue
            _ACTIVE_HANDLES.discard(h)
            try:
                safe_handler_remove(h, bpy.types.SpaceView3D, "WINDOW")
            except (ValueError, RuntimeError, ReferenceError):
                pass
            setattr(self, name, None)

    def _finish(self, context):
        self._remove_handlers()
        context.workspace.status_text_set(None)
        if context.area:
            context.area.tag_redraw()
        # Blender keeps finished operator instances alive in the redo stack.
        # Dropping every bmesh-derived reference here stops a later addon
        # reload from dealloc'ing them against freed mesh data.
        self._regions = []
        self._preview_segs = []
        self._seam_segs = []
        self._clamped = False
        self._preview_key = None
        self._bm = None
        self._obj = None
        self._hud = None
        self._help = None

    def _status_text(self):
        typed = f" | typing: {self._input_str}" if self._input_str else ""
        return (
            f"Inset: thickness = {self.thickness:.4f}{typed} | "
            f"depth = {self.depth:.4f} | "
            f"mode = {self.mode} (I) | "
            f"collapse = {'on' if self.use_collapse else 'off'} (C) | "
            f"boundary = {'on' if self.use_boundary else 'off'} (B) | "
            f"UV stripe = {'on' if self.use_uv_stripe else 'off'} (U) | "
            "[Mouse] drag | [Ctrl+Mouse] depth | [Shift] precise | "
            "[Enter/LMB] confirm | [Esc/RMB] cancel"
        )

    def _hud_thickness(self):
        """Thickness value shown in the HUD.

        With ``use_collapse`` off, ``apply_inset``/the preview clamp each
        region to its own ``first_event_t`` — the requested thickness can
        keep climbing past that with no visible effect. Showing the
        requested value there would silently lie about what the preview
        displays, so the HUD instead shows the effective (capped) value:
        the smallest per-region cap, or the requested thickness itself when
        that is lower (or when collapse is allowed, in which case there is
        no cap to speak of).
        """
        t = float(self.thickness)
        if self.use_collapse or t <= EPS:
            return t
        caps = [clamp_cap(tl) for _region, tl in getattr(self, "_regions", ())]
        return min([t] + caps) if caps else t

    # ------------------------------------------------------------------
    # Preview
    # ------------------------------------------------------------------

    def _rebuild_preview(self):
        """Refresh the cached 3D preview segments if a parameter moved.

        Walking the wavefront (``front_at`` + ``pos_at``) and snapping every
        front vert onto the surface through the region BVH is far too heavy for
        a draw callback: the HUD keeps a ~``hud_anim_fps`` tick timer alive, so
        the handler fires continuously even with the mouse idle. The timer is
        still wanted -- it drives the HUD cursor-follow and the Help overlay
        animations -- so the fix is to cache instead of dropping the tick.
        Recomputation is keyed on every input the segments depend on.
        """
        key = (self.thickness, self.depth, self.mode,
               self.use_collapse, self.use_boundary)
        if key == self._preview_key:
            return
        self._preview_key = key
        segs, seams, clamped = self._build_preview_layers()
        self._preview_segs = segs
        self._seam_segs = seams
        self._clamped = clamped

    def _build_preview_layers(self):
        """Compute the three preview layers in world space.

        Mirrors what ``apply_inset`` would build at the current thickness:
        the 2D positions lifted back onto the original surface and pushed
        along the region normal by ``depth``. Returns
        ``(front_segs, seam_segs, clamped)`` where each ``*_segs`` is a flat
        list of segment endpoints (pairs) and ``clamped`` is True when any
        region's requested thickness ran past its no-collapse cap.
        """
        front_segs, seam_segs = [], []
        clamped = False
        t = float(self.thickness)
        if abs(t) <= EPS:
            return front_segs, seam_segs, clamped   # zero: no-op

        if t < 0.0:
            return self._build_outset_preview_layers(-t), seam_segs, clamped

        for region, tl in getattr(self, "_regions", ()):
            t_eff = effective_t(tl, t, self.use_collapse)
            if t_eff <= EPS:
                continue
            if not self.use_collapse and t > clamp_cap(tl):
                clamped = True

            n = region.basis[2]
            offset = n * self.depth if abs(self.depth) > 1e-9 else None
            bent = bool(region.hinges)

            def to_world(p2d, region=region, offset=offset, bent=bent):
                co = surface_snap(region, lift_to_3d(region, p2d))
                if bent and offset is not None:
                    return co + _depth_vec(region, p2d, self.depth)
                return co + offset if offset is not None else co

            # -- front loops --------------------------------------------
            # On a bent region the wire gets a point on every hinge, so it
            # bends at the crease instead of chording across it.
            for loop in tl.front_at(t_eff):
                pts2d = [tl.pos_at(vid, t_eff) for vid in loop]
                if bent:
                    pts2d = _insert_hinge_points(region, pts2d)[0]
                pts = [to_world(p) for p in pts2d]
                if len(pts) < 2:
                    continue
                for i, p in enumerate(pts):
                    # A stretch along a cut crease is the ridge, not the front.
                    k = (i + 1) % len(pts)
                    if region.seams and _on_seam_segment(region, pts2d[i], pts2d[k]):
                        continue
                    front_segs.append(p)
                    front_segs.append(pts[k])

            # -- medial seams --------------------------------------------
            # Wall-top chain segments whose both endpoints sit exactly on
            # a skeleton node born at or before t_eff: these are the
            # already-collapsed sections of the wavefront, so highlighting
            # them shows the user where collapse actually happened.
            node_keys = {
                (round(node.pos[0], WELD_DIGITS), round(node.pos[1], WELD_DIGITS))
                for node in tl.nodes if node.t <= t_eff + EPS
            }
            if not node_keys:
                continue
            walls = tl.walls_at(t_eff)
            for j, chain in walls.items():
                if j in region.seam_edges:
                    continue
                for i in range(len(chain) - 1):
                    p, q = chain[i], chain[i + 1]
                    pk = (round(p[0], WELD_DIGITS), round(p[1], WELD_DIGITS))
                    qk = (round(q[0], WELD_DIGITS), round(q[1], WELD_DIGITS))
                    if pk in node_keys and qk in node_keys:
                        line = [p, q]
                        if bent:
                            line = _insert_hinge_points(region, line, closed=False)[0]
                        for s in range(len(line) - 1):
                            seam_segs.append(to_world(line[s]))
                            seam_segs.append(to_world(line[s + 1]))

        return front_segs, seam_segs, clamped

    def _build_outset_preview_layers(self, t_abs):
        """Front-loop segments for the naive outset preview (t < 0).

        No timeline/wavefront involved -- just the same per-vertex outward
        offset ``_apply_outset``/``_outset_positions`` would build, lifted to
        world space (no BVH snap, see ``_apply_outset``'s docstring) and
        pushed along the region normal by ``depth``. No seams, no clamp
        flag: those only mean something for the collapsing wavefront.
        """
        front_segs = []
        for region, _tl in getattr(self, "_regions", ()):
            weights = resolve_weights(region, self.use_boundary)
            n = region.basis[2]
            offset = n * self.depth if abs(self.depth) > 1e-9 else None
            outer_loops = _outset_positions(region, weights, t_abs)
            hinges = _outset_hinges(region, outer_loops) if region.hinges else None
            seams = _outset_seams(region, outer_loops) if region.seams else []
            for loop2d in outer_loops:
                if hinges is None:
                    pts = [lift_to_3d(region, p) for p in loop2d]
                    if offset is not None:
                        pts = [p + offset for p in pts]
                else:
                    loop2d = _insert_hinge_points(region, loop2d, hinges=hinges)[0]
                    pts = [_lift_outset(region, p, hinges, seams) for p in loop2d]
                    if offset is not None:
                        pts = [p + _depth_vec(region, q, self.depth, hinges, seams)
                               for p, q in zip(pts, loop2d)]
                if len(pts) < 2:
                    continue
                for i, p in enumerate(pts):
                    k = (i + 1) % len(pts)
                    if seams and _on_seam_segment(region, loop2d[i], loop2d[k], seams):
                        continue
                    front_segs.append(p)
                    front_segs.append(pts[k])
        return front_segs

    def _drop_dead_handlers(self):
        """Both draw handlers, removed from inside a draw callback whose operator was freed."""
        for name in ("_handle_view", "_handle"):
            try:
                h = getattr(self, name, None)
            except ReferenceError:
                h = None
            if h is not None:
                _ACTIVE_HANDLES.discard(h)
                try:
                    safe_handler_remove(h, bpy.types.SpaceView3D, "WINDOW")
                except (ValueError, RuntimeError, ReferenceError):
                    pass

    def _draw_view_callback(self, context):
        """POST_VIEW: the inset front and the seams, dimmed where geometry hides them."""
        # Guard against an in-place addon reload freeing this operator's RNA
        # struct while the draw handler is still registered.
        try:
            mw = self._obj.matrix_world
        except (ReferenceError, AttributeError):
            self._drop_dead_handlers()
            return
        # Cached 3D segments. Any exception escaping a draw handler repeats
        # every single frame and can wedge the UI, so a failure draws nothing.
        try:
            front = [mw @ co for co in getattr(self, "_preview_segs", None) or ()]
            seam = [mw @ co for co in getattr(self, "_seam_segs", None) or ()]
            # Clamp feedback: with collapse disallowed and the requested
            # thickness past the region's first-event cap, the front is
            # already sitting at the clamp -- flag it in the warning colour
            # instead of the normal preview cyan.
            front_role = (Role.ERROR_LINE if getattr(self, "_clamped", False)
                          else Role.PREVIEW_LINE)
            if front:
                draw.edges_world(front, role=front_role, context=context)
            if seam:
                draw.edges_world(seam, role=Role.LOCKED_LINE, context=context)
        except Exception:
            pass

    def _draw_callback(self, context):
        """POST_PIXEL: the HUD and the help."""
        if context.region_data is None:
            return
        try:
            self._obj.matrix_world
        except (ReferenceError, AttributeError):
            self._drop_dead_handlers()
            return
        hud = getattr(self, "_hud", None)
        helpo = getattr(self, "_help", None)
        last_event = getattr(self, "_last_event", None)
        if helpo is not None:
            helpo.draw(context, last_event)
        if hud is not None:
            hud.set_header(f"Typing: {self._input_str}" if self._input_str else None)
            hud.draw(context, last_event)

    # ------------------------------------------------------------------
    # Execute (topology change)
    # ------------------------------------------------------------------

    def execute(self, context):
        """Redo-panel / scripting entry point. The modal confirm goes through
        the same ``_run`` body after tearing its overlays down."""
        return self._run(context)

    def _run(self, context):
        obj = context.active_object
        me = obj.data
        bm = bmesh.from_edit_mesh(me)

        t = float(self.thickness)

        regions, warnings = collect_regions(bm, self.mode)
        for msg in warnings:
            self.report({'WARNING'}, "Inset: region skipped (%s)" % msg)
        if not regions:
            if not warnings:
                self.report({'WARNING'}, "Inset: no faces selected")
            return {'CANCELLED'}
        if abs(t) <= EPS:
            self.report({'WARNING'},
                        "Inset: zero thickness — nothing to apply")
            return {'CANCELLED'}

        changed = 0
        mutated = False
        select = (self.select_inner, self.select_walls)
        stripes = []  # each region's StripeLoops, for UV Stripe
        if t < 0.0:
            # Naive outset, no skeleton/timeline needed -- see _apply_outset.
            for region in regions:
                weights = resolve_weights(region, self.use_boundary)
                n_faces, did, loops = _apply_outset(bm, region, weights, -t,
                                                    self.depth, select)
                changed += n_faces
                mutated = mutated or did
                stripes.append(loops)
        else:
            for region, tl in self._build_timelines(regions):
                n_faces, did, loops = apply_inset(bm, region, tl, t, self.depth,
                                                  self.use_collapse, self.report, select)
                changed += n_faces
                mutated = mutated or did
                stripes.append(loops)

        if not mutated:
            # Every region's effective thickness degenerated to zero, so bm was
            # left untouched. That is a legitimate outcome (collapse off on a
            # region whose first event is at t=0, an all-frozen boundary, ...)
            # but returning CANCELLED without a word looks like a dead hotkey.
            self.report({'WARNING'},
                        "Inset: effective thickness is zero for every "
                        "region — nothing to apply (try Collapse/Boundary on, "
                        "or a larger thickness)")
            return {'CANCELLED'}

        # Any mutation must be reported as FINISHED so Blender pushes an undo
        # step -- returning CANCELLED after geometry was already deleted would
        # leave the change unundoable.
        if not changed:
            self.report({'WARNING'},
                        "Inset: no faces produced for this thickness")
        if self.use_uv_stripe:
            self._uv_stripe(context, bm, stripes)
        # apply_inset/_apply_outset set the face-level selection. Faces left selected switch the mesh to
        # face select mode: in vertex or edge mode their selected edges also belong to the faces beside
        # them, and a tool that reads the selection by mode (Zen UV's Fit to Trim) takes those too.
        if mutated and (self.select_inner or self.select_walls):
            context.tool_settings.mesh_select_mode = (False, False, True)
            bm.select_mode = {'FACE'}
        bm.select_flush_mode()
        bmesh.update_edit_mesh(me, loop_triangles=True, destructive=True)
        return {'FINISHED'}

    def _uv_stripe(self, context, bm, stripes):
        """Unwrap every boundary loop's walls as one strip, with UV Stripe's settings.

        ``stripes`` holds each region's ``StripeLoop``s. A loop without a
        single wall face (a frozen open border) has nothing to unwrap and is
        passed over. A region with a loop that cannot be laid out is skipped
        whole, with a warning. Each strip's old UV placement is read from its
        own faces before any UV is written, while they still hold the UVs
        ``_copy_face_attrs`` interpolated onto them: In Place puts every strip
        back where its own faces were. The settings are UV Stripe's last-used ones
        (``uv_stripe_bridge.StripeSettings.from_last``): the pieces go through
        ``prepare_strip`` and ``finish_stripes``, as in UV Stripe and Edge Slide.
        Split at Seams and Merge Doubles do not apply to new wall faces; Active without
        the active face among the walls lays out In Place, silently.
        """
        bm.verts.index_update()  # stripe_for's ids
        bm.faces.index_update()
        settings = uv_stripe_bridge.StripeSettings.from_last(context)
        contexts, groups, pieces_all = [], [], []
        for loops in stripes:
            loops = [loop for loop in loops if any(face is not None for _top, face in loop.walls)]
            try:
                built = [
                    uv_stripe_bridge.prepare_strip(*stripe_for(loop), **settings.shape_kwargs())
                    for loop in loops
                ]
            except ValueError as exc:
                self.report({'WARNING'}, f"Inset: UV Stripe skipped ({exc})")
                continue
            for pieces, reason in built:   # the pieces of one loop share a Fit scale
                if reason:
                    self.report({'WARNING'}, f"Inset: UV Stripe not split ({reason})")
                group = len(set(groups))
                for strip, strip_faces in pieces:
                    contexts.append(uv_stripe_bridge.uv_context(bm, list(strip_faces.values())))
                    groups.append(group)
                    pieces_all.append((strip, strip_faces))
        if pieces_all:
            uv_stripe_bridge.finish_stripes(bm, pieces_all, contexts, groups, settings)
