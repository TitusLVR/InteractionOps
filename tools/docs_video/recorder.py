"""Record an operator demo: a real Blender window, a real operator, scripted input.

Runs inside Blender (started by make.py with --enable-event-simulate). A story from stories/<name>.py
yields once per video frame; each frame is saved as a PNG plus a line in track.json with the pointer,
the pressed keys and the current step. compose.py draws the pointer and the keys on top afterwards.
"""
import importlib.util
import json
import math
import os
import sys
import time
import traceback

import bpy
from bpy_extras.view3d_utils import location_3d_to_region_2d
from mathutils import Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
FPS = 30
UI_SCALE = 1.5
DRAFT = int(os.environ.get("IOPS_VIDEO_DRAFT", "0"))     # N: keep only every Nth frame, for a storyboard


def ease(t):
    return t * t * (3.0 - 2.0 * t)


class Rec:
    def __init__(self, out_dir):
        self.out = out_dir
        self.win = bpy.context.window_manager.windows[0]
        self.area = next(a for a in self.win.screen.areas if a.type == "VIEW_3D")
        self.region = next(r for r in self.area.regions if r.type == "WINDOW")
        self.space = self.area.spaces.active
        self.rv3d = self.space.region_3d
        self.mouse = [0.0, 0.0]         # a story places it first thing in play()
        self.mods = {"ctrl": False, "shift": False, "alt": False}
        self.lmb = False
        self.chips = []         # [[label, first frame, last frame]]
        self.clicks = []        # [[frame, x, y]]
        self.steps = []         # [{"t": frame, "title": ..., "text": ..., "keys": [...]}]
        self.track = []
        self.frame = 0

    # --- input -------------------------------------------------------------
    def send(self, type_, value):
        self.win.event_simulate(type=type_, value=value,
                                x=int(self.region.x + self.mouse[0]),
                                y=int(self.region.y + self.mouse[1]), **self.mods)

    def point(self, co):
        """World position -> region pixels."""
        p = location_3d_to_region_2d(self.region, self.rv3d, Vector(co))
        return (p.x, p.y)

    def chip(self, label, frames=26):
        self.chips.append([label, self.frame, self.frame + frames])

    # --- building blocks, each one is a generator of frames ------------------
    def wait(self, seconds):
        for _ in range(max(1, round(seconds * FPS))):
            yield

    def move(self, target, seconds=0.7):
        """`target`: pixels, or a function of 0..1 returning pixels (a path)."""
        start = tuple(self.mouse)
        n = max(1, round(seconds * FPS))
        for i in range(1, n + 1):
            k = ease(i / n)
            if callable(target):
                self.mouse = list(target(k))
            else:
                self.mouse = [start[j] + (target[j] - start[j]) * k for j in (0, 1)]
            self.send("MOUSEMOVE", "NOTHING")
            yield

    def key(self, type_, label=None, after=0.7, **mods):
        self.chip(label or type_)
        self.mods.update(mods)
        self.send(type_, "PRESS")
        yield
        yield
        self.send(type_, "RELEASE")
        for m in mods:
            self.mods[m] = False
        yield from self.wait(after)

    def wheel(self, count, up=True, label="Ctrl + Wheel", every=0.22, after=0.5, **mods):
        self.mods.update(mods)
        self.chip(label, round(count * every * FPS) + 14)
        for _ in range(count):
            self.send("WHEELUPMOUSE" if up else "WHEELDOWNMOUSE", "PRESS")
            yield from self.wait(every)
        for m in mods:
            self.mods[m] = False
        yield from self.wait(after)

    def press(self, label="LMB"):
        self.chip(label)
        self.lmb = True
        self.clicks.append([self.frame, *self.mouse])
        self.send("LEFTMOUSE", "PRESS")
        yield
        yield

    def rmb(self, label="RMB", after=0.5, **mods):
        self.chip(label)
        self.mods.update(mods)
        self.clicks.append([self.frame, *self.mouse])
        self.send("RIGHTMOUSE", "PRESS")
        yield
        yield
        self.send("RIGHTMOUSE", "RELEASE")
        for m in mods:
            self.mods[m] = False
        yield from self.wait(after)

    def type(self, text, after=0.5):
        """Digits, one key cap per key."""
        names = {"0": "ZERO", "1": "ONE", "2": "TWO", "3": "THREE", "4": "FOUR", "5": "FIVE", "6": "SIX",
                 "7": "SEVEN", "8": "EIGHT", "9": "NINE", ".": "PERIOD", "-": "MINUS"}
        for ch in text:
            yield from self.key(names[ch], ch, after=0.25)
        yield from self.wait(after)

    def release(self):
        self.lmb = False
        self.send("LEFTMOUSE", "RELEASE")
        yield

    def click(self, label="LMB", after=0.5):
        yield from self.press(label)
        yield
        yield from self.release()
        yield from self.wait(after)

    def orbit(self, degrees, seconds, zoom=1.0):
        """Turn the view around the world Z axis."""
        rot, dist = self.rv3d.view_rotation.copy(), self.rv3d.view_distance
        n = round(seconds * FPS)
        for i in range(1, n + 1):
            k = ease(i / n)
            self.rv3d.view_rotation = Quaternion((0, 0, 1), math.radians(degrees) * k) @ rot
            self.rv3d.view_distance = dist * (1.0 + (zoom - 1.0) * k)
            yield

    def step(self, title, text, keys=()):
        self.steps.append({"t": self.frame, "title": title, "text": text, "keys": list(keys)})

    def run(self, op, label):
        """Start an operator ('iops.xxx') the way a menu or a hotkey does."""
        cat, name = op.split(".")
        self.chip(label, 40)
        with bpy.context.temp_override(window=self.win, area=self.area, region=self.region):
            result = getattr(getattr(bpy.ops, cat), name)("INVOKE_DEFAULT")
        if "RUNNING_MODAL" not in result and "FINISHED" not in result:
            raise RuntimeError(f"{op}: {result}")

    # --- view and capture -----------------------------------------------------
    def look(self, target, distance, azimuth, elevation, lens=65):
        self.space.lens = lens
        self.rv3d.view_perspective = "PERSP"
        self.rv3d.view_location = target
        self.rv3d.view_distance = distance
        self.rv3d.view_rotation = (Quaternion((0, 0, 1), math.radians(azimuth))
                                   @ Quaternion((1, 0, 0), math.radians(90 - elevation)))

    def capture(self):
        if DRAFT and self.frame % DRAFT:
            self.track.append({"m": [round(v, 1) for v in self.mouse], "lmb": self.lmb})
            self.frame += 1
            bpy.ops.wm.redraw_timer(type="DRAW_WIN_SWAP", iterations=1)
            return
        with bpy.context.temp_override(window=self.win, area=self.area, region=self.region):
            bpy.ops.screen.screenshot_area(filepath=os.path.join(self.out, f"f{self.frame:05d}.png"),
                                           check_existing=False)
        self.track.append({"m": [round(v, 1) for v in self.mouse], "lmb": self.lmb})
        self.frame += 1

    def save(self, meta):
        data = {"fps": FPS, "size": [self.area.width, self.area.height],
                "offset": [self.region.x - self.area.x, self.region.y - self.area.y],
                "frames": self.track, "chips": self.chips, "clicks": self.clicks, "steps": self.steps, **meta}
        with open(os.path.join(self.out, "track.json"), "w", encoding="utf-8") as f:
            json.dump(data, f)


def setup_ui():
    prefs = bpy.context.preferences
    prefs.view.ui_scale = UI_SCALE
    prefs.view.show_splash = False
    prefs.view.smooth_view = 0
    win = bpy.context.window_manager.windows[0]
    area = max((a for a in win.screen.areas if a.type == "VIEW_3D"), key=lambda a: a.width)
    region = next(r for r in area.regions if r.type == "WINDOW")
    with bpy.context.temp_override(window=win, area=area, region=region):
        bpy.ops.screen.screen_full_area(use_hide_panels=True)


def setup_theme():
    """Frigus Nox: the Blender theme and the add-on's own theme of the same name."""
    import _rna_xml as rna_xml
    from bl_ui.space_userpref import USERPREF_MT_interface_theme_presets as presets
    rna_xml.xml_file_run(bpy.context, os.path.join(HERE, "Frigus_Nox.xml"), presets.preset_xml_map,
                         secure_types=getattr(presets, "preset_xml_secure_types", None))
    theme = bpy.context.preferences.addons[os.path.basename(REPO)].preferences.iops_theme
    with open(os.path.join(REPO, "presets", "themes", "Frigus Nox.itheme"), encoding="utf-8") as f:
        for name, value in json.load(f).items():
            if hasattr(theme, name):
                try:
                    setattr(theme, name, value)
                except (TypeError, ValueError, AttributeError) as e:
                    print("theme:", name, e)


def setup_addon():
    """Readable at the width of a docs page: bigger HUD text and lines. The HUD sits at the right edge
    (HUD position preference) so that it never covers the model."""
    prefs = bpy.context.preferences.addons[os.path.basename(REPO)].preferences
    prefs.iops_stat = False
    setup_theme()
    theme = prefs.iops_theme
    theme.text_size_hud_header, theme.text_size_hud_key, theme.text_size_hud_label = 32, 27, 27
    theme.hud_mode = "right_center"
    theme.hud_anchor_offset_x = -40
    for p in theme.bl_rna.properties:
        if p.type == "FLOAT" and p.identifier.startswith(("point_size_", "line_width_")):
            setattr(theme, p.identifier, min(getattr(theme, p.identifier) * 1.5, p.hard_max))
    bpy.context.preferences.themes[0].view_3d.edge_width = 2


def setup_view():
    space = next(a for a in bpy.context.window_manager.windows[0].screen.areas
                 if a.type == "VIEW_3D").spaces.active
    for name in ("show_region_header", "show_region_tool_header", "show_region_toolbar",
                 "show_region_ui", "show_region_hud", "show_region_asset_shelf"):
        if hasattr(space, name):
            try:
                setattr(space, name, False)
            except (AttributeError, TypeError):
                pass
    space.show_gizmo_navigate = False
    space.overlay.show_text = False
    space.overlay.show_stats = False
    sh = space.shading
    sh.type = "SOLID"
    sh.color_type = "OBJECT"
    sh.show_cavity = True
    sh.cavity_type = "BOTH"
    sh.show_object_outline = True


def main():
    name, out_dir = sys.argv[sys.argv.index("--") + 1:][:2]
    sys.path.insert(0, os.path.join(REPO, "tests", "blender"))
    from _isolation import require_isolated_user_resources
    require_isolated_user_resources()
    sys.path.insert(0, os.path.dirname(REPO))
    bpy.ops.preferences.addon_enable(module=os.path.basename(REPO))

    sys.path.insert(0, os.path.join(HERE, "stories"))
    spec = importlib.util.spec_from_file_location("story", os.path.join(HERE, "stories", name + ".py"))
    story = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(story)
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj)
    setup_ui()
    setup_addon()
    state = {"phase": 0, "rec": None, "gen": None, "t0": time.time()}

    def tick():
        try:
            return advance()
        except Exception:
            traceback.print_exc()
            sys.stdout.flush()
            sys.stderr.flush()
            if state["rec"]:
                state["rec"].save({"error": True})
            os._exit(1)

    def advance():
        if state["phase"] < 2:          # let the full-screen area and the hidden regions settle
            if state["phase"] == 1:
                setup_view()
            state["phase"] += 1
            return 0.5
        if state["gen"] is None:
            rec = state["rec"] = Rec(out_dir)
            story.scene(rec)
            bpy.ops.ed.undo_push(message="Scene")     # what Ctrl + Z inside a tool falls back to
            state["gen"] = story.play(rec)
            return 0.3
        rec = state["rec"]
        if rec.track or state["phase"] == 3:
            rec.capture()
        state["phase"] = 3
        try:
            next(state["gen"])
        except StopIteration:
            rec.save(story.META)
            print(f"RECORDED {rec.frame} frames in {time.time() - state['t0']:.0f}s", flush=True)
            os._exit(0)
        return 0.001

    bpy.app.timers.register(tick, first_interval=0.5)


try:
    main()
except Exception:
    traceback.print_exc()
    sys.stderr.flush()
    os._exit(1)             # never leave a Blender window behind
