"""The links of the node pie on real nodes: every slot of the shipped rules is spawned on its active node and must
be wired into the input a user would pick by hand; spliced nodes must pass their main output on.

Run with an isolated user resource folder (the script refuses the real one, see ``_isolation.py``):
``BLENDER_USER_RESOURCES="$TEMP/iops_blender_res" blender --background --factory-startup --python-exit-code 1
--python <this>``.
"""

import os
import sys
import traceback

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _isolation import require_isolated_user_resources  # noqa: E402

require_isolated_user_resources()

ADDON = "InteractionOps"

# Input by spawned node; where it depends on the source, {source type: input, None: any other}.
GEOMETRY = {"GEOMETRY": "Geometry"}
INPUTS = {
    "GeometryNodeSetPosition": {**GEOMETRY, "VECTOR": "Position", None: "Selection"},
    "GeometryNodeTransform": {**GEOMETRY, None: "Translation"},
    "GeometryNodeJoinGeometry": GEOMETRY,
    "GeometryNodeSetMaterial": {**GEOMETRY, None: "Selection"},
    "GeometryNodeMergeByDistance": {**GEOMETRY, None: "Selection"},
    "GeometryNodeSubdivisionSurface": {"GEOMETRY": "Mesh", None: "Level"},
    "GeometryNodeSetShadeSmooth": {"GEOMETRY": "Mesh", None: "Selection"},
    "GeometryNodeInstanceOnPoints": {"GEOMETRY": "Points", None: "Selection"},
    "GeometryNodeStoreNamedAttribute": {**GEOMETRY, None: "Value"},
    "GeometryNodePointsToVertices": "Points",
    "GeometryNodeDeleteGeometry": GEOMETRY,
    "GeometryNodeProximity": {**GEOMETRY, None: "Sample Position"},
    "GeometryNodeAttributeStatistic": GEOMETRY,
    "GeometryNodeSwitch": "Switch",
    # a captured field gets an item of its own, named after its source
    "GeometryNodeCaptureAttribute": {**GEOMETRY, None: "<item>"},
    "ShaderNodeMath": "Value",
    "ShaderNodeVectorMath": "Vector",
    "ShaderNodeSeparateXYZ": "Vector",
    "ShaderNodeCombineXYZ": "X",
    "ShaderNodeMapRange": {"VECTOR": "Vector", "RGBA": "Vector", "ROTATION": "Vector", None: "Value"},
    "ShaderNodeMix": "A",
    "ShaderNodeOutputMaterial": "Surface",
    "ShaderNodeMixShader": {"SHADER": "Shader", None: "Factor"},
    "ShaderNodeAddShader": "Shader",
    "ShaderNodeValToRGB": "Factor",
    "ShaderNodeHueSaturation": "Color",
    "ShaderNodeBrightContrast": "Color",
    "ShaderNodeInvert": "Color",
    "ShaderNodeSeparateColor": "Color",
    "ShaderNodeBump": {"VECTOR": "Normal", None: "Height"},
    "ShaderNodeMapping": "Vector",
    "ShaderNodeTexNoise": "Vector",
    "ShaderNodeTexVoronoi": "Vector",
    "ShaderNodeTexImage": "Vector",
    "ShaderNodeNormalMap": "Color",
    "ShaderNodeClamp": "Value",
    "ShaderNodeFloatCurve": "Value",
    "ShaderNodeDisplacement": "Height",
}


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


def new_tree(kind):
    if kind == "GeometryNodeTree":
        return bpy.data.node_groups.new("Probe", kind)
    mat = bpy.data.materials.new("Probe")
    mat.use_nodes = True
    mat.node_tree.nodes.clear()
    return mat.node_tree


def spawn(tree, active, entry):
    """The operator's path without its context."""
    from InteractionOps.operators.node_pie import ops
    if isinstance(entry, str):
        entry = {"node": entry}
    new = tree.nodes.new(entry["node"])
    ops._apply_entry_props(new, entry, lambda kinds, text: None)
    ops.match_data_type(active, new, entry)
    plan = ops.plan_for(tree, active, new, entry)
    ops.apply_plan(tree, plan, active, new)
    return new


def links(tree):
    return {(k.from_node.name, k.from_socket.name, k.to_node.name, k.to_socket.name) for k in tree.links}


def test_every_default_slot_goes_into_the_data_input():
    from InteractionOps.utils import node_pie_rules as rules
    wrong, checked = [], 0
    for kind, table in rules.DEFAULTS.items():
        for idname, rule in table.items():
            if idname == rules.FALLBACK_KEY:
                continue
            for entry in filter(None, rule["slots"]):
                tree = new_tree(kind)
                active = tree.nodes.new(idname)
                new = spawn(tree, active, entry)
                found = [k for k in tree.links if k.to_node == new]
                if not found:       # a field node behind geometry, and the other way round
                    source = next(s for s in active.outputs if s.enabled and not s.hide)
                    assert source.type == "GEOMETRY" or entry["node"] == "GeometryNodeJoinGeometry", (idname, entry)
                    continue
                source, target = found[0].from_socket, found[0].to_socket
                want = INPUTS[entry["node"]]
                if isinstance(want, dict):
                    want = want.get(source.type, want.get(None))
                if want == "<item>":
                    want = source.name
                checked += 1
                if target.name != want or not target.enabled:
                    wrong.append((idname, source.name, entry["node"], target.name, want))
    assert checked > 300, checked
    assert not wrong, "\n".join(map(str, wrong))


def test_first_pair_of_mix_in_the_right_type():
    from InteractionOps.utils import node_pie_rules as rules
    tree = new_tree("ShaderNodeTree")
    image = tree.nodes.new("ShaderNodeTexImage")
    entry = next(e for e in rules.DEFAULTS["ShaderNodeTree"]["ShaderNodeTexImage"]["slots"]
                 if e["node"] == "ShaderNodeMix")
    mix = spawn(tree, image, entry)
    assert [s.type for s in mix.inputs if s.is_linked] == ["RGBA"]


def test_typed_nodes_take_the_type_of_their_source():
    """Mix, Map Range and Store Attribute arrive as Float: a vector would lose its components."""
    want = {"ShaderNodeMix": {"GeometryNodeInputPosition": "VECTOR", "ShaderNodeCombineXYZ": "VECTOR",
                              "FunctionNodeInputColor": "RGBA", "FunctionNodeAxisAngleToRotation": "ROTATION",
                              "GeometryNodeInputIndex": "VALUE"},
            "ShaderNodeMapRange": {"GeometryNodeInputPosition": "VECTOR", "FunctionNodeInputColor": "VECTOR",
                                   "FunctionNodeAxisAngleToRotation": "VECTOR", "GeometryNodeInputIndex": "VALUE"},
            "GeometryNodeStoreNamedAttribute": {"GeometryNodeInputPosition": "VECTOR", "FunctionNodeInputColor": "RGBA",
                                                "FunctionNodeAxisAngleToRotation": "ROTATION",
                                                "FunctionNodeCombineMatrix": "MATRIX",
                                                "GeometryNodeInputIndex": "INT", "FunctionNodeInputBool": "BOOLEAN"}}
    for idname, sources in want.items():
        for source, kind in sources.items():
            tree = new_tree("GeometryNodeTree")
            spawn(tree, tree.nodes.new(source), idname)
            found = list(tree.links)
            assert len(found) == 1 and found[0].is_valid, (idname, source, links(tree))
            assert found[0].to_socket.type == kind, (idname, source, found[0].to_socket.type)
    # a type set in the rule wins
    tree = new_tree("GeometryNodeTree")
    mix = spawn(tree, tree.nodes.new("GeometryNodeInputPosition"),
                {"node": "ShaderNodeMix", "props": {"data_type": "FLOAT"}})
    assert mix.data_type == "FLOAT"


def test_vector_goes_through_a_spliced_mix():
    tree = new_tree("GeometryNodeTree")
    pos, out = tree.nodes.new("GeometryNodeInputPosition"), tree.nodes.new("GeometryNodeSetPosition")
    tree.links.new(pos.outputs[0], out.inputs["Position"])
    for idname in ("ShaderNodeMix", "ShaderNodeMapRange"):
        new = spawn(tree, pos, idname)
        link = next(k for k in tree.links if k.from_node == new)
        assert link.from_socket.type == "VECTOR" and link.from_socket.enabled, (idname, links(tree))


def test_raycast_into_set_position_links_the_hit_position():
    from InteractionOps.utils import node_pie_rules as rules
    slots = rules.DEFAULTS["GeometryNodeTree"]["GeometryNodeRaycast"]["slots"]
    tree = new_tree("GeometryNodeTree")
    ray = tree.nodes.new("GeometryNodeRaycast")
    new = spawn(tree, ray, next(e for e in slots if e["node"] == "GeometryNodeSetPosition"))
    assert links(tree) == {(ray.name, "Hit Position", new.name, "Position")}, links(tree)


def test_captured_field_feeds_field_nodes():
    """Behind Capture Attribute a field node takes the captured item, a geometry node the geometry."""
    from InteractionOps.utils import node_pie_rules as rules
    slots = rules.DEFAULTS["GeometryNodeTree"]["GeometryNodeCaptureAttribute"]["slots"]
    for entry in filter(None, slots):
        tree = new_tree("GeometryNodeTree")
        cap = tree.nodes.new("GeometryNodeCaptureAttribute")
        cap.capture_items.new("VECTOR", "Position")
        new = spawn(tree, cap, entry)
        source = {k.from_socket.name for k in tree.links if k.to_node == new}
        want = "Geometry" if "GEOMETRY" in {s.type for s in new.inputs} else "Position"
        assert source == {want}, (entry["node"], links(tree))
        if entry["node"] in ("ShaderNodeMix", "ShaderNodeMapRange"):
            assert tree.links[0].to_socket.type == "VECTOR", entry["node"]
    # nothing captured yet: no link to the empty socket
    tree = new_tree("GeometryNodeTree")
    spawn(tree, tree.nodes.new("GeometryNodeCaptureAttribute"), "ShaderNodeMath")
    assert not tree.links, links(tree)


def test_splice_passes_the_color_on():
    for idname in ("ShaderNodeValToRGB", "ShaderNodeTexImage"):
        tree = new_tree("ShaderNodeTree")
        noise = tree.nodes.new("ShaderNodeTexNoise")
        mix = tree.nodes.new("ShaderNodeMixShader")
        tree.links.new(noise.outputs[0], mix.inputs[0])
        new = spawn(tree, noise, idname)
        got = links(tree)
        assert (new.name, "Color", mix.name, mix.inputs[0].name) in got and len(got) == 2, got


def test_splice_exact_type_still_wins_elsewhere():
    tree = new_tree("ShaderNodeTree")
    coord, old = tree.nodes.new("ShaderNodeTexCoord"), tree.nodes.new("ShaderNodeBsdfPrincipled")
    tree.links.new(coord.outputs["Generated"], old.inputs["Base Color"])
    new = spawn(tree, coord, "ShaderNodeTexNoise")
    assert (new.name, "Color", old.name, "Base Color") in links(tree), links(tree)


def test_splice_through_capture_attribute():
    """The field comes out of the item it went into; a second consumer shares it."""
    tree = new_tree("GeometryNodeTree")
    pos = tree.nodes.new("GeometryNodeInputPosition")
    a, b = tree.nodes.new("GeometryNodeSetPosition"), tree.nodes.new("ShaderNodeSeparateXYZ")
    tree.links.new(pos.outputs[0], a.inputs["Position"])
    tree.links.new(pos.outputs[0], b.inputs[0])
    cap = spawn(tree, pos, "GeometryNodeCaptureAttribute")
    assert links(tree) == {(pos.name, "Position", cap.name, "Position"), (cap.name, "Position", a.name, "Position"),
                           (cap.name, "Position", b.name, "Vector")}, links(tree)
    assert len(cap.capture_items) == 1 and cap.capture_items[0].data_type == "FLOAT_VECTOR"
    assert all(k.is_valid for k in tree.links)
    # geometry still goes straight through
    tree = new_tree("GeometryNodeTree")
    cube, out = tree.nodes.new("GeometryNodeMeshCube"), tree.nodes.new("GeometryNodeSetPosition")
    tree.links.new(cube.outputs[0], out.inputs[0])
    cap = spawn(tree, cube, "GeometryNodeCaptureAttribute")
    assert links(tree) == {(cube.name, "Mesh", cap.name, "Geometry"), (cap.name, "Geometry", out.name, "Geometry")}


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
