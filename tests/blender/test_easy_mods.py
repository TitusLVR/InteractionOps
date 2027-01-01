"""Headless tests of the Easy Modifier operators and of Spline Type: Array Caps (modal keys driven on a stand-in),
Array Curve, Curve, Shwarp, and the type the Spline Type HUD shows.

Run with an isolated user resource folder (the script refuses the real one, see ``_isolation.py``):
``BLENDER_USER_RESOURCES="$TEMP/iops_blender_res" blender --background --factory-startup --python-exit-code 1
--python <this>``.
"""

import os
import sys
import traceback
from types import SimpleNamespace

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _isolation import require_isolated_user_resources  # noqa: E402

require_isolated_user_resources()

ADDON = "InteractionOps"


def enable_addon():
    repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    repo_parent = os.path.dirname(repo_root)
    if repo_parent not in sys.path:
        sys.path.insert(0, repo_parent)
    bpy.ops.preferences.addon_enable(module=ADDON)
    assert ADDON in bpy.context.preferences.addons, "addon not enabled"
    import InteractionOps
    loaded = os.path.dirname(os.path.abspath(InteractionOps.__file__))
    assert os.path.samefile(loaded, repo_root), f"addon loaded from {loaded}"


# --- fixtures -----------------------------------------------------------------------------------------------------

def reset():
    if bpy.context.object is not None and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)


def cube(name, x=0.0):
    me = bpy.data.meshes.new(name)
    h = 0.5
    me.from_pydata([(a, b, c) for a in (-h, h) for b in (-h, h) for c in (-h, h)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location.x = x
    return ob


def curve(name="Path", types=("POLY",)):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    for k, kind in enumerate(types):
        sp = cu.splines.new(kind)
        pts = sp.bezier_points if kind == "BEZIER" else sp.points
        pts.add(4 - len(pts))
        for i, p in enumerate(pts):
            p.co = (i, k, 0) if kind == "BEZIER" else (i, k, 0, 1)
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def select(*objs, active):
    bpy.context.view_layer.update()
    for ob in bpy.context.view_layer.objects:
        ob.select_set(ob in objs)
    bpy.context.view_layer.objects.active = active
    bpy.context.view_layer.update()


def view3d():
    win = bpy.context.window_manager.windows[0]
    area = next(a for a in win.screen.areas if a.type == "VIEW_3D")
    return {"window": win, "area": area, "region": next(r for r in area.regions if r.type == "WINDOW")}


def run(name, **props):
    with bpy.context.temp_override(**view3d()):
        return getattr(bpy.ops.iops, name)("EXEC_DEFAULT", **props)


def mods(ob):
    return [m.type for m in ob.modifiers]


def event(kind, value="PRESS", **kw):
    return SimpleNamespace(type=kind, value=value, shift=False, ctrl=False, alt=False, oskey=False,
                           mouse_x=0, mouse_y=0, mouse_region_x=0, mouse_region_y=0, **kw)


class StandIn:
    """An instance of operator class `cls` without Blender: its methods, bound here."""

    def __init__(self, cls):
        self._cls = cls
        self.reports = []

    def report(self, kinds, message):
        self.reports.append((set(kinds), message))

    def __getattr__(self, name):
        attr = getattr(self._cls, name)
        return attr.__get__(self) if hasattr(attr, "__get__") else attr


class Caps:
    """Easy Array Caps, started on a stand-in; its draw handlers are recorded."""

    def __init__(self, *objs, active):
        from InteractionOps.operators import easy_mod_array as module
        self.handlers = []
        module.safe_handler_add = lambda *a, **k: self.handlers.append(len(self.handlers) + 1) or self.handlers[-1]
        module.safe_handler_remove = lambda h, *a: self.handlers.remove(h) if h in self.handlers else None
        select(*objs, active=active)
        self.op = StandIn(module.IOPS_OT_Easy_Mod_Array_Caps)
        with bpy.context.temp_override(**view3d()):
            ctx = self.context()
            self.result = self.op.invoke(ctx, event("MOUSEMOVE"))

    @staticmethod
    def context():
        ctx = bpy.context
        return SimpleNamespace(object=ctx.object, area=ctx.area, region=ctx.region, scene=ctx.scene,
                               preferences=SimpleNamespace(addons={}),
                               window_manager=SimpleNamespace(modal_handler_add=lambda op: True))

    def key(self, kind):
        with bpy.context.temp_override(**view3d()):
            return self.op.modal(self.context(), event(kind))


# --- Array Caps ---------------------------------------------------------------------------------------------------

def test_caps_one_cap_is_the_start_cap():
    for axis, i in (("X", 0), ("Y", 1), ("Z", 2)):
        reset()
        mid, cap, path = cube("Mid"), cube("Cap", -2), curve()
        caps = Caps(mid, cap, path, active=mid)
        assert caps.key(axis) == {"RUNNING_MODAL"}
        want = 1.0 if axis == "Z" else -1.0
        assert abs(cap.location[i] - want) < 1e-5, (axis, cap.location[:])
        caps.key("F")
        caps.key("A")
        mod = mid.modifiers["CappedArray"]
        assert mod.start_cap == cap and mod.end_cap is None, (mod.start_cap, mod.end_cap)
        assert cap.name == "Mid_START_CAP", cap.name
        assert caps.key("RET") == {"FINISHED"} and not caps.handlers


def test_caps_two_caps():
    reset()
    mid, a, b = cube("Mid"), cube("A", -2), cube("B", 2)
    caps = Caps(mid, a, b, active=mid)
    start, end = caps.op.cap_objs
    caps.key("X")
    assert abs(start.location.x + 1) < 1e-5 and abs(end.location.x - 1) < 1e-5
    caps.key("A")
    mod = mid.modifiers["CappedArray"]
    assert (mod.start_cap, mod.end_cap) == (start, end)
    caps.key("F")
    assert (mod.start_cap, mod.end_cap) == (end, start)
    count = mod.count
    caps.key("NUMPAD_PLUS")
    assert mod.count == count + 1
    caps.key("NUMPAD_MINUS")
    assert mod.count == count


def test_caps_count_without_array_does_nothing():
    reset()
    mid, a, b = cube("Mid"), cube("A", -2), cube("B", 2)
    caps = Caps(mid, a, b, active=mid)
    for kind in ("NUMPAD_PLUS", "NUMPAD_MINUS"):
        assert caps.key(kind) == {"RUNNING_MODAL"}
    assert not mid.modifiers


def test_caps_without_a_cap_is_refused():
    reset()
    mid, c1, c2 = cube("Mid"), curve("C1"), curve("C2")
    caps = Caps(mid, c1, c2, active=mid)
    assert caps.result == {"CANCELLED"} and not caps.handlers, (caps.result, caps.handlers)


def test_caps_error_removes_the_hud():
    reset()
    mid, a, b = cube("Mid"), cube("A", -2), cube("B", 2)
    caps = Caps(mid, a, b, active=mid)
    assert caps.handlers
    bpy.data.objects.remove(a)
    try:
        caps.key("X")
    except ReferenceError:
        pass
    else:
        raise AssertionError("expected an error from the removed cap")
    assert not caps.handlers, "HUD draw handler left behind"


# --- Array Curve / Curve ------------------------------------------------------------------------------------------

def test_array_curve_on_a_bare_mesh():
    reset()
    ob, path = cube("Ob"), curve()
    select(ob, path, active=ob)
    assert run("modifier_easy_array_curve") == {"FINISHED"}
    assert mods(ob) == ["ARRAY", "CURVE"]
    assert ob.modifiers[0].curve == path and ob.modifiers[1].object == path
    select(ob, active=ob)
    assert run("modifier_easy_array_curve") == {"FINISHED"}
    assert bpy.context.view_layer.objects.active == path


def test_array_curve_keeps_other_modifiers():
    reset()
    ob, path = cube("Ob"), curve()
    ob.modifiers.new("Bevel", "BEVEL")
    select(ob, path, active=ob)
    assert run("modifier_easy_array_curve") == {"FINISHED"}
    assert mods(ob) == ["BEVEL", "ARRAY", "CURVE"], mods(ob)
    assert ob.modifiers[1].fit_type == "FIT_CURVE" and ob.modifiers[1].curve == path
    other = curve("Other")
    select(ob, other, active=ob)
    run("modifier_easy_array_curve")
    assert mods(ob) == ["BEVEL", "ARRAY", "CURVE"], mods(ob)
    assert ob.modifiers[1].curve == other and ob.modifiers[2].object == other


def test_array_curve_reuses_an_array_and_adds_the_curve():
    reset()
    ob, path = cube("Ob"), curve()
    ob.modifiers.new("Mine", "ARRAY")
    select(ob, path, active=ob)
    run("modifier_easy_array_curve")
    assert mods(ob) == ["ARRAY", "CURVE"], mods(ob)
    assert ob.modifiers[0].name == "Mine" and ob.modifiers[0].curve == path
    assert ob.modifiers[1].object == path
    reset()
    ob, path = cube("Ob"), curve()
    ob.modifiers.new("Mine", "ARRAY")
    select(ob, path, active=ob)
    run("modifier_easy_array_curve", add_curve_mod=False, use_array_fit_curve=False)
    assert mods(ob) == ["ARRAY"] and ob.modifiers[0].fit_type == "FIXED_COUNT"


def test_array_curve_and_curve_report_when_nothing_is_done():
    for name in ("modifier_easy_array_curve", "modifier_easy_curve"):
        reset()
        a, b = cube("A"), cube("B", 2)
        select(a, b, active=a)
        assert run(name) == {"CANCELLED"}, name
        select(a, active=a)
        assert run(name) == {"CANCELLED"}, name


def test_curve():
    reset()
    ob, path = cube("Ob"), curve()
    ob.modifiers.new("Bevel", "BEVEL")
    select(ob, path, active=ob)
    assert run("modifier_easy_curve") == {"FINISHED"}
    assert mods(ob) == ["BEVEL", "CURVE"], mods(ob)
    other = curve("Other")
    select(ob, other, active=ob)
    run("modifier_easy_curve")
    assert mods(ob) == ["BEVEL", "CURVE"] and ob.modifiers[1].object == other
    run("modifier_easy_curve", Replace_Curve_Modifier=False)
    assert mods(ob) == ["BEVEL", "CURVE", "CURVE"]
    select(ob, active=ob)
    assert run("modifier_easy_curve") == {"FINISHED"}
    assert bpy.context.view_layer.objects.active == other


# --- Shwarp -------------------------------------------------------------------------------------------------------

def shwarp(names, active, location, **props):
    reset()
    ob, target = cube("Ob"), cube("Target", 3)
    for n in names:
        ob.modifiers.new(n, "BEVEL")
    if active is not None:
        ob.modifiers.active = ob.modifiers[active]
    select(ob, target, active=target)
    assert run("modifier_easy_shwarp", stack_location=location, **props) == {"FINISHED"}
    short = {"iOps Shwarp": "S", "iOps Transfer Normals": "N"}
    return "".join(short.get(m.name, m.name) for m in ob.modifiers)


def test_shwarp_place_in_the_stack():
    for location, one, two in (("First", "Sabc", "SNabc"), ("Last", "abcS", "abcSN"),
                               ("Before Active", "aSbc", "aSNbc"), ("After Active", "abSc", "abSNc")):
        got = shwarp("abc", 1, location)
        assert got == one, (location, got)
        got = shwarp("abc", 1, location, transfer_normals=True)
        assert got == two, (location, got)
    assert shwarp("abc", 2, "After Active") == "abcS"
    assert shwarp("abc", 0, "Before Active") == "Sabc"


def test_shwarp_on_an_object_without_modifiers():
    for location in ("First", "Last", "Before Active", "After Active"):
        assert shwarp("", None, location, transfer_normals=True) == "SN", location


# --- Spline Type --------------------------------------------------------------------------------------------------

def test_spline_type_shows_the_selected_splines():
    from InteractionOps.operators import curve_spline_type as module
    module.safe_handler_add = lambda *a, **k: None

    def shown(*chosen):
        reset()
        ob = curve(types=("POLY", "BEZIER", "NURBS", "POLY"))
        select(ob, active=ob)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.curve.select_all(action="DESELECT")
        for i, sp in enumerate(ob.data.splines):
            if i in chosen:
                if sp.type == "BEZIER":
                    sp.bezier_points[1].select_control_point = True
                else:
                    sp.points[1].select = True
        ob.data.splines.active = ob.data.splines[0]
        op = StandIn(module.IOPS_OT_CurveSplineType)
        with bpy.context.temp_override(**view3d()):
            ctx = Caps.context()
            ctx.view_layer = bpy.context.view_layer
            ctx.objects_in_mode_unique_data = bpy.context.objects_in_mode_unique_data
            assert op.invoke(ctx, event("MOUSEMOVE")) == {"RUNNING_MODAL"}
        rows = [p for section in op._hud.param_sections for p in section.params]
        return next(p for p in rows if p.name.startswith("Spline Type")).value_text()

    assert shown(0) == "POLY"
    assert shown(1) == "BEZIER", shown(1)
    assert shown(2) == "NURBS"
    assert shown(0, 3) == "POLY"
    assert shown(1, 2) == "Mixed"


def main():
    enable_addon()
    failed = 0
    for name, fn in sorted(globals().items()):
        if not name.startswith("test_") or not callable(fn):
            continue
        try:
            fn()
            print(f"PASS {name}")
        except Exception:
            failed += 1
            print(f"FAIL {name}")
            traceback.print_exc()
    print(f"{failed} failed")
    sys.stdout.flush()
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
