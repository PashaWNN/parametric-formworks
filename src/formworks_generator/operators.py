"""Blender operators exposed by Formworks Generator."""

from __future__ import annotations

import traceback

import bpy

from .axis import canonical_dimensions
from .blender_bridge import create_formwork_object
from .geometry import generate_formwork
from .measurements import measure_evaluated_mesh
from .models import FormworkParameters
from .units import parameter_length_scale


def _parameters_from_scene(settings, scene) -> FormworkParameters:
    scale = parameter_length_scale(
        settings.parameter_units,
        scene.unit_settings.scale_length,
    )
    return FormworkParameters(
        offset=settings.offset * scale,
        height_offset=settings.height_offset * scale,
        corner_radius=settings.corner_radius * scale,
        thickness=settings.thickness * scale,
        connector_length=settings.connector_length * scale,
        stiffener_width=settings.stiffener_width * scale,
        stiffener_height=settings.stiffener_height * scale,
        mold_half_gap=settings.mold_half_gap * scale,
        tessellation_tolerance=settings.tessellation_tolerance * scale,
    )


class FORMWORKS_OT_generate(bpy.types.Operator):
    bl_idname = "object.formworks_generate"
    bl_label = "Generate Formworks"
    bl_description = "Generate one placed formwork for every selected mesh object"
    bl_options = {"REGISTER", "UNDO"}

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT" and any(
            obj.type == "MESH" and not obj.get("formworks_generator")
            for obj in context.selected_objects
        )

    def execute(self, context):
        source_objects = [
            obj
            for obj in context.selected_objects
            if obj.type == "MESH" and not obj.get("formworks_generator")
        ]
        source_objects.sort(key=lambda obj: obj.name_full.casefold())
        if not source_objects:
            self.report({"ERROR"}, "Select at least one source mesh object")
            return {"CANCELLED"}

        scene = context.scene
        settings = scene.formworks_settings
        parameters = _parameters_from_scene(settings, scene)
        results = scene.formworks_results
        results.clear()
        depsgraph = context.evaluated_depsgraph_get()

        generated_count = 0
        error_count = 0
        for source in source_objects:
            result = results.add()
            result.source_object = source
            result.source_name = source.name_full
            try:
                measurement = measure_evaluated_mesh(source, depsgraph)
                model = canonical_dimensions(measurement.dimensions, settings.vertical_axis)
                generated = generate_formwork(model, parameters)
                formwork = create_formwork_object(
                    source=source,
                    measurement=measurement,
                    generated=generated,
                    vertical_axis=settings.vertical_axis,
                    model_height=model.height,
                )
                result.generated_object = formwork
                result.inner_volume = generated.inner_volume
                result.mesh_volume = measurement.volume
                result.target_volume = generated.inner_volume - measurement.volume
                result.is_manifold = measurement.is_manifold
                generated_count += 1
            except Exception as exc:  # Continue the batch and expose errors per object.
                result.error = str(exc) or exc.__class__.__name__
                error_count += 1
                traceback.print_exc()

        scene.formworks_result_index = 0
        if generated_count == 0:
            self.report({"ERROR"}, f"No formworks generated ({error_count} errors)")
            return {"CANCELLED"}

        if error_count:
            self.report(
                {"WARNING"},
                f"Generated {generated_count} formworks; {error_count} objects failed",
            )
        else:
            self.report({"INFO"}, f"Generated {generated_count} formworks")
        return {"FINISHED"}
