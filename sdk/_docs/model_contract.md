# `model.py` contract (SDK carrier)

You author **one** Python file, `model.py`, that is the source of truth for a
single articulated 3D object. It is compiled by Artisan's own compiler
(`compile_model`), which exports URDF + meshes and runs the baseline QC gate.

## SDK reference library (read on demand)
This contract is your entrypoint. The full SDK reference is readable via
`read_file("<name>")` — read the exact page before guessing a helper's name or
signature. Available pages:

- `20_core_types.md` — geometry / material / articulation / inertial core types.
- `30_articulated_object.md` — object/part/articulation authoring + lookups.
- `55_placement_reference.md` — advanced Anchor sources, provenance, composition, and compatibility.
- `56_hollow_shells.md` — hollow-shell construction recipes.
- `81_manipulation_tasks.md` — tasks.json v2 bindings, whole-body and serial-grip exceptions.
- `50_placement.md` — `AnchorSelector`, `attach`, `gap`, `center_between`, `snap`,
  required frames/binding, mating normals, clearance, and derived dimensions. Use
  `read_file("50_placement")` before authoring a relation instead of guessing.
- `80_testing.md` — allowance policy and Review QA entrypoint; follow its links for full API references.
- `10_errors.md` — common compile/authoring failures and how to read them.
- `70_probe_tooling.md` — `probe_model` inspection catalog.
- CadQuery: `35_cadquery.md` (overview), `36_cadquery_primer.md`,
  `37_cadquery_workplane.md`, `38_cadquery_sketch.md`, `39_cadquery_assembly.md`,
  `39c_cadquery_api_ref.md`, `39d_cadquery_gears.md`.
- Geometry families (read the matching one before the low-level mesh page):
  `40_mesh_geometry.md`, `41_panels_and_grilles.md`, `42_brackets_and_mounts.md`,
  `43_fans_and_rotors.md`, `44_knobs_and_controls.md`, `45_wires.md`,
  `46_section_lofts.md`, `47_bezels_and_frames.md`, `48_wheels_and_tires.md`,
  `49_hinges.md`.
- `50_blender_freeform.md` — author genuinely organic/soft parts (upholstered
  cushions, irregular outlines, draped covers) in headless Blender via
  `run_blender` + `mesh_from_input`, when primitives/lofts cannot express the
  shape. Read this before building any soft/organic piece.

Plus ~90 worked examples: `find_examples(query, joint_type=...)` searches the
full `sdk/_examples/` corpus, and you can `read_file("<example>.md")` by name.

## Required top-level symbols

```python
from __future__ import annotations

from sdk import ArticulatedObject, Box, TestContext, TestReport


def build_object_model() -> ArticulatedObject:
    model = ArticulatedObject(name="base_plate")
    finish = model.material("paint", rgba=(0.2, 0.3, 0.4, 1.0), material_class="painted_metal")
    base = model.part("base", est_mass_kg=0.4)
    base.visual(Box((0.20, 0.12, 0.01)), material=finish, name="plate")
    return model


object_model = build_object_model()


def run_tests() -> TestReport:
    return TestContext(object_model).report()
```

This minimal solid-part skeleton demonstrates the required symbols, mass, material,
and named visual; it does not prescribe your object's geometry. Every pose that
depends on another element must use `AnchorSelector` with `attach`/`gap`/
`center_between`/`snap`, followed by `model.bind_placement`. This includes two
visuals inside one part and articulation origins via `PlacementTarget.joint`.
Replacing a dependent relation with a hand-derived literal is a contract violation.
Keep a plain `Origin` for an element's own internal fabrication coordinate.
Read `read_file("50_placement")` before authoring your first relation.
For the complete hollow cabinet, seated/flush/proud chain, and compact hinge/joint
example, use `read_file("relational_cabinet_with_hinge.md")`.

`object_model` (top-level) and `build_object_model()` and `run_tests()` are all
required. `run_tests()` must return `ctx.report()`.

## Articulation types
Pipeline models may author only `ArticulationType.REVOLUTE`, `PRISMATIC`,
`CONTINUOUS`, and `FIXED`.
- REVOLUTE/PRISMATIC: require `MotionLimits(lower=..., upper=...)` with lower < upper.
- CONTINUOUS: require `MotionLimits(effort=..., velocity=...)` without finite
  `lower`/`upper` bounds. Use keyword arguments: the first two positional fields
  are effort and velocity, not the position bounds.
- axis must be **unit length** and expressed in the **child-local frame**
  (the #1 failure mode is an un-normalized or wrong-frame axis).

## Geometry
- Prefer SDK primitives for genuinely SOLID parts (a knob, a pin, a flat panel,
  a strut): `Box((x,y,z))`, `Cylinder(radius=, length=)`, `Sphere(radius=)`.
- For complex shapes use the higher-level generators or cadquery via
  `mesh_from_cadquery(...)`. Find archetypes with `find_examples(query, joint_type=...)`.
- `est_mass_kg=<kg>` is REQUIRED on every `model.part(...)` — the compile gate fails
  a part without it. It is the physics-export mass source (enrich scales inertia from
  geometry). Estimate the REAL mass from size + material + hollow-vs-solid; the
  `<mass_audit>` block after `compile_model` reports each part's implied solidity for a
  self-check (Quality bar 1g). `Inertial` itself stays OPTIONAL — omit it; mass comes
  from `est_mass_kg`.

### Hollow shells
Shells, enclosures, shades, cups, and housings MUST have real thin walls and their
real openings. A solid envelope hides contents and creates false physical overlap.
Keep contents in the cavity with clearance; containment alone needs no allowance.
Read `56_hollow_shells.md` for CadQuery, boolean, and lathe recipes. Study a matching
`find_examples("enclosure")` / `find_examples("shell")` pattern before building a container.

## What the compile gate (deterministic, all objects) checks
single root + acyclic tree, unique part/articulation names, axis unit +
child-local, ordered limits, mesh assets present, no isolated/floating parts,
no unintended rest-pose overlap (FIXED-welded seams are advisory), geometry scale sanity, and your `run_tests()`.

## Scope of `run_tests()` (allowances only, NOT where you write tests)
`run_tests()` is a REQUIRED top-level symbol (the compiler errors without it and
reads your allowances out of it). In this three-agent Pipeline its job is to
DECLARE intended exceptions to the baseline QC — `allow_overlap(...)` /
`allow_isolated_part(...)` (see below). With nothing to declare it can be just
`return TestContext(object_model).report()`. Do NOT encode the object's
functional spec here: object-specific functional acceptance tests (e.g. "a
fridge door opens to ≤ ~120°", "a drawer cannot be pulled fully out") are
authored independently by ReviewAgent in `qa_tests.py::qa_tests(ctx)`. Do not
weaken your geometry to pre-satisfy them.

## Genuine exceptions only

`allow_overlap` records real interpenetration, not mere containment, flush contact,
or proximity. Build real hollow shells, bores, and clearanced connectors first.
Do not mask a solid container proxy, misplaced part, or moving penetration with an
allowance. FIXED-welded rest overlaps are advisory; they need no declaration.

Only genuinely unavoidable, localized interpenetration may be declared: for example
an irreducible gear-tooth proxy, compliant seal compression, or an inclusion in a
solid transmissive volume that cannot be hollowed. Give a literally true reason and
scope it to the named elements; a whole-link blanket can hide another collision.
`allow_isolated_part` is for a genuinely loose part, not a missing connector.
The complete policy and exact signatures are in `80_testing.md`.

```python
# Inside run_tests(), only when that real local exception is unavoidable:
ctx.allow_overlap("seal", "housing", elem_a="lip", elem_b="seat",
                  reason="compliant lip compresses locally against its seat")
```

Declarations cannot waive a hard candidate-physics finding. Intended cavity
contents or a seated interface are not by themselves reasons to declare overlap.

Access gates are NOT yours to author. When the blueprint declares a part behind a
cover (a drawer behind a door) via a part's `motion_gate`, the motion screen
respects it automatically — it checks that gated joint's travel with the gate held
OPEN and treats a door-closed-vs-drawer-out contact as an unreachable-pose phantom,
not a defect. You do NOT write gates anywhere in `model.py`, and you must NOT clamp
a gated joint's `MotionLimits` or distort geometry to dodge such a phantom.

## Iterate
`write_file` / `replace` → `probe_model` (inspect structure) → `compile_model`
(fix every BLOCKING signal) → stop only on COMPILE SUCCESS with no later edits.

When compile feedback reports suppressed blockers, read
`reports/compile_findings.json` for the complete blocker and placement evidence.
Read complete exact-candidate warning strings only from
`reports/physics_validation.json`. In either case, compare the report's
`model_sha256` with the current `model.py` before relying on it.
