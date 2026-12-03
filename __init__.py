# ruff: noqa: I001 — import order is intentional here: thematic grouping,
# and the .operators.modifiers descriptor import sequence defines the
# REGISTRY (grid icon) order. Do not auto-sort.
import bpy
import json
import os

from .operators.hotkeys.load_hotkeys import (
    IOPS_OT_LoadUserHotkeys,
    IOPS_OT_LoadDefaultHotkeys,
)
from .operators.hotkeys.save_hotkeys import IOPS_OT_SaveUserHotkeys

from .operators.preferences.io_addon_preferences import (
    IOPS_OT_SaveAddonPreferences,
    IOPS_OT_LoadAddonPreferences,
)
from .operators.preferences.io_theme import (
    IOPS_OT_ThemeSaveAs,
    IOPS_OT_ThemeSave,
    IOPS_OT_ThemeDelete,
    IOPS_OT_ThemeOpenFolder,
    ensure_default_presets as _ensure_default_theme_presets,
)

from .operators.align_origin_to_normal import IOPS_OT_AlignOriginToNormal
from .operators.mouseover_fill_select import IOPS_MouseoverFillSelect
from .operators.materials_from_textures import IOPS_OT_MaterialsFromTextures
from .operators.cursor_origin.mesh import IOPS_OT_CursorOrigin_Mesh
from .operators.curve_spline_type import IOPS_OT_CurveSplineType
from .operators.curve_subdivide import IOPS_OT_CurveSubdivide
from .operators.grid_from_active import IOPS_OT_ToGridFromActive
from .operators.iops import IOPS_OT_Main
from .operators.library_reload import IOPS_OT_Reload_Libraries
from .operators.instance_collection_append import (
    IOPS_OT_Instance_Collection_Append,
    IOPS_OT_Scan_Source_Collections,
    IOPS_UL_SourceCollectionsList,
    IOPS_OT_Select_All_Collections,
)
from .operators.image_reload import IOPS_OT_Reload_Images
from .operators.maya_isolate import IOPS_OT_MayaIsolate
from .operators.split_screen_area import IOPS_OT_SwitchScreenArea
from .operators.outliner_collection_ops import (
    IOPS_OT_Collections_Include,
    IOPS_OT_Collections_Exclude,
    IOPS_OT_Collections_Remove_Keep_Objects,
    IOPS_OT_Collections_Group_Duplicates,
    IOPS_OT_Object_Move_To_Active_Collection,
    IOPS_OT_Object_Move_To_Scene_Collection,
    IOPS_OT_Collection_Activate_By_Object,
    IOPS_OT_Collection_Select_Objects,
    IOPS_OT_Collections_Cleanup_Empty,
)

if bpy.app.version[0] < 3:
    from .operators.split_screen_area import IOPS_OT_SplitScreenArea
else:
    from .operators.split_screen_area_new import IOPS_OT_SplitScreenArea

from .operators.mesh_convert_selection import (
    IOPS_OT_ToEdges,
    IOPS_OT_ToFaces,
    IOPS_OT_ToVerts,
)

from .operators.modes import (
    IOPS_OT_ESC,
    IOPS_OT_F1,
    IOPS_OT_F2,
    IOPS_OT_F3,
    IOPS_OT_F4,
    IOPS_OT_F5,
)

from .operators.ui_toggles import (
    IOPS_OT_HelpToggleMarker,
    IOPS_OT_HudParamsToggleMarker,
)

from .operators.object_align_to_face import IOPS_OT_AlignObjectToFace
from .operators.object_match_transform_active import IOPS_OT_MatchTransformActive
from .operators.mesh_to_grid import IOPS_OT_mesh_to_grid
from .operators.mesh_copy_edges_length import IOPS_MESH_OT_CopyEdgesLength
from .operators.mesh_copy_edges_angle import IOPS_MESH_OT_CopyEdgesAngle
from .operators.drag_snap import IOPS_OT_DragSnap
from .operators.drag_snap_uv import IOPS_OT_DragSnapUV
from .operators.uv_info import IOPS_OT_UVInfoRect
from .operators.uv_visual_cursor import IOPS_OT_VisualCursorUV
from .operators.drag_snap_cursor import IOPS_OT_DragSnapCursor
from .operators.iops_cursor import IOPS_OT_CursorPlace
from .operators import iops_cursor as _iops_cursor
from .operators.object_normalize import IOPS_OT_object_normalize
from .operators.object_replace import IOPS_OT_Object_Replace
from .operators.object_rotate import (
    IOPS_OT_object_rotate_MX,
    IOPS_OT_object_rotate_MY,
    IOPS_OT_object_rotate_MZ,
    IOPS_OT_object_rotate_X,
    IOPS_OT_object_rotate_Y,
    IOPS_OT_object_rotate_Z,
)
from .operators.object_auto_smooth import (
    IOPS_OT_AutoSmooth,
    IOPS_OT_ClearCustomNormals,
    IOPS_OT_RelinkEssentials,
    IOPS_OT_Object_Shade,
    IOPS_OT_Object_Auto_Smooth_Toggle,
)
from .operators.object_change_scale import IOPS_OT_ChangeScale

from .operators.object_three_point_rotation import IOPS_OT_ThreePointRotation
from .operators.object_visual_origin import IOPS_OT_VisualOrigin
from .operators.mesh_quick_snap import IOPS_OT_Mesh_QuickSnap

from .operators.save_load_space_data import IOPS_OT_LoadSpaceData, IOPS_OT_SaveSpaceData

from .prefs.addon_preferences import IOPS_AddonPreferences
from .prefs.theme import classes as _theme_classes
from .prefs.node_pie_prefs import classes as _node_pie_prefs_classes
from .prefs.addon_properties import IOPS_AddonProperties
from .prefs.addon_properties import IOPS_SceneProperties, IOPS_CollectionItem, IOPS_ExecutorScriptItem, IOPS_WidgetListItem, IOPS_RenameSettings, IOPS_WidgetDataKV, IOPS_WidgetDataBlock

from .operators.assign_vertex_color import (
    IOPS_OT_VertexColorAssign,
    IOPS_OT_VertexColorAlphaAssign,
    IOPS_OT_VertexColorChannel,
)
from .operators.mesh_vertex_paint import (IOPS_OT_MeshVertexPaint, IOPS_OT_MeshVertexColorFilter,
                                          IOPS_OT_MeshVertexPaintColor)
from .operators.object_color import (
    IOPS_OT_ObjectColor_Apply,
    IOPS_OT_ObjectColor_CopyFromActive,
    IOPS_OT_ObjectColor_ApplyRecent,
)
from .ui.iops_object_color_panel import IOPS_PT_Object_Color_Panel
from .ui.iops_uv_panel import IOPS_PT_UV_Panel
from .operators.object_drop_it import IOPS_OT_Drop_It
from .operators.object_kitbash_grid import IOPS_OT_KitBash_Grid
from .operators.align_between_two import IOPS_OT_Align_between_two

from .ui.iops_tm_panel import (
    IOPS_OT_edit_origin,
    IOPS_OT_transform_orientation_create,
    IOPS_OT_transform_orientation_cleanup,
    IOPS_OT_transform_orientation_delete,
    IOPS_OT_homonize_uvmaps_names,
    IOPS_OT_uvmaps_cleanup,
    IOPS_PT_TPS_Panel,
    IOPS_PT_TM_Panel,
    IOPS_OT_Call_TPS_Panel,
    IOPS_OT_Call_TM_Panel,
    IOPS_PT_Collection_Append_Panel,
    IOPS_OT_Call_Collection_Append_Panel,
    IOPS_PT_VCol_Panel,
)

from .ui.iops_data_panel import IOPS_PT_DATA_Panel, IOPS_OT_Call_Data_Panel
from .ui.iops_mod_window import IOPS_OT_Modifier_Window
from .ui.iops_modifiers_panel import (
    IOPS_PT_Modifiers_Panel,
    IOPS_OT_Call_Modifiers_Panel,
)
# iOps Materials panel (operators/materials + ui/iops_materials_panel.py)
from .operators import materials as _materials
from .ui import iops_materials_panel as _materials_panel
from .ui import iops_materials_shelf as _materials_shelf
from .ui import materials_shelf as _material_strip
from .ui.materials_shelf import events as _material_strip_events

# iOps Modifiers module: descriptor files register themselves into
# iops_mod_registry.REGISTRY on import; tool modules carry the operators.
from .operators.modifiers import (
    iops_mod_registry,
    iops_mod_bevel, iops_mod_boolean, iops_mod_mirror, iops_mod_array,  # noqa: F401
    iops_mod_solidify, iops_mod_subsurf, iops_mod_screw, iops_mod_weld,  # noqa: F401
    iops_mod_triangulate, iops_mod_decimate, iops_mod_remesh,  # noqa: F401
    iops_mod_wireframe, iops_mod_curve, iops_mod_lattice,  # noqa: F401
    iops_mod_simple_deform, iops_mod_displace, iops_mod_shrinkwrap,  # noqa: F401
    iops_mod_weighted_normal,  # noqa: F401
    iops_mod_stack, iops_mod_sort, iops_mod_cleanup, iops_mod_sync_vis,
    iops_mod_pick_target, iops_mod_select_users,
    iops_mod_safe_apply, iops_mod_list, iops_mod_defaults,
    iops_mod_adaptive_decimate, iops_mod_collapse_stack, iops_mod_iron,
)

_modifiers_classes = (
    iops_mod_list.IOPS_MT_ModGridAdd,
    iops_mod_list.IOPS_OT_ModGridListAdd,
    iops_mod_list.IOPS_OT_ModGridListAction,
    iops_mod_list.IOPS_MT_ModSaveDefaultSlot,
    iops_mod_list.IOPS_OT_ModSaveSlotDefault,
    iops_mod_registry.IOPS_OT_ModGridClick,
    iops_mod_stack.IOPS_OT_ModStackAction,
    iops_mod_stack.IOPS_OT_ModGroupToggle,
    iops_mod_sort.IOPS_OT_ModSortStack,
    iops_mod_sort.IOPS_MT_ModSortAddHead,
    iops_mod_sort.IOPS_MT_ModSortAddTail,
    iops_mod_sort.IOPS_OT_ModSortListAdd,
    iops_mod_sort.IOPS_OT_ModSortListAction,
    iops_mod_cleanup.IOPS_OT_ModCleanup,
    iops_mod_sync_vis.IOPS_OT_ModSyncVis,
    iops_mod_select_users.IOPS_OT_ModSelectTargetUsers,
    iops_mod_pick_target.IOPS_OT_ModPickTarget,
    iops_mod_safe_apply.IOPS_OT_ModSafeApplyTransform,
    iops_mod_adaptive_decimate.IOPS_OT_ModAdaptiveDecimate,
    iops_mod_iron.IOPS_OT_ModIron,
    iops_mod_collapse_stack.IOPS_OT_ModCollapseStack,
)

from .ui.iops_pie_split import (
    IOPS_OT_Split_Area_Pie_1,
    IOPS_OT_Split_Area_Pie_2,
    IOPS_OT_Split_Area_Pie_3,
    IOPS_OT_Split_Area_Pie_4,
    IOPS_OT_Split_Area_Pie_6,
    IOPS_OT_Split_Area_Pie_7,
    IOPS_OT_Split_Area_Pie_8,
    IOPS_OT_Split_Area_Pie_9,
    IOPS_MT_Pie_Split,
    IOPS_OT_Call_Pie_Split,
)

from .ui.iops_pie_shading import (
    IOPS_OT_Apply_Shading_Preset,
    IOPS_MT_Pie_Shading,
    IOPS_OT_Call_Pie_Shading,
)

from .ui.iops_pie_snap_combos import (
    IOPS_MT_Pie_Snap_Combos,
    IOPS_OT_Call_Pie_Snap_Combos,
)
from .ui.iops_pie_falloff import (IOPS_MT_Falloff_More, IOPS_MT_Pie_Falloff,
                                  IOPS_OT_Call_Pie_Falloff)

from .ui.iops_pie_menu import IOPS_MT_Pie_Menu, IOPS_OT_Call_Pie_Menu
from .ui.iops_pie_external import IOPS_MT_Pie_External, IOPS_OT_Call_Pie_External
from .ui.iops_pie_node import IOPS_MT_Pie_Node, IOPS_OT_Call_Pie_Node
from .ui.iops_pie_uv_align import IOPS_MT_Pie_UV_Align, IOPS_OT_UV_Call_Pie_Align
from .operators.uv_align_contextual import IOPS_OT_UV_Align_Contextual
from .operators.open_asset_in_current_blender import IOPS_OT_OpenAssetInCurrentBlender

# IOPS Library (ported asset-library workflow)
from .operators.library.library_refresh import (
    IOPS_OT_LibraryFindMaster,
    IOPS_OT_LibraryRefresh,
)
from .operators.library.library_insert import IOPS_OT_LibraryInsertAsset
from .operators.library.library_remove import IOPS_OT_LibraryRemoveAsset
from .operators.library.library_publish import IOPS_OT_LibraryPublish
from .operators.library.library_popup import IOPS_OT_LibraryPopup
from .ui.iops_pie_edit import (
    IOPS_MT_Pie_Edit,
    IOPS_OT_Call_Pie_Edit,
    IOPS_MT_Pie_Edit_Modes,
    IOPS_OT_Set_Empty_Size,
    IOPS_OT_Set_Empty_Display,
    IOPS_OT_Copy_Empty_Size_From_Active,
    IOPS_OT_ReloadEmptyReferenceImage,
    IOPS_OT_Reload_Instance_Library,
    IOPS_OT_EditPieOperatorSearch,
)
from .operators.z_ops import (
    Z_OT_GrowLoop,
    Z_OT_ShrinkLoop,
    Z_OT_GrowRing,
    Z_OT_ShrinkRing,
    Z_OT_SelectBoundedLoop,
    Z_OT_SelectBoundedRing,
    Z_OT_EdgeEq,
    Z_OT_EdgeLineUp,
    Z_OT_ContextDelete,
    Z_OT_PutOn,
    Z_OT_Mirror,
    Z_OT_EdgeConnect,
)

from .operators.easy_mod_curve import IOPS_OT_Easy_Mod_Curve
from .operators.easy_mod_array import (
    IOPS_OT_Easy_Mod_Array_Caps,
    IOPS_OT_Easy_Mod_Array_Curve,
)
from .operators.object_radial_array import IOPS_OT_Object_Radial_Array
from .operators import object_radial_array as _radial_array
from .operators.object_mirror_rotate import IOPS_OT_Object_Mirror_Rotate
from .operators.object_aligner import IOPS_OT_Object_Aligner
from .operators.easy_mod_shwarp import IOPS_OT_Easy_Mod_Shwarp
from .operators.bevel_edge_data import (
    IOPS_OT_BevelEdgeDataFix,
    IOPS_OT_PinUnwrapBevel,
)
from .operators.object_name_from_active import IOPS_OT_Object_Name_From_Active, IOPS_OT_Object_Name_From_Active_Apply
from .operators.object_search_rename import IOPS_OT_Object_Search_Rename
from .operators.object_select_similar_name import IOPS_OT_SelectSimilarName
from .operators.object_select_booleans import (
    classes as _select_booleans_classes,
    draw_select_menu as draw_select_booleans_menu,
)

from .operators.object_uvmaps_cleaner import (
    IOPS_OT_Clean_UVMap_0,
    IOPS_OT_Clean_UVMap_1,
    IOPS_OT_Clean_UVMap_2,
    IOPS_OT_Clean_UVMap_3,
    IOPS_OT_Clean_UVMap_4,
    IOPS_OT_Clean_UVMap_5,
    IOPS_OT_Clean_UVMap_6,
    IOPS_OT_Clean_UVMap_7,
)

from .operators.object_uvmaps_add_remove import (
    IOPS_OT_Add_UVMap,
    IOPS_OT_Remove_UVMap_by_Active_Name,
    IOPS_OT_Active_UVMap_by_Active,
    IOPS_OT_Active_UVMap_by_Active_Name,
    IOPS_OT_Rename_UVMap_by_Active_Name,
    IOPS_OT_Sort_UVMaps_by_Name,
)

from .operators.executor import (
    IOPS_OT_Executor,
    IOPS_PT_ExecuteList,
    IOPS_OT_Call_MT_Executor,
)
from .operators.widgets_panel import classes as _widgets_panel_classes
from .operators.uv_image_slots import classes as _uv_image_slots_classes
from .operators.purge_widget_data import classes as _purge_widget_data_classes
from .operators.render_asset_thumbnail import IOPS_OT_RenderAssetThumbnail
from .operators.run_text import IOPS_OT_RunText
from .operators.ui_prop_switch import (
    IOPS_OT_ActiveObject_Scroll_UP,
    IOPS_OT_ActiveObject_Scroll_DOWN,
)
from .operators.snap_combos import IOPS_OT_SetSnapCombo


from .utils.functions import (register_keymaps, unregister_keymaps,
                               fix_old_keymaps, merge_missing_defaults,
                               build_bindable_defaults,
                               register_ui_toggle_keymaps)

# Hotkeys
from .prefs.hotkeys_default import keys_default as keys_default

# Preferences
from .operators.preferences.io_addon_preferences import load_iops_preferences

# IOPS Statistics
from .utils.draw_stats import draw_iops_statistics

# IOPS UV Channel Hop
from .operators.mesh_uv_channel_hop import IOPS_OT_Mesh_UV_Channel_Hop

# IOPS Edge bisect with cursor
from .operators.mesh_cursor_bisect import IOPS_OT_Mesh_Cursor_Bisect
from .operators.mesh_quick_connect import IOPS_OT_Mesh_Quick_Connect
from .operators.mesh_to_tris_to_quad import IOPS_OT_MeshToTrisToQuads
from .operators.mesh_straight_bevel import IOPS_OT_straight_bevel
from .operators.mesh_inset import IOPS_OT_inset
from .operators.mesh_edge_slide import IOPS_OT_edge_slide
from .operators.mesh_shear import IOPS_OT_mesh_shear
from .operators.mesh_hinge import IOPS_OT_mesh_hinge
from .operators.falloff.props import IOPS_FalloffField, IOPS_FalloffSettings
from .operators.falloff.fields import (IOPS_OT_mesh_falloff_field_add,
                                       IOPS_OT_mesh_falloff_field_remove,
                                       IOPS_OT_mesh_falloff_field_move,
                                       IOPS_OT_mesh_falloff_clear,
                                       IOPS_OT_mesh_falloff_fit,
                                       IOPS_OT_mesh_falloff_pivot_reset)
from .operators.falloff.ops import (IOPS_OT_mesh_falloff_move,
                                    IOPS_OT_mesh_falloff_rotate,
                                    IOPS_OT_mesh_falloff_scale,
                                    IOPS_OT_mesh_falloff_normal_offset)
from .operators.falloff.slide import (IOPS_OT_mesh_field_edge_slide,
                                      IOPS_OT_mesh_field_offset_edge_slide)
from .operators.falloff import tool as falloff_tool
from .operators.falloff.tool import (IOPS_GT_falloff_handle, IOPS_GGT_falloff,
                                     IOPS_UL_falloff_fields, IOPS_PT_falloff_stack)
from .operators.mesh_converge import IOPS_OT_mesh_converge
from .operators.mesh_vert_fuse import IOPS_OT_mesh_vert_fuse
from .operators.mesh_vertex_group_rename import IOPS_OT_VertexGroupRenameActive
from .operators.mesh_snapshot import IOPS_OT_mesh_snapshot
from .operators.node_pie import classes as _node_pie_classes
from .operators.mesh_extrude_attrs import (IOPS_OT_extrude_attr_fix,
                                           IOPS_OT_extrude_attr_fix_post,
                                           IOPS_OT_mesh_extrude_ex_macro,
                                           IOPS_OT_mesh_extrude_ex_normals,
                                           IOPS_OT_mesh_extrude_ex_indiv,
                                           IOPS_OT_mesh_extrude_ex,
                                           define_extrude_macro,
                                           draw_extrude_menu)
# from .operators.mesh_polygon_bevel import IOPS_OT_polygon_bevel  # WIP

from .operators.mesh_selection_sets import (
    IOPS_SS_ObjectRef,
    IOPS_SS_SceneSet,
    IOPS_OT_SSNew,
    IOPS_OT_SSRecall,
    IOPS_OT_SSReplace,
    IOPS_OT_SSDelete,
    IOPS_OT_SSDeleteAll,
    IOPS_OT_SSUnion,
    IOPS_OT_SSDifference,
    IOPS_OT_SSRename,
    IOPS_OT_SSBool,
)
from .operators import instance_edit_state
from .operators.instance_edit import (
    IOPS_OT_instance_edit_start,
    IOPS_OT_instance_edit_restore,
    IOPS_OT_instance_edit_stop,
)
from .operators.instance_edit_linked import (
    IOPS_OT_instance_edit_commit,
    IOPS_OT_instance_edit_cancel,
    IOPS_OT_instance_edit_rollback_source,
    IOPS_OT_instance_edit_backups_cleanup,
)
from .ui.iops_instance_edit_header import draw_iops_instance_edit_header
from .ui.iops_selection_sets_panel import (
    IOPS_SS_MirrorItem,
    IOPS_OT_SSRefresh,
    IOPS_OT_SSPreview,
    IOPS_OT_SSPreviewAll,
    IOPS_UL_SelectionSets,
    IOPS_PT_SelectionSets_Panel,
    draw_iops_ss_header,
    register_selection_sets_ui,
    unregister_selection_sets_ui,
)

from .operators.mesh_visual_uv import IOPS_OT_MeshVisualUV
from .operators.mesh_nonplanar_overlay import (
    IOPS_OT_MeshNonPlanarOverlay, IOPS_OT_MeshNonPlanarSelect)
from .operators.mesh_zfight_overlay import (
    IOPS_OT_MeshZFightOverlay, IOPS_OT_MeshZFightSelect)
from .operators.mesh_hidden_faces_overlay import (
    IOPS_OT_MeshHiddenFacesOverlay, IOPS_OT_MeshHiddenFacesSelect)
from .operators.object_negative_scale_overlay import IOPS_OT_ObjectNegativeScaleOverlay
from .operators import mesh_attribute_editor as _attr_editor
from .ui import iops_attribute_panel as _attr_panel
from .operators.mesh_uv_shortest_mark import IOPS_OT_Mesh_UV_Shortest_Mark
from .operators.mesh_uv_stripe import IOPS_OT_Mesh_UV_Stripe
from .operators.mesh_uv_pipe import IOPS_OT_Mesh_UV_Pipe
from .operators.open_asset_in_new_blender import IOPS_OT_OpenAssetInNewBlender
from .operators.draw_theme_preview import (IOPS_OT_DrawThemePreview,
                                            IOPS_OT_StopThemePreview)

# GPU Widget framework (persistent clickable viewport panels)
from .ui import widgets as ui_widgets
from .prefs.widget_composer import classes as _widget_composer_classes
from .operators.preferences.io_widgets import classes as _io_widgets_classes

# Concrete GPU widget definitions (widgets/edge_data.py, ...). Optional —
# the framework registers fine without it while the package lands.
try:
    from . import widgets as iops_widgets
except ModuleNotFoundError:
    iops_widgets = None
    print("IOPS: concrete widgets package not found, framework only")

# Asset Management
from .operators.assets_management import (
    IOPS_OT_AssetClear,
    IOPS_OT_AssetCreateCatalog,
    IOPS_OT_AssetDeleteCatalog,
    IOPS_OT_AssetDeleteEmptyCatalogs,
    IOPS_OT_AssetMark,
    IOPS_OT_AssetMoveToCatalog,
    IOPS_OT_AssetSearchDeleteCatalog,
    IOPS_OT_AssetSearchMoveToCatalog,
    IOPS_OT_Call_Pie_Assets,
    IOPS_OT_ClearAssetBrowserFilter,
    IOPS_OT_ExpandInstanceCollection,
    IOPS_OT_MakeInstancesReal,
    IOPS_OT_SelectInstanceSourceCollection,
    IOPS_OT_SelectCollectionInstances,
    IOPS_OT_RefreshAssetBrowser,
    IOPS_OT_SelectInAssetBrowser,
    IOPS_OT_SetAssetLibrary,
    register_pool_menus,
    unregister_pool_menus,
)

# Material Override
from .operators.material_override import (
    IOPS_MaterialOverrideSettings,
    IOPS_OT_Call_Material_Override_Panel,
    IOPS_OT_Material_Override_Apply,
    IOPS_OT_Material_Override_Clear,
    IOPS_OT_Material_Override_Clear_Rendering_Flag,
    IOPS_OT_Material_Override_Generate_Previews,
    IOPS_OT_Material_Override_Refresh_Previews,
    IOPS_PT_Material_Override_Panel,
)
from .ui.iops_pie_assets import (
    IOPS_MT_AssetDeleteCatalogsSub,
    IOPS_MT_AssetMarkSub,
    IOPS_MT_CatalogBrowseActive,
    IOPS_MT_LibraryPublishSub,
    IOPS_MT_Pie_Assets,
)
from .ui.iops_library_panel import IOPS_PT_Library

bl_info = {
    "name": "iOps",
    "authors": "Titus, Cyrill, Aleksey",
    "version": (7, 7, 7),
    "blender": (5, 0, 0),
    "location": "View3D > Toolbar and View3D",
    "description": "iOPS - Boost your Blender Interactivity :p",
    "warning": "",
    "wiki_url": "https://interactionops-docs.readthedocs.io/en/latest/index.html",
    "tracker_url": "https://github.com/TitusLVR/InteractionOps/issues",
    "category": "Tools",
}


# Classes for reg and unreg
classes = (
    *_theme_classes,
    *_node_pie_prefs_classes,
    *_widget_composer_classes,  # PropertyGroups before IOPS_AddonPreferences
    *iops_mod_defaults.DEFAULTS_CLASSES,  # same rule — per-type defaults
    iops_mod_list.IOPS_ModGridItem,  # after the defaults it points to
    iops_mod_sort.IOPS_ModSortItem,
    IOPS_AddonPreferences,
    *_io_widgets_classes,
    IOPS_OT_DrawThemePreview,
    IOPS_OT_StopThemePreview,
    IOPS_CollectionItem,
    IOPS_ExecutorScriptItem,
    IOPS_AddonProperties,
    IOPS_WidgetListItem,
    IOPS_RenameSettings,  # PointerProperty target — must register before IOPS_SceneProperties
    IOPS_WidgetDataKV,     # CollectionProperty targets — same rule
    IOPS_WidgetDataBlock,
    IOPS_FalloffField,     # PointerProperty / CollectionProperty targets — must register before IOPS_SceneProperties
    IOPS_FalloffSettings,
    IOPS_SceneProperties,
    IOPS_OT_Collections_Include,
    IOPS_OT_Collections_Exclude,
    IOPS_OT_Collections_Remove_Keep_Objects,
    IOPS_OT_Collections_Group_Duplicates,
    IOPS_OT_Object_Move_To_Active_Collection,
    IOPS_OT_Object_Move_To_Scene_Collection,
    IOPS_OT_Collection_Activate_By_Object,
    IOPS_OT_Collection_Select_Objects,
    IOPS_OT_Collections_Cleanup_Empty,
    IOPS_OT_Main,
    IOPS_OT_F1,
    IOPS_OT_F2,
    IOPS_OT_F3,
    IOPS_OT_F4,
    IOPS_OT_F5,
    IOPS_OT_ESC,
    IOPS_OT_HelpToggleMarker,
    IOPS_OT_HudParamsToggleMarker,
    IOPS_OT_CursorOrigin_Mesh,
    IOPS_OT_CurveSubdivide,
    IOPS_OT_CurveSplineType,
    IOPS_OT_ToFaces,
    IOPS_OT_ToEdges,
    IOPS_OT_ToVerts,
    IOPS_OT_AlignObjectToFace,
    IOPS_OT_Align_between_two,
    IOPS_OT_VisualOrigin,
    IOPS_OT_AutoSmooth,
    IOPS_OT_ClearCustomNormals,
    IOPS_OT_RelinkEssentials,
    IOPS_OT_Object_Shade,
    IOPS_OT_Object_Auto_Smooth_Toggle,
    IOPS_OT_ChangeScale,
    IOPS_OT_object_rotate_Z,
    IOPS_OT_object_rotate_MZ,
    IOPS_OT_object_rotate_Y,
    IOPS_OT_object_rotate_MY,
    IOPS_OT_object_rotate_X,
    IOPS_OT_object_rotate_MX,
    IOPS_OT_object_normalize,
    IOPS_OT_Object_Replace,
    IOPS_OT_ToGridFromActive,
    IOPS_OT_transform_orientation_create,
    IOPS_OT_transform_orientation_delete,
    IOPS_OT_transform_orientation_cleanup,
    IOPS_OT_homonize_uvmaps_names,
    IOPS_OT_uvmaps_cleanup,
    IOPS_OT_edit_origin,
    IOPS_OT_mesh_to_grid,
    IOPS_OT_ThreePointRotation,
    IOPS_OT_AlignOriginToNormal,
    IOPS_OT_MatchTransformActive,
    IOPS_PT_TM_Panel,
    IOPS_OT_Call_TM_Panel,
    IOPS_PT_Collection_Append_Panel,
    IOPS_OT_Call_Collection_Append_Panel,
    IOPS_PT_TPS_Panel,
    IOPS_OT_Call_TPS_Panel,
    IOPS_MT_Pie_Menu,
    IOPS_OT_Call_Pie_Menu,
    IOPS_MT_Pie_External,
    IOPS_OT_Call_Pie_External,
    IOPS_MT_Pie_Node,
    IOPS_OT_Call_Pie_Node,
    IOPS_MT_Pie_UV_Align,
    IOPS_OT_UV_Call_Pie_Align,
    IOPS_OT_UV_Align_Contextual,
    IOPS_MT_Pie_Edit,
    IOPS_MT_Pie_Edit_Modes,
    IOPS_OT_Set_Empty_Size,
    IOPS_OT_Set_Empty_Display,
    IOPS_OT_Copy_Empty_Size_From_Active,
    IOPS_OT_ReloadEmptyReferenceImage,
    IOPS_OT_Reload_Instance_Library,
    IOPS_OT_EditPieOperatorSearch,
    IOPS_OT_OpenAssetInNewBlender,
    IOPS_OT_Split_Area_Pie_1,
    IOPS_OT_Split_Area_Pie_2,
    IOPS_OT_Split_Area_Pie_3,
    IOPS_OT_Split_Area_Pie_4,
    IOPS_OT_Split_Area_Pie_6,
    IOPS_OT_Split_Area_Pie_7,
    IOPS_OT_Split_Area_Pie_8,
    IOPS_OT_Split_Area_Pie_9,
    IOPS_OT_Call_Pie_Edit,
    IOPS_MT_Pie_Split,
    IOPS_OT_Call_Pie_Split,
    IOPS_OT_Apply_Shading_Preset,
    IOPS_MT_Pie_Shading,
    IOPS_OT_Call_Pie_Shading,
    IOPS_MT_Pie_Snap_Combos,
    IOPS_OT_Call_Pie_Snap_Combos,
    IOPS_MT_Falloff_More,
    IOPS_MT_Pie_Falloff,
    IOPS_OT_Call_Pie_Falloff,
    IOPS_PT_DATA_Panel,
    IOPS_OT_Call_Data_Panel,
    IOPS_OT_Easy_Mod_Curve,
    IOPS_OT_Executor,
    IOPS_PT_ExecuteList,
    IOPS_OT_Call_MT_Executor,
    IOPS_OT_Easy_Mod_Array_Caps,
    IOPS_OT_Easy_Mod_Array_Curve,
    IOPS_OT_Object_Radial_Array,
    IOPS_OT_Object_Mirror_Rotate,
    IOPS_OT_Object_Aligner,
    IOPS_OT_Easy_Mod_Shwarp,
    IOPS_OT_BevelEdgeDataFix,
    IOPS_OT_PinUnwrapBevel,
    IOPS_OT_Mesh_QuickSnap,
    IOPS_OT_LoadDefaultHotkeys,
    IOPS_OT_LoadUserHotkeys,
    IOPS_OT_SaveUserHotkeys,
    IOPS_OT_SaveAddonPreferences,
    IOPS_OT_LoadAddonPreferences,
    IOPS_OT_ThemeSaveAs,
    IOPS_OT_ThemeSave,
    IOPS_OT_ThemeDelete,
    IOPS_OT_ThemeOpenFolder,
    IOPS_OT_RenderAssetThumbnail,
    IOPS_OT_RunText,
    IOPS_OT_MayaIsolate,
    IOPS_OT_Mesh_Cursor_Bisect,
    IOPS_OT_Mesh_Quick_Connect,
    IOPS_OT_DragSnap,
    IOPS_OT_DragSnapUV,
    IOPS_OT_UVInfoRect,
    IOPS_OT_VisualCursorUV,
    IOPS_OT_DragSnapCursor,
    IOPS_OT_CursorPlace,
    IOPS_OT_ActiveObject_Scroll_UP,
    IOPS_OT_ActiveObject_Scroll_DOWN,
    IOPS_OT_VertexColorAssign,
    IOPS_OT_VertexColorAlphaAssign,
    IOPS_OT_VertexColorChannel,
    IOPS_OT_MeshVertexPaint,
    IOPS_OT_MeshVertexColorFilter,
    IOPS_OT_MeshVertexPaintColor,
    IOPS_PT_VCol_Panel,
    IOPS_OT_ObjectColor_Apply,
    IOPS_OT_ObjectColor_CopyFromActive,
    IOPS_OT_ObjectColor_ApplyRecent,
    IOPS_PT_Object_Color_Panel,
    IOPS_PT_UV_Panel,
    IOPS_OT_SplitScreenArea,
    IOPS_OT_SwitchScreenArea,
    IOPS_OT_SaveSpaceData,
    IOPS_OT_LoadSpaceData,
    IOPS_OT_MaterialsFromTextures,
    IOPS_OT_Drop_It,
    IOPS_OT_KitBash_Grid,
    IOPS_OT_Clean_UVMap_0,
    IOPS_OT_Clean_UVMap_1,
    IOPS_OT_Clean_UVMap_2,
    IOPS_OT_Clean_UVMap_3,
    IOPS_OT_Clean_UVMap_4,
    IOPS_OT_Clean_UVMap_5,
    IOPS_OT_Clean_UVMap_6,
    IOPS_OT_Clean_UVMap_7,
    IOPS_OT_Add_UVMap,
    IOPS_OT_Remove_UVMap_by_Active_Name,
    IOPS_OT_Active_UVMap_by_Active,
    IOPS_OT_Active_UVMap_by_Active_Name,
    IOPS_OT_Rename_UVMap_by_Active_Name,
    IOPS_OT_Sort_UVMaps_by_Name,
    IOPS_OT_Mesh_UV_Channel_Hop,
    IOPS_OT_Object_Name_From_Active,
    IOPS_OT_Object_Name_From_Active_Apply,
    IOPS_OT_Object_Search_Rename,
    IOPS_OT_SelectSimilarName,
    *_select_booleans_classes,
    IOPS_MouseoverFillSelect,
    IOPS_MESH_OT_CopyEdgesLength,
    IOPS_MESH_OT_CopyEdgesAngle,
    IOPS_OT_SetSnapCombo,
    IOPS_OT_Reload_Libraries,
    IOPS_OT_Scan_Source_Collections,
    IOPS_OT_Instance_Collection_Append,
    IOPS_OT_Select_All_Collections,
    IOPS_UL_SourceCollectionsList,
    IOPS_OT_Reload_Images,
    Z_OT_GrowLoop,
    Z_OT_ShrinkLoop,
    Z_OT_GrowRing,
    Z_OT_ShrinkRing,
    Z_OT_SelectBoundedLoop,
    Z_OT_SelectBoundedRing,
    Z_OT_EdgeEq,
    Z_OT_EdgeLineUp,
    Z_OT_ContextDelete,
    Z_OT_PutOn,
    Z_OT_Mirror,
    Z_OT_EdgeConnect,
    IOPS_OT_OpenAssetInCurrentBlender,
    IOPS_OT_AssetMoveToCatalog,
    IOPS_OT_AssetCreateCatalog,
    IOPS_OT_AssetDeleteCatalog,
    IOPS_OT_AssetDeleteEmptyCatalogs,
    IOPS_OT_AssetSearchMoveToCatalog,
    IOPS_OT_AssetSearchDeleteCatalog,
    IOPS_OT_AssetMark,
    IOPS_OT_AssetClear,
    IOPS_OT_SetAssetLibrary,
    IOPS_MT_AssetMarkSub,
    IOPS_MT_LibraryPublishSub,
    IOPS_MT_CatalogBrowseActive,
    IOPS_MT_AssetDeleteCatalogsSub,
    IOPS_MT_Pie_Assets,
    IOPS_OT_SelectInAssetBrowser,
    IOPS_OT_ClearAssetBrowserFilter,
    IOPS_OT_RefreshAssetBrowser,
    IOPS_OT_ExpandInstanceCollection,
    IOPS_OT_MakeInstancesReal,
    IOPS_OT_SelectInstanceSourceCollection,
    IOPS_OT_SelectCollectionInstances,
    IOPS_OT_Call_Pie_Assets,
    IOPS_OT_LibraryFindMaster,
    IOPS_OT_LibraryRefresh,
    IOPS_OT_LibraryInsertAsset,
    IOPS_OT_LibraryRemoveAsset,
    IOPS_OT_LibraryPublish,
    IOPS_OT_LibraryPopup,
    IOPS_PT_Library,
    IOPS_OT_Modifier_Window,
    *_modifiers_classes,
    IOPS_PT_Modifiers_Panel,
    IOPS_OT_Call_Modifiers_Panel,
    *_materials.CLASSES,   # IOPS_MaterialsState first: WM PointerProperty target
    *_materials_panel.UI_CLASSES,
    *_materials_shelf.UI_CLASSES,
    *_material_strip_events.CLASSES,
    IOPS_OT_MeshToTrisToQuads,
    IOPS_OT_straight_bevel,
    IOPS_OT_inset,
    IOPS_OT_edge_slide,
    IOPS_OT_mesh_shear,
    IOPS_OT_mesh_hinge,
    IOPS_OT_mesh_falloff_field_add,
    IOPS_OT_mesh_falloff_field_remove,
    IOPS_OT_mesh_falloff_field_move,
    IOPS_OT_mesh_falloff_clear,
    IOPS_OT_mesh_falloff_fit,
    IOPS_OT_mesh_falloff_pivot_reset,
    IOPS_OT_mesh_falloff_move,
    IOPS_OT_mesh_falloff_rotate,
    IOPS_OT_mesh_falloff_scale,
    IOPS_OT_mesh_falloff_normal_offset,
    IOPS_OT_mesh_field_edge_slide,
    IOPS_OT_mesh_field_offset_edge_slide,
    IOPS_GT_falloff_handle,
    IOPS_GGT_falloff,
    IOPS_UL_falloff_fields,
    IOPS_PT_falloff_stack,
    IOPS_OT_mesh_converge,
    IOPS_OT_mesh_vert_fuse,
    IOPS_OT_VertexGroupRenameActive,
    IOPS_OT_mesh_snapshot,
    *_node_pie_classes,
    IOPS_SS_ObjectRef,     # CollectionProperty target — must register before IOPS_SS_SceneSet
    IOPS_SS_SceneSet,      # CollectionProperty target — must register before Scene.iops_selection_sets
    IOPS_OT_SSNew,
    IOPS_OT_SSRecall,
    IOPS_OT_SSReplace,
    IOPS_OT_SSDelete,
    IOPS_OT_SSDeleteAll,
    IOPS_OT_SSUnion,
    IOPS_OT_SSDifference,
    IOPS_OT_SSRename,
    IOPS_OT_SSBool,
    IOPS_SS_MirrorItem,   # CollectionProperty target — before rest of the UI classes
    IOPS_OT_SSRefresh,
    IOPS_OT_SSPreview,
    IOPS_OT_SSPreviewAll,
    IOPS_UL_SelectionSets,
    IOPS_PT_SelectionSets_Panel,
    *_attr_editor.OPERATOR_CLASSES,
    *_attr_panel.UI_CLASSES,
    *instance_edit_state.CLASSES,
    *_radial_array.CLASSES,
    IOPS_OT_instance_edit_start,
    IOPS_OT_instance_edit_restore,
    IOPS_OT_instance_edit_stop,
    IOPS_OT_instance_edit_commit,
    IOPS_OT_instance_edit_cancel,
    IOPS_OT_instance_edit_rollback_source,
    IOPS_OT_instance_edit_backups_cleanup,
    IOPS_OT_extrude_attr_fix,
    IOPS_OT_extrude_attr_fix_post,
    IOPS_OT_mesh_extrude_ex_macro,
    IOPS_OT_mesh_extrude_ex_normals,
    IOPS_OT_mesh_extrude_ex_indiv,
    IOPS_OT_mesh_extrude_ex,
    IOPS_OT_MeshVisualUV,
    IOPS_OT_MeshNonPlanarOverlay,
    IOPS_OT_MeshNonPlanarSelect,
    IOPS_OT_MeshZFightOverlay,
    IOPS_OT_MeshZFightSelect,
    IOPS_OT_MeshHiddenFacesOverlay,
    IOPS_OT_MeshHiddenFacesSelect,
    IOPS_OT_ObjectNegativeScaleOverlay,
    IOPS_OT_Mesh_UV_Shortest_Mark,
    IOPS_OT_Mesh_UV_Stripe,
    IOPS_OT_Mesh_UV_Pipe,
    # IOPS_OT_polygon_bevel,  # WIP
    IOPS_MaterialOverrideSettings,
    IOPS_OT_Material_Override_Clear_Rendering_Flag,
    IOPS_OT_Material_Override_Refresh_Previews,
    IOPS_OT_Material_Override_Generate_Previews,
    IOPS_OT_Material_Override_Apply,
    IOPS_OT_Material_Override_Clear,
    IOPS_PT_Material_Override_Panel,
    IOPS_OT_Call_Material_Override_Panel,
    # GPU widget operators (iops.widget_toggle / iops.widget_interact)
    *ui_widgets.classes,
    *_widgets_panel_classes,
    *_uv_image_slots_classes,
    *_purge_widget_data_classes,
)

reg_cls, unreg_cls = bpy.utils.register_classes_factory(classes)

# def draw_iops_hud():
#     # set_drawing_dpi(get_dpi())
#     # dpi_factor = get_dpi_factor()

#     # if addon.preference().color.Hops_display_logo:
#     draw_logo_hops()
draw_handler = None


def keymap_registration():
    path = bpy.utils.script_path_user()
    user_hotkeys_file = os.path.join(path, "presets", "IOPS", "iops_hotkeys_user.py")
    fix_old_keymaps()

    if os.path.exists(user_hotkeys_file):
        try:
            with open(user_hotkeys_file, encoding='utf-8') as f:
                keys_user = json.load(f)
            if not isinstance(keys_user, list):
                print("IOPS: Invalid hotkeys file format, using defaults")
                keys_user = keys_default
            # Merge in any defaults the saved file predates, so operators added
            # since the user last saved become bindable (in-memory only).
            register_keymaps(merge_missing_defaults(keys_user))
        except Exception as e:
            print(f"IOPS: Error loading user hotkeys - {e}, using defaults")
            register_keymaps(build_bindable_defaults())
    else:
        register_keymaps(build_bindable_defaults())

    register_ui_toggle_keymaps()
    bpy.context.window_manager.keyconfigs.update()


def _sync_hud_from_blender_theme_if_pristine():
    """First-install convenience: if the user hasn't touched any of the
    HUD color/panel prefs (all still equal to their hardcoded defaults),
    seed them from Blender's current theme so the HUD blends with the
    rest of the UI out of the box. Skipped silently if the user has
    customised any of those prefs."""
    try:
        prefs = bpy.context.preferences.addons["InteractionOps"].preferences
        t = prefs.iops_theme
    except (KeyError, AttributeError):
        return
    watched = ("color_hud_header", "color_hud_key",
               "color_hud_active_value", "color_hud_label",
               "color_hud_label_inactive", "color_hud_stats_error",
               "panel_bg_color")
    if any(t.is_property_set(p) for p in watched):
        return
    try:
        bpy.ops.iops.theme_use_blender_hud_colors()
    except (RuntimeError, AttributeError) as e:
        print(f"IOPS: initial HUD theme sync skipped: {e}")


def register():
    reg_cls()
    define_extrude_macro()
    register_pool_menus()
    try:
        _ensure_default_theme_presets()
    except Exception as e:
        print(f"IOPS: ensure_default_theme_presets failed: {e}")
    try:
        _sync_hud_from_blender_theme_if_pristine()
    except Exception as e:
        print(f"IOPS: HUD theme sync failed: {e}")

    bpy.types.WindowManager.IOPS_AddonProperties = bpy.props.PointerProperty(
        type=IOPS_AddonProperties
    )

    from .operators.library import props as library_props
    library_props.register_wm_properties()

    from .operators.uv_image_slots import register_slot_props
    register_slot_props()
    register_selection_sets_ui()
    _attr_panel.register_attribute_ui()
    _materials.register_props()
    _materials_shelf.register_shelf_ui()
    _materials_panel.register_context_menu()

    from .ui.iops_pie_edit import register_empty_size_prop
    register_empty_size_prop()
    from .ui.iops_pie_edit import register_gp_stroke_width_prop
    register_gp_stroke_width_prop()

    bpy.types.Scene.IOPS = bpy.props.PointerProperty(type=IOPS_SceneProperties)
    bpy.types.Scene.iops_material_override_settings = bpy.props.PointerProperty(type=IOPS_MaterialOverrideSettings)
    bpy.types.Scene.iops_selection_sets = bpy.props.CollectionProperty(
        type=IOPS_SS_SceneSet
    )
    instance_edit_state.register_props()
    _radial_array.register_props()
    _iops_cursor.register_props()
    try:
        bpy.types.MESH_MT_CopyFaceSettings.append(add_copy_edge_length_item)
        bpy.types.VIEW3D_MT_copypopup.append(object_copy_match_dimensions)
        bpy.types.VIEW3D_MT_edit_mesh_select_similar.append(select_interior_faces)
    except Exception:
        print(
            "MESH_MT_CopyFaceSettings not found, enable the Copy 'Attributes Menu' addon"
        )
    bpy.types.OUTLINER_MT_collection.append(outliner_collection_ops)
    bpy.types.ASSETBROWSER_MT_context_menu.append(open_asset_in_current_blender)
    bpy.types.VIEW3D_MT_object_apply.append(object_apply_change_scale)
    bpy.types.VIEW3D_MT_editor_menus.append(draw_iops_ss_header)
    bpy.types.VIEW3D_MT_editor_menus.append(draw_iops_instance_edit_header)
    bpy.types.VIEW3D_MT_edit_mesh_extrude.append(draw_extrude_menu)
    bpy.types.VIEW3D_MT_vertex_group.append(vertex_group_rename_active)
    register_select_similar_name_menu()

    # Register the draw handler if the statistics are enabled and disable the statistics if they are not
    if bpy.context.preferences.addons["InteractionOps"].preferences.iops_stat:
        global draw_handler
        from .ui.draw import safe_handler_add
        draw_handler = safe_handler_add(
            bpy.types.SpaceView3D,
            draw_iops_statistics, (), "WINDOW", "POST_PIXEL",
        )
        print("IOPS Statistics Registered!")
    else:
        print("IOPS Statistics Disabled!")

    load_iops_preferences()
    # the shelf's default preview size follows the thumbnail-size pref
    try:
        _materials_shelf.apply_preview_size()
    except Exception as e:
        print(f"IOPS materials: shelf preview size not applied: {e}")
    keymap_registration()
    # iOps material shelf: draw handlers, thumbnail timer, input keymap
    try:
        _material_strip.register()
    except Exception as e:
        print(f"IOPS materials: shelf register failed: {e}")

    # Seed the modifiers grid list with the curated set on first run.
    # Deferred to a timer: prefs can't be written from register() while
    # Blender is still starting up (restricted context).
    bpy.app.timers.register(iops_mod_list.seed_grid_list_if_empty,
                            first_interval=0.1)

    # GPU widget framework: app handlers + persisted widget state + the
    # LEFTMOUSE interact keymap entry. Must run after the operator classes
    # are registered and after load_iops_preferences().
    ui_widgets.register()
    if iops_widgets is not None and hasattr(iops_widgets, "register"):
        iops_widgets.register()
        # Composed (JSON) widgets + the prefs Widgets-tab mirror
        try:
            from .widgets import composed
            from .prefs import widget_composer
            problems = composed.load_all()
            for fn, errors in problems.items():
                print(f"IOPS widgets: {fn}: {'; '.join(errors)}")
            widget_composer.sync_from_files()
        except Exception as e:
            print(f"IOPS widgets: composed widget load failed: {e}")

    # Falloff toolbar tool + its field draw handlers (after the classes,
    # incl. the gizmo group the tool names as its widget)
    try:
        falloff_tool.register()
    except Exception as e:
        print("IOPS: falloff tool register failed:", e)

    print("IOPS Registered!")


def unregister():
    # Falloff tool and its draw / depsgraph handlers first, while its classes
    # still exist; safe when the tool is active or never got registered
    try:
        falloff_tool.unregister()
    except Exception as e:
        print("IOPS: falloff tool unregister failed:", e)
    if bpy.app.timers.is_registered(iops_mod_list.seed_grid_list_if_empty):
        bpy.app.timers.unregister(iops_mod_list.seed_grid_list_if_empty)
    # Vertex Paint palette icons (bpy.utils.previews collection).
    try:
        from .operators.mesh_vertex_paint import release_color_icons
        release_color_icons()
    except Exception:
        pass
    try:
        _attr_panel.unregister_attribute_ui()
    except Exception as exc:
        print(f"IOPS attributes: unregister failed: {exc}")
    unregister_selection_sets_ui()
    try:
        _material_strip.unregister()
    except Exception as exc:
        print(f"IOPS materials: shelf unregister failed: {exc}")
    try:
        _materials_panel.unregister_context_menu()
        _materials_shelf.unregister_shelf_ui()
        _materials.unregister_props()
    except Exception as exc:
        print(f"IOPS materials: unregister failed: {exc}")
    # GPU widget teardown first (reverse of register): concrete widgets,
    # then the framework — saves widget state to prefs, removes ONLY its
    # own keymap entry and app/draw handlers. Guarded so a failure here
    # never blocks the rest of the addon's unregister.
    try:
        if iops_widgets is not None and hasattr(iops_widgets, "unregister"):
            iops_widgets.unregister()
        ui_widgets.unregister()
    except Exception as e:
        print("IOPS: widget system unregister failed:", e)
    # Persist the current prefs (incl. the full Theme snapshot — preset
    # name, colors, font sizes, HUD placement) before anything is torn
    # down, so manual tweaks survive addon reloads without requiring an
    # explicit Save click or a userpref.blend write.
    try:
        from .operators.preferences.io_addon_preferences import save_iops_preferences
        save_iops_preferences()
    except Exception as e:
        print("IOPS: prefs autosave on unregister failed:", e)
    # Kill any running theme-preview install before classes go away, so
    # the draw handlers + 60fps timer don't outlive the operator class.
    try:
        from .operators.draw_theme_preview import cleanup_live_installs
        cleanup_live_installs()
    except Exception as e:
        print("IOPS: theme-preview cleanup failed:", e)
    # Kill the non-planar overlay's draw + app handlers before classes go
    # away. Removes only this addon's handlers.
    try:
        from .operators.mesh_nonplanar_overlay import disable_overlay
        disable_overlay()
    except Exception as e:
        print("IOPS: non-planar overlay cleanup failed:", e)
    try:
        from .operators.mesh_zfight_overlay import (
            disable_overlay as disable_zfight_overlay)
        disable_zfight_overlay()
    except Exception as e:
        print("IOPS: z-fight overlay cleanup failed:", e)
    try:
        from .operators.mesh_hidden_faces_overlay import (
            disable_overlay as disable_hidden_faces_overlay)
        disable_hidden_faces_overlay()
    except Exception as e:
        print("IOPS: hidden-faces overlay cleanup failed:", e)
    try:
        from .operators.object_negative_scale_overlay import (
            disable_overlay as disable_negative_scale_overlay)
        disable_negative_scale_overlay()
    except Exception as e:
        print("IOPS: negative-scale overlay cleanup failed:", e)
    try:
        from .operators.library import library_popup as _library_popup
        from .operators.library import common as _library_common
        from .operators.library import props as _library_props
        from .operators.library import worker_session as _library_worker_session
        _library_worker_session.shutdown_session()
        _library_popup.shutdown()
        _library_common.reset_overlay_textures()
        _library_props.unregister_wm_properties()
    except Exception as e:
        print("IOPS: library unregister failed:", e)
    # Node pie: drop the probed catalog, the merged rules and the warn-once
    # set, all of which are module globals and would otherwise survive a
    # disable/enable in the same session.
    try:
        from .operators import node_pie as _node_pie
        _node_pie.unregister()
    except Exception as e:
        print("IOPS: node pie unregister failed:", e)
    try:
        bpy.types.MESH_MT_CopyFaceSettings.remove(add_copy_edge_length_item)
        bpy.types.VIEW3D_MT_copypopup.remove(object_copy_match_dimensions)
        bpy.types.OUTLINER_MT_collection.remove(outliner_collection_ops)
        bpy.types.VIEW3D_MT_edit_mesh_select_similar.remove(select_interior_faces)
        bpy.types.ASSETBROWSER_MT_context_menu.remove(open_asset_in_current_blender)
        bpy.types.VIEW3D_MT_object_apply.remove(object_apply_change_scale)
    except Exception as e:
        print(e)
    try:
        bpy.types.VIEW3D_MT_editor_menus.remove(draw_iops_ss_header)
    except Exception:
        pass
    try:
        bpy.types.VIEW3D_MT_editor_menus.remove(draw_iops_instance_edit_header)
    except Exception:
        pass
    try:
        bpy.types.VIEW3D_MT_edit_mesh_extrude.remove(draw_extrude_menu)
    except Exception:
        pass
    try:
        bpy.types.VIEW3D_MT_vertex_group.remove(vertex_group_rename_active)
    except Exception:
        pass
    unregister_select_similar_name_menu()
    unregister_pool_menus()
    unreg_cls()
    del bpy.types.Scene.IOPS
    del bpy.types.Scene.iops_material_override_settings
    try:
        del bpy.types.Scene.iops_selection_sets
    except AttributeError:
        pass
    instance_edit_state.unregister_props()
    _radial_array.unregister_props()
    _iops_cursor.unregister_props()
    try:
        from .operators.uv_image_slots import unregister_slot_props
        unregister_slot_props()
    except Exception as e:
        print("IOPS: UV image slot props unregister failed:", e)
    try:
        from .ui.iops_pie_edit import unregister_empty_size_prop
        unregister_empty_size_prop()
        from .ui.iops_pie_edit import unregister_gp_stroke_width_prop
        unregister_gp_stroke_width_prop()
    except Exception as e:
        print("IOPS: empty size prop unregister failed:", e)
    del bpy.types.WindowManager.IOPS_AddonProperties
    unregister_keymaps()

    # Unregister the draw handler
    global draw_handler
    if draw_handler is not None:
        from .ui.draw import safe_handler_remove
        safe_handler_remove(draw_handler, bpy.types.SpaceView3D, "WINDOW")
    draw_handler = None

    print("IOPS Unregistered!")


def add_copy_edge_length_item(self, context):
    self.layout.operator(IOPS_MESH_OT_CopyEdgesLength.bl_idname)
    self.layout.operator(IOPS_MESH_OT_CopyEdgesAngle.bl_idname)

def open_asset_in_current_blender(self, context):
    self.layout.operator(IOPS_OT_OpenAssetInCurrentBlender.bl_idname)
    self.layout.separator()
    self.layout.operator(IOPS_OT_RenderAssetThumbnail.bl_idname, text="Render Asset Thumbnail")
    self.layout.operator(IOPS_OT_Call_Pie_Assets.bl_idname, text="Move Asset to Catalog")

def outliner_collection_ops(self, context):
    self.layout.separator()
    self.layout.operator(IOPS_OT_Collections_Include.bl_idname)
    self.layout.operator(IOPS_OT_Collections_Exclude.bl_idname)
    self.layout.separator()
    self.layout.operator(IOPS_OT_Collections_Group_Duplicates.bl_idname, icon="OUTLINER_COLLECTION")
    self.layout.operator(IOPS_OT_Collections_Remove_Keep_Objects.bl_idname, icon="TRASH")


def select_interior_faces(self, context):
    self.layout.operator("mesh.select_interior_faces")


def object_apply_change_scale(self, context):
    self.layout.separator()
    self.layout.operator(IOPS_OT_ChangeScale.bl_idname)


def vertex_group_rename_active(self, context):
    # Appended to Blender's Ctrl+G Vertex Groups menu. The menu sets
    # EXEC_AREA, which would skip invoke(); restore INVOKE so the popup shows.
    ob = context.active_object
    if ob is not None and ob.vertex_groups.active is not None:
        layout = self.layout
        layout.operator_context = "INVOKE_DEFAULT"
        layout.operator(IOPS_OT_VertexGroupRenameActive.bl_idname)


def object_copy_match_dimensions(self, context):
    # Appended to the Copy Attributes Menu addon's object Ctrl+C popup.
    self.layout.operator(IOPS_OT_MatchTransformActive.bl_idname,
                         text="Match Object's Dimensions")


def select_grouped_similar_name(self, context):
    self.layout.operator(IOPS_OT_SelectSimilarName.bl_idname)


def register_select_similar_name_menu():
    """Register Select Similar Name and the Boolean / Mirror link selectors
    to the View3D Select menu and the HOPS menu if available."""
    bpy.types.VIEW3D_MT_select_object.append(select_grouped_similar_name)
    bpy.types.VIEW3D_MT_select_object.append(draw_select_booleans_menu)
    if hasattr(bpy.types, "HOPS_MT_SelectGrouped"):
        bpy.types.HOPS_MT_SelectGrouped.append(select_grouped_similar_name)
        bpy.types.HOPS_MT_SelectGrouped.append(draw_select_booleans_menu)


def unregister_select_similar_name_menu():
    """Unregister Select Similar Name and the link selectors from menus."""
    for fn in (select_grouped_similar_name, draw_select_booleans_menu):
        try:
            bpy.types.VIEW3D_MT_select_object.remove(fn)
        except Exception:
            pass
        if hasattr(bpy.types, "HOPS_MT_SelectGrouped"):
            try:
                bpy.types.HOPS_MT_SelectGrouped.remove(fn)
            except Exception:
                pass


if __name__ == "__main__":
    register()
