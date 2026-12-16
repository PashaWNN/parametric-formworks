# Mold workflow rebuild: proposed implementation plan

Status: milestone A implemented as the separate `mold_workflow` extension.
See [foundation release notes](mold_workflow_foundation.md) for its current scope.
Milestones B–I remain planned; analysis and geometry generation are not yet
implemented in the replacement.
Updated: 2026-10-15.

## Scope and confirmed assumptions

Build a new Blender extension from scratch. Use the existing extension as an
algorithm and behavior reference, particularly for formwork dimensions, units,
and previously discovered undercut failures. Keep the existing extension usable
while developing the replacement under a separate extension ID and source root.

The workflow covers several independent mold projects in one Blender file:

0. Analyze interference while a clay cast shrinks inside a rigid plaster mold.
1. Analyze directional release using one or several named pull directions.
2. Draw splitting lines, obtain closed surface regions, and assign directions.
3. Grow a shared cellular cutting structure through an editable mold block.
4. Construct closed mold-piece solids and subtract the master.
5. Place linked male/female registration locks on neighboring mold pieces.
6. Generate formworks and locks from editable parametric drawings bundled with
   the add-on.

Confirmed by the user:

- Shrinkage analysis initially needs geometric interference risk for clay in a
  rigid plaster mold before demolding. It does not require stress or fracture
  prediction.
- Region editing may cut a dedicated working copy. Dense meshes need a
  user-controlled preview resolution. Preserve the original source.
- Formworks and locks are generated from editable parametric drawing/template
  files included in the add-on. The requirement is to alter their source design
  easily; STEP export/import is not the intended workflow.
- Default lock clearance is a 0.15 mm difference in diameter, equivalent to
  0.075 mm per side.

The current installed Blender version is 5.0.1. Use it as the initial tested
target; expand compatibility after verifying the complete numerical and binary
dependency stack on each additional Blender/Python/platform combination.

## 1. Overall design

### One mold project per master

A scene contains a list of mold projects. Each has its own stable ID and owns:

- Source object reference, evaluated input snapshot, and model coordinate frame.
- An editable working mesh and optional lighter interaction preview.
- Named directions, with stable IDs, vectors, and selected-overlay flags.
- Analysis settings and results for that model.
- A splitting-line network, region IDs, and direction assignments.
- Mold-part definitions. A direction and a part are separate concepts: multiple
  regions or parts may share a direction without becoming one solid by accident.
- An editable base mold block, pouring/funnel designation, and material domain.
- Shared interfaces, junctions, growth checkpoints, and manual guide patches.
- Generated part solids, linked locks, and formwork definitions.

Names are the primary labels in lists, menus, hover inspection, and warnings.
Colors are supplementary. Renaming an object or direction must not break links.
Copying a project must create a new ownership ID rather than accidentally share
mutable directions, guides, or results with the original.

### Stages and invalidation

The UI is a sequence of stages: Prepare, Analyze, Regions, Grow, Parts, Locks,
Formworks. Each shows prerequisites, its current result, and any repair needed.
Users can return to earlier stages; invalid downstream results are marked stale
without deleting their last accepted versions.

Track input revisions for geometry, transforms, scene units, directions, region
boundaries, block geometry, guide edits, lock parameters, and CAD templates.
Examples:

- Renaming a direction updates labels without repeating geometry analysis.
- Selecting different overlay directions recombines cached results immediately.
- Moving one direction invalidates only its analysis and dependent assignments
  or part geometry.
- Editing a splitting line invalidates affected regions and downstream walls.
- Moving the block invalidates growth and solids, not source undercut analysis.
- Editing a lock affects its two neighbor parts, not the source regions.

Persistent authoring state is saved in the `.blend`; large acceleration
structures are rebuildable caches keyed by project and input revision. Never
use one scene-wide mesh cache for all mold projects. Growth checkpoints must
include topology, interface ownership, constraints, and a solver/schema version,
so save/reopen/resume behaves predictably.

### Geometry and interaction layers

Keep three representations with explicit mappings:

1. The preserved high-resolution source/evaluated snapshot for geometric truth.
2. Working/preview meshes for interaction and region topology.
3. The shared interface complex and final closed volumes.

Surface anchors store a geometry revision, source triangle reference, and
barycentric coordinates. Region boundaries remain surface-constrained during
resampling. A changed source invalidates anchors unless reprojection succeeds
within a declared distance and topology tolerance. Do not silently transfer
regions across nearby animal limbs or across a thin shell.

A lower-resolution preview must report its maximum accepted geometric error.
Final cavity geometry uses the source resolution. Boundary transfer back to
that geometry must preserve the partition exactly or report the failed area.
If a preview merges a gap or erases a thin feature, require more resolution
locally before committing that region.

### Numerical and packaging foundation

- Express user dimensions in explicit physical units. Normalize and center
  numerical computation in a model frame; convert to millimeters for CAD.
- Keep display-object transforms separate from the assembled mold coordinates.
- Treat non-uniform scale and mirrored transforms explicitly, including normals
  and winding; do not require the user to destroy transforms to obtain accuracy.
- Separate geometric tolerances, deliberate detail filters, Boolean tolerance,
  preview error, and lock clearance. One epsilon must not control all of them.
- Keep geometry code independent of `bpy` where feasible. Blender adapters own
  property storage, evaluated meshes, operators, and viewport interaction.
- Long jobs need visible progress, cancellation, and transactional results.
  Use timer slices or isolated workers for numerical arrays; workers must not
  mutate Blender data from a background thread.
- Package pinned wheels for the chosen Blender Python and platform. Verify
  dependency licenses and binary compatibility before selecting a native
  geometry kernel. Installations must not download dependencies at runtime.
- Build and test the new extension separately from the working old extension.

## 2. Early feasibility gate: prove the hard geometry first

Before committing to the production growth implementation, build small,
headless geometry experiments on synthetic meshes. A full painting UI is not
needed for these experiments; use predefined region boundaries.

Compare two candidates:

| Candidate | What it contributes | Main question to resolve |
| --- | --- | --- |
| Connected advancing fronts | Direct rings of growing wall mesh, controllable normals, editable fronts | Can collision events merge sheets and junctions without cracks or inverted cells? |
| Constrained volumetric partition | Assign outside-master material to region-derived cells; extract shared interfaces | Can it preserve exact roots, small gaps, and smooth directional constraints at an affordable resolution? |

The recommended starting hypothesis is volumetric ownership for consistent
topology, with explicit surfaces for editing and display. This is a hypothesis
to benchmark, not a claim that a Voronoi partition alone satisfies the workflow.
Nearest-region propagation by itself does not establish smoothness, direction
compatibility, or valid junctions.

Advance growth in visible distance bands even if the internal solver is
volumetric. Each band is accepted only after checking its geometry and cell
ownership. Surface extraction must use a method that preserves shared
multi-region junctions; separately meshing each scalar field can leave cracks.

The feasibility gate must demonstrate:

- Two regions on a sphere producing two closed complementary block volumes.
- Two close curved legs where opposite growing fronts meet into one shared wall.
- Three- and four-part junctions with consistent interface ownership.
- A deliberate sharp collision that stops before invalid geometry is accepted.
- A saved guide patch that changes the result and allows resume.
- A mold block intersected by a protruding pouring funnel.
- A measured resolution/error budget that does not erase the smallest required
  feature. If the candidate cannot meet that budget, choose another kernel or
  constrain supported cases before building the full UI.

This gate includes constructing test solids, not just making plausible-looking
walls. Otherwise a surface algorithm may appear successful but fail stage 4.

## 3. Step 0: shrinkage interference analysis

### User workflow

Choose a mold project, set shrinkage percentage, select or position a contraction
center, and preview contraction with a slider. Start with uniform contraction.
Expose an anisotropic X/Y/Z mode later without changing the core data model.

For a surface point `p`, center `c`, and shrink fraction `s`, the initial model is
`p(s) = c + (1 - s) * (p - c)`. The chosen center is visible and editable; a
centroid default is only an initial assumption, not a measured material property.
For disconnected bodies, permit separate shrinkage groups rather than one
arbitrary center for the entire scene.

Before mold parts exist, treat the complement of the original closed master as
an idealized rigid mold. After stage 4, evaluate against the actual mold pieces
and allow excluded/removed pieces. Restrict assessment to actual contact areas
when a base mold block is present; a protruding funnel must not be reported as
colliding with imaginary plaster outside the block.

### Geometric method and outputs

- Use the normal component of contraction displacement for a fast local
  indication of separation versus inward contact with the mold.
- Validate risk with swept trajectories or adaptive intermediate contraction
  samples against solid inside/outside and intersection queries. An endpoint
  test alone can miss a path that passes through a protrusion and ends clear.
- Measure interference depth in physical units and record the shrinkage amount
  where interference first appears.
- Color clear separation green, near contact yellow, geometric interference
  red, and unclassifiable input gray. Provide a physical detail tolerance.
- Support hover inspection and a ghost of the contracted mesh so the user can
  see why an area is marked.

Describe the result as geometric risk under the chosen contraction model.
Material friction, drying gradients, shell stiffness, stresses, and cracking
need additional material data and a separate physical solver. A hollow casting
can still be screened by its mold-contact surface, but the initial model does
not resolve wall-thickness deformation or slip-casting mechanics.

Acceptance: a sphere contracts clear; an annular/ring cavity can catch its core;
a concave bridge can interfere away from the nearest original surface; zero
shrinkage gives no artificial penetration; swept and endpoint results differ
correctly in a crossing example. Unit and transform changes preserve physical
results.

## 4. Step 1: named directions and undercut analysis

Reimplement evaluated-mesh extraction, geometric normals, visibility queries,
and draft analysis behind project-owned data. Preserve the discovered failure
cases as behavior tests, rather than copying the old code wholesale.

Directions have editable names, selectable arrows, and axis/from-view creation.
They are saved separately for each project. Names identify the directions in
all assignment controls and diagnostics.

Provide these overlays:

- One direction: clear, blocked, insufficient draft, tolerated detail, unknown.
- Any selected direction: show whether at least one checked direction works.
- All selected directions: show whether every checked direction works.
- Coverage count: distinguish none, one, and several accessible directions.

Hover text lists accessible direction names. Tolerance-accepted directions are
reported separately from strictly clear ones; never silently paint a hit as
strict green. Combined overlays must make their rule explicit and identify
missing/stale results instead of treating an unanalyzed direction as blocked.

Use area-based statistics, not triangle counts, for coverage. Acceleration
structures are reused within a project. Analyzing one direction must not erase
other valid results for that same input revision.

Acceptance: several meshes with independent named directions; rename and
save/reopen; switches among selected directions without ray recomputation;
repeated intersections, nearby thin detail, tangential rays, concavities,
mirroring, and scaled geometry. Test strict and tolerated states separately.

## 5. Step 2: splitting lines and surface regions

### Interaction

Provide a surface-cutting tool with familiar Knife behavior: click successive
points, preview the next segment, snap to existing cuts/vertices, close a loop,
join an existing line, rotate the view, confirm, cancel, and undo. Default to
visible surface only, with a clearly explicit cut-through mode if supported.

Prototype integration with Blender's native Knife before deciding how much
custom modal interaction is necessary. The acceptance requirement is the
interaction and resulting topology, not a particular operator implementation.

Cuts are committed to the dedicated working mesh and marked as splitting
edges. Preserve the surface anchor network as well, so lines can be recompiled
or refined when interaction resolution changes. Do not depend on transient
vertex indices or the current selection to remember the user's borders.

The user can edit/delete a line, join endpoints, and adjust points constrained
to the master surface. Changing a line triggers local region reconstruction.

### Regions and assignments

Find regions by traversing face adjacency without crossing splitting edges.
Show them with stable names/IDs and a clear border overlay. Every face of the
working contact surface must have exactly one region. Open lines and tiny
endpoint gaps are highlighted; a line that fails to separate the surface must
not pretend to create two regions. This matters for handles and torus-like
topology, where one closed loop may be non-separating.

Assign each region to a named direction manually, or use Suggest Direction:

`score(region, direction) = strictly clear surface area / total region area`.

The area is measured in model coordinates and integrated from the analysis
geometry, with boundary sampling/refinement as needed. Tolerated area, low draft,
and blocked area are reported separately. Ties, low coverage, missing analyses,
and nearly equal candidates are shown for review. Choosing the largest green
fraction does not certify that the whole region releases.

Default to a separate part definition for each connected region. Users may
group regions deliberately; do not merge distant regions merely because they
share a direction. Flag groups that would generate disconnected mold solids.

Acceptance: two hemispheres; nonplanar cuts; joins and multiway junctions;
closed-loop and non-separating-loop cases; a tiny broken endpoint; dense preview
mapping; source edits; undo/redo; and save/reopen with region identity intact.

## 6. Step 3: base mold and cellular cutting structure

### Base mold block

Create a separately editable block object. Users translate, rotate, scale, or
enter dimensions with Blender tools. Display it as wireframe/transparent/hidden
without hiding the cutting structure. The block need not contain the entire
master: the funnel can protrude intentionally.

Define `B` as the block volume and `M` as the closed master volume. The material
to partition is `B minus M`, including any desired separate core regions.
An open master needs a valid computational closure on a working copy; that
closure must not accidentally remove the intended pouring opening in the
resulting mold. Validate disconnected components and thin mold walls explicitly.

### Shared structure

Every interface stores its own ID and the IDs of the two neighboring parts.
Junctions store the incident interfaces and cells. Shared interfaces are created
once and later used with opposite orientation for their two neighbors.

At each splitting line, generate an anchored root strip penetrating the master
by an explicit small distance, then grow outward. The initial wall tangent
plane should contain the boundary tangent and a smoothed master normal. This
makes the wall approximately perpendicular to the master surface. Bound the
normal smoothing scale so it cannot erase a genuine shape feature.

Further growth balances:

- Attachment to the intended root and region pair.
- Approximate perpendicularity near the master.
- Surface smoothness and controlled curvature farther out.
- Clearance and compatible removal for both neighboring part directions.
- Collision avoidance, consistent cell ownership, and minimum cell thickness.
- Termination at or beyond the base mold boundary.

Normals at the root, removal directions, smoothness, and collision avoidance can
be mutually incompatible. The solver must identify that conflict, not force a
result with flipped normals or hidden self-intersections.

### Iteration and meeting fronts

Expose Initialize, Step, Run, Pause, Resume, and Restore Checkpoint. Each iteration
uses an adaptive step length based on local curvature and nearby geometry.
Detect potential front events before moving through them, then classify them:

- Compatible fronts for the same interface join through a shared seam.
- Different interfaces meet through a valid labeled junction.
- A front reaching the block boundary finishes with sufficient outside overlap.
- A front re-entering the master, creating a sliver cell, inverting triangles,
  or making an angle below the configured limit rejects the step.

On failure, keep the last valid checkpoint and highlight the precise front,
angle, collision, or ownership conflict. Include a useful repair suggestion.
Some boundary/direction combinations require a different region split or an
extra part; smoothing cannot solve every case.

### Manual repair and resume

Allow a guide surface/patch assigned to a named interface, together with locked
vertices or pinned boundary curves. To resume, validate that the guide joins
the expected interface, stays within tolerance of its attachment, has consistent
orientation, and does not change neighboring cell identities unintentionally.
The solver must use the guide as an actual constraint.

Support direct mesh edits through an explicit Commit Interface Edit operation.
Rebuild affected adjacency and collision structures, revalidate, then resume.
Arbitrary edits that destroy ownership must stop with a repair report. Preserve
manual constraints during regeneration rather than overwriting them.

Acceptance: the feasibility corpus above, plus concave feet, near-touching legs,
very narrow channels, curved roots, high-valence junctions, and step-size versus
resolution convergence. After hide/show and save/reopen, iteration and repair
must resume from the same accepted geometry.

## 7. Step 4: closed mold-part solids

Use the shared structure to construct each cell's oriented closed boundary.
That boundary combines appropriate pieces of the block exterior, shared walls,
and the master contact surface. The interior root overlap is a construction aid;
it must not create an arbitrary cap across a complex master cavity.

One possible formulation is `P_i = (B intersect C_i) minus M`, where `C_i` is a
closed cell derived from the partition. Another is direct reconstruction of the
material cell boundary. Select the implementation through the geometry gate.
In either case, no single open non-manifold wall object is assumed to be a valid
Boolean solid. Do not thicken every wall into a cutter and accidentally leave
unrequested kerfs between neighboring parts.

Initially benchmark Blender's Exact Boolean and a standalone mesh-solid kernel
such as Manifold on valid operands. Use an exact arrangement method if required
by the shared topology. Native-wheel availability, licensing, precision, and
preservation of face provenance are part of that decision. Do not convert a
million-triangle organic master into millions of CAD faces just to cut it.

For every accepted result check:

- Closed, consistently oriented, non-self-intersecting solid boundary.
- Expected connected-component count and absence of zero-thickness fragments.
- No unwanted overlap or gap between neighboring pieces.
- The union of pieces matches `B minus M` before intentional lock clearance.
- Cavity deviation from the source is within the declared tolerance.
- Pouring openings and protruding funnels remain correctly represented.
- The matching interface is geometrically identical on both sides.

Also perform removal-path collision checks between generated pieces and the
master. A manifold mold piece can still be mechanically trapped. Start with
straight translation along its assigned direction and check a proposed removal
order with already removed pieces excluded. Report cycles or unresolved traps.

Acceptance includes volume-conservation and interface-matching tests, not just
successful Boolean return codes or a plausible viewport result.

## 8. Step 5: paired registration locks

### Shape and parameters

Implement the requested master lock as a revolved profile: a hemisphere joined
to a short cylinder, with the datum at the parent sphere's center. Separate
visible neck height, embedded depth, radius, and orientation. Store the profile
and its dimensional constraints in an editable parametric drawing bundled with
the add-on. Evaluate that same drawing to generate the solid and Blender
preview.

The male shape is united with one part. The female cutter is derived from that
definition with explicit clearance. Default diametral clearance is 0.15 mm, so
the female radius is the male radius plus 0.075 mm. For example, a 10.00 mm pin
has a 10.15 mm hole. Label the UI parameter as Diameter Clearance and divide it
by two when evaluating radial/profile offsets. Axial clearance may be specified
independently; the diametral setting does not imply an axial increase. Uniformly
scaling a copied pin is not a constant clearance.

### Interaction and pairing

Click an exposed mating interface on a generated part to preview a lock. Use
the saved interface adjacency to find the neighboring part, validate that it is
present, then preview the pin/cavity pair before confirming.

Default orientation follows a compatible part pull direction. Allow interface
normal, selected axis, and a custom gizmo. If the two directions are incompatible
with the proposed pin extraction, show the conflict before accepting the lock.
At a junction or ambiguous click, show the candidate named neighbors rather
than choosing a nearby unrelated object. Reject external block faces with no
mate unless the user explicitly selects a manual partner.

Store locks as linked features in the assembled coordinate frame. Exploding
parts for inspection must not move the pin and hole relative to their assembly
placement. Radius/clearance edits update both features; deletion removes both
operations. Regeneration reattaches the lock by interface ID and surface anchor
or marks it stale if the interface changed beyond tolerance.

Check remaining wall thickness, distance from cavity and part edges, lock-lock
collisions, correct pairing, and removal clearance. Keep an editable feature
stack and avoid permanent Boolean application until an explicit bake/export.

Acceptance: one pair, multiple pairs, curved interfaces, triple-junction
ambiguity, reversed male/female roles, non-uniform display transforms, changed
clearance, deletion, and regenerated interfaces.

## 9. Step 6: bundled editable parametric drawings

Rebuild the formwork and lock generators around editable source drawings stored
in the add-on's template directory. A drawing describes a constrained outline
or profile, with named dimensions and construction operations such as extrusion,
revolution, and rounding. It is the reusable design used to generate geometry,
rather than a baked mesh or an exported delivery file.

Expose routine dimensions such as offsets, height, wall thickness, rounding,
ribs, connectors, and axis/frame in Blender. To change the underlying design,
the user edits the bundled drawing/template, reloads it, and regenerates the
affected formworks or locks. Preserve dimensions and placement from the
existing generator as reference acceptance cases.

The template contract includes:

- The editable sketch/profile and its dimensional or geometric constraints.
- Named parameter bindings, units, defaults, and allowed ranges.
- Construction operations and named attachment/orientation datums.
- Template identity and revision for detecting affected generated objects.
- A reload/regenerate command that validates the changed drawing and retains
  the previous accepted geometry if the template cannot be evaluated.

Select the authoring format through a small template-editing prototype: edit a
formwork outline and a lock profile, change their constraints, then regenerate
both in the packaged Blender environment. Prefer a format with usable sketch
editing and preserved parameters. If a native CAD document is selected, verify
that its evaluator can be distributed and loaded with the add-on. Do not settle
for moving the current hard-coded geometry into another Python file without an
editable drawing representation.

Use one template mechanism for both formwork components and locks. Male and
female lock variants come from the same drawing, with female radial offsets
derived from half the diameter-clearance value. Keep dense organic cavity
geometry as meshes where appropriate; drawing-based primitives do not require
converting the entire master into CAD geometry.

Retain the useful measurements: enclosed/cavity space, master volume, mold
material/target volume, and individual part volume, each with explicit meaning
and units. Verify their definitions for masters that protrude through the block.

Acceptance: editing an actual bundled outline/profile changes generated
geometry; constraints and named parameters survive reload; male/female pairing
preserves the 0.15 mm diameter difference; invalid template edits retain the last
accepted result; equivalent physical dimensions across scene unit scales; and
the earlier 58.7 x 12.6 x 38.5 mm placement/scale regression.

## 10. Delivery sequence and completion gates

| Milestone | Deliverable | Gate before proceeding |
| --- | --- | --- |
| A | New extension foundation and several independent mold projects | Persistence, IDs, units, transforms, undo, and invalidation verified |
| B | Numerical feasibility experiments for cellular growth and solids | Two legs, triple junction, funnel, and stop/repair/resume produce valid material cells |
| C | Shrinkage and named multi-direction undercut analysis | Analytic examples and former false-green cases pass |
| D | Knife-like seam editing, closed regions, assignment controls | Complete surface ownership, dense-preview transfer, and reopen/undo verified |
| E | Editable block and simple two-part growth | Smooth anchored wall produces matching closed cells |
| F | Complex growth, junctions, checkpoints, manual repair | Narrow-gap and multi-part corpus passes, conflicts stop visibly |
| G | Full-resolution mold solids and removal validation | Closure, matching interfaces, volume conservation, and withdrawal checks pass |
| H | Linked male/female locks | Correct pairing, clearance, regeneration, and deletion pass |
| I | Bundled parametric drawings, formworks, release packaging | Source-drawing edits, parameter regeneration, and packaged Blender end-to-end workflow pass |

Milestone B is deliberately early: its prototypes establish whether the chosen
geometry representation can support the hardest stages before the rest of the
extension depends on it. It does not need polished user interaction.

The first reviewable implementation should be milestone A. The first geometry
review should be milestone B. Then build and validate each later stage in order,
with a small Blender demo file and explicit known limits for every milestone.

## 11. Test corpus and practical limits

Use deterministic synthetic models with known expected outcomes:

- Sphere, box, cylinder, and asymmetric closed master: basic scale and normals.
- Ring/torus, cup with core, and concave bridge: shrinkage and nonlocal contact.
- Two and four curved legs, adjustable spacing: growth collisions and merging.
- Three-way and four-way interfaces: shared junction topology.
- Thin slivers, nearly coplanar surfaces, touching components: invalid-solid
  handling and tolerance sensitivity.
- Pouring funnel through the block, off-center and rotated blocks: clipping.
- Open, inverted, duplicate, self-intersecting, and non-manifold inputs: precise
  preflight reports and controlled repair on working copies.
- Mirrored objects, unapplied non-uniform scales, transformed parents, and
  several projects: coordinates and ownership.
- Dense organic geometry at progressively finer previews and final resolution:
  memory, responsiveness, boundary accuracy, and deterministic results.

Measure maximum surface error, minimum gap preservation, interface angle,
volume residuals, peak memory, and time. Set limits from these benchmarks and
the smallest required physical detail. Do not hide inadequate grid resolution
by smoothing or present arbitrary complex geometry as universally solvable.

## 12. Technical references checked during planning

The design above is a proposal. These primary sources support the relevant
platform constraints and candidate geometry methods; they do not establish that
the proposed cellular solver has already been implemented or validated.

- [Blender Knife tool](https://docs.blender.org/manual/id/4.0/modeling/meshes/editing/mesh/knife_topology_tool.html): reference interaction, surface cutting, and occlusion controls. Exact interaction integration will be tested in the target Blender version.
- [Blender Boolean modifier](https://docs.blender.org/manual/en/dev/modeling/modifiers/generate/booleans.html): operand validity and solver constraints.
- [Manifold documentation](https://manifoldcad.org/docs/html/): candidate solid-mesh Boolean kernel; its input requirements still need validation.
- [CGAL Polygon Mesh Processing](https://doc.cgal.org/latest/Polygon_mesh_processing/index.html): corefinement, exact geometry, and volume-boundary constraints.
- [Mesh Arrangements for Solid Geometry](https://www.cs.columbia.edu/cg/mesh-arrangements/mesh-arrangements-for-solid-geometry-siggraph-2016-zhou-et-al.pdf): research basis for deriving cells from shared surface arrangements.
- [libigl tutorial](https://libigl.github.io/tutorial/): signed distances, winding numbers, and geometry query methods.
- [FreeCAD manual](https://www.freecad.org/manual/a-freecad-manual.pdf): background on sketch constraints and native parametric documents as a possible drawing/template authoring format. The final template format remains subject to the editing and packaging prototype above.
