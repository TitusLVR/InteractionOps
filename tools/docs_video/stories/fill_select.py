import bmesh
import bpy
from kit import BODY, LIFT, edit, hide_cursor, obj_from, prism

META = {"op": "iops.mesh_mouseover_fill_select", "title": "Mouseover Fill Select", "poster": 0.6}
NX, NY = 18, 12
LX, LY = 1.9, 1.15
I0, I1, J0, J1 = 2, 9, 2, 8                     # the border, in cells
GRIP = (1.05, -0.05)


def height(x, y):
    return 0.78 - 0.12 * abs(x / LX) ** 2.5 - 0.34 * (abs(y) / LY) ** 2.5


def at(i, j):
    """The middle of a cell of the hood."""
    x, y = -LX + 2 * LX * (i + 0.5) / NX, -LY + 2 * LY * (j + 0.5) / NY
    return (x, y, height(x, y) + LIFT)


def scene(rec):
    bm = bmesh.new()
    grid = [[bm.verts.new((x, y, height(x, y))) for y in (-LY + 2 * LY * j / NY for j in range(NY + 1))]
            for x in (-LX + 2 * LX * i / NX for i in range(NX + 1))]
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
    # a grip, a loose part of the same mesh
    gx, gy = GRIP
    z = height(gx, gy) - 0.03
    prism([(gx - 0.4, z), (gx - 0.27, z), (gx - 0.2, z + 0.16), (gx + 0.2, z + 0.16), (gx + 0.27, z), (gx + 0.4, z),
           (gx + 0.3, z + 0.28), (gx - 0.3, z + 0.28)], gy - 0.09, gy + 0.09, bm=bm)
    edit(obj_from(bm, "Hood", BODY, (0, 0, LIFT)), "FACE")
    hide_cursor()
    bpy.context.preferences.view.show_tooltips = False
    rec.look((0.0, 0, 0.2), 5.7, 22, 42)


def play(rec):
    rec.mouse = list(rec.point((0.9, -1.9, 0)))
    rec.step("Draw a border", "A closed ring of faces, here with Ctrl + click from corner to corner.",
             ["LMB", "Ctrl + LMB"])
    for k, cell in enumerate(((I0, J0), (I1, J0), (I1, J1), (I0, J1), (I0, J0 + 1))):
        yield from rec.move(rec.point(at(*cell)), 0.5)
        yield from rec.wait(0.15)
        rec.mods["ctrl"] = k > 0
        yield from rec.click("Ctrl + LMB" if k else "LMB", after=0.05)
        rec.mods["ctrl"] = False
        yield from rec.wait(0.1)
    yield from rec.wait(0.5)
    rec.step("Point inside and fill", "The fill starts from the face under the mouse and stops at the selected faces. "
             "No click needed.", ["Mouseover Fill Select"])
    yield from rec.move(rec.point(at(5, 5)), 0.7)
    yield from rec.wait(0.3)
    rec.run("iops.mesh_mouseover_fill_select", "Mouseover Fill Select")
    yield from rec.wait(1.4)
    rec.step("Add a loose part", "Without a border it takes everything that is connected, here the whole grip. The old "
             "selection stays.")
    yield from rec.move(rec.point((GRIP[0], GRIP[1], height(*GRIP) + 0.25 + LIFT)), 0.8)
    yield from rec.wait(0.3)
    rec.run("iops.mesh_mouseover_fill_select", "Mouseover Fill Select")
    yield from rec.wait(1.3)
    yield from rec.orbit(-30, 2.0)
    yield from rec.wait(0.7)
