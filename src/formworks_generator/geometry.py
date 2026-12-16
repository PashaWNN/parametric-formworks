"""CAD geometry adapted from the original standalone formworks.py script."""

from __future__ import annotations

from .models import FormworkParameters, GeneratedFormwork, ModelDimensions


def generate_formwork(
    model: ModelDimensions, parameters: FormworkParameters
) -> GeneratedFormwork:
    """Generate and tessellate one formwork in its canonical local frame.

    build123d is imported lazily so the add-on can register and show a useful
    error if an unpackaged development copy is installed without its wheels.
    """

    model.validate()
    parameters.validate_for(model)

    try:
        from build123d import (
            BuildLine,
            BuildPart,
            BuildSketch,
            FilletPolyline,
            Plane,
            Polyline,
            Side,
            add,
            extrude,
            make_face,
            mirror,
            offset,
        )
    except ImportError as exc:
        raise RuntimeError(
            "build123d is unavailable. Install a packaged extension built with "
            "tools/build_extension.py so its wheels are included."
        ) from exc

    def corner_line(*points: tuple[float, float]) -> None:
        if parameters.corner_radius > 0.0:
            FilletPolyline(*points, radius=float(parameters.corner_radius))
        else:
            Polyline(*points)

    half_width = model.width / 2.0 + parameters.offset
    half_length = model.length / 2.0 + parameters.offset
    total_height = model.height + parameters.height_offset

    # This is deliberately kept structurally close to the proven standalone
    # algorithm so future changes can be compared line by line.
    with BuildSketch():
        with BuildLine() as base_line:
            corner_line((0.0, 0.0), (half_width, 0.0), (half_width, half_length))
            Polyline(
                (half_width, half_length),
                (
                    half_width
                    + parameters.thickness
                    + parameters.connector_length,
                    half_length,
                ),
            )
            mirror(about=Plane.YZ)

    with BuildPart() as part_single:
        with BuildSketch() as part_single_sketch:
            with BuildLine():
                add(base_line)
                offset(amount=parameters.thickness, side=Side.LEFT)
            make_face()
        extrude(part_single_sketch.face(), amount=total_height)

        with BuildSketch() as stiffener_sketch:
            with BuildLine():
                add(base_line)
                offset(
                    amount=parameters.thickness + parameters.stiffener_width,
                    side=Side.LEFT,
                )
            make_face()
        extrude(stiffener_sketch.face(), amount=parameters.stiffener_height)

    with BuildPart() as parts:
        add(part_single.part)
        mirror(about=Plane.XZ.offset(-(half_length + parameters.mold_half_gap)))

    with BuildPart() as volume_part:
        with BuildSketch():
            with BuildLine():
                corner_line(
                    (0.0, -half_length),
                    (half_width, -half_length),
                    (half_width, 0.0),
                )
                Polyline((half_width, 0.0), (0.0, 0.0))
                mirror(about=Plane.YZ)
                mirror(about=Plane.XZ)
            make_face()
        extrude(amount=total_height)

    shape = parts.part
    vertices, triangles = shape.tessellate(parameters.tessellation_tolerance)
    return GeneratedFormwork(
        vertices=tuple(tuple(float(value) for value in vertex) for vertex in vertices),
        triangles=tuple(tuple(int(index) for index in face) for face in triangles),
        inner_volume=float(volume_part.part.volume),
    )
