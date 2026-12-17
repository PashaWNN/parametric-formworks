# Formworks Generator for Blender

A Blender extension for generating parametric mold formworks from mesh objects
and analyzing directional undercuts. It reports the source mesh volume, mold
inner-space volume, and their difference. Geometry generation uses build123d
and Open Cascade.

This repository also includes **Mold Workflow**, a separate extension for
organizing mold projects, working copies, and pull directions. See the
[foundation guide](docs/mold_workflow_foundation.md) for its current scope.

## Installation

1. Download a Formworks Generator ZIP matching your operating system,
   architecture, and Blender Python version from a release or build one using
   the instructions below.
2. In Blender, open **Edit > Preferences > Add-ons** and choose
   **Install from Disk** from the menu.
3. Select the ZIP and enable **Formworks Generator**.
4. Open the 3D View sidebar with **N** and select the **Formworks** tab.

Blender 5.3.1 on Apple Silicon uses the `cp313` package. Blender builds using
Python 3.11 require `cp311`. The package includes native CAD dependencies and
may take time to install or load on first use.

## Build from source

Install Python 3.11 or newer with pip and have Blender available. Run from the
repository root.

```bash
python3 tools/build_extension.py --blender /path/to/blender
```

The script detects Blender's Python version and writes the ZIP to `dist/`.
To build for other platforms, repeat `--platform` as needed.

```bash
python3 tools/build_extension.py --blender /path/to/blender \
  --platform macos-arm64 --platform windows-x64
```

Supported build targets are `macos-arm64`, `macos-x64`, `linux-x64`, and
`windows-x64`. Use `--python-version 3.13` or `--python-version 3.11` to
override the detected version for cross-building. Runtime testing has been
performed on Apple Silicon. Wheel resolution was checked for all four targets.

To build the separate Mold Workflow extension, run
`python3 tools/build_mold_workflow.py --blender /path/to/blender`.
Its installation and use are covered in the [foundation guide](docs/mold_workflow_foundation.md).

## Use


1. Select one or more mesh objects in Object Mode.
2. Open **3D View > Sidebar > Formworks**.
3. Choose **Millimeters** for physically scaled scenes (the default), then set
   the formwork values. The add-on converts them using the scene Unit Scale.
   Choose **Blender Units** only for legacy unitless models whose coordinate
   values themselves represent millimeters.
4. Choose the source-local vertical axis. Z is the default; X and Y rotate the
   generated formwork so that axis is vertical for the mold.
5. Click **Generate for N Selected**.

The latest batch is shown in the results list. Volumes respect the scene unit
settings when formatted. A warning appears for non-manifold source meshes,
because their calculated volume may not be physically meaningful.

## Undercut analysis

1. Choose a mesh in **Formworks > Undercut Analysis > Target**.
2. Add any number of pull directions with the +X/−X, +Y/−Y, +Z/−Z, or
   **Add From View** buttons. Each direction is a visible arrow object. Select
   and rotate an arrow in Object Mode to define an arbitrary direction.
3. Set the minimum draft angle and the physical **Ignore Details Below** value,
   then run **Analyze All**. Use **Analyze Active** after adjusting one arrow.
4. Use **Active Direction** display mode and select a direction in the list to
   inspect its cached color overlay:
   green means no obstruction was hit, red is blocked by overlapping geometry,
   orange has insufficient draft, and blue hit geometry that was deliberately
   accepted by the detail-thickness or sample-coverage filter.
5. Check multiple directions in the direction list, run **Analyze Checked**, and
   switch the display to **Selected Directions**. A direction's own color means
   the area is accessible only from that direction. A lighter blend means it is
   accessible from two or more checked directions. Red means none of the
   checked directions can release it.

The earlier automatic mold-part assignment and click-to-grow assignment tools
have been removed. A future painted-region and shared cutting-wall design is
recorded in `docs/postponed_mold_partition_design.md`, but is intentionally not
part of the current analysis workflow.

**Ignore Details Below** is deliberately expressed as a length, in millimeters
or Blender units. It ignores a closed obstruction when its projected thickness
between ray entry and exit is no greater than that value. It does not ignore a
large obstruction merely because the empty gap before it is small. It also
accepts isolated warning islands whose total area is smaller than approximately
the value squared. Use zero for strict geometric analysis; start around the
smallest feature your mold process can reliably reproduce for scanned or noisy
models.

When a ray intersects several shells or folds, accepting one thin obstruction
does not accept the rest of the path.

Only one localized thin obstruction can be accepted on a ray. Entering a second
shell, or entering overlapping geometry again before the first exit, is always
treated as a complex undercut and remains blocked.

The analysis uses evaluated geometry and geometric triangle normals. Consistent,
outward-facing mesh normals are therefore important. Direction arrows and UI
settings are saved in the `.blend`; computed overlays are intentionally cached
in memory and should be recalculated after reopening the file, editing the mesh,
changing a modifier, rotating an arrow, or changing an analysis setting.

Sampling controls the number of visibility rays per triangle. **Balanced** is a
good default. **Detailed** catches narrow partial overlaps more reliably at the
cost of analysis time on dense meshes.

## Dependency packaging

The build uses the pinned packages in `requirements-wheel.txt`. The target
Open Cascade wheel requires `cadquery-vtk` on Python 3.13 and `vtk` on 3.11.
`requirements-wheel-vtk.txt` constrains both distributions. Blender's
extension builder validates the staged manifest and bundled wheels.

## Development checks

The core dimension mapping and parameter validation work outside Blender:

```bash
PYTHONPATH=src python3 -m unittest discover -s tests
python3 -m compileall -q src tools tests
```

After installing and enabling the built ZIP in a test profile, the Blender-side
generation test can be run with:

```bash
blender --background --python-exit-code 1 --python tests/blender_smoke.py
blender --background --python-exit-code 1 --python tests/blender_undercut_smoke.py
```
