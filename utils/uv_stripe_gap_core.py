"""UV Stripe's Gap: the free long side of a piece broken open in UV, so its faces are not stretched.

Pure Python (stdlib only), no bpy, so it runs under plain pytest.

Under Straight Sides "Longer Side" or "Shorter Side" one long side (rail) of a piece is straight; the other is
free (``free_rail``). Gap leaves the straight rail as it is laid out, its vertices shared by their faces (sewn),
and gives every face its own UV corner for each vertex of the free rail: the UVs are torn there, the mesh is not.
Each face is pulled from its laid-out corners towards its real shape set on its own edge of the straight rail
(the face laid flat, turned and scaled as a whole so that edge lands where it is laid out: a uniform scale is no
stretch). The free corners move along the straight line between the two, by the same fraction ``t`` for every
copy of one vertex, so the copies part by ``t`` times the distance their real-shape places lie apart. ``t`` is
the gap (a fraction of the piece's UV height) over that distance, at most 1: beyond it the faces are at their
real shape and a wider gap adds nothing. Gap 0 changes nothing.

The moved free corners then lie on one line along the strip (one v in strip space: horizontal on the sheet for a
Horizontal piece, vertical for a Vertical one): each keeps its u and takes the v halfway between the lowest and
the highest of them, so the copies of a broken vertex part along the strip only and the free rail stays one
straight row. Faces whose real shapes differ in height (a fan over an oval) give a little of their shape for it.

Only a piece one face wide is broken (every face between the two rails); a wider piece is left as it is. A
triangle fan (one rail a single vertex, the pole) breaks only with its arc straight: the pole is the free rail,
one corner per triangle. A rail of one vertex has no edge to set a face on, so it is never the sewn one.

``break_open`` returns the broken layout with the ids of the vertices it broke (``broken_vertices``), the points
the interactive mode marks, so the marks come from the very break that was made.
"""

import math

from .uv_stripe_core import TIE_TOL, Strip, Vec2, _flatten_face, weld_tolerance

GAP_DEFAULT = 0.0
GAP_SIDES = ("LONGER", "SHORTER")     # the Straight Sides values Gap applies under


def one_face_wide(strip: Strip) -> bool:
    """Whether every face of ``strip`` has only rail vertices (its near and far rows): no vertex between them."""
    rails = set(strip.near) | set(strip.far)
    return all(v in rails for face in strip.faces.values() for v in face)


def _similar(p: Vec2, a: Vec2, b: Vec2, qa: Vec2, qb: Vec2) -> Vec2 | None:
    """``p`` under the turn, uniform scale and shift taking ``a`` to ``qa`` and ``b`` to ``qb``; None when ``a`` and
    ``b`` coincide."""
    za, zb, zp = complex(*a), complex(*b), complex(*p)
    if abs(zb - za) <= TIE_TOL:
        return None
    w = complex(*qa) + (zp - za) * (complex(*qb) - complex(*qa)) / (zb - za)
    return (w.real, w.imag)


def _natural(strip: Strip, uv: dict, fid: int, sewn: set) -> dict[int, Vec2] | None:
    """The free corners of face ``fid`` at its real shape set on its edge of the straight rail (``sewn``: that
    rail's vertex ids), by vertex id; None when the face has no edge on the rail or no area."""
    face = strip.faces[fid]
    n = len(face)
    edge = None
    for k in range(n):
        a, b = face[k], face[(k + 1) % n]
        if a in sewn and b in sewn and a != b:
            length = math.dist(uv[(fid, a)], uv[(fid, b)])
            if edge is None or length > edge[0]:
                edge = (length, k, (k + 1) % n)
    if edge is None or edge[0] <= TIE_TOL:
        return None
    flat = _flatten_face(strip.verts, face, weld_tolerance(strip) * 1e-3)
    if flat is None:
        return None
    _length, i, j = edge
    out = {}
    for k, v in enumerate(face):
        if v in sewn:
            continue
        p = _similar(flat[k], flat[i], flat[j], uv[(fid, face[i])], uv[(fid, face[j])])
        if p is None:
            return None
        out[v] = p
    return out


def break_open(strip: Strip, uv: dict, free: str | None, gap: float, height: float) -> tuple[dict, frozenset]:
    """``uv`` (``uv_stripe_core.stripe_uvs`` of ``strip``, by (face id, vertex id) corner) with the ``free`` rail
    ("near" or "far") broken open by ``gap`` (0 to 1, a fraction of ``height``, the piece's UV height): see the
    module. The corners of one vertex that share a place in ``uv`` part by ``gap * height`` at most; a corner
    no other shares (an end of the rail, the seam of a closed piece) moves as the face's other free corners do,
    or by ``gap * height`` at most when it has none. A fan's pole (``uv_stripe_auto_core.pole_rail``) is a free
    rail of one vertex: all its corners share one place, and each triangle gets its own. Every moved corner then
    takes one common v (the free rail one straight row), keeping its u.

    Returns (the broken layout, the ids of the free vertices it broke: those whose corners lay on one place and
    now lie apart). The layout is ``uv`` itself, unchanged, and the ids empty, for gap 0, no free rail or a
    piece more than one face wide."""
    unchanged = (uv, frozenset())
    if gap <= 0.0 or free not in ("near", "far") or height <= 0.0 or not one_face_wide(strip):
        return unchanged
    straight = strip.far if free == "near" else strip.near
    sewn = set(straight)
    free_ids = set(strip.near if free == "near" else strip.far) - sewn
    natural = {}
    for fid in strip.faces:
        found = _natural(strip, uv, fid, sewn)
        if found:
            natural[fid] = found
    if not natural:
        return unchanged
    size = max(height, TIE_TOL)
    weld = 1e-9 * size
    # the corners of each free vertex that lie on one place: one UV vertex before the break
    groups: list[list[tuple[int, int]]] = []
    for (fid, v), p in uv.items():
        if v not in free_ids or fid not in natural:
            continue
        for group in groups:
            g = group[0]
            if g[1] == v and math.dist(uv[g], p) <= weld:
                group.append((fid, v))
                break
        else:
            groups.append([(fid, v)])
    distance = gap * height
    t: dict[tuple[int, int], float] = {}
    broken = set()
    for group in groups:
        if len(group) < 2:
            continue
        spread = max(math.dist(natural[a[0]][a[1]], natural[b[0]][b[1]]) for a in group for b in group)
        share = 1.0 if spread <= weld else min(1.0, distance / spread)
        t.update(dict.fromkeys(group, share))
        if spread > weld:
            broken.add(group[0][1])
    for group in groups:
        if len(group) >= 2:
            continue
        fid, v = group[0]
        siblings = [t[(fid, w)] for w in natural[fid] if (fid, w) in t]
        if siblings:
            t[(fid, v)] = max(siblings)
        else:
            move = math.dist(natural[fid][v], uv[(fid, v)])
            t[(fid, v)] = 1.0 if move <= weld else min(1.0, distance / move)
    if not t:
        return unchanged
    # the line the free rail ends on: the v halfway between the lowest and the highest real-shape place, the one
    # that takes no corner further from its real shape than it must
    low = min(natural[fid][v][1] for fid, v in t)
    high = max(natural[fid][v][1] for fid, v in t)
    line = low if high - low <= weld else 0.5 * (low + high)
    out = dict(uv)
    for (fid, v), share in t.items():
        # u towards the real shape, v towards the line, both by the share: the copies of one vertex (one place,
        # one share) keep one v and part along the strip only
        p, q = uv[(fid, v)], natural[fid][v]
        out[(fid, v)] = (p[0] + (q[0] - p[0]) * share, p[1] + (line - p[1]) * share)
    return out, frozenset(broken)


def broken_uvs(strip: Strip, uv: dict, free: str | None, gap: float, height: float) -> dict:
    """The broken layout of ``break_open``: ``uv`` itself, unchanged, for gap 0, no free rail or a piece more than
    one face wide."""
    return break_open(strip, uv, free, gap, height)[0]


def broken_vertices(strip: Strip, uv: dict, free: str | None, gap: float, height: float) -> frozenset:
    """The ids of the free vertices ``break_open`` breaks (each now with several UV corners apart): the points the
    interactive mode marks. Empty when nothing is broken."""
    return break_open(strip, uv, free, gap, height)[1]


def broken_extent(uv: dict, length: float, height: float) -> tuple[dict, float, float]:
    """A broken layout (``broken_uvs``) laid from (0, 0) again: the box (0, 0) to (``length``, ``height``) the
    piece was laid out over, grown to hold every corner; the corners shifted so the box starts at (0, 0).
    Returns (uv, u extent, v extent); unchanged when every corner lies in the box."""
    if not uv:
        return uv, length, height
    lo_u = min(0.0, min(p[0] for p in uv.values()))
    lo_v = min(0.0, min(p[1] for p in uv.values()))
    hi_u = max(length, max(p[0] for p in uv.values()))
    hi_v = max(height, max(p[1] for p in uv.values()))
    if lo_u == 0.0 and lo_v == 0.0:
        return uv, hi_u, hi_v
    return {k: (p[0] - lo_u, p[1] - lo_v) for k, p in uv.items()}, hi_u - lo_u, hi_v - lo_v
