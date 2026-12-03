"""Viewport highlight for the iOps shelf (POST_VIEW draw handler).

- Hover: while a shelf cell is hovered (and Highlight On Hover is on), the
  faces that use its material on visible mesh objects are filled. The
  triangles come from the evaluated meshes (what the viewport shows,
  modifiers included); the CPU arrays are cached per (material, depsgraph
  generation) and turned into one GPU batch in the draw callback. At most
  MAX_TRIS triangles are collected (objects in view-layer order, the last
  one cut); past that the highlight is partial.
- Drag: the object under the cursor gets its bounding box drawn, and with
  Alt the face under the cursor is filled.
Fills use the Non-Planar overlay's depth-shrink shader (depth tested, no
z-fighting) in theme colours.
"""
import time

import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader

from ...operators.materials import common, state
from ..draw import Role, draw_scope, get_theme, primitives, \
    safe_handler_add, safe_handler_remove

MAX_TRIS = 2_000_000

_CACHE = {"key": None, "geom": None, "batch": None, "tris": 0,
          "capped": False, "ms": 0.0}
_HANDLE = {"view": None}
# drag target, written by events.py: {"bbox": [8 world corners],
# "face": [world triangle coords] or None}
DROP = {"target": None}


def collect(context, mat, max_tris=MAX_TRIS):
    """(float32 (N*3, 3) world triangle coords, triangle count, capped)
    of the faces using `mat` on visible mesh objects."""
    depsgraph = context.evaluated_depsgraph_get()
    chunks, total, capped = [], 0, False
    for obj in common.view_layer_objects(context):
        if obj.type != "MESH" or not obj.visible_get():
            continue
        slots = [i for i, s in enumerate(obj.material_slots)
                 if s.material == mat]
        if not slots:
            continue
        me = obj.evaluated_get(depsgraph).data
        n = len(me.loop_triangles)
        if not n:
            continue
        mi = np.empty(n, dtype=np.int32)
        me.loop_triangles.foreach_get("material_index", mi)
        mask = np.isin(mi, slots)
        count = int(mask.sum())
        if not count:
            continue
        tv = np.empty(n * 3, dtype=np.int32)
        me.loop_triangles.foreach_get("vertices", tv)
        tv = tv.reshape(n, 3)[mask]
        if total + count > max_tris:
            tv = tv[:max_tris - total]
            count = len(tv)
            capped = True
        co = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(obj.matrix_world, dtype=np.float32)
        world = co @ mw[:3, :3].T + mw[:3, 3]
        chunks.append(world[tv.reshape(-1)])
        total += count
        if capped:
            break
    if not chunks:
        return np.empty((0, 3), dtype=np.float32), 0, False
    return np.concatenate(chunks), total, capped


def set_hover(context, mat):
    """Hovered material (None clears). Rebuilds the CPU arrays only when
    the material or the depsgraph generation changed."""
    if mat is None:
        if _CACHE["key"] is not None:
            _CACHE.update(key=None, geom=None, batch=None, mask=None, tris=0)
            _tag()
        return
    try:
        limit = int(common.addon_prefs(context).materials_highlight_max_tris)
    except (KeyError, AttributeError):
        limit = MAX_TRIS
    key = (common.material_key(mat), state.generation(), limit)
    if key == _CACHE["key"]:
        return
    t0 = time.perf_counter()
    try:
        geom, tris, capped = collect(context, mat, limit)
    except (ReferenceError, RuntimeError, ValueError):
        geom, tris, capped = None, 0, False
    _CACHE.update(key=key, geom=geom, batch=None, mask=None, tris=tris,
                  capped=capped,
                  ms=(time.perf_counter() - t0) * 1000.0)
    _tag()


def cache_info():
    return {"tris": _CACHE["tris"], "capped": _CACHE["capped"],
            "ms": _CACHE["ms"], "key": _CACHE["key"]}


def _tag():
    from . import tag_redraw_all
    tag_redraw_all()


def _fill_batch(coords, color):
    from ...operators.mesh_nonplanar_overlay import _get_shader
    shader = _get_shader()
    cols = np.empty((len(coords), 4), dtype=np.float32)
    cols[:] = color
    return shader, batch_for_shader(shader, "TRIS",
                                    {"pos": coords, "color": cols})


def _draw_fill(shader, batch):
    from ...operators.mesh_nonplanar_overlay import DEPTH_SHRINK
    shader.bind()
    shader.uniform_float("viewMat", gpu.matrix.get_model_view_matrix())
    shader.uniform_float("projMat", gpu.matrix.get_projection_matrix())
    shader.uniform_float("depthShrink", DEPTH_SHRINK)
    # Depth pre-pass: with viewport overlays off there is no scene depth to
    # test against, and the fill (depth_mask off) stacked every inner layer.
    # Writing the fill's own depth first leaves only its front layer.
    # With overlays off the depth buffer is not the scene's (stale data from
    # an earlier view), so the fill was clipped away after the view moved:
    # start from a clean depth.
    space = bpy.context.space_data
    if space is not None and not space.overlay.show_overlays:
        gpu.state.active_framebuffer_get().clear(depth=1.0)
    with draw_scope(depth="LESS_EQUAL", depth_mask=True,
                    color_mask=(False, False, False, False)):
        batch.draw(shader)
    gpu.state.depth_test_set("LESS_EQUAL")  # the scope reset it to LESS
    batch.draw(shader)


OUTLINE_MAX_PX = 3.0  # the shader scans OUTLINE_MAX_PX + 1 texels around

_OUTLINE = {"shader": None, "off": None, "size": None}

# Outside the mask, the distance d to the nearest covered texel gives the
# alpha: 1 within `width`, fading to 0 over the next pixel (anti-aliased).
_OUTLINE_FRAG = """
void main() {
    if (texture(mask, uv).a > 0.5) {
        discard;
    }
    float dmin = 99.0;
    for (int y = -4; y <= 4; y++) {
        for (int x = -4; x <= 4; x++) {
            vec2 o = vec2(float(x), float(y));
            if (texture(mask, uv + o * texel).a > 0.5) {
                dmin = min(dmin, length(o));
            }
        }
    }
    float a = clamp(width + 1.0 - dmin, 0.0, 1.0);
    if (a <= 0.0) {
        discard;
    }
    fragColor = vec4(color.rgb, color.a * a);
}
"""


def _outline_shader():
    if _OUTLINE["shader"] is None:
        info = gpu.types.GPUShaderCreateInfo()
        info.sampler(0, "FLOAT_2D", "mask")
        info.push_constant("VEC4", "color")
        info.push_constant("VEC2", "texel")
        info.push_constant("FLOAT", "width")
        info.vertex_in(0, "VEC2", "pos")
        iface = gpu.types.GPUStageInterfaceInfo("iops_outline_iface")
        iface.smooth("VEC2", "uv")
        info.vertex_out(iface)
        info.fragment_out(0, "VEC4", "fragColor")
        info.vertex_source(
            "void main() { uv = pos * 0.5 + 0.5;"
            " gl_Position = vec4(pos, 0.0, 1.0); }")
        info.fragment_source(_OUTLINE_FRAG)
        _OUTLINE["shader"] = gpu.shader.create_from_info(info)
    return _OUTLINE["shader"]


def _mask_batch(coords):
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    return shader, batch_for_shader(shader, "TRIS", {"pos": coords})


def _free_outline():
    off = _OUTLINE["off"]
    if off is not None:
        try:
            off.free()
        except (ReferenceError, RuntimeError):
            pass
    _OUTLINE.update(off=None, size=None)


def _draw_outline(context, mask, color, width):
    """The highlight's silhouette: the triangles go into an offscreen mask
    at the viewport's size and a fullscreen pass paints the pixels within
    `width` px outside the mask, soft-edged. Scene depth is not used (with overlays
    off there is none), so the outline follows the filled shape."""
    region = context.region
    size = (region.width, region.height)
    if _OUTLINE["size"] != size:
        _free_outline()
        _OUTLINE["off"] = gpu.types.GPUOffScreen(*size)
        _OUTLINE["size"] = size
    off = _OUTLINE["off"]
    mshader, mbatch = mask
    with off.bind():
        gpu.state.active_framebuffer_get().clear(color=(0.0, 0.0, 0.0, 0.0),
                                                 depth=1.0)
        gpu.state.depth_test_set("NONE")
        gpu.state.blend_set("NONE")
        mshader.bind()
        mshader.uniform_float("color", (1.0, 1.0, 1.0, 1.0))
        mbatch.draw(mshader)
    shader = _outline_shader()
    quad = batch_for_shader(shader, "TRI_FAN", {
        "pos": ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))})
    with draw_scope(blend="ALPHA", depth="NONE", depth_mask=False):
        shader.bind()
        shader.uniform_sampler("mask", off.texture_color)
        shader.uniform_float("color", color)
        shader.uniform_float("texel", (1.0 / size[0], 1.0 / size[1]))
        shader.uniform_float("width", width)
        quad.draw(shader)


_BBOX_EDGES = ((0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7),
               (7, 4), (0, 4), (1, 5), (2, 6), (3, 7))


def _draw_view():
    context = bpy.context
    from . import shelf_active
    if not shelf_active(context):
        return
    theme = get_theme(context)
    try:
        prefs = common.addon_prefs(context)
        hover_on = prefs.materials_highlight_hover
        outline_px = min(prefs.materials_highlight_outline, OUTLINE_MAX_PX)
    except (KeyError, AttributeError):
        hover_on = False
        outline_px = 0.0
    geom = _CACHE["geom"]
    if hover_on and geom is not None and len(geom):
        if _CACHE["batch"] is None:
            _CACHE["batch"] = _fill_batch(
                geom, theme.color_for(Role.GHOST_ACTIVE))
        with draw_scope(blend="ALPHA", depth="LESS_EQUAL", depth_mask=False):
            _draw_fill(*_CACHE["batch"])
        if _CACHE.get("mask") is None:
            _CACHE["mask"] = _mask_batch(geom)
        outline = tuple(theme.color_for(Role.GHOST_ACTIVE)[:3]) + (1.0,)
        if outline_px > 0.0:
            _draw_outline(context, _CACHE["mask"], outline, outline_px)
    target = DROP["target"]
    if target is not None:
        corners = target["bbox"]
        flat = [corners[i] for edge in _BBOX_EDGES for i in edge]
        primitives.edges_world(flat, role=Role.ACTIVE_LINE, theme=theme,
                               occluded_min=0.5)
        face = target.get("face")
        if face is not None and len(face):
            shader, batch = _fill_batch(
                np.asarray(face, dtype=np.float32),
                theme.color_for(Role.GHOST_ACTIVE))
            with draw_scope(blend="ALPHA", depth="LESS_EQUAL",
                            depth_mask=False):
                _draw_fill(shader, batch)


def clear():
    _CACHE.update(key=None, geom=None, batch=None, mask=None, tris=0,
                  capped=False)
    DROP["target"] = None
    _free_outline()


def register():
    if _HANDLE["view"] is None:
        _HANDLE["view"] = safe_handler_add(bpy.types.SpaceView3D, _draw_view,
                                           (), "WINDOW", "POST_VIEW")


def unregister():
    if _HANDLE["view"] is not None:
        safe_handler_remove(_HANDLE["view"], bpy.types.SpaceView3D, "WINDOW")
        _HANDLE["view"] = None
    clear()


def handler_installed():
    return _HANDLE["view"] is not None
