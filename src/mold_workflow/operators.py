"""Authoring operations for independent mold projects and directions."""

import bpy
from bpy.props import EnumProperty
from mathutils import Matrix, Vector

from .core import new_id, unique_name
from .geometry import prepare_working_copy, remove_owned_object, tag_owned, verify_source
from .state import active_project, initialize_stages, invalidate, transaction

AXES = {
    "POS_X": ((1, 0, 0), "+X"),
    "NEG_X": ((-1, 0, 0), "−X"),
    "POS_Y": ((0, 1, 0), "+Y"),
    "NEG_Y": ((0, -1, 0), "−Y"),
    "POS_Z": ((0, 0, 1), "+Z"),
    "NEG_Z": ((0, 0, -1), "−Z"),
}


def new_project(scene, source, name=None):
    settings = scene.mold_workflow
    with transaction():
        project = settings.projects.add()
        project.uuid = new_id()
        project.name = unique_name(name or source.name, (item.name for item in settings.projects if item != project))
        project.source_object = source
        collection = bpy.data.collections.new(f"Mold · {project.name}")
        collection["mwf_owner"] = project.uuid
        scene.collection.children.link(collection)
        project.owned_collection = collection
        frame = bpy.data.objects.new(f"{project.name} · Model Frame", None)
        collection.objects.link(frame)
        tag_owned(frame, project, "FRAME")
        frame.empty_display_type = "PLAIN_AXES"
        frame.empty_display_size = max(max(source.dimensions) * 0.15, 0.001)
        frame.lock_location = (True, True, True)
        frame.lock_rotation = (True, True, True)
        frame.lock_scale = (True, True, True)
        frame.hide_select = True
        project.frame_object = frame
        initialize_stages(project)
        settings.active_project_index = len(settings.projects) - 1
    return project


class MWF_OT_project_add(bpy.types.Operator):
    bl_idname = "mwf.project_add"
    bl_label = "Create Mold Projects"
    bl_description = "Create and prepare an independent mold project for each selected source mesh"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and any(
            obj.type == "MESH" and not obj.get("mwf_owner") for obj in context.selected_objects
        )

    def execute(self, context):
        sources = [obj for obj in context.selected_objects if obj.type == "MESH" and not obj.get("mwf_owner")]
        prepared = 0
        for source in sources:
            project = new_project(context.scene, source)
            try:
                prepare_working_copy(project, context)
                prepared += 1
            except (RuntimeError, ValueError) as exc:
                project.validation_message = str(exc)
                self.report({"WARNING"}, f"{source.name}: {exc}")
        self.report({"INFO"}, f"Created {len(sources)} projects; prepared {prepared} working copies")
        return {"FINISHED"}


class MWF_OT_prepare(bpy.types.Operator):
    bl_idname = "mwf.prepare"
    bl_label = "Rebuild Working Copy"
    bl_description = "Replace the project's snapshot and working copy from its evaluated source"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and active_project(context.scene) is not None

    def invoke(self, context, _event):
        project = active_project(context.scene)
        if project.working_object:
            return context.window_manager.invoke_confirm(self, _event)
        return self.execute(context)

    def execute(self, context):
        project = active_project(context.scene)
        try:
            prepare_working_copy(project, context)
        except (RuntimeError, ValueError) as exc:
            project.validation_message = str(exc)
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"}, f"Prepared {project.working_triangles:,} working triangles")
        return {"FINISHED"}


class MWF_OT_verify(bpy.types.Operator):
    bl_idname = "mwf.verify"
    bl_label = "Check Source Changes"
    bl_description = "Check the evaluated mesh, modifiers, transforms, and unit scale against the saved snapshot"
    bl_options = {"REGISTER"}

    @classmethod
    def poll(cls, context):
        return active_project(context.scene) is not None

    def execute(self, context):
        project = active_project(context.scene)
        try:
            unchanged = verify_source(project, context)
        except (RuntimeError, ValueError) as exc:
            self.report({"ERROR"}, str(exc))
            return {"CANCELLED"}
        self.report({"INFO"} if unchanged else {"WARNING"}, "Source matches snapshot" if unchanged else "Source changed or is not prepared; rebuild the working copy")
        return {"FINISHED"}


class MWF_OT_project_duplicate(bpy.types.Operator):
    bl_idname = "mwf.project_duplicate"
    bl_label = "Duplicate Mold Project"
    bl_description = "Copy the project with independent geometry and direction IDs; retain its source reference"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        project = active_project(context.scene)
        return (
            context.mode == "OBJECT" and project is not None
            and project.source_object is not None and project.frame_object is not None
            and project.owned_collection is not None
        )

    def execute(self, context):
        original = active_project(context.scene)
        project = new_project(context.scene, original.source_object, original.name)
        with transaction():
            project.frame_object.matrix_world = original.frame_object.matrix_world.copy()
            mapping = {original.frame_object: project.frame_object}
            for obj in (original.source_snapshot, original.working_object):
                if obj is None:
                    continue
                copied = obj.copy()
                copied.data = obj.data.copy()
                project.owned_collection.objects.link(copied)
                tag_owned(copied, project, obj["mwf_role"])
                copied.parent = project.frame_object
                copied.matrix_parent_inverse = obj.matrix_parent_inverse.copy()
                copied.matrix_basis = obj.matrix_basis.copy()
                mapping[obj] = copied
            project.source_snapshot = mapping.get(original.source_snapshot)
            project.working_object = mapping.get(original.working_object)
            for field in (
                "working_ratio", "prepared_scale_length", "source_fingerprint",
                "source_matrix_signature", "source_triangles", "working_triangles",
                "lock_diameter_clearance_mm", "validation_message",
            ):
                setattr(project, field, getattr(original, field))
            source_stage = original.stages["PREPARE"]
            stage = project.stages["PREPARE"]
            for field in ("has_result", "dirty", "input_revision", "result_revision", "reason"):
                setattr(stage, field, getattr(source_stage, field))
            for item in original.directions:
                copied_item = project.directions.add()
                copied_item.uuid = new_id()
                copied_item.project_uuid = project.uuid
                copied_item.name = item.name
                copied_item.vector = item.vector
                copied_item.selected = item.selected
                if item.arrow_object:
                    arrow = item.arrow_object.copy()
                    project.owned_collection.objects.link(arrow)
                    tag_owned(arrow, project, "DIRECTION")
                    arrow["mwf_direction"] = copied_item.uuid
                    arrow.parent = project.frame_object
                    arrow.matrix_parent_inverse = item.arrow_object.matrix_parent_inverse.copy()
                    arrow.matrix_basis = item.arrow_object.matrix_basis.copy()
                    copied_item.arrow_object = arrow
            project.active_direction_index = original.active_direction_index
        self.report({"INFO"}, "Duplicated project with independent working geometry and directions")
        return {"FINISHED"}


class MWF_OT_project_remove(bpy.types.Operator):
    bl_idname = "mwf.project_remove"
    bl_label = "Remove Mold Project"
    bl_description = "Remove this project's owned geometry and directions; preserve its original source"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and active_project(context.scene) is not None

    def invoke(self, context, event):
        return context.window_manager.invoke_confirm(self, event)

    def execute(self, context):
        settings = context.scene.mold_workflow
        project = active_project(context.scene)
        project_id = project.uuid
        collection = project.owned_collection
        # Exact referenced objects only. User-created copies and unrelated
        # collection content are not recursively deleted by owner tags.
        objects = [item.arrow_object for item in project.directions]
        objects += [project.source_snapshot, project.working_object, project.frame_object]
        with transaction():
            for obj in objects:
                remove_owned_object(obj, project_id)
            settings.projects.remove(settings.active_project_index)
            settings.active_project_index = max(0, min(settings.active_project_index, len(settings.projects) - 1))
            if collection is not None and not collection.objects and not collection.children:
                bpy.data.collections.remove(collection)
        self.report({"INFO"}, "Removed project-owned copies and arrows; original source preserved (Undo available)")
        return {"FINISHED"}


class MWF_OT_select_object(bpy.types.Operator):
    bl_idname = "mwf.select_object"
    bl_label = "Select Project Object"
    bl_options = {"REGISTER"}
    role: EnumProperty(items=(("SOURCE", "Source", ""), ("WORKING", "Working", ""), ("ARROW", "Arrow", "")))

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and active_project(context.scene) is not None

    def execute(self, context):
        project = active_project(context.scene)
        if self.role == "SOURCE":
            obj = project.source_object
        elif self.role == "WORKING":
            obj = project.working_object
        else:
            index = min(project.active_direction_index, len(project.directions) - 1)
            obj = project.directions[index].arrow_object if index >= 0 else None
        if obj is None or obj.name not in context.view_layer.objects:
            self.report({"ERROR"}, "Object is missing or excluded from this view layer")
            return {"CANCELLED"}
        for selected in context.selected_objects:
            selected.select_set(False)
        obj.hide_set(False)
        obj.select_set(True)
        context.view_layer.objects.active = obj
        return {"FINISHED"}


class MWF_OT_direction_add(bpy.types.Operator):
    bl_idname = "mwf.direction_add"
    bl_label = "Add Named Direction"
    bl_description = "Add a project-owned pull direction; rename it in the list"
    bl_options = {"REGISTER", "UNDO"}
    axis: EnumProperty(items=tuple((key, label, "Project model axis") for key, (_vector, label) in AXES.items()) + (("VIEW", "From View", "Point toward the current view"),), default="POS_Z")

    @classmethod
    def poll(cls, context):
        project = active_project(context.scene)
        return (
            context.mode == "OBJECT" and project is not None
            and project.frame_object is not None and project.owned_collection is not None
        )

    def execute(self, context):
        project = active_project(context.scene)
        if self.axis == "VIEW":
            region = getattr(context.space_data, "region_3d", None)
            if region is None:
                self.report({"ERROR"}, "From View needs a 3D View")
                return {"CANCELLED"}
            world_vector = region.view_rotation @ Vector((0, 0, 1))
            vector = project.frame_object.matrix_world.to_quaternion().inverted() @ world_vector
            label = "View"
        else:
            values, label = AXES[self.axis]
            vector = Vector(values)
        with transaction():
            item = project.directions.add()
            item.uuid = new_id()
            item.project_uuid = project.uuid
            item.name = unique_name(f"Pull {label}", (other.name for other in project.directions if other != item))
            item.vector = vector
            arrow = bpy.data.objects.new(f"{project.name} · {item.name}", None)
            project.owned_collection.objects.link(arrow)
            tag_owned(arrow, project, "DIRECTION")
            arrow["mwf_direction"] = item.uuid
            arrow.parent = project.frame_object
            arrow.matrix_parent_inverse = Matrix.Identity(4)
            arrow.rotation_mode = "QUATERNION"
            arrow.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(vector.normalized())
            arrow.empty_display_type = "SINGLE_ARROW"
            source = project.working_object or project.source_object
            arrow.empty_display_size = max(max(source.dimensions) * 0.6, 0.001) if source else 0.1
            arrow.show_in_front = True
            item.arrow_object = arrow
            project.active_direction_index = len(project.directions) - 1
            invalidate(project, "DIRECTION", "A pull direction was added")
        return {"FINISHED"}


class MWF_OT_direction_remove(bpy.types.Operator):
    bl_idname = "mwf.direction_remove"
    bl_label = "Remove Direction"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        project = active_project(context.scene)
        return context.mode == "OBJECT" and project is not None and bool(project.directions)

    def execute(self, context):
        project = active_project(context.scene)
        index = min(project.active_direction_index, len(project.directions) - 1)
        with transaction():
            remove_owned_object(project.directions[index].arrow_object, project.uuid)
            project.directions.remove(index)
            project.active_direction_index = max(0, min(index, len(project.directions) - 1))
            invalidate(project, "DIRECTION", "A pull direction was removed")
        return {"FINISHED"}
