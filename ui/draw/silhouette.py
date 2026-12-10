"""Screen-space silhouette outline of a set of triangles: the triangles go
into an offscreen mask at the viewport's size and a fullscreen pass paints
the pixels within `width` px outside the mask, soft-edged. Scene depth is
not used, so the outline follows the whole filled shape and stays visible
over the geometry in front of it.

Used by the material shelf highlight and by ui/draw/ghost (the clone and
placement previews of Mirror Rotate, Radial Array, Aligner and Three Point
Rotation). Shaders and the offscreen are created lazily: background
mode has no GPU context.
"""
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader

from .state import draw_scope

MAX_PX = 3.0  # the shader scans MAX_PX + 1 texels around
GHOST_PX = 1.5  # clone previews: the material highlight's default width

_STATE = {"shader": None, "offs": {}}   # offscreen per region size
_MAX_OFFSCREENS = 4

# Outside the mask, the distance d to the nearest covered texel gives the
# alpha: 1 within `width`, fading to 0 over the next pixel (anti-aliased).
_FRAG = """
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


def _shader():
    if _STATE["shader"] is None:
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
        info.fragment_source(_FRAG)
        _STATE["shader"] = gpu.shader.create_from_info(info)
    return _STATE["shader"]


def mask_batch(coords):
    """(shader, batch) of world triangle coords — a flat list of Vectors or
    an (N*3, 3) array — for `outline`. Build once per geometry change."""
    shader = gpu.shader.from_builtin("UNIFORM_COLOR")
    data = np.ascontiguousarray(coords, dtype=np.float32).reshape(-1, 3)
    return shader, batch_for_shader(shader, "TRIS", {"pos": data})


def free():
    for off in _STATE["offs"].values():
        try:
            off.free()
        except (ReferenceError, RuntimeError):
            pass
    _STATE["offs"] = {}


def outline(context, mask, color, width):
    """Paint the silhouette of `mask` `width` px wide (clamped to MAX_PX) in
    `color`, over everything in the region. `mask` is a (shader, batch) from
    `mask_batch`, or a callable that draws the covered triangles opaque into
    the bound offscreen (with the current view matrices)."""
    width = min(float(width), MAX_PX)
    if width <= 0.0:
        return
    region = context.region
    size = (region.width, region.height)
    offs = _STATE["offs"]
    off = offs.get(size)
    if off is None:
        if len(offs) >= _MAX_OFFSCREENS:      # regions resized: start over
            free()
            offs = _STATE["offs"]
        off = offs[size] = gpu.types.GPUOffScreen(*size)
    with off.bind():
        gpu.state.active_framebuffer_get().clear(color=(0.0, 0.0, 0.0, 0.0),
                                                 depth=1.0)
        gpu.state.depth_test_set("NONE")
        gpu.state.blend_set("NONE")
        gpu.state.face_culling_set("NONE")
        if callable(mask):
            mask()
        else:
            mshader, mbatch = mask
            mshader.bind()
            mshader.uniform_float("color", (1.0, 1.0, 1.0, 1.0))
            mbatch.draw(mshader)
    shader = _shader()
    quad = batch_for_shader(shader, "TRI_FAN", {
        "pos": ((-1.0, -1.0), (1.0, -1.0), (1.0, 1.0), (-1.0, 1.0))})
    with draw_scope(blend="ALPHA", depth="NONE", depth_mask=False):
        shader.bind()
        shader.uniform_sampler("mask", off.texture_color)
        shader.uniform_float("color", color)
        shader.uniform_float("texel", (1.0 / size[0], 1.0 / size[1]))
        shader.uniform_float("width", width)
        quad.draw(shader)
