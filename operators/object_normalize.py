import bpy
import math
from mathutils import Quaternion, Vector
from bpy.props import BoolProperty, IntProperty


class IOPS_OT_object_normalize(bpy.types.Operator):
    """Normalize location,Rotation,Scale,Dimensions values"""

    bl_idname = "iops.object_normalize"
    is_bindable = True
    bl_label = "IOPS object normalize"
    bl_options = {"REGISTER", "UNDO"}

    precision: IntProperty(
        name="Precision",
        description="Digits after point",
        default=2,
        soft_min=0,
        soft_max=10,
    )
    location: BoolProperty(
        name="Trim location", description="Trim location values", default=True
    )
    rotation: BoolProperty(
        name="Trim rotation", description="Trim rotation values", default=True
    )

    dimensions: BoolProperty(
        name="Trim dimension", description="Trim dimension values", default=True
    )

    @classmethod
    def poll(self, context):
        return (
            context.area is not None
            and context.area.type == "VIEW_3D"
            and context.mode == "OBJECT"
            and len(context.view_layer.objects.selected) != 0
            and context.view_layer.objects.active is not None
            and (
                context.view_layer.objects.active.type == "MESH"
                or context.view_layer.objects.active.type == "EMPTY"
            )
        )

    def execute(self, context):
        selection = context.view_layer.objects.selected
        dg = bpy.context.evaluated_depsgraph_get()
        for ob in selection:
            if self.location:
                pos_x = round(ob.location.x, self.precision)
                pos_y = round(ob.location.y, self.precision)
                pos_z = round(ob.location.z, self.precision)
                ob.location.x = pos_x
                ob.location.y = pos_y
                ob.location.z = pos_z

            if self.rotation:
                # Other rotation modes are rounded as XYZ angles
                if ob.rotation_mode == "QUATERNION":
                    euler = ob.rotation_quaternion.to_euler()
                elif ob.rotation_mode == "AXIS_ANGLE":
                    angle, *axis = ob.rotation_axis_angle
                    euler = Quaternion(axis, angle).to_euler()
                else:
                    euler = ob.rotation_euler
                euler.x = math.radians(round(math.degrees(euler.x), self.precision))
                euler.y = math.radians(round(math.degrees(euler.y), self.precision))
                euler.z = math.radians(round(math.degrees(euler.z), self.precision))
                if ob.rotation_mode == "QUATERNION":
                    ob.rotation_quaternion = euler.to_quaternion()
                elif ob.rotation_mode == "AXIS_ANGLE":
                    axis, angle = euler.to_quaternion().to_axis_angle()
                    ob.rotation_axis_angle = (angle, *axis)

            if self.dimensions:
                # A size that would round to 0 stays as it is
                dim_x = round(ob.dimensions.x, self.precision) or ob.dimensions.x
                dim_y = round(ob.dimensions.y, self.precision) or ob.dimensions.y
                dim_z = round(ob.dimensions.z, self.precision) or ob.dimensions.z
                ob.dimensions = Vector((dim_x, dim_y, dim_z))
        dg.update()
        self.report({"INFO"}, "Object dimensions normalized")
        return {"FINISHED"}
