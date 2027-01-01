from kit import LIFT, edit, hide_cursor, obj_from, prism

META = {"op": "iops.mesh_cursor_bisect", "title": "Cursor Bisect", "poster": 0.53}
# An L-shaped block: profile in XZ, 2 deep in Y.
PROFILE = [(-1.6, 0.0), (1.6, 0.0), (1.6, 0.8), (-0.2, 0.8), (-0.2, 2.0), (-1.6, 2.0)]
Y0, Y1 = -1.0, 1.0


def scene(rec):
    edit(obj_from(prism(PROFILE, Y0, Y1), "Block", location=(0, 0, LIFT)), "EDGE")
    rec.look((0.45, 0.25, 0.8), 8.6, 30, 28)


def play(rec):
    rec.mouse = list(rec.point((1.4, -2.2, 0)))
    rec.step("Edit Mode, no selection needed", "The cut goes through the whole mesh, or only through selected faces.")
    yield from rec.wait(1.2)
    rec.step("Run Cursor Bisect", "The 3D cursor sticks to the face under the mouse and shows the cut line.",
             ["iOps Pie"])
    rec.run("iops.mesh_cursor_bisect", "iOps Pie › Cursor Bisect")
    yield from rec.wait(0.5)
    yield from rec.move(rec.point((0.9, Y0, 0.62)), 0.9)
    yield from rec.move(rec.point((-1.0, Y0, 1.8)), 1.1)
    yield from rec.move(rec.point((-0.35, Y0, 1.3)), 0.8)
    yield from rec.wait(0.4)

    rec.step("Cut", "Click to cut. The tool stays active, so keep cutting.", ["LMB"])
    yield from rec.move(rec.point((-0.9, Y0, 1.85)), 0.8)
    yield from rec.wait(0.3)
    yield from rec.click(after=0.8)

    rec.step("Snap to equal parts", "Ctrl + Wheel divides the edge under the mouse. The cut snaps to the points.",
             ["Ctrl + Wheel"])
    yield from rec.move(rec.point((0.6, Y0, 0.66)), 0.9)
    yield from rec.wheel(5, ctrl=True, after=0.4)
    yield from rec.move(rec.point((1.15, Y0, 0.66)), 0.7)
    yield from rec.move(rec.point((0.45, Y0, 0.66)), 0.8)

    rec.step("Cut at every point", "F turns on Fill Cut: one click cuts at all snap points of the edge.", ["F", "LMB"])
    yield from rec.key("F", after=0.9)
    yield from rec.click(after=0.9)
    yield from rec.key("F", after=0.4)
    yield from rec.wheel(5, up=False, ctrl=True, every=0.1, after=0.3)

    rec.step("Two parallel cuts", "B makes two cuts at once. Type the distance between them.", ["B", "0 - 9", "LMB"])
    yield from rec.move(rec.point((-1.5, Y0, 1.4)), 0.9)
    yield from rec.key("B", after=0.8)
    for key, label in (("BACK_SPACE", "Backspace"), ("TWO", "2"), ("FIVE", "5")):
        yield from rec.key(key, label, after=0.35)
    yield from rec.wait(0.5)
    yield from rec.click(after=0.9)

    rec.step("Finish", "Space keeps the cuts. Ctrl + Z inside the tool takes back the last one.", ["Space"])
    yield from rec.key("SPACE", "Space", after=0.6)
    hide_cursor()
    yield from rec.orbit(-35, 2.2)
    yield from rec.wait(1.0)
