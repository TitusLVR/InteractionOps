import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, obj_from

META = {"op": "iops.mesh_nonplanar_overlay", "title": "Non-Planar Faces Overlay", "poster": 0.3}
NX, NY = 8, 6
LX, LY = 1.75, 1.15
BUMPS = {(3, 2): 0.17, (6, 2): 0.07, (5, 4): -0.03}        # grid points that left the surface, and by how much


# --- shared with the other overlay stories ----------------------------------------------------------
def counter_on():
    """The iOps statistics overlay at the top left, without the rows that do not matter here."""
    prefs = bpy.context.preferences.addons["InteractionOps"].preferences
    prefs.iops_stat = True
    for name in ("show_filename_stat", "show_dimensions_stat", "show_modifiers_stat", "show_material_stat",
                 "show_instances_stat", "show_parent_stat", "show_collection_stat"):
        setattr(prefs, name, False)
    theme = prefs.iops_theme
    theme.stats_text_size = 30
    theme.stats_offset_x, theme.stats_offset_y = 50, 50
    theme.stats_column_spacing = 6.5
    bpy.context.preferences.view.show_tooltips = False


def grab(rec, axis, a, b, seconds=1.2, after=0.6):
    """Blender's own move, G and an axis: from world point `a` to `b`."""
    pa, pb = rec.point(a), rec.point(b)
    yield from rec.key("G", "G", after=0.15)
    yield from rec.key(axis, axis, after=0.2)
    m = rec.mouse
    yield from rec.move((m[0] + pb[0] - pa[0], m[1] + pb[1] - pa[1]), seconds)
    yield from rec.wait(0.15)
    yield from rec.click(after=after)


# --- scene ------------------------------------------------------------------------------------------
def height(x, y):
    """A sum of two curves, so every face of the grid is flat."""
    return 0.95 - 0.30 * abs((x + 0.5) / LX) ** 2.2 - 0.38 * (abs(y) / LY) ** 2.4


def knot(i, j):
    x, y = -LX + 2 * LX * i / NX, -LY + 2 * LY * j / NY
    return (x, y, height(x, y))


def scene(rec):
    bm = bmesh.new()
    grid = [[bm.verts.new(knot(i, j)) for j in range(NY + 1)] for i in range(NX + 1)]
    for (i, j), d in BUMPS.items():
        grid[i][j].co.z += d
    for i in range(NX):
        for j in range(NY):
            bm.faces.new((grid[i][j], grid[i + 1][j], grid[i + 1][j + 1], grid[i][j + 1]))
    rim = ([grid[i][0] for i in range(NX)] + [grid[NX][j] for j in range(NY)]
           + [grid[i][NY] for i in range(NX, 0, -1)] + [grid[0][j] for j in range(NY, 0, -1)])
    foot = [bm.verts.new((v.co.x, v.co.y, 0)) for v in rim]
    for k in range(len(rim)):
        m = (k + 1) % len(rim)
        bm.faces.new((rim[k], foot[k], foot[m], rim[m]))
    bm.faces.new(foot)
    ob = obj_from(bm, "Cowl", BODY, (0, 0, LIFT))
    ob.data.uv_layers.new(name="UVMap")
    edit(ob, "VERT")
    hide_cursor()
    counter_on()
    rec.look((0.0, 0, 0.3), 6.2, 26, 36)


def play(rec):
    rec.mouse = list(rec.point((1.0, -2.0, 0)))
    rec.step("Not every face is flat", "A few points of this cowl slipped. Warped faces shade badly and are hard to spot "
             "by eye.")
    yield from rec.wait(1.7)
    rec.step("The overlay finds them", "The stronger the warp, the stronger the tint. The counter is in the iOps "
             "statistics.")
    rec.run("iops.mesh_nonplanar_overlay", "iOps Pie › Non-Planar Overlay")
    yield from rec.wait(1.9)

    rec.step("It follows every move", "Push the point down. The tint fades, and it is gone when the faces are flat again.",
             ["G", "Z"])
    x, y, z = knot(3, 2)
    top, goal = (x, y, z + BUMPS[3, 2] + LIFT), (x, y, z + LIFT)
    yield from rec.move(rec.point(top), 0.8)
    yield from rec.wait(0.2)
    yield from rec.click(after=0.3)
    yield from grab(rec, "Z", top, goal, 1.5, after=0.9)
    rec.step("Select the rest", "The Select button next to the overlay button picks every warped face.",
             ["Select Non-Planar Faces"])
    rec.run("iops.mesh_nonplanar_select", "iOps Pie › Select Non-Planar Faces")
    yield from rec.wait(1.2)
    rec.step("Triangles are always flat", "Split the selected faces with Ctrl + T, and the counter is at zero.",
             ["Ctrl + T"])
    yield from rec.key("T", "Ctrl + T", ctrl=True, after=1.0)
    bpy.ops.mesh.select_all(action="DESELECT")
    yield from rec.orbit(-40, 2.2)
    yield from rec.wait(0.7)
