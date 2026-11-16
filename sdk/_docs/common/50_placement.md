# Relational Placement

## Purpose

Use relational placement when a pose should follow another element's face,
edge, surface, axis, or span. The API evaluates deterministic geometry at model
build time and returns an absolute pose; it is not a runtime constraint solver.

In Pipeline authoring, use a hand-written `Origin(...)` for an independent
fabrication/styling coordinate. A pose that depends on another element requires a
bound relation, including when both visuals belong to one part. If a strict query
has no unique feature, use `explicit_anchor(...)` with its known design frame and
bind the relation; do not replace the dependency with a freehand placement guess.

The most common case is **two visuals inside one part** — a display seated on a
fascia, a button proud of a panel, a grip flush with a roof. That is not a
special case of assembly, it is the bulk of it. Read
[Seating One Visual Against Another In The Same Part](#seating-one-visual-against-another-in-the-same-part)
first; it also documents the one frame argument that decides whether the call
works at all.

## Core Imports

```python
from sdk import (
    AnchorSelector,
    FrameRef,
    PlacementTarget,
    RigidFrame,
    anchor,
    attach,
    center_between,
    explicit_anchor,
    gap,
    snap,
)
```

All distances are meters. `RigidFrame.basis` stores orthonormal `(+x, +y, +z)`
axes as columns. Euler angles appear only at the `Origin` boundary.

## Mental Model

- `FrameRef` names the coordinate system that will consume the result.
- `Anchor` is a point, plane, or axis expressed in that frame.
- `AnchorSource.source_kind` records which verified feature or aggregate selector
  produced it; the independent `owner_kind` records whether its owner is a Visual,
  Part, joint, supported standalone object, or unregistered object.
- `PlacementResult` is the subject's absolute candidate pose plus its immutable,
  ordered solve-operation provenance in that frame.
- `PlacementTarget` applies the result to one mutable model field.
- Placement operations are pure: they do not mutate parts or run global
  collision checks.

Every operation accepts an explicit `from_placement=` when it follows an earlier
operation. An unchained call starts from the subject's authored pose and is
independent. Later operations write only their controlled subspace: for example,
`center_between` writes one translation line and preserves orthogonal translation
and all rotation from the previous result.

## Frames And Binding

Use the frame belonging to the field that receives the pose:

```python
part_frame = FrameRef.part_local(part)                # Visual.origin
joint_frame = FrameRef.parent_link_local(parent_part) # articulation origin
```

Apply a final result through the model-owned binding API:

```python
model.bind_placement(PlacementTarget.visual(support), result)
model.bind_placement(PlacementTarget.joint(model.get_joint("drawer_slide")), result)
```

Visual binding requires the result subject to be that Visual. Joint binding
accepts the joint or its child Part as the result subject and requires the
parent-link-local frame. Stable visual identity and complete bind/provenance records are described in
`55_placement_reference.md`; complete evidence remains in `reports/compile_findings.json`.

## Analytic Anchors

Structured selectors avoid concatenated magic names:

```python
face = anchor(panel, AnchorSelector.face("+z", uv=(0.25, 0.75)), frame=part_frame)
edge = anchor(support, AnchorSelector.edge("+y", "-z", t=0.5), frame=part_frame)
corner = anchor(block, AnchorSelector.corner("+x", "-y", "+z"), frame=part_frame)
```

- `uv` and `t` are strict normalized values in `[0, 1]`; unlike the legacy
  `place_on_face_uv`, they are not clamped.
- Face `+z` is the outward normal. Edge `+z` is its line direction.
- Box selectors are exact. Cylinder/Sphere support only features the analytic
  shape actually owns. Unsupported or underdetermined features fail locally.
- A Part selector is an explicit bounds selector over the union of its elements;
  use a Visual when the relation belongs to one exact element.

### Seating One Visual Against Another In The Same Part

Two visuals on one part still have a real dependency: the display backing follows
the fascia it is mounted on. Express it as a relation, so moving the fascia moves
the display with it.

```python
from sdk import (
    AnchorSelector,
    ArticulatedObject,
    Box,
    FrameRef,
    Origin,
    PlacementTarget,
    anchor,
    attach,
)

model = ArticulatedObject(name="control_drawer")
part = model.part("drawer")

# The host carries its own design coordinate: where the fascia sits on the drawer.
fascia = part.visual(
    Box((0.36, 0.018, 0.11)),
    origin=Origin(xyz=(0.0, 0.12, 0.055)),
    name="fascia",
)
# The dependent carries no coordinate at all — the relation supplies it.
display = part.visual(Box((0.14, 0.006, 0.05)), name="display_backing")

# ONE frame for both Anchors: the PART that owns them. See the explanation below.
frame = FrameRef.part_local(part)
seat = attach(
    anchor(display, AnchorSelector.face("-y"), frame=frame),
    anchor(fascia, AnchorSelector.face("+y"), frame=frame),
    # Mating faces meet back-to-back: the subject's outward normal (+z of a face
    # Anchor) runs OPPOSITE the host's. "+x": "+x" then pins the remaining twist.
    axis_map={"+z": "-z", "+x": "+x"},
    uv_offset=(0.0, -0.012),  # 12 mm along the host face, in the TARGET Anchor's +y
)
model.bind_placement(PlacementTarget.visual(display), seat)

seated_origin = display.origin  # Origin(xyz=(0.0, 0.132, 0.067))
```

Two rules this example encodes, both of which reject a first correct-looking
attempt:

**Frame identity.** `anchor(...)` defaults to `frame=FrameRef.part_local(subject)`
and `FrameRef` compares **owner identity**, so two visuals on one part default to
two different frames and `attach(...)` refuses them:

```text
ValidationError: subject and target Anchors must use the same consumption frame
```

Pass `frame=FrameRef.part_local(part)` — the owning Part, not either Visual — to
**both** `anchor(...)` calls. That single argument is the difference between the
relation working and falling back to a literal.

**Mating normals.** Omitting `axis_map` performs full frame-to-frame alignment,
which turns the subject 180 degrees and seats it *inside* the host (here
`y=0.126` instead of `0.132`). Two mating faces are back-to-back, so map the
subject's `+z` to the target's `-z`.

### Fabricate, Then Assemble

Pass 1 writes each part's own geometry and internal offsets. Pass 2 derives every
host-dependent pose from that geometry, including two visuals in the same part.
Both passes may live in one script; the split is dependency order, not tool calls.
For a complete build-then-seat recipe and edge-to-edge attachment, read
`55_placement_reference.md`.

`axis_map` maps signed subject-Anchor axes to signed target-Anchor axes. Two
non-collinear mappings determine full rotation. One mapping aligns only that axis
and inherits twist from `from_placement`. Omitting `axis_map` maps corresponding
axes and performs full frame-to-frame alignment. Contradictory or collinear maps
fail at the call site.

Offsets have separate meanings:

- `translate=(x, y, z)`: target-Anchor-local translation.
- `clearance=d`: target Anchor `+z` stand-off.
- `uv_offset=(u, v)`: target Anchor `(+x, +y)` in-plane offset.
- `Anchor.offset(translate=..., clearance=..., uv=...)`: move an Anchor itself.

## Span And Composition

`gap(...)` only measures and takes no `clearance=`; derive fitted length as
`gap(start, end) - 2 * end_clearance`. `center_between(...)` writes one translation
line, preserving the seed's orthogonal coordinates and rotation. Chain operations
with `from_placement=`. `snap(...)` searches only its explicit `against=` set;
ambiguity and insufficient travel fail locally. Full recipes: `55_placement_reference.md`.

## Derived Dimensions

Sizes follow the same dependency rule as poses: write one determinant and derive
every mating dimension from it. Blueprint values fix the outer envelope; as-built
host geometry fixes interior and mating features. Common families are:

- A feature that **fits inside** another: `insert_size = host_inner_size - 2 * fit_clearance`.
- A shell that **wraps around** another: `shell_outer = wrapped_outer + 2 * wall_thickness`.
- A member that **spans between** features: `member_length = gap(start, end) - 2 * end_clearance`.
- A bore that another feature **passes through**: `bore_diameter = shaft_diameter + 2 * radial_clearance`.
- Repeated features that **patterns onto** a host: `pattern_pitch = host_span / (count - 1)`.
- A guide sized for the **travel it must cover**: `guide_length = travel + carriage_length + end_margin`.

Use shared constants when both dimensions are authored together. Use `anchor(...)`
and `gap(...)` when the determinant is as-built geometry. `probe_model` verifies
the determinant; its printed value is not a new literal source.

## Other Anchor Sources And Compatibility

Read `55_placement_reference.md` before using `surface_anchor(...)`,
`bounds_anchor(...)`, `mesh_feature_anchor(...)`, `semantic_anchor(...)`, or
`cadquery_anchor(...)`. Bounds are layout measurements, not verified contact faces.
Strict feature queries can return `no-feature` or `ambiguity`; use a verified
surface or `explicit_anchor(...)` fallback instead of inventing triangle features.
For a dependent pose, use `explicit_anchor(...)` with a known design frame when
the strict query fails; a hand-written `Origin(...)` stays valid for independent
fabrication offsets. See the reference for explicit point/plane/axis kinds.
A point Anchor preserves orientation when attached without `axis_map`; it cannot
take an `axis_map` (use plane or axis for orientation). `kind="frame"` is unsupported.
New same-task Blender meshes may declare semantic Anchors in their producing script;
external or legacy meshes cannot invent them.

`place_on_surface` / `place_on_face(_uv)` remain compatibility helpers;
`proud_for_flush_mount(...)` is deprecated. Full signatures and compatibility
semantics remain in `55_placement_reference.md`.

## Final Validation

Placement calls validate only local facts: frame/subject mismatch, invalid or
ambiguous selectors, contradictory axis maps, and blocked declared snaps. The
complete object model must still go through `compile_model`, whose existing
collision, island, motion, and related QC reports remain authoritative. The
compiler does not attribute collisions to placement commands and the relational
layer does not suppress or rewrite those findings.

## See Also

- `20_core_types.md` for `Origin`, `Visual`, and `Part`
- `50_blender_freeform.md` for same-script semantic Anchor declarations
- `35_cadquery.md` for CadQuery authoring
- `49_hinges.md` and `51_slides.md` for shared connector specs
