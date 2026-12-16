"""Stage navigation and project preparation in a dedicated Blender sidebar."""

from __future__ import annotations

import bpy

from .core import STAGE_LABELS, millimeters_per_blender_unit
from .state import active_project, stage_status

FUTURE_STAGES = {
    "ANALYZE": ("Shrinkage and undercut analysis", "Scheduled after the cellular geometry prototype (milestone C)"),
    "REGIONS": ("Draw splitting lines and assign regions", "Scheduled for milestone D"),
    "GROW": ("Grow shared cutting surfaces", "Scheduled for milestones E and F"),
    "PARTS": ("Construct closed mold pieces", "Scheduled for milestone G"),
    "LOCKS": ("Place paired registration locks", "Scheduled for milestone H"),
    "FORMWORKS": ("Generate from editable parametric drawings", "Scheduled for milestone I"),
}


class MWF_UL_projects(bpy.types.UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active_data, _active_property, _index):
        row = layout.row(align=True)
        row.prop(item, "name", text="", emboss=False, icon="OUTLINER_COLLECTION")
        status = stage_status(item, "PREPARE")
        row.label(text="", icon={"READY": "CHECKMARK", "STALE": "ERROR", "EMPTY": "RADIOBUT_OFF"}[status])


class MWF_UL_directions(bpy.types.UIList):
    def draw_item(self, _context, layout, _data, item, _icon, _active_data, _active_property, _index):
        row = layout.row(align=True)
        row.prop(item, "selected", text="")
        row.prop(item, "name", text="", emboss=False, icon="EMPTY_AXIS")
        if item.validation_message:
            row.label(text="", icon="ERROR")


class VIEW3D_PT_mold_workflow(bpy.types.Panel):
    bl_label = "Mold Workflow · Foundation"
    bl_idname = "VIEW3D_PT_mold_workflow"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Mold Workflow"

    def draw(self, context):
        layout = self.layout
        settings = context.scene.mold_workflow
        layout.label(text="Milestone A · Projects and preparation", icon="INFO")
        layout.template_list(
            "MWF_UL_projects", "", settings, "projects", settings,
            "active_project_index", rows=max(2, min(5, len(settings.projects))),
        )
        row = layout.row(align=True)
        row.operator("mwf.project_add", text="From Selected", icon="ADD")
        row.operator("mwf.project_duplicate", text="", icon="DUPLICATE")
        row.operator("mwf.project_remove", text="", icon="TRASH")
        project = active_project(context.scene)
        if project is None:
            layout.label(text="Select source meshes to create mold projects")
            return

        layout.prop(project, "source_object")
        row = layout.row(align=True)
        op = row.operator("mwf.select_object", text="Select Source", icon="MESH_DATA")
        op.role = "SOURCE"
        op = row.operator("mwf.select_object", text="Select Working", icon="EDITMODE_HLT")
        op.role = "WORKING"
        layout.prop(project, "active_stage", text="Stage")
        key = project.active_stage
        stage = project.stages.get(key)
        box = layout.box()
        box.label(text=STAGE_LABELS[key])
        status = stage_status(project, key)
        box.label(
            text={"READY": "Prepared", "STALE": "Stale · update required", "EMPTY": "No generated result"}[status],
            icon={"READY": "CHECKMARK", "STALE": "ERROR", "EMPTY": "RADIOBUT_OFF"}[status],
        )
        if key == "PREPARE":
            box.prop(project, "working_ratio", slider=True)
            box.operator("mwf.prepare", icon="FILE_REFRESH")
            box.operator("mwf.verify", icon="VIEWZOOM")
            if project.source_triangles:
                box.label(text=f"Snapshot: {project.source_triangles:,} triangles")
                box.label(text=f"Working: {project.working_triangles:,} triangles")
            if project.working_object:
                scale = millimeters_per_blender_unit(context.scene.unit_settings.scale_length)
                dimensions = project.working_object.dimensions
                box.label(text="Size (mm): " + " × ".join(f"{value * scale:.3f}" for value in dimensions))
            box.label(text="Working copy is editable; snapshot is preserved")
            if stage and stage.dirty:
                box.label(text=stage.reason, icon="INFO")
        else:
            title, schedule = FUTURE_STAGES[key]
            box.label(text=title)
            box.label(text=schedule, icon="INFO")
            if key == "LOCKS":
                box.label(text=f"Default diameter clearance: {project.lock_diameter_clearance_mm:.3f} mm")
        if project.validation_message:
            box.label(text=project.validation_message, icon="ERROR")

        directions = layout.box()
        directions.label(text="Named Pull Directions", icon="EMPTY_AXIS")
        directions.template_list(
            "MWF_UL_directions", "", project, "directions", project,
            "active_direction_index", rows=max(2, min(5, len(project.directions))),
        )
        grid = directions.grid_flow(row_major=True, columns=3, align=True)
        for key, label in (("POS_X", "+X"), ("POS_Y", "+Y"), ("POS_Z", "+Z"), ("NEG_X", "−X"), ("NEG_Y", "−Y"), ("NEG_Z", "−Z")):
            grid.operator("mwf.direction_add", text=label).axis = key
        directions.operator("mwf.direction_add", text="Add From View", icon="HIDE_OFF").axis = "VIEW"
        if project.directions:
            index = min(project.active_direction_index, len(project.directions) - 1)
            item = project.directions[index]
            directions.prop(item, "name", text="Name")
            directions.prop(item, "vector")
            row = directions.row(align=True)
            row.operator("mwf.select_object", text="Select Arrow", icon="RESTRICT_SELECT_OFF").role = "ARROW"
            row.operator("mwf.direction_remove", text="Remove", icon="X")
            if item.validation_message:
                directions.label(text=item.validation_message, icon="ERROR")
        directions.label(text="Axes use this project's model frame")
        directions.label(text="Overlay tools arrive in milestone C", icon="INFO")
