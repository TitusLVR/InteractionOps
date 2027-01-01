"""Stories in other editors: a UV or a Shader Editor beside the 3D Viewport.

    def scene(rec):
        ...                                         # build the scene as usual
        editors.open(rec, "UV", 0.55)               # the UV Editor takes the left 55 %

    def play(rec):
        yield from editors.settle(rec)              # first thing: the window gets its size, nothing is recorded
        editors.frame_uv(rec, (0.5, 0.5), 800)      # the views are set here, not in scene()
        rec.mouse = list(rec.uv(0.2, 0.3))

The recorder's own viewport is full screen, and Blender does not split a full-screen area. So `open` makes a second
window of the same size without bars, splits that one, and turns the recorder into an `EditorRec`:
- `rec.mouse` and all positions are pixels of the whole window; events go to the editor under the pointer.
- `rec.uv(u, v)`, `rec.node(x, y)`, `rec.point(co)` give the position in the UV, node and 3D editor.
- `rec.run` starts an operator in the editor under the pointer, so move there first. `rec.hotkey` presses a real one.
- `rec.view`, `rec.editor`: the two areas.
"""
import ctypes
import os
import time
from ctypes import wintypes

import __main__ as recorder
import bmesh
import bpy
import numpy as np

SIZE = (1920, 1080)
EDITORS = {"UV": "UV", "SHADER": "ShaderNodeTree", "GEOMETRY": "GeometryNodeTree"}
NOISE = ("show_region_header", "show_region_tool_header", "show_region_toolbar", "show_region_ui",
         "show_region_hud", "show_region_asset_shelf", "show_region_footer")


def main_region(area):
    return next(r for r in area.regions if r.type == "WINDOW")


class EditorRec(recorder.Rec):
    """The recorder on a split window. Made by `open`, never directly."""
    ready = False

    def refresh(self):
        """Python keeps no valid areas over a window resize: look them up again."""
        self.win = bpy.context.window_manager.windows[-1]
        self.view = next(a for a in self.win.screen.areas if a.type == "VIEW_3D")
        self.editor = next(a for a in self.win.screen.areas if a.type in {"IMAGE_EDITOR", "NODE_EDITOR"})
        self.area, self.region = self.view, main_region(self.view)
        self.space = self.view.spaces.active
        self.rv3d = self.space.region_3d

    # --- input ---
    def send(self, type_, value, **more):
        self.win.event_simulate(type=type_, value=value, x=int(self.mouse[0]), y=int(self.mouse[1]),
                                **self.mods, **more)

    def under_mouse(self):
        x = self.mouse[0]
        return next(a for a in self.win.screen.areas
                    if a.x <= x < a.x + a.width and a.y <= self.mouse[1] < a.y + a.height)

    def override(self, area=None):
        area = area or self.under_mouse()
        return bpy.context.temp_override(window=self.win, screen=self.win.screen, area=area, region=main_region(area))

    def run(self, op, label, **props):
        cat, name = op.split(".")
        if label:
            self.chip(label, 40)
        with self.override():
            result = getattr(getattr(bpy.ops, cat), name)("INVOKE_DEFAULT", True, **props)
        if "RUNNING_MODAL" not in result and "FINISHED" not in result:
            raise RuntimeError(f"{op}: {result}")

    def hotkey(self, type_, label, after=0.5, **mods):
        """A real hotkey, modifier keys included."""
        yield from self.key(type_, label, after=after, **mods)

    def text(self, string, every=0.14, after=0.3):
        """Letters and digits typed into an open text field, Enter at the end."""
        names = {"0": "ZERO", "1": "ONE", "2": "TWO", "3": "THREE", "4": "FOUR", "5": "FIVE", "6": "SIX",
                 "7": "SEVEN", "8": "EIGHT", "9": "NINE", ".": "PERIOD", " ": "SPACE"}
        for ch in string:
            self.chip(ch)
            name = names.get(ch, ch.upper())
            self.send(name, "PRESS", unicode=ch)
            yield from self.wait(every)
            self.send(name, "RELEASE")
        yield from self.wait(0.15)
        yield from self.key("RET", "Enter", after=after)

    def hold(self, key, label, seconds=0.5):
        """Press and keep a modifier: hold("LEFT_ALT", "Alt"). `let_go` ends it."""
        self.mods[label.lower()] = True
        self.chip(label, round(seconds * recorder.FPS) + 10)
        self.send(key, "PRESS")
        yield from self.wait(seconds)

    def let_go(self, key, label):
        self.mods[label.lower()] = False
        self.send(key, "RELEASE")
        yield

    # --- positions, in pixels of the window ---
    def point(self, co):
        x, y = super().point(co)
        return (self.region.x + x, self.region.y + y)

    def _view2d(self, x, y):
        region = main_region(self.editor)
        px, py = region.view2d.view_to_region(x, y, clip=False)
        return (region.x + px, region.y + py)

    def uv(self, u, v):
        return self._view2d(u, v)

    def node(self, x, y):
        """`x`, `y` as in Node.location."""
        k = bpy.context.preferences.system.ui_scale
        return self._view2d(x * k, y * k)

    # --- capture ---
    def capture(self):
        if not self.ready:
            return
        draft = recorder.DRAFT and self.frame % recorder.DRAFT
        with bpy.context.temp_override(window=self.win, screen=self.win.screen):
            if draft:
                bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
            else:
                bpy.ops.screen.screenshot(filepath=os.path.join(self.out, f"f{self.frame:05d}.png"),
                                          check_existing=False)
        self.track.append({"m": [round(v, 1) for v in self.mouse], "lmb": self.lmb})
        self.frame += 1

    def save(self, meta):
        full = type("Full", (), {"x": 0, "y": 0, "width": self.win.width, "height": self.win.height})
        self.area = self.region = full
        super().save(meta)


def open(rec, kind="UV", share=0.5, side="LEFT"):
    """Second window: the editor `kind` takes `share` of it at `side` (LEFT or BOTTOM), the 3D Viewport the rest."""
    old = rec.space
    rec.kind, rec.share, rec.side = kind, share, side
    rec.old = {"shading": {k: getattr(old.shading, k) for k in
                           ("type", "color_type", "show_cavity", "cavity_type", "show_object_outline")}}
    rec.__class__ = EditorRec


def _resize(win):
    """Exactly SIZE inside the frame: Blender opens the window smaller than its parent."""
    user = ctypes.windll.user32
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def each(hwnd, _):
        pid = wintypes.DWORD()
        user.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        name = ctypes.create_unicode_buffer(64)
        user.GetClassNameW(hwnd, name, 64)
        if pid.value == os.getpid() and user.IsWindowVisible(hwnd) and "GHOST" in name.value:
            client = wintypes.RECT()
            user.GetClientRect(hwnd, ctypes.byref(client))
            found.append((hwnd, client.right, client.bottom))
        return True

    user.EnumWindows(each, 0)
    hwnd, w, h = next(f for f in found if f[1:] == (win.width, win.height))
    outer = wintypes.RECT()
    user.GetWindowRect(hwnd, ctypes.byref(outer))
    flags = 0x0004 | 0x0010                 # keep the order, do not take the focus
    user.SetWindowPos(hwnd, None, 60, 60, outer.right - outer.left - w + SIZE[0],
                      outer.bottom - outer.top - h + SIZE[1], flags)


def _pause(n=8):
    """Let Blender handle its own events. No redraw_timer here: it crashes while the screens change."""
    for _ in range(n):
        time.sleep(0.04)
        yield


def settle(rec):
    """Size and split the window, hide the noise. Call first in play()."""
    with bpy.context.temp_override(window=rec.win, area=rec.area, region=rec.region):
        bpy.ops.screen.screen_full_area(use_hide_panels=True)       # a full-screen area cannot open a window
    yield from _pause()
    win = bpy.context.window_manager.windows[0]
    area = max((a for a in win.screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width)
    with bpy.context.temp_override(window=win, screen=win.screen, area=area, region=main_region(area)):
        bpy.ops.wm.window_new()
    yield from _pause()
    _resize(bpy.context.window_manager.windows[-1])
    yield from _pause()
    win = bpy.context.window_manager.windows[-1]
    if (win.width, win.height) != SIZE:
        raise RuntimeError(f"window is {win.width} x {win.height}")
    area = win.screen.areas[0]
    bottom = rec.side == "BOTTOM"
    with bpy.context.temp_override(window=win, screen=win.screen, area=area, region=main_region(area)):
        bpy.ops.screen.area_split(direction="HORIZONTAL" if bottom else "VERTICAL", factor=rec.share)
    yield from _pause()
    win = bpy.context.window_manager.windows[-1]
    areas = sorted(win.screen.areas, key=lambda a: (a.x, a.y))
    areas[0].ui_type = EDITORS[rec.kind]
    yield from _pause()
    for a in win.screen.areas:
        space = a.spaces.active
        for name in NOISE:
            if hasattr(space, name):
                try:
                    setattr(space, name, False)
                except (AttributeError, TypeError):
                    pass
    rec.refresh()
    sp = rec.space
    for k, v in rec.old["shading"].items():
        setattr(sp.shading, k, v)
    sp.show_gizmo_navigate = False
    sp.overlay.show_text = sp.overlay.show_stats = False
    es = rec.editor.spaces.active
    if rec.kind == "UV":
        es.show_gizmo_navigate = False
    else:
        es.overlay.show_context_path = False
    _theme(rec)
    yield from _pause()
    rec.refresh()
    rec.ready = True


def split_off(rec, area, ui_type, factor):
    """One more area: `ui_type` in the upper `factor` of `area`. In play(), after settle()."""
    rec.ready = False
    old = [a.as_pointer() for a in rec.win.screen.areas]
    with rec.override(area):
        bpy.ops.screen.area_split(direction="HORIZONTAL", factor=1.0 - factor)
    yield from _pause()
    win = bpy.context.window_manager.windows[-1]
    new = next(a for a in win.screen.areas if a.as_pointer() not in old)
    other = min((a for a in win.screen.areas if a.x == new.x and a != new), key=lambda a: abs(a.y - new.y))
    max((new, other), key=lambda a: a.y).ui_type = ui_type
    yield from _pause()
    rec.refresh()
    for a in rec.win.screen.areas:
        if a.ui_type == ui_type:
            a.spaces.active.show_region_header = False
    yield from _pause()
    rec.refresh()
    rec.ready = True


def steady(rec, story):
    """Runs a story with Material Preview: while new shaders compile, no frames are taken."""
    def graph():
        tree = rec.editor.spaces.active.edit_tree
        return [n.name for n in tree.nodes], [(l.from_socket.as_pointer(), l.to_socket.as_pointer()) for l in tree.links]

    last = None
    for _ in story:
        now = graph()
        if now != last:
            rec.ready = False
            end = time.time() + (1.5 if last else 5.0)
            while time.time() < end or bpy.app.is_job_running("SHADER_COMPILATION"):
                time.sleep(0.03)
                yield
            rec.ready, last = True, now
        yield


def deselect():
    """Nothing selected and no active face, for a clean final view."""
    bpy.ops.mesh.select_all(action="DESELECT")
    me = bpy.context.object.data
    bm = bmesh.from_edit_mesh(me)
    bm.faces.active = None
    bmesh.update_edit_mesh(me)


def _theme(rec):
    """Lines that stay readable in a small video; the HUD goes to the top edge, above the UVs."""
    t = bpy.context.preferences.themes[0]
    v3 = t.view_3d
    v3.face_select = v3.face_mode_select = v3.editmesh_active = (0.0, 1.0, 0.72, 0.1)
    v3.edge_select = v3.edge_mode_select = (0.0, 1.0, 0.72)
    pie = t.user_interface.wcol_pie_menu
    pie.inner, pie.text, pie.text_sel = (0.07, 0.08, 0.10, 1.0), (1, 1, 1), (1, 1, 1)
    if rec.kind == "UV":
        ie = t.image_editor
        ie.wire_edit = (0.86, 0.88, 0.92)
        ie.vertex = (0.86, 0.88, 0.92)
        ie.edge_select = ie.vertex_select = (0.0, 1.0, 0.72)
        ie.face_select = ie.face_mode_select = ie.editmesh_active = (0.0, 1.0, 0.72, 0.2)
        ie.edge_width, ie.vertex_size = 3, 6
    iops = bpy.context.preferences.addons[os.path.basename(recorder.REPO)].preferences.iops_theme
    for p in iops.bl_rna.properties:
        if p.type == "FLOAT" and p.identifier.startswith(("point_size_", "line_width_")):
            setattr(iops, p.identifier, min(getattr(iops, p.identifier) * 1.7, p.hard_max))
    prefs = bpy.context.preferences.view
    prefs.pie_tap_timeout, prefs.pie_animation_timeout = 1000, 0    # a pie stays open, however slow a frame is
    iops.hud_mode, iops.hud_anchor_offset_x = "top_right", -24
    iops.help_corner = "top_left"


# --- views -------------------------------------------------------------------------------------------
def frame_uv(rec, center, pixels, image=None):
    """Put the UV position `center` in the middle; one UV unit is `pixels` wide. `image` shows in the background."""
    space = rec.editor.spaces.active
    if image:
        space.image = image
    width = space.image.size[0] if space.image else 256
    cursor = tuple(space.cursor_location)
    with rec.override(rec.editor):
        bpy.ops.image.view_zoom_ratio(ratio=pixels / width)
        space.cursor_location = center
        bpy.ops.image.view_center_cursor()
    space.cursor_location = cursor


def frame_nodes(rec, left, right, top):
    """Show the strip from `left` to `right` (Node.location units) with `top` at the upper edge."""
    region = main_region(rec.editor)
    k = bpy.context.preferences.system.ui_scale
    height = (right - left) * region.height / region.width
    for _ in range(3):              # the zoom is limited per step
        a = region.view2d.view_to_region(left * k, (top - height) * k, clip=False)
        b = region.view2d.view_to_region(right * k, top * k, clip=False)
        with rec.override(rec.editor):
            bpy.ops.view2d.zoom_border("EXEC_DEFAULT", xmin=a[0], ymin=a[1], xmax=b[0], ymax=b[1],
                                       wait_for_input=False)


def pan_nodes(rec, units, seconds):
    """Slide the node view sideways by `units` (Node.location units)."""
    n = max(1, round(seconds * recorder.FPS))
    full = units * (rec.node(1000, 0)[0] - rec.node(0, 0)[0]) / 1000
    done = 0
    for i in range(1, n + 1):
        to = round(full * recorder.ease(i / n))
        with rec.override(rec.editor):
            bpy.ops.view2d.pan("EXEC_DEFAULT", deltax=to - done, deltay=0)
        done = to
        yield


# --- textures ----------------------------------------------------------------------------------------
GLYPHS = {
    "A": "01110100011000111111100011000110001", "D": "11110100011000110001100011000111110",
    "E": "11111100001000011110100001000011111", "F": "11111100001000011110100001000010000",
    "I": "01110001000010000100001000010001110", "L": "10000100001000010000100001000011111",
    "N": "10001110011010110011100011000110001", "O": "01110100011000110001100011000101110",
    "R": "11110100011000111110101001001010001", "T": "11111001000010000100001000010000100",
    "U": "10001100011000110001100011000101110", "P": "11110100011000111110100001000010000",
    " ": "0" * 35,
}


def stencil(px, text, u, v, height, color):
    """Write `text` into a (rows, columns, 3) array; (u, v) is its lower left corner, all in UV units."""
    size = px.shape[0]
    dot = max(1, round(height * size / 7))
    x0, y0 = round(u * size), round(v * size)
    for n, ch in enumerate(text):
        bits = np.array([int(c) for c in GLYPHS[ch]], bool).reshape(7, 5)[::-1]
        big = bits.repeat(dot, 0).repeat(dot, 1)
        x = x0 + n * 6 * dot
        px[y0:y0 + big.shape[0], x:x + big.shape[1]][big] = color


def checker(size=1024, cells=8, stripe="ROW"):
    """Squares with an arrow each, every fourth row (or column) is orange. Returns the (size, size, 3) array."""
    y, x = np.mgrid[0:size, 0:size] * cells / size
    i, j = x.astype(int), y.astype(int)
    u, v = x - i - 0.5, y - j - 0.5
    light = (i + j) % 2 == 1
    px = np.where(light[..., None], (0.56, 0.60, 0.66), (0.30, 0.34, 0.41))
    row = (j if stripe == "ROW" else i) % 4 == 1
    px[row] = np.where(light[row][:, None], (0.90, 0.50, 0.12), (0.72, 0.36, 0.06))
    arrow = ((np.abs(u) < 0.25 - v) & (v > -0.02)) | ((np.abs(u) < 0.07) & (v > -0.25) & (v < 0.1))
    px[arrow] *= 0.62
    return px


def to_image(px, name="Checker"):
    size = px.shape[0]
    img = bpy.data.images.new(name, size, size)
    img.pixels.foreach_set(np.dstack((px, np.ones((size, size)))).astype(np.float32).ravel())
    img.update()
    img.pack()
    return img


def textured(ob, img):
    """A material with the image; the viewport shows it with color type TEXTURE."""
    mat = bpy.data.materials.new(img.name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.new("ShaderNodeTexImage")
    node.image = img
    mat.node_tree.nodes.active = node
    ob.data.materials.append(mat)
