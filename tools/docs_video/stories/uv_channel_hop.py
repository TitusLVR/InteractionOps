import bmesh
import bpy
import editors
from kit import LIFT, edit, hide_cursor, obj_from
from mathutils import Vector

META = {"op": "iops.mesh_uv_channel_hop", "title": "UV Channel Hop", "poster": 0.45}
W = 1.2                         # half width
# side outline (y, z) of the desk console, from the lower front edge over the top to the lower back edge
SIDE = [(-0.95, 0.0), (-0.95, 0.55), (-0.25, 1.0), (0.05, 1.55), (0.75, 1.55), (0.75, 0.0)]


def scene(rec):
    bm = bmesh.new()
    a, b = ([bm.verts.new((x, y, z)) for y, z in SIDE] for x in (-W, W))
    n = len(SIDE)
    strip = [bm.faces.new((a[i], b[i], b[(i + 1) % n], a[(i + 1) % n])) for i in range(n)]      # last one: the bottom
    ends = [bm.faces.new(a), bm.faces.new(b)]
    size = [(Vector(SIDE[(i + 1) % n]) - Vector(SIDE[i])).length for i in range(n)]

    def strip_uv(layer, i, u, v, k, kv=None):
        kv = kv or k
        for lp, (s, t) in zip(strip[i].loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[layer].uv = (u + s * 2 * W * k, v + t * size[i] * kv)

    def end_uv(layer, j, u, v, k):
        for lp in ends[j].loops:
            y = lp.vert.co.y + 0.95
            lp[layer].uv = (u + (1.7 - y if j == 0 else y) * k, v + lp.vert.co.z * k)

    # 1: the front unrolled in one piece
    one = bm.loops.layers.uv.new("UVMap")
    v, k = 0.03, 0.17
    for i in range(4):
        strip_uv(one, i, 0.05, v, k)
        v += size[i] * k
    strip_uv(one, 4, 0.53, 0.03, k)
    strip_uv(one, 5, 0.53, 0.335, k * 0.9)
    end_uv(one, 0, 0.05, 0.62, k)
    end_uv(one, 1, 0.40, 0.62, k)
    # 2: every face on its own, for baked light
    two = bm.loops.layers.uv.new("Lightmap")
    k = 0.165
    for i, at in enumerate(((0.04, 0.03), (0.04, 0.15), (0.04, 0.315), (0.04, 0.45), (0.50, 0.03), (0.50, 0.32))):
        strip_uv(two, i, *at, k)
    end_uv(two, 0, 0.04, 0.62, k)
    end_uv(two, 1, 0.50, 0.62, k)
    # 3: the faces lie on the stripes of a trim sheet
    three = bm.loops.layers.uv.new("Trim")
    for i, row in enumerate((1, 2, 5, 1, 2, 0)):       # rows 1 and 2 share an edge: no seam between those faces
        gap = 0.0 if row in (1, 2) else 0.008
        strip_uv(three, i, 0.06, row * 0.125 + gap, 0.36, (0.125 - 2 * gap) / size[i])
    for j in range(2):
        end_uv(three, j, 0.06 + j * 0.45, 0.385, 0.15)
    inner = [set(strip[i].edges) & set(strip[i + 1].edges) for i in range(3)]
    for e in bm.edges:
        e.seam = not any(e in pair for pair in inner)
    ob = obj_from(bm, "Console", (1, 1, 1, 1), (0, 0, LIFT))
    ob.data.uv_layers.active_index = 0
    ob.data.uv_layers[0].active_render = True
    px = editors.checker()
    rec.image = editors.to_image(px * 0.45, "Dark checker")
    editors.textured(ob, editors.to_image(px))
    rec.space.shading.color_type = "TEXTURE"
    view = bpy.context.preferences.themes[0].view_3d
    view.edge_width = 4
    view.seam = (1.0, 0.16, 0.10)
    bpy.context.preferences.view.show_tooltips = False
    bpy.context.scene.tool_settings.use_uv_select_sync = True
    edit(ob, "FACE")
    hide_cursor()
    editors.open(rec, "UV", 0.52)


def play(rec):
    yield from editors.settle(rec)
    yield from editors.split_off(rec, rec.view, "PROPERTIES", 0.27)
    props = next(a for a in rec.win.screen.areas if a.type == "PROPERTIES")
    props.spaces.active.context = "DATA"
    rec.ready = False
    yield from rec.wait(0.5)
    with rec.override(props):
        for _ in range(9):
            bpy.ops.view2d.scroll_down(deltay=40)
    yield from rec.wait(0.5)
    rec.mouse = [props.x + 260, props.y + props.height - 52]        # open the UV Maps panel
    yield from rec.click(after=1.5)
    rec.chips.clear()
    rec.clicks.clear()
    rec.ready = True
    editors.frame_uv(rec, (0.5, 0.42), 960, rec.image)
    rec.look((0.05, -0.05, 0.14), 5.5, 28, 26)

    def panel(show):
        with rec.override(rec.view):
            rec.space.show_region_hud = show

    def hop(label="iOps Pie \u203a UV Channel Hop"):
        rec.run("iops.mesh_uv_channel_hop", label)
        panel(False)

    rec.mouse = list(rec.point((1.3, -1.3, 0)))
    rec.step("Three UV maps, one model", "Usually you would pick them in the Data properties.")
    yield from rec.wait(1.5)
    rec.step("Hop to the next map", "The UVs, the texture on the model and the render map change together.")
    hop()
    yield from rec.wait(2.2)
    rec.step("Seams follow", "They are marked again from the islands of the new map. Here two faces share one island: the "
             "line between them is gone.")
    hop()
    yield from rec.wait(2.2)
    rec.step("Hop back", "In Adjust Last Operation: Hop to Previous. Turn Mark Seams off to keep your own seams.")
    panel(True)
    yield from rec.wait(0.3)
    hud = next(r for r in rec.view.regions if r.type == "HUD")
    yield from rec.move((hud.x + 60, hud.y + hud.height - 22), 0.7)
    yield from rec.click(after=0.5)
    hud = next(r for r in rec.view.regions if r.type == "HUD")
    yield from rec.move((hud.x + 275, hud.y + hud.height - 139), 0.5)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.5)
    yield from rec.wait(1.6)
    panel(False)
    yield from rec.orbit(14, 1.2)
    yield from rec.wait(0.7)
