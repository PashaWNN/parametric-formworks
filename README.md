# Formworks Generator for Blender

The new workflow rebuild is being developed as the separate **Mold Workflow**
extension. Its first release provides independent projects, working copies, and
named directions. See [the foundation guide](docs/mold_workflow_foundation.md)
and [rebuild plan](docs/mold_workflow_rebuild_plan.md). The generator described
below remains available as the reference extension.

Formworks Generator is a Blender 4.2+ extension that creates the parametric
formwork from the selected mesh objects and reports three values for each one:

- formwork inner-space volume;
- evaluated source-mesh volume;
- target volume (`inner space - source mesh`).

It also provides directional undercut analysis for planning multi-part molds.
Unlike normal-only shader coloring, the analyzer casts rays against an evaluated
mesh BVH, so an otherwise well-oriented surface is still marked blocked when
another part of a concave model overlaps it in the pull direction.

The CAD construction is adapted from the existing standalone `formworks.py`
algorithm. Generated objects are placed against the source object's evaluated
bounding box, inherit its location and local orientation, and remain in the same
Blender collection. Modifiers are included when measuring the source.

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

## Build an installable extension

Formworks Generator supports Blender's embedded Python 3.11 and 3.13.
The build script queries Blender for its Python version and bundles the matching
build123d and Open Cascade wheels in a self-contained ZIP. For Blender 5.3.1
on Apple Silicon, use `formworks_generator-0.3.1-macos_arm64-cp313.zip`.

For the current machine:

```bash
python3 tools/build_extension.py \
  --blender /Applications/Blender.app/Contents/MacOS/Blender
```

For explicit or multiple targets:

```bash
python3 tools/build_extension.py \
  --blender /path/to/blender \
  --platform macos-arm64 \
  --platform windows-x64
```

Artifacts are written to `dist/`. Install the ZIP through **Edit > Preferences >
Add-ons > Install from Disk**. Native wheel availability depends on the target;
if a build123d dependency has no wheel for a requested platform, pip stops the
build instead of silently creating an incomplete package.

The archive suffix identifies Blender's Python version. Use `cp313` for Python
3.13 and `cp311` for Python 3.11. To cross-build, pass `--python-version 3.13`
or `--python-version 3.11`. The interpreter running the build script can differ
from the target.

`requirements-wheel.in` records the direct dependency and `requirements-wheel.txt`
pins the shared packages. The target Open Cascade wheel requires `cadquery-vtk`
on Python 3.13 and `vtk` on 3.11. `requirements-wheel-vtk.txt` constrains both
distributions so pip downloads only the one required for that target.

The source manifest deliberately contains no `wheels` or `platforms` entries.
Those fields are generated only in the staging copy, so builds for different
platforms cannot leave stale binary paths in version control.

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
