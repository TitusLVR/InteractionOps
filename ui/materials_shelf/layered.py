"""Striped previews for layered materials.

Blender's preview ball has no vertex colours and no custom UV attributes, so a
material built from layer node groups blended by a vertex-colour mask renders
as a flat grey ball. For such a material each layer (a top-level group node
that outputs a shader) is rendered on its own in a temporary material, and the
renders are composited as diagonal stripes, one per layer, into mat.preview.

The work is stepped by thumbs._tick(), one render request at a time and only
while no preview job runs (overlapping Cycles preview jobs freeze Blender).
"""
import re
import time

import bpy
import numpy as np

from ...operators.materials import common

MIN_LAYERS = 2
TIMEOUT = 20.0          # seconds to wait for one layer render

_QUEUE = []             # material keys waiting for a striped preview
_DONE = {}              # key -> checksum of the pixels written by us
_JOB = {}               # running job state, empty when idle


def _natural(name):
    return [int(p) if p.isdigit() else re.sub(r"[\W_]+", "", p.lower())
            for p in re.split(r"(\d+)", name)]


def layer_nodes(mat):
    """Top-level group nodes of the material that output a shader, in
    natural name order."""
    tree = getattr(mat, "node_tree", None)
    if tree is None:
        return []
    found = []
    for node in tree.nodes:
        if node.bl_idname != "ShaderNodeGroup" or node.node_tree is None:
            continue
        if any(o.type == "SHADER" for o in node.outputs):
            found.append(node)
    found.sort(key=lambda n: _natural(n.name))
    return found


def is_layered(mat):
    return len(layer_nodes(mat)) >= MIN_LAYERS


def checksum(px):
    return float(px[::97].sum())


def needs_stripes(key, mat, px):
    """True when the material is layered and its preview is not the one we
    composited (Blender's flat ball, or edited since)."""
    if _DONE.get(key) == checksum(px):
        return False
    return is_layered(mat)


def enqueue(key):
    if key not in _QUEUE and _JOB.get("key") != key:
        _QUEUE.append(key)


def regenerate(mat):
    """Forget the striped preview and render it again."""
    key = common.material_key(mat)
    _DONE.pop(key, None)
    if is_layered(mat):
        enqueue(key)


def busy():
    return bool(_QUEUE or _JOB)


def _build_temp(mat, node):
    tmp = bpy.data.materials.new(".iops_layer_preview")
    tmp.use_nodes = True
    nt = tmp.node_tree
    nt.nodes.clear()
    grp = nt.nodes.new("ShaderNodeGroup")
    grp.node_tree = node.node_tree
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    uv = None
    for src, dst in zip(node.inputs, grp.inputs):
        if src.is_linked:
            origin = src.links[0].from_node
            if (origin.bl_idname == "ShaderNodeAttribute"
                    and dst.type == "VECTOR"):
                if uv is None:
                    uv = nt.nodes.new("ShaderNodeTexCoord")
                nt.links.new(uv.outputs["UV"], dst)
        elif hasattr(src, "default_value") and hasattr(dst, "default_value"):
            try:
                dst.default_value = src.default_value
            except (TypeError, ValueError, AttributeError):
                pass
    shader = next(o for o in grp.outputs if o.type == "SHADER")
    nt.links.new(shader, out.inputs["Surface"])
    return tmp


def _cleanup():
    for tmp in _JOB.get("temps", ()):
        if tmp.name in bpy.data.materials:
            bpy.data.materials.remove(tmp)
    _JOB.clear()


def _read(mat):
    prv = mat.preview
    if prv is None:
        return None
    w, h = prv.image_size
    if w <= 0 or h <= 0:
        return None
    px = np.empty(w * h * 4, dtype=np.float32)
    prv.image_pixels_float.foreach_get(px)
    if not px.any():
        return None
    return w, h, px


def composite(images, w, h):
    """Diagonal stripes, one per image, in order."""
    n = len(images)
    ys, xs = np.mgrid[0:h, 0:w]
    t = (xs + (h - 1 - ys)).astype(np.float32)
    # equal stripe widths across the ball itself, not across the whole image
    alpha = np.max([i.reshape(h, w, 4)[..., 3] for i in images], axis=0)
    solid = alpha > 0.5
    lo, hi = (t[solid].min(), t[solid].max()) if solid.any() else (0.0, t.max())
    t = np.clip((t - lo) / max(hi - lo, 1.0), 0.0, 1.0)
    idx = np.minimum((t * n).astype(int), n - 1)
    out = np.zeros((h, w, 4), dtype=np.float32)
    for i, img in enumerate(images):
        mask = idx == i
        out[mask] = img.reshape(h, w, 4)[mask]
    return out.reshape(-1)


def _finish(mat):
    imgs = _JOB["images"]
    w, h = imgs[0][0], imgs[0][1]
    imgs = [i[2] for i in imgs if (i[0], i[1]) == (w, h)]
    out = composite(imgs, w, h)
    prv = mat.preview_ensure()
    prv.image_size = (w, h)
    prv.image_pixels_float.foreach_set(out)
    _DONE[_JOB["key"]] = checksum(out)


def step(override):
    """Advance the job by one action. Call only while no preview job runs."""
    if not _JOB:
        while _QUEUE:
            key = _QUEUE.pop(0)
            mat = common.find_material(*key)
            if mat is None:
                continue
            nodes = layer_nodes(mat)
            if len(nodes) < MIN_LAYERS:
                continue
            temps = [_build_temp(mat, n) for n in nodes]
            _JOB.update(key=key, temps=temps, images=[], asked=None)
            break
        else:
            return
    mat = common.find_material(*_JOB["key"])
    if mat is None:
        _cleanup()
        return
    temps = _JOB["temps"]
    if _JOB["asked"] is not None:
        data = _read(temps[len(_JOB["images"])])
        if data is not None:
            _JOB["images"].append(data)
            _JOB["asked"] = None
            if len(_JOB["images"]) == len(temps):
                try:
                    _finish(mat)
                finally:
                    _cleanup()
                from . import tag_redraw_all
                tag_redraw_all()
                return
        elif time.monotonic() - _JOB["asked"] > TIMEOUT:
            _cleanup()
            return
        else:
            return
    if override is None:
        return
    try:
        with bpy.context.temp_override(**override):
            temps[len(_JOB["images"])].asset_generate_preview()
        _JOB["asked"] = time.monotonic()
    except (RuntimeError, TypeError, AttributeError):
        _cleanup()


def free_all():
    _cleanup()
    _QUEUE.clear()
    _DONE.clear()
