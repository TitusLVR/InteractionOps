import bpy
import os
import json
from ...prefs.iops_prefs import get_iops_prefs
from ...utils.split_areas_dict import split_areas_dict, split_areas_position_list
from ...utils.renamed_idnames import migrate_idname, migrate_operator_call

# Save Addon Preferences
def save_iops_preferences():
    """Save addon preferences to JSON file with error handling"""
    try:
        iops_prefs = get_iops_prefs()
        path = bpy.utils.script_path_user()
        folder = os.path.join(path, "presets", "IOPS")
        iops_prefs_file = os.path.join(path, "presets", "IOPS", "iops_prefs_user.json")

        # Create directory if it doesn't exist
        os.makedirs(folder, exist_ok=True)

        # Write to a temporary file first, then rename (atomic operation)
        temp_file = iops_prefs_file + ".tmp"
        with open(temp_file, "w", encoding='utf-8') as f:
            json.dump(iops_prefs, f, indent=4)
        
        # Replace the old file with the new one
        if os.path.exists(iops_prefs_file):
            os.replace(temp_file, iops_prefs_file)
        else:
            os.rename(temp_file, iops_prefs_file)
        
        print(f"IOPS Preferences saved successfully to: {iops_prefs_file}")
        return True
        
    except Exception as e:
        print(f"IOPS Preferences: Error saving preferences - {e}")
        # Clean up temp file if it exists
        if os.path.exists(temp_file):
            try:
                os.remove(temp_file)
            except Exception:
                pass
        return False


def get_split_pos_ui(pos, ui):
    for p in split_areas_position_list:
        if p[0] == pos:
            pos_num = p[4]
    for key, value in split_areas_dict.items():
        if value["ui"] == ui:
            ui_num = value["num"]
    return pos_num, ui_num


# Load Addon Preferences
def load_iops_preferences():
    prefs = bpy.context.preferences.addons["InteractionOps"].preferences
    path = bpy.utils.script_path_user()
    iops_prefs_file = os.path.join(path, "presets", "IOPS", "iops_prefs_user.json")
    
    # Get default preferences structure for fallback
    default_prefs = get_iops_prefs()
    
    try:
        # Check if file exists
        if not os.path.exists(iops_prefs_file):
            print("IOPS Preferences file not found. Creating new one with defaults at:", iops_prefs_file)
            save_iops_preferences()
            return
        
        # Try to load and parse JSON
        try:
            with open(iops_prefs_file, "r", encoding='utf-8') as f:
                iops_prefs = json.load(f)
        except json.JSONDecodeError as e:
            print(f"IOPS Preferences: JSON decode error - {e}. Using defaults and creating backup.")
            # Backup corrupted file
            backup_file = iops_prefs_file + ".backup"
            try:
                os.rename(iops_prefs_file, backup_file)
                print(f"Corrupted preferences backed up to: {backup_file}")
            except Exception:
                pass
            save_iops_preferences()
            return
        except Exception as e:
            print(f"IOPS Preferences: Error reading file - {e}. Using defaults.")
            save_iops_preferences()
            return
        
        # Validate that iops_prefs is a dictionary
        if not isinstance(iops_prefs, dict):
            print("IOPS Preferences: Invalid file format. Using defaults.")
            save_iops_preferences()
            return
        
        # Safe get helper with default fallback
        def safe_get(data, key, default=None):
            """Safely get value from dict with default fallback"""
            try:
                return data.get(key, default)
            except (AttributeError, KeyError):
                return default
        
        # Process each preference section with error handling
        for key, value in iops_prefs.items():
            try:
                match key:
                    case "IOPS_DEBUG":
                        if isinstance(value, dict):
                            prefs.IOPS_DEBUG = safe_get(value, "IOPS_DEBUG", 
                                default_prefs.get("IOPS_DEBUG", {}).get("IOPS_DEBUG", False))
                    
                    case "GENERAL":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("GENERAL", {})
                            category = safe_get(value, "category",
                                                defaults.get("category", "iOps"))
                            # Guarded: the update callback re-registers
                            # the N-panel, no point doing it for a no-op.
                            if isinstance(category, str) and category \
                                    and category != prefs.category:
                                prefs.category = category

                    case "EXECUTOR":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("EXECUTOR", {})
                            prefs.executor_scripts_folder = safe_get(value, "executor_scripts_folder",
                                defaults.get("executor_scripts_folder", bpy.utils.script_path_user()))
                            prefs.executor_column_count = safe_get(value, "executor_column_count",
                                defaults.get("executor_column_count", 20))
                            # Handle old typo in JSON key
                            prefs.executor_name_length = safe_get(value, "executor_name_length",
                                safe_get(value, "executor_name_lenght", defaults.get("executor_name_length", 100)))
                            prefs.executor_use_script_path_user = safe_get(value, "executor_use_script_path_user",
                                defaults.get("executor_use_script_path_user", True))
                            prefs.executor_scripts_subfolder = safe_get(value, "executor_scripts_subfolder",
                                defaults.get("executor_scripts_subfolder", "iops_exec"))

                    case "WIDGETS_FOLDER":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("WIDGETS_FOLDER", {})
                            prefs.widgets_use_script_path_user = safe_get(
                                value, "widgets_use_script_path_user",
                                defaults.get("widgets_use_script_path_user", True))
                            prefs.widgets_subfolder = safe_get(
                                value, "widgets_subfolder",
                                defaults.get("widgets_subfolder", "presets/IOPS/widgets"))
                            prefs.widgets_folder = safe_get(
                                value, "widgets_folder",
                                defaults.get("widgets_folder", bpy.utils.script_path_user()))

                    case "LIBRARY":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("LIBRARY", {})
                            prefs.library_master_file = safe_get(
                                value, "library_master_file",
                                defaults.get("library_master_file", ""))
                            prefs.library_preview_size = safe_get(
                                value, "library_preview_size",
                                defaults.get("library_preview_size", 5))
                            prefs.library_shader_group = safe_get(
                                value, "library_shader_group",
                                defaults.get("library_shader_group", ""))

                    case "SPLIT_AREA_PIES":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("SPLIT_AREA_PIES", {})
                            for pie in value:
                                try:
                                    pie_num = pie[-1]
                                    pie_data = safe_get(value, pie, {})
                                    if not isinstance(pie_data, dict):
                                        continue
                                    
                                    # Get default values for this pie
                                    pie_defaults = defaults.get(pie, {})
                                    
                                    # Get the raw values from JSON
                                    pos_raw = safe_get(pie_data, f"split_area_pie_{pie_num}_pos",
                                        pie_defaults.get(f"split_area_pie_{pie_num}_pos", "BOTTOM"))
                                    ui_raw = safe_get(pie_data, f"split_area_pie_{pie_num}_ui",
                                        pie_defaults.get(f"split_area_pie_{pie_num}_ui", "VIEW_3D"))
                                    
                                    # Convert old numeric format to string enum format if needed
                                    if isinstance(pos_raw, int):
                                        for p in split_areas_position_list:
                                            if p[4] == pos_raw:
                                                pos = p[0]
                                                break
                                        else:
                                            pos = "BOTTOM"
                                    else:
                                        pos = pos_raw
                                    
                                    if isinstance(ui_raw, int):
                                        for split_key, val in split_areas_dict.items():
                                            if val["num"] == ui_raw:
                                                ui = val["ui"]
                                                break
                                        else:
                                            ui = "VIEW_3D"
                                    else:
                                        ui = ui_raw
                                    
                                    setattr(prefs, f"split_area_pie_{pie_num}_factor",
                                        safe_get(pie_data, f"split_area_pie_{pie_num}_factor",
                                        pie_defaults.get(f"split_area_pie_{pie_num}_factor", 0.5)))
                                    setattr(prefs, f"split_area_pie_{pie_num}_pos", pos)
                                    setattr(prefs, f"split_area_pie_{pie_num}_ui", ui)
                                    
                                    # Handle alt_ui if it exists
                                    if f"split_area_pie_{pie_num}_alt_ui" in pie_data:
                                        alt_ui_raw = safe_get(pie_data, f"split_area_pie_{pie_num}_alt_ui",
                                            pie_defaults.get(f"split_area_pie_{pie_num}_alt_ui", "VIEW_3D"))
                                        if isinstance(alt_ui_raw, int):
                                            for split_key, val in split_areas_dict.items():
                                                if val["num"] == alt_ui_raw:
                                                    alt_ui = val["ui"]
                                                    break
                                            else:
                                                alt_ui = "VIEW_3D"
                                        else:
                                            alt_ui = alt_ui_raw
                                        setattr(prefs, f"split_area_pie_{pie_num}_alt_ui", alt_ui)
                                except Exception as e:
                                    print(f"IOPS Prefs: Error loading split area pie {pie} - {e}")
                                    continue
                    
                    case "SHADING_PIES":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("SHADING_PIES", {})
                            for pie in value:
                                try:
                                    pie_num = pie[-1]
                                    pie_data = safe_get(value, pie, {})
                                    if not isinstance(pie_data, dict):
                                        continue
                                    pie_defaults = defaults.get(pie, {})
                                    for suffix in ("enable", "name", "type", "light",
                                                   "color_type", "single_color",
                                                   "render_pass", "scene_world"):
                                        key_ = f"shading_pie_{pie_num}_{suffix}"
                                        if not hasattr(prefs, key_):
                                            continue
                                        val_ = safe_get(pie_data, key_, pie_defaults.get(key_))
                                        if val_ is None:
                                            continue
                                        try:
                                            setattr(prefs, key_, val_)
                                        except (TypeError, ValueError) as e:
                                            print(f"IOPS Prefs: Skipping invalid value for {key_} - {e}")
                                except Exception as e:
                                    print(f"IOPS Prefs: Error loading shading pie {pie} - {e}")
                                    continue

                    case "EDIT_PIES":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("EDIT_PIES", {})
                            for ctx_section in value:
                                try:
                                    ctx = ctx_section.lower()
                                    ctx_data = safe_get(value, ctx_section, {})
                                    if not isinstance(ctx_data, dict):
                                        continue
                                    ctx_defaults = defaults.get(ctx_section, {})
                                    for slot in ("nw", "ne", "sw", "se"):
                                        for suffix in ("content", "custom", "label"):
                                            key_ = f"edit_pie_{ctx}_{slot}_{suffix}"
                                            if not hasattr(prefs, key_):
                                                continue
                                            val_ = safe_get(ctx_data, key_, ctx_defaults.get(key_))
                                            if val_ is None:
                                                continue
                                            # Saved under an operator's old idname: follow the rename.
                                            if suffix == "content":
                                                val_ = migrate_idname(val_)
                                            elif suffix == "custom":
                                                val_ = migrate_operator_call(val_)
                                            try:
                                                setattr(prefs, key_, val_)
                                            except (TypeError, ValueError) as e:
                                                print(f"IOPS Prefs: Skipping invalid value for {key_} - {e}")
                                except Exception as e:
                                    print(f"IOPS Prefs: Error loading edit pie {ctx_section} - {e}")
                                    continue

                    case "CURSOR_BISECT":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("CURSOR_BISECT", {})
                            for key_, default_ in (
                                ("cursor_bisect_edge_subdivisions", 1),
                                ("cursor_bisect_face_depth", 5),
                                ("cursor_bisect_max_faces", 1000),
                                ("cursor_bisect_merge_distance", 0.005),
                                ("cursor_bisect_rotation_step", 45.0),
                                ("cursor_bisect_coplanar_angle", 5.0),
                                ("cursor_bisect_delimit_angle", 30.0),
                                ("cursor_bisect_snap_threshold", 30.0),
                                ("cursor_bisect_snap_use_modifiers", True),
                            ):
                                if hasattr(prefs, key_):
                                    setattr(prefs, key_,
                                            safe_get(value, key_, defaults.get(key_, default_)))

                    case "NONPLANAR_OVERLAY":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("NONPLANAR_OVERLAY", {})
                            if hasattr(prefs, "nonplanar_angle"):
                                prefs.nonplanar_angle = safe_get(
                                    value, "nonplanar_angle",
                                    defaults.get("nonplanar_angle", 0.5))

                    case "ZFIGHT_OVERLAY":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("ZFIGHT_OVERLAY", {})
                            for key_, default_ in (
                                ("zfight_angle", 0.5),
                                ("zfight_distance", 0.0001),
                                ("zfight_in_front", True),
                            ):
                                if hasattr(prefs, key_):
                                    setattr(prefs, key_,
                                            safe_get(value, key_, defaults.get(key_, default_)))

                    case "HIDDEN_FACES_OVERLAY":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("HIDDEN_FACES_OVERLAY", {})
                            for key_, default_ in (
                                ("hidden_faces_rays", 128),
                                ("hidden_faces_in_front", False),
                            ):
                                if hasattr(prefs, key_):
                                    setattr(prefs, key_,
                                            safe_get(value, key_, defaults.get(key_, default_)))

                    case "NEGATIVE_SCALE_OVERLAY":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("NEGATIVE_SCALE_OVERLAY", {})
                            if hasattr(prefs, "negative_scale_color"):
                                prefs.negative_scale_color = safe_get(
                                    value, "negative_scale_color",
                                    defaults.get("negative_scale_color",
                                                 (1.0, 0.0, 0.0, 0.35)))

                    case "ATTRIBUTES":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("ATTRIBUTES", {})
                            if hasattr(prefs, "attr_preview_max_labels"):
                                prefs.attr_preview_max_labels = safe_get(
                                    value, "attr_preview_max_labels",
                                    defaults.get("attr_preview_max_labels", 2000))

                    case "MATERIALS_PANEL":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("MATERIALS_PANEL", {})
                            # "SHELF" was Blender's asset shelf before the
                            # iOps shelf took the Shelf name
                            if value.get("materials_ui_mode") == "SHELF":
                                value = dict(value, materials_ui_mode="LIBRARY_SHELF")
                            for key_, default_ in (
                                ("materials_thumbnail_size", 4),
                                ("materials_list_rows", 8),
                                ("materials_gallery_rows", 3),
                                ("materials_stack_duplicates", True),
                                ("materials_default_view", "LIST"),
                                ("materials_ui_mode", "PANEL"),
                                ("materials_import_method", "APPEND_REUSE"),
                                ("materials_library", ""),
                                ("materials_popup_width", 12),
                                ("materials_shelf_height", 150),
                                ("materials_shelf_thumbnail", 72),
                                ("materials_highlight_hover", True),
                                ("materials_highlight_outline", 1.5),
                                ("materials_highlight_max_tris", 2000000),
                                ("materials_shelf_tools_direction", "ROW"),
                                ("materials_shelf_tools_position", "CENTER"),
                                ("materials_shelf_align", "CENTER"),
                                ("materials_shelf_width", 100),
                            ):
                                if hasattr(prefs, key_):
                                    try:
                                        setattr(prefs, key_,
                                                safe_get(value, key_, defaults.get(key_, default_)))
                                    except (TypeError, ValueError) as e:
                                        print(f"IOPS Prefs: Skipping invalid value for {key_} - {e}")

                    case "UI_TEXT_STAT":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("UI_TEXT_STAT", {})
                            prefs.iops_stat = safe_get(value, "iops_stat", defaults.get("iops_stat", True))
                            prefs.show_filename_stat = safe_get(value, "show_filename_stat", defaults.get("show_filename_stat", True))
                            for key_, default_ in (
                                ("iops_ss_header", True),
                                ("iops_instance_edit_header", True),
                                ("iops_instance_edit_p4", True),
                                ("iops_instance_edit_worker_timeout", 300),
                                ("iops_instance_edit_backup_location", "NEXT_TO_SOURCE"),
                                ("iops_instance_edit_backup_dir", ""),
                                ("iops_instance_edit_backup_count", 3),
                                ("iops_instance_edit_prune_only_mine", True),
                                ("show_filename_full_path", False),
                                ("show_dimensions_stat", True),
                                ("show_instances_stat", False),
                                ("show_collection_stat", True),
                                ("show_modifiers_stat", False),
                                ("show_material_stat", False),
                                ("show_material_users_stat", False),
                                ("show_material_max_rows", 8),
                                ("show_parent_stat", False),
                                ("show_units_stat", False),
                                ("show_empty_mesh_stat", True),
                                ("show_view_position_stat", False),
                            ):
                                setattr(prefs, key_,
                                        safe_get(value, key_, defaults.get(key_, default_)))

                    case "TEXTURE_TO_MATERIAL":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("TEXTURE_TO_MATERIAL", {})
                            prefs.texture_to_material_prefixes = safe_get(value, "texture_to_material_prefixes",
                                defaults.get("texture_to_material_prefixes", "env_"))
                            prefs.texture_to_material_suffixes = safe_get(value, "texture_to_material_suffixes",
                                defaults.get("texture_to_material_suffixes", "_df,_dfa,_mk,_emk,_nm"))
                    
                    case "SNAP_COMBOS":
                        # In Blender 5.0, snap combos are stored in JSON file only
                        # No need to set ID properties - they're read directly from JSON
                        # This case is kept for compatibility but snap combos are handled
                        # directly in snap_combos.py via JSON file
                        pass
                    
                    case "MODIFIER_WINDOW":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("MODIFIER_WINDOW", {})
                            prefs.modifier_window_method = safe_get(value, "modifier_window_method",
                                defaults.get("modifier_window_method", "RENDER"))

                    case "VISUAL_UV":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("VISUAL_UV", {})
                            if hasattr(prefs, "visual_uv_normal_offset"):
                                prefs.visual_uv_normal_offset = safe_get(
                                    value, "visual_uv_normal_offset",
                                    defaults.get("visual_uv_normal_offset", 0.002))
                            if hasattr(prefs, "visual_uv_random_range"):
                                prefs.visual_uv_random_range = safe_get(
                                    value, "visual_uv_random_range",
                                    defaults.get("visual_uv_random_range", 2))
                            if hasattr(prefs, "visual_uv_gizmo_padding"):
                                prefs.visual_uv_gizmo_padding = safe_get(
                                    value, "visual_uv_gizmo_padding",
                                    defaults.get("visual_uv_gizmo_padding", 0))
                            for i in range(8):
                                key_ = f"island_palette_{i}"
                                if not hasattr(prefs, key_):
                                    continue
                                col = safe_get(value, key_, defaults.get(key_))
                                if isinstance(col, (list, tuple)) and len(col) == 4:
                                    try:
                                        setattr(prefs, key_, tuple(float(c) for c in col))
                                    except (TypeError, ValueError) as e:
                                        print(f"IOPS Prefs: Skipping invalid value for {key_} - {e}")

                    case "MODIFIERS_PANEL":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("MODIFIERS_PANEL", {})
                            for key_, default_ in (
                                ("modifiers_grid_columns", 6),
                                ("modifiers_show_stack", True),
                            ):
                                if hasattr(prefs, key_):
                                    try:
                                        setattr(prefs, key_,
                                                safe_get(value, key_, defaults.get(key_, default_)))
                                    except (TypeError, ValueError) as e:
                                        print(f"IOPS Prefs: Skipping invalid value for {key_} - {e}")

                            # Grid slots: replace the whole list only when
                            # the JSON carries one (older files don't). An
                            # empty list is honoured too — the seed timer
                            # refills an empty grid with the curated set.
                            grid = value.get("grid")
                            if isinstance(grid, list) and hasattr(prefs, "modifiers_grid_items"):
                                from ...operators.modifiers import iops_mod_defaults as mod_defaults
                                items = prefs.modifiers_grid_items
                                items.clear()
                                for slot in grid:
                                    if not isinstance(slot, dict):
                                        continue
                                    mod_type = slot.get("mod_type")
                                    if not isinstance(mod_type, str) or not mod_type:
                                        continue
                                    item = items.add()
                                    item.mod_type = mod_type
                                    label = slot.get("label", "")
                                    item.label = label if isinstance(label, str) else ""
                                    settings = slot.get("settings")
                                    group = mod_defaults.get_group(item, mod_type)
                                    if group is not None and isinstance(settings, dict) and settings:
                                        mod_defaults.set_group_values(group, settings)
                                prefs.modifiers_grid_index = min(
                                    prefs.modifiers_grid_index, max(len(items) - 1, 0))

                            # Sort-order rules, same replace-when-present rule.
                            for json_key, band, index_prop in (
                                ("sort_head", "mod_sort_head", "mod_sort_head_index"),
                                ("sort_tail", "mod_sort_tail", "mod_sort_tail_index"),
                            ):
                                rules = value.get(json_key)
                                if not isinstance(rules, list) or not hasattr(prefs, band):
                                    continue
                                items = getattr(prefs, band)
                                items.clear()
                                for rule in rules:
                                    if not isinstance(rule, dict):
                                        continue
                                    mod_type = rule.get("mod_type")
                                    if not isinstance(mod_type, str) or not mod_type:
                                        continue
                                    it = items.add()
                                    it.mod_type = mod_type
                                    names = rule.get("names", "")
                                    it.names = names if isinstance(names, str) else ""
                                    pin = rule.get("pin_to_last", False)
                                    it.pin_to_last = pin if isinstance(pin, bool) else False
                                setattr(prefs, index_prop, min(
                                    getattr(prefs, index_prop), max(len(items) - 1, 0)))
                            if hasattr(prefs, "mod_sort_seeded") and "mod_sort_seeded" in value:
                                seeded = value.get("mod_sort_seeded")
                                if isinstance(seeded, bool):
                                    prefs.mod_sort_seeded = seeded

                    case "RADIAL_ARRAY":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("RADIAL_ARRAY", {})
                            for attr, default_ in (("radial_array_remember_settings", True),
                                                   ("radial_array_heavy_polygons", 50000)):
                                if hasattr(prefs, attr):
                                    setattr(prefs, attr,
                                            safe_get(value, attr, defaults.get(attr, default_)))

                    case "MIRROR_ROTATE":
                        if isinstance(value, dict):
                            defaults = default_prefs.get("MIRROR_ROTATE", {})
                            for attr in ("mirror_rotate_method",
                                         "mirror_rotate_apply_mirror",
                                         "mirror_rotate_apply_rotate",
                                         "mirror_rotate_pivot",
                                         "mirror_rotate_orientation",
                                         "mirror_rotate_axis",
                                         "mirror_rotate_clone"):
                                try:
                                    setattr(prefs, attr,
                                            safe_get(value, attr, defaults.get(attr)))
                                except (TypeError, ValueError):
                                    pass

                    case "THEME":
                        if isinstance(value, dict) and hasattr(prefs, "iops_theme"):
                            theme = prefs.iops_theme
                            # 1) Restore ALL saved theme values (colors, font
                            #    sizes, HUD placement, ...) — the last active
                            #    state, including manual tweaks. Missing keys
                            #    keep their current/default values.
                            values = safe_get(value, "values", {})
                            if isinstance(values, dict) and values:
                                from .io_theme import apply_theme_dict
                                apply_theme_dict(theme, values)
                            # 2) Restore the preset NAME afterwards (selection
                            #    state only — applying it would re-load the
                            #    preset file and clobber the tweaks above).
                            #    Missing/empty name falls back to the first
                            #    preset via the enum getter.
                            name = safe_get(value, "theme_preset_name", "")
                            if isinstance(name, str):
                                theme.theme_preset_name = name

                    case "WIDGETS":
                        # Legacy section (widget UI state moved into the
                        # .blend, Scene.IOPS.widgets_ui_state) — ignored
                        # so old exported prefs JSONs load without noise.
                        pass

                    case _:
                        print(f"IOPS Prefs: No entry for {key}")
            
            except Exception as e:
                print(f"IOPS Prefs: Error processing section '{key}' - {e}")
                continue
        
        # Save the preferences to ensure any missing attributes are filled with defaults
        print("IOPS Preferences loaded successfully.")
        
    except Exception as e:
        print(f"IOPS Preferences: Unexpected error - {e}. Creating new preferences file.")
        save_iops_preferences()
        return


class IOPS_OT_SaveAddonPreferences(bpy.types.Operator):
    bl_idname = "iops.save_addon_preferences"
    bl_label = "Save Addon Preferences"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        save_iops_preferences()
        print("IOPS Preferences were Saved.")
        return {"FINISHED"}


class IOPS_OT_LoadAddonPreferences(bpy.types.Operator):
    bl_idname = "iops.load_addon_preferences"
    bl_label = "Load Addon Preferences"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        load_iops_preferences()
        print("IOPS Preferences were Loaded")
        return {"FINISHED"}
