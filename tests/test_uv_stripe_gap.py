"""UV Stripe's Gap (``utils/uv_stripe_gap_core``): the free long side broken open in UV, the straight one sewn."""
import math

import pytest
from uv_stripe_fixtures import flat_annulus, wide_band

from utils import uv_stripe_core as core
from utils.uv_stripe_auto_core import _rail_length, candidates, default_shape, free_rail, lay_shaped, piece_sides, pole_rail
from utils.uv_stripe_gap_core import break_open, broken_extent, broken_uvs, broken_vertices, one_face_wide
from utils.uv_stripe_select_core import strip_from_faces

GAPS = (0.0, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0)


def _washer():
    """The flat washer of 32 quads (loops of about 29 and 60.6), one closed strip."""
    verts, faces = flat_annulus(32, 9.65, 4.6)
    strip = strip_from_faces(verts, faces)
    assert strip.closed
    return strip


def _sector(n=8, inner=2.0, outer=3.0, sweep=120.0):
    """An open strip of ``n`` quads over a flat annulus sector: its rows differ in length."""
    verts = {}
    for i in range(n + 1):
        a = math.radians(sweep) * i / n
        verts[i] = (inner * math.cos(a), inner * math.sin(a), 0.0)
        verts[n + 1 + i] = (outer * math.cos(a), outer * math.sin(a), 0.0)
    faces = {i: (i, i + 1, n + 2 + i, n + 1 + i) for i in range(n)}
    return strip_from_faces(verts, faces)


def _worst(strip, uv):
    return max(core.face_stretch([strip.verts[v] for v in face], [uv[(fid, v)] for v in face])
               for fid, face in strip.faces.items())


def _longer(strip):
    return "near" if _rail_length(strip, strip.near) >= _rail_length(strip, strip.far) else "far"


def _other(rail):
    return "far" if rail == "near" else "near"


def _corners_of(uv, v):
    return [p for (_fid, w), p in uv.items() if w == v]


def test_gap_zero_leaves_the_layout_as_it_is():
    strip = _washer()
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    for free in ("near", "far", None):
        assert broken_uvs(strip, uv, free, 0.0, height) is uv
    assert broken_uvs(strip, uv, None, 0.5, height) is uv
    assert broken_extent(uv, core.strip_extent(strip), height) == (uv, core.strip_extent(strip), height)


@pytest.mark.parametrize("straight", ("longer", "shorter"))
def test_a_wider_gap_stretches_the_washer_less_down_to_its_real_shape(straight):
    strip = _washer()
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    longer = _longer(strip)
    free = _other(longer) if straight == "longer" else longer
    worst = [_worst(strip, broken_uvs(strip, uv, free, g, height)) for g in GAPS]
    assert worst[0] > 1.5
    assert all(b <= a + 1e-9 for a, b in zip(worst, worst[1:])), worst
    assert worst[-1] == pytest.approx(1.0, abs=1e-6)


def test_the_straight_rail_stays_sewn_and_the_free_corners_part_by_the_gap():
    strip = _washer()
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    straight = _longer(strip)
    free = _other(straight)
    broken = broken_uvs(strip, uv, free, 0.05, height)
    for v in getattr(strip, straight):
        # sewn: every corner where it lay before (the seam's two places stay two)
        assert sorted(_corners_of(broken, v)) == pytest.approx(sorted(_corners_of(uv, v)))
        assert len({(round(p[0], 9), round(p[1], 9)) for p in _corners_of(broken, v)}) <= 2
    seam = {v for v in getattr(strip, free) if len({round(p[0], 9) for p in _corners_of(uv, v)}) > 1}
    for v in getattr(strip, free):
        corners = _corners_of(broken, v)
        assert len(corners) == 2
        if v not in seam:
            assert math.dist(*corners) == pytest.approx(0.05 * height, rel=1e-9)
    # the free side straight before the break, its rail at one v
    assert len({round(p[1], 9) for v in getattr(strip, free) for p in _corners_of(uv, v)}) == 1


def test_the_gap_stops_where_the_faces_reach_their_real_shape():
    strip = _washer()
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    free = _other(_longer(strip))
    widest = broken_uvs(strip, uv, free, 1.0, height)
    assert widest == broken_uvs(strip, uv, free, 0.5, height)
    v = next(iter(getattr(strip, free)[5:6]))
    natural = math.dist(*_corners_of(widest, v))
    assert 0.0 < natural < 0.5 * height                 # the clamp: the real-shape distance, well short of the gap


def test_the_extent_grows_to_hold_corners_beyond_the_box():
    strip = _washer()
    uv = core.stripe_uvs(strip)
    length, height = core.strip_extent(strip), core.strip_v_extent(strip)
    inside = broken_uvs(strip, uv, _other(_longer(strip)), 1.0, height)     # the narrow side hangs inside
    assert broken_extent(inside, length, height) == (inside, length, height)
    fanned = broken_uvs(strip, uv, _longer(strip), 1.0, height)            # the wide side fans out beyond it
    placed, u_extent, v_extent = broken_extent(fanned, length, height)
    assert v_extent > height and u_extent > length
    assert min(p[0] for p in placed.values()) == pytest.approx(0.0)
    assert min(p[1] for p in placed.values()) == pytest.approx(0.0)
    assert max(p[0] for p in placed.values()) == pytest.approx(u_extent)


def test_free_rail_follows_straight_sides_on_a_closed_piece():
    strip = _washer()
    lay_shaped(strip, "LONGER", "SLANTED", 100.0)
    longer = _longer(strip)
    assert free_rail(strip, "LONGER") == _other(longer)
    assert free_rail(strip, "SHORTER") == longer
    assert free_rail(strip, "BOTH") is None and free_rail(strip, "NONE") is None


def test_an_open_piece_breaks_its_free_side_down_to_the_real_shape():
    for sides in ("LONGER", "SHORTER"):
        strip = _sector()
        lay_shaped(strip, sides, "SLANTED", 100.0)
        free = free_rail(strip, sides)
        longer = _longer(strip)
        assert free == (_other(longer) if sides == "LONGER" else longer), sides
        uv = core.stripe_uvs(strip)
        height = core.strip_v_extent(strip)
        worst = [_worst(strip, broken_uvs(strip, uv, free, g, height)) for g in GAPS]
        # the balanced layout spaces the straight rail unevenly, so the faces' real shapes differ in height: the
        # free rail drawn into one line costs them a little shape (and the stretch may tick up by a hair near the
        # clamp), well below the sewn layout's
        assert all(b <= a + 5e-3 for a, b in zip(worst, worst[1:])), (sides, worst)
        assert worst[-1] < 1.15 < worst[0], (sides, worst)


def test_a_picked_straight_side_is_the_one_kept_sewn():
    strip = _sector()
    longer = _longer(strip)
    shorter = _other(longer)
    edge, fid = piece_sides(strip)[shorter][2]
    picks = ((fid, edge, True), )
    lay_shaped(strip, "LONGER", "SLANTED", 100.0, picks=picks)
    # both rails straight now (the longer by the setting, the shorter by the pick): nothing is free
    assert free_rail(strip, "LONGER", picks=picks) is None
    edge, fid = piece_sides(strip)[longer][2]
    freed = ((fid, edge, False), (piece_sides(strip)[shorter][2][1], piece_sides(strip)[shorter][2][0], True))
    lay_shaped(strip, "LONGER", "SLANTED", 100.0, picks=freed)
    assert free_rail(strip, "LONGER", picks=freed) == longer


def test_a_piece_several_faces_wide_is_not_broken():
    verts, faces = wide_band(12)
    strip = strip_from_faces(verts, faces)
    assert not one_face_wide(strip)
    uv = core.stripe_uvs(strip)
    assert broken_uvs(strip, uv, "far", 1.0, core.strip_v_extent(strip)) is uv
    assert free_rail(strip, "LONGER") is None


def _fan(n=8, radius=0.3677, sweep=90.0):
    """A flat quarter disc of ``n`` triangles round one pole vertex (the centre): a connector hole's fan."""
    verts = {0: (0.0, 0.0, 0.0)}
    for i in range(n + 1):
        a = math.radians(90.0 + sweep * i / n)
        verts[1 + i] = (radius * math.cos(a), radius * math.sin(a), 0.0)
    faces = {i: (2 + i, 1 + i, 0) for i in range(n)}
    return strip_from_faces(verts, faces)


def _places(uv, v):
    return {(round(p[0], 9), round(p[1], 9)) for p in _corners_of(uv, v)}


def _grown(before, after):
    """The vertices with more distinct UV places in ``after`` than in ``before``."""
    ids = {v for _fid, v in before}
    return {v for v in ids if len(_places(after, v)) > len(_places(before, v))}


def test_a_fan_reads_as_a_strip_with_its_pole_for_one_rail():
    strip = _fan()
    assert not strip.closed and one_face_wide(strip)
    pole = pole_rail(strip)
    assert pole is not None and len(set(getattr(strip, pole))) == 1
    assert getattr(strip, pole)[0] == 0
    arc = _other(pole)
    # the arc straight: one rail asked, the pole a rail of one vertex, so the straight-row layout is a candidate
    shape = default_shape(strip, "LONGER")
    assert getattr(shape, arc) and not getattr(shape, pole)
    assert ("TRUE", "BOTH", "FREE") in candidates(strip, shape)


@pytest.mark.parametrize("limit", (1.25, 3.0, 100.0))
def test_a_fan_under_longer_side_keeps_its_arc_straight_and_frees_the_pole(limit):
    strip = _fan()
    lay_shaped(strip, "LONGER", "AUTO", limit)
    assert strip.layout == "TRUE"
    assert free_rail(strip, "LONGER", "AUTO") == pole_rail(strip)


def test_the_gap_breaks_a_fans_pole_into_one_corner_per_triangle():
    strip = _fan()
    lay_shaped(strip, "LONGER", "AUTO", 1.25)
    free = free_rail(strip, "LONGER", "AUTO")
    arc = getattr(strip, _other(free))
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    assert len(_places(uv, 0)) == 1
    assert broken_uvs(strip, uv, free, 0.0, height) is uv
    broken = broken_uvs(strip, uv, free, 0.05, height)
    assert len(_places(broken, 0)) == len(strip.faces) == 8
    for v in arc:                                           # the arc stays sewn, where it lay
        assert sorted(_corners_of(broken, v)) == pytest.approx(sorted(_corners_of(uv, v)))
    worst = [_worst(strip, broken_uvs(strip, uv, free, g, height)) for g in GAPS]
    assert worst[0] > 2.0
    assert all(b < a - 1e-9 for a, b in zip(worst[1:], worst[2:])), worst    # falls with every step ...
    assert worst[-1] == pytest.approx(1.0, abs=1e-6)                         # ... down to the real shape


def test_a_fan_under_shorter_side_breaks_nothing():
    # the pole would be the straight side: a rail of one vertex has no edge to set a face on
    strip = _fan()
    lay_shaped(strip, "SHORTER", "AUTO", 100.0)
    assert free_rail(strip, "SHORTER", "AUTO") is None
    # and were the arc named free, nothing has an edge on the pole to be laid on
    uv = core.stripe_uvs(strip)
    assert broken_uvs(strip, uv, _other(pole_rail(strip)), 0.5, core.strip_v_extent(strip)) is uv


def test_pole_rail_is_none_for_a_strip_with_two_real_rails():
    assert pole_rail(_sector()) is None
    assert pole_rail(_washer()) is None


def _laid(name):
    if name == "fan":
        strip, sides = _fan(), "LONGER"
    elif name == "sector":
        strip, sides = _sector(), "SHORTER"
    else:
        strip, sides = _washer(), "LONGER"
    lay_shaped(strip, sides, "SLANTED", 100.0)
    return strip, free_rail(strip, sides)


@pytest.mark.parametrize("name", ("fan", "sector", "washer"))
def test_the_broken_vertices_are_those_the_break_gave_more_corners(name):
    strip, free = _laid(name)
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    for gap in (0.02, 0.3, 1.0):
        layout, ids = break_open(strip, uv, free, gap, height)
        assert layout == broken_uvs(strip, uv, free, gap, height)
        assert ids == broken_vertices(strip, uv, free, gap, height)
        assert ids and ids == _grown(uv, layout), (name, gap)
        assert ids <= set(getattr(strip, free))
    if name == "fan":
        assert broken_vertices(strip, uv, free, 0.3, height) == {0}


def test_nothing_is_marked_where_nothing_is_broken():
    strip, free = _laid("washer")
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    assert break_open(strip, uv, free, 0.0, height) == (uv, frozenset())
    assert broken_vertices(strip, uv, None, 0.5, height) == frozenset()
    verts, faces = wide_band(12)
    wide = strip_from_faces(verts, faces)
    assert broken_vertices(wide, core.stripe_uvs(wide), "far", 1.0, core.strip_v_extent(wide)) == frozenset()


def _oval_fan(n=14, a=0.27, b=0.3):
    """A flat quarter oval of ``n`` triangles round one pole vertex (the centre), spaced unevenly along the
    outline: triangles of different size and real height, as a connector hole's fan on an oval outline."""
    verts = {0: (0.0, 0.0, 0.0)}
    for i in range(n + 1):
        angle = math.radians(90.0 + 90.0 * (i / n) ** 1.4)
        verts[1 + i] = (a * math.cos(angle), b * math.sin(angle), 0.0)
    return strip_from_faces(verts, {i: (2 + i, 1 + i, 0) for i in range(n)})


def _free_rows(strip, free, layout):
    """Per free vertex: the v of its corners in ``layout``."""
    return {v: [p[1] for p in _corners_of(layout, v)] for v in set(getattr(strip, free))}


def test_the_broken_copies_of_an_oval_fans_pole_lie_on_one_line():
    strip = _oval_fan()
    lay_shaped(strip, "LONGER", "AUTO", 100.0)
    free = free_rail(strip, "LONGER", "AUTO")
    assert free == pole_rail(strip)
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    assert broken_uvs(strip, uv, free, 0.0, height) is uv
    worst = []
    for gap in GAPS[1:]:
        broken = broken_uvs(strip, uv, free, gap, height)
        worst.append(_worst(strip, broken))
        pole = _corners_of(broken, 0)
        assert len(_places(broken, 0)) == len(strip.faces) == 14
        # one v for all 14 copies (strip space: the line along the strip), apart along u only
        assert max(p[1] for p in pole) - min(p[1] for p in pole) <= 1e-9 * height, gap
        assert max(p[0] for p in pole) - min(p[0] for p in pole) > 0.0
    assert all(b <= a + 1e-9 for a, b in zip(worst, worst[1:])), worst
    assert worst[-1] < 1.1, worst


@pytest.mark.parametrize("name", ("fan", "sector", "washer"))
def test_every_broken_vertex_keeps_one_v_and_the_full_break_is_one_row(name):
    strip, free = _laid(name)
    uv = core.stripe_uvs(strip)
    height = core.strip_v_extent(strip)
    for gap in (0.02, 0.3, 1.0):
        layout, ids = break_open(strip, uv, free, gap, height)
        rows = _free_rows(strip, free, layout)
        for v in ids:
            assert max(rows[v]) - min(rows[v]) <= 1e-9 * height, (name, gap, v)
    # at the full gap every free corner, the rail's ends and a ring's seam too, lies on the one line
    every = [y for ys in _free_rows(strip, free, broken_uvs(strip, uv, free, 1.0, height)).values() for y in ys]
    assert max(every) - min(every) <= 1e-9 * height, name
