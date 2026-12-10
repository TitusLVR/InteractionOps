"""Ghost previews of objects that are not in the scene yet (clones, placements,
rotations): a transparent fill plus a screen-space silhouette outline, the
look of the material shelf highlight.

Geometry is uploaded once: a `GhostGeom` holds numpy arrays in some local
space and builds its indexed GPU batches on first draw. Every instance is the
same batch drawn under its own matrix (`gpu.matrix`), so a frame costs a few
draw calls per instance and no per-vertex Python work, however many clones
there are.

    geom = ghost.GhostGeom(verts, tris, edges)
    ghost.draw(context, [(geom, matrix, Role.GHOST_ACTIVE), ...])

Fill: a depth pre-pass over all instances, then the colour pass at
depth=EQUAL, so overlapping clones and inner walls never stack alpha. Back
faces are culled; instances under a mirroring matrix (negative determinant)
cull front faces instead, which keeps their outside visible. Box geometry
(heavy sources in light mode) and wire meshes (no faces) draw their edges. Shaders and batches need a GPU context: build geometry
anywhere, draw only in draw handlers.
"""
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader

from . import shaders, silhouette
from .state import draw_scope
from .theme import Role, get_theme


class GhostGeom:
    """Triangles (and optional edges) in a local space, with GPU batches
    built lazily on the first draw."""

    __slots__ = ("verts", "tris", "edges", "is_box", "_tri_batch", "_line_batch")

    def __init__(self, verts, tris, edges=None, *, is_box=False):
        self.verts = np.ascontiguousarray(verts, dtype=np.float32).reshape(-1, 3)
        self.tris = np.ascontiguousarray(tris, dtype=np.uint32).reshape(-1, 3)
        self.edges = (None if edges is None
                      else np.ascontiguousarray(edges, dtype=np.uint32).reshape(-1, 2))
        self.is_box = is_box
        self._tri_batch = None
        self._line_batch = None

    def __len__(self):
        return len(self.tris)

    @property
    def wire(self):
        """Edges are drawn: boxes, and meshes without faces (wire meshes)."""
        return self.edges is not None and len(self.edges) and (self.is_box or not len(self.tris))

    def tri_batch(self):
        if self._tri_batch is None:
            self._tri_batch = batch_for_shader(
                shaders.uniform_color(), "TRIS", {"pos": self.verts}, indices=self.tris)
        return self._tri_batch

    def line_batch(self):
        if self._line_batch is None and self.edges is not None and len(self.edges):
            self._line_batch = batch_for_shader(
                shaders.polyline_uniform_color(), "LINES", {"pos": self.verts},
                indices=self.edges)
        return self._line_batch


def _color(th, role_or_color):
    if isinstance(role_or_color, Role):
        return tuple(th.color_for(role_or_color))
    return tuple(role_or_color)


def _draw_each(items, shader, batch_of, color=None):
    """Draw `batch_of(geom)` for every (geom, matrix, colour) item under its
    matrix; `color` overrides the item colour (the depth and mask passes)."""
    for geom, matrix, item_color in items:
        batch = batch_of(geom)
        if batch is None:
            continue
        shader.uniform_float("color", color if color is not None else item_color)
        gpu.matrix.push()
        try:
            gpu.matrix.multiply_matrix(matrix)
            batch.draw(shader)
        finally:
            gpu.matrix.pop()


def draw(context, items, *, outline=silhouette.GHOST_PX, theme=None):
    """Draw ghost instances: `items` is [(GhostGeom, matrix_world, Role or
    RGBA)]. Each distinct colour gets its own silhouette outline `outline` px
    wide (0 draws none)."""
    th = theme if theme is not None else get_theme(context)
    resolved = [(g, m, _color(th, c)) for g, m, c in items
                if g is not None and (len(g) or g.wire)]
    if not resolved:
        return
    wires = [it for it in resolved if it[0].wire]
    resolved = [it for it in resolved if len(it[0])]
    normal = [it for it in resolved if it[1].to_3x3().determinant() >= 0.0]
    mirrored = [it for it in resolved if it[1].to_3x3().determinant() < 0.0]
    shader = shaders.uniform_color()
    tri = GhostGeom.tri_batch
    passes = ((normal, "BACK"), (mirrored, "FRONT"))

    for group, cull in passes:
        if not group:
            continue
        with draw_scope(blend="NONE", depth="LESS_EQUAL", face_culling=cull,
                        depth_mask=True, color_mask=(False, False, False, False)):
            shader.bind()
            _draw_each(group, shader, tri, color=(0.0, 0.0, 0.0, 0.0))
    for group, cull in passes:
        if not group:
            continue
        with draw_scope(blend="ALPHA", depth="EQUAL", face_culling=cull,
                        depth_mask=False):
            shader.bind()
            _draw_each(group, shader, tri)

    if wires:
        line_shader = shaders.polyline_uniform_color()
        with draw_scope(blend="ALPHA", depth="LESS_EQUAL"):
            line_shader.bind()
            line_shader.uniform_float("lineWidth", th.line_width_for(Role.GHOST_EDGE))
            line_shader.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
            _draw_each(wires, line_shader, GhostGeom.line_batch,
                       color=th.color_for(Role.GHOST_EDGE))

    if outline <= 0.0:
        return
    by_color = {}
    for it in resolved:
        by_color.setdefault(it[2], []).append(it)
    for color, group in by_color.items():
        def mask(group=group):
            shader.bind()
            _draw_each(group, shader, tri, color=(1.0, 1.0, 1.0, 1.0))
        silhouette.outline(context, mask, tuple(color[:3]) + (1.0,), outline)
