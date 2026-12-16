"""3D View sidebar UI."""

from __future__ import annotations

import bpy


def _format_volume(scene, value: float) -> str:
    units = scene.unit_settings
    if units.system == "NONE":
        return f"{value:,.6g} BU³"

    cubic_meters = value * (units.scale_length**3)
    try:
        return bpy.utils.units.to_string(
            units.system,
            "VOLUME",
            cubic_meters,
            precision=5,
            split_unit=units.use_separate,
        )
    except (TypeError, ValueError):
        return f"{cubic_meters:,.6g} m³"


class FORMWORKS_UL_results(bpy.types.UIList):
    def draw_item(
        self,
        _context,
        layout,
        _data,
        item,
        _icon,
        _active_data,
        _active_property,
        _index,
    ):
        icon = "ERROR" if item.error else "CHECKMARK"
        layout.label(text=item.source_name or "Missing source", icon=icon)


class FORMWORKS_UL_undercut_directions(bpy.types.UIList):
    def draw_item(
        self,
        _context,
        layout,
        _data,
        item,
        _icon,
        _active_data,
        _active_property,
        _index,
    ):
        row = layout.row(align=True)
        row.prop(item, "color", text="")
        arrow = item.direction_object
        icon = "EMPTY_AXIS" if arrow is not None else "ERROR"
        row.prop(item, "include_in_combined", text="")
        row.label(text=item.name or "Pull Direction", icon=icon)
        row.label(text="", icon="CHECKMARK" if item.analyzed else "RADIOBUT_OFF")


class VIEW3D_PT_formworks_generator(bpy.types.Panel):
    bl_label = "Formworks Generator"
    bl_idname = "VIEW3D_PT_formworks_generator"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Formworks"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        settings = scene.formworks_settings

        box = layout.box()
        box.label(text="Formwork Parameters")
        box.prop(settings, "parameter_units")
        if settings.parameter_units == "MILLIMETERS":
            box.label(text="Dimension values below are millimeters", icon="INFO")
        else:
            box.label(text="Dimension values below are Blender units", icon="INFO")
        box.prop(settings, "vertical_axis", expand=True)

        grid = box.grid_flow(row_major=True, columns=2, even_columns=True, align=True)
        grid.prop(settings, "offset")
        grid.prop(settings, "height_offset")
        grid.prop(settings, "corner_radius")
        grid.prop(settings, "thickness")
        grid.prop(settings, "connector_length")
        grid.prop(settings, "stiffener_width")
        grid.prop(settings, "stiffener_height")
        grid.prop(settings, "mold_half_gap")
        grid.prop(settings, "tessellation_tolerance")

        selected_count = sum(
            obj.type == "MESH" and not obj.get("formworks_generator")
            for obj in context.selected_objects
        )
        label = (
            f"Generate for {selected_count} Selected"
            if selected_count
            else "Select Mesh Objects"
        )
        row = layout.row()
        row.scale_y = 1.4
        row.enabled = selected_count > 0
        row.operator("object.formworks_generate", text=label, icon="MOD_SOLIDIFY")

        results = scene.formworks_results
        if not results:
            return

        layout.separator()
        layout.label(text="Latest Results")
        layout.template_list(
            "FORMWORKS_UL_results",
            "",
            scene,
            "formworks_results",
            scene,
            "formworks_result_index",
            rows=min(5, max(2, len(results))),
        )

        index = min(scene.formworks_result_index, len(results) - 1)
        result = results[index]
        details = layout.box()
        details.label(text=result.source_name, icon="MESH_DATA")
        if result.error:
            details.label(text=result.error, icon="ERROR")
            return

        details.label(text=f"Inner space: {_format_volume(scene, result.inner_volume)}")
        details.label(text=f"Source mesh: {_format_volume(scene, result.mesh_volume)}")
        details.label(text=f"Target: {_format_volume(scene, result.target_volume)}")
        if not result.is_manifold:
            details.label(text="Source mesh is not manifold; volume may be invalid", icon="ERROR")
        if result.target_volume < 0.0:
            details.label(text="Source volume exceeds the inner space", icon="ERROR")


class VIEW3D_PT_formworks_undercut(bpy.types.Panel):
    bl_label = "Undercut Analysis"
    bl_idname = "VIEW3D_PT_formworks_undercut"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Formworks"

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.formworks_undercut

        layout.prop(settings, "target_object")
        if settings.target_object is None:
            layout.label(text="Select a mesh, then add a direction", icon="INFO")

        direction_box = layout.box()
        direction_box.label(text="Pull Directions")
        direction_box.template_list(
            "FORMWORKS_UL_undercut_directions",
            "",
            settings,
            "directions",
            settings,
            "active_direction_index",
            rows=max(2, min(6, len(settings.directions))),
        )

        axis_grid = direction_box.grid_flow(
            row_major=True, columns=3, even_columns=True, align=True
        )
        for value, label in (
            ("POS_X", "+X"),
            ("POS_Y", "+Y"),
            ("POS_Z", "+Z"),
            ("NEG_X", "−X"),
            ("NEG_Y", "−Y"),
            ("NEG_Z", "−Z"),
        ):
            operator = axis_grid.operator(
                "object.formworks_undercut_add_direction", text=label
            )
            operator.direction = value
        operator = direction_box.operator(
            "object.formworks_undercut_add_direction",
            text="Add From View",
            icon="HIDE_OFF",
        )
        operator.direction = "VIEW"

        row = direction_box.row(align=True)
        row.enabled = bool(settings.directions)
        row.operator(
            "object.formworks_undercut_select_direction",
            text="Select Arrow",
            icon="RESTRICT_SELECT_OFF",
        )
        row.operator(
            "object.formworks_undercut_reverse_direction",
            text="Reverse",
            icon="FILE_REFRESH",
        )
        row.operator(
            "object.formworks_undercut_remove_direction",
            text="",
            icon="TRASH",
        )
        direction_box.label(
            text="Rotate an arrow, then run Analyze Active or Analyze All",
            icon="ORIENTATION_GIMBAL",
        )

        analysis = layout.box()
        analysis.label(text="Analysis")
        analysis.prop(settings, "minimum_draft_angle")
        row = analysis.row(align=True)
        row.prop(settings, "detail_threshold")
        row.prop(settings, "length_units", text="")
        analysis.prop(settings, "sample_count", expand=True)
        analysis.prop(settings, "blocked_sample_ratio")

        controls_enabled = bool(settings.directions) and settings.target_object is not None
        row = analysis.row(align=True)
        row.enabled = controls_enabled
        operator = row.operator(
            "object.formworks_undercut_analyze",
            text="Analyze Active",
            icon="VIEWZOOM",
        )
        operator.scope = "ACTIVE"
        operator = row.operator(
            "object.formworks_undercut_analyze",
            text="Analyze Checked",
            icon="CHECKBOX_HLT",
        )
        operator.scope = "SELECTED"
        row = analysis.row()
        row.enabled = controls_enabled
        operator = row.operator(
            "object.formworks_undercut_analyze",
            text="Analyze All",
            icon="SHADING_RENDERED",
        )
        operator.scope = "ALL"

        if settings.directions:
            index = min(settings.active_direction_index, len(settings.directions) - 1)
            item = settings.directions[index]
            stats = analysis.column(align=True)
            if item.analyzed:
                stats.label(text=f"Accessible: {item.accessible_count:,}", icon="CHECKMARK")
                stats.label(text=f"Blocked: {item.blocked_count:,}", icon="CANCEL")
                stats.label(text=f"Low draft: {item.low_draft_count:,}", icon="ERROR")
                stats.label(text=f"Ignored detail: {item.ignored_count:,}", icon="INFO")
            else:
                stats.label(text="Active direction needs analysis", icon="RADIOBUT_OFF")

        display = layout.box()
        display.label(text="Display")
        display.prop(settings, "overlay_mode", expand=True)
        row = display.row(align=True)
        row.prop(settings, "overlay_enabled")
        row.prop(settings, "overlay_opacity")
        if settings.overlay_mode == "ACTIVE_DIRECTION":
            legend = display.column(align=True)
            legend.label(text="Green: releasable  •  Red: blocked")
            legend.label(text="Orange: low draft  •  Blue: ignored detail")
        else:
            selected = [item for item in settings.directions if item.include_in_combined]
            analyzed = sum(item.analyzed for item in selected)
            legend = display.column(align=True)
            legend.label(
                text=f"Checked: {len(selected)}  •  Analyzed: {analyzed}",
                icon="CHECKBOX_HLT",
            )
            legend.label(text="Direction color: accessible from one")
            legend.label(text="Light blend: accessible from several")
            legend.label(text="Red: inaccessible from all checked directions")
            if selected and analyzed < len(selected):
                legend.label(text="Run Analyze Checked to refresh all", icon="ERROR")
        display.operator(
            "object.formworks_undercut_clear_analysis",
            text="Clear Analysis",
            icon="X",
        )
