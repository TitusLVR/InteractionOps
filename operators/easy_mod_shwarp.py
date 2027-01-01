import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
)


class IOPS_OT_Easy_Mod_Shwarp(bpy.types.Operator):
    """Select picked curve in curve modifier"""

    bl_idname = "iops.modifier_easy_shwarp"
    bl_label = "Easy Modifier - Shrinkwarp"
    bl_options = {"REGISTER", "UNDO"}

    shwarp_offset: FloatProperty(
        name="Offset",
        description="Offset factor",
        default=0.0,
        min=0.00,
        max=9999.0,
    )
    shwarp_method: EnumProperty(
        name="Mode",
        description="Mod",
        items=[
            ("NEAREST_SURFACEPOINT", "NEAREST_SURFACEPOINT", "", "", 0),
            ("PROJECT", "PROJECT", "", "", 1),
            ("NEAREST_VERTEX", "NEAREST_VERTEX", "", "", 2),
            ("TARGET_PROJECT", "TARGET_PROJECT", "", "", 3),
        ],
        default="PROJECT",
    )
    shwarp_use_vg: BoolProperty(
        name="Use vertex groups", description="Takes last one", default=False
    )

    transfer_normals: BoolProperty(
        name="Transfer Normals",
        description="Add mod to transfer normals from target object",
        default=False,
    )

    stack_location: EnumProperty(
        name="Mod location in stack",
        description="Where to put SWARP modifier?",
        items=[
            ("First", "First", "", "", 0),
            ("Last", "Last", "", "", 1),
            ("Before Active", "Before Active", "", "", 2),
            ("After Active", "After Active", "", "", 3),
        ],
        default="Last",
    )

    @classmethod
    def poll(cls, context):
        return (
            context.object
            and context.object.type == "MESH"
            and context.area.type == "VIEW_3D"
            and len(context.view_layer.objects.selected) >= 2
        )

    def _move_up(self, ob, mod, index):
        """Move `mod` up to `index`, or as far as the modifiers above let it."""
        for i in range(ob.modifiers.find(mod.name), index, -1):
            try:
                ob.modifiers.move(i, i - 1)
            except RuntimeError as e:
                self.report({"WARNING"}, f"{ob.name}: {mod.name} stays lower in the stack: {e}")
                break

    def execute(self, context):
        target = context.active_object
        objs = []

        for ob in context.view_layer.objects.selected:
            if ob.name != target.name and ob.type == "MESH":
                objs.append(ob)

        if objs and target:
            # print(objs)
            for ob in objs:
                if self.shwarp_use_vg and ob.vertex_groups[:] == []:
                    self.shwarp_use_vg = False
                    self.transfer_normals = False

                # Place in the stack; None: at the end (also when no modifier is active)
                active = ob.modifiers.active
                location = None
                if self.stack_location == "First":
                    location = 0
                elif active and self.stack_location == "Before Active":
                    location = ob.modifiers.find(active.name)
                elif active and self.stack_location == "After Active":
                    location = ob.modifiers.find(active.name) + 1

                if "iOps Shwarp" in ob.modifiers.keys():
                    continue
                    # mod = ob.modifiers['iOps Shwarp']
                    # mod.show_in_editmode = True
                    # mod.show_on_cage = True
                    # mod.target = target
                    # mod.offset = self.shwarp_offset
                    # mod.wrap_method = self.shwarp_method
                    # if self.shwarp_use_vg:
                    #     mod.vertex_group = ob.vertex_groups[0].name
                else:
                    mod = ob.modifiers.new("iOps Shwarp", type="SHRINKWRAP")
                    mod.show_in_editmode = True
                    mod.show_on_cage = True
                    mod.target = target
                    mod.offset = self.shwarp_offset
                    mod.wrap_method = self.shwarp_method
                    if self.shwarp_use_vg and ob.vertex_groups:
                        mod.vertex_group = ob.vertex_groups[0].name

                    if location is not None:
                        self._move_up(ob, mod, location)

                # Best settings for default Z projection, will use first group for snapping
                if self.shwarp_method == "PROJECT":
                    mod.use_project_z = True
                    mod.use_negative_direction = True
                    mod.use_positive_direction = True
                    if self.shwarp_use_vg and ob.vertex_groups:
                        mod.vertex_group = ob.vertex_groups[0].name

                if self.transfer_normals:
                    if "iOps Transfer Normals" not in ob.modifiers.keys():
                        mod = ob.modifiers.new(
                            "iOps Transfer Normals", type="DATA_TRANSFER"
                        )
                        mod.object = target
                        mod.use_loop_data = True
                        mod.data_types_loops = {"CUSTOM_NORMAL"}
                        mod.loop_mapping = "POLYINTERP_NEAREST"
                        if self.shwarp_use_vg and ob.vertex_groups:
                            mod.vertex_group = ob.vertex_groups[0].name
                        # Right behind the Shrinkwrap
                        self._move_up(ob, mod, ob.modifiers.find("iOps Shwarp") + 1)
                    else:
                        continue

        return {"FINISHED"}
