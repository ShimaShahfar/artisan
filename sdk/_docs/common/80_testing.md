# Testing

The Pipeline QA entry point. Read `testing_api` for the full supported QA method
and alias reference. Both topics resolve with `read_file(...)`, including
offset/limit windows.

## Ownership and Execution

- CodingAgent's required `model.py::run_tests()` declares baseline-QC allowances
  only (or returns an empty report), ending with `return ctx.report()`.
- ReviewAgent authors `qa_tests.py::qa_tests(ctx)` for blueprint-stated functional,
  kinematic, contact and acceptance assertions. It persists across repairs.
- Review's `run_tests` tool executes that QA, not the model's allowances function.
  It inherits extracted allowances and adds size-sanity warnings. Default feedback
  is a check tally with failures/warnings; full reports remain in the trace.
- An in-scope real assertion failure is a model issue. A tester error without failures means
  Review must repair its test/import/API use; do not route that as a Coding defect.

## Review QA Model Access

`run_tests` loads the inspection model once and calls the authored
`qa_tests(ctx)`. Prefer `ctx.model` to inspect that object; `object_model` and
`ctx` are also available in the test module namespace. Import required SDK types
normally, for example `from sdk import Origin`.

For existing tests, `import model` and `from model import object_model` resolve
to the same inspected object as `ctx.model`. This compatibility module is local
to that QA execution: it does not re-run `model.py`, alter `sys.modules`, or
expose builder functions or other authored globals. Do not call
`model.build_object_model()` or create a replacement model for QA. A missing
symbol/import remains a tester error for ReviewAgent to repair.

## Evidence and QA Discipline

`compile_model` owns baseline validity, one root, mesh readiness, geometric support,
within-part connectivity and current-pose overlap QC. The separate P4 motion-engine-v2
and exact candidate physics report own their deterministic acceptance evidence.
Do not rerun physics checks as a replacement for that bound report.
For a `[gated-precondition]` use the complete v2 fixed witness and render that pose
to judge whether it is a sensible operating configuration; stale provenance is not proof.

Review still authors and runs QA: drive joints, check motion-range collisions and
assert blueprint travel, limits and required contacts. Keep checks incremental and
preserve every valid assertion; remove fabricated goalposts. Use explicit blueprint
dimensions, not invented aesthetic thresholds. Inspect ambiguous geometry with a
focused probe before encoding a lasting exact invariant. Preserve referenced visual
names or update every dependent assertion together.

Function is expressed by joints, supported couplings and the corresponding runtime,
not inferred hidden controls/valves, internal force-transmission contact or contact-driven
actuation. Require physical internal-mechanism reconstruction only if the original
user explicitly requests it. This scope overrides inferred blueprint hints/acceptance,
rationale and prior QA/issues, even if old acceptance calls an inferred internal control
"primary". Excluded hidden structure receives no QA, issue or score penalty;
remove/rewrite assertions based only on it. Preserve every independent visible-control,
coupling/runtime, attachment, access, direction, collision and clearance check.

For EACH declared kinematic coupling (`proportional`, `crank_slider`, `cam`,
`scotch_yoke`), call `expect_coupled_motion` with the declared sense, driving the
driver. P4 checks wiring/ratio/template conformance; QA checks follower motion.
Also inspect EACH depicted control/linkage's form, placement, attachment, action and
clearance; no hidden contact train is required to justify the coupling. For `latch_release`,
`self_closer`, `momentary`, instead check static target-end clearance and closed vs
triggered renders; `expect_coupled_motion` is not a dynamics test.

## Allowance Policy

An allowance is a claim to verify, scoped to its named connection, not a pass for
another contact or a penetration appearing/deepening in motion. Build real cavities,
bores, channels and connector clearances. A bulb inside a hollow shade, contents in
a bin, or a shaft in a bore must occupy the cavity with clearance: **solid-proxy
containment is not an acceptable overlap**. Flush contact needs no overlap allowance.
Fixed/welded rest-overlap findings treated as advisory by baseline QC need no
allowance merely to make that advisory disappear; this never excuses moving interference.

`allow_overlap` is a last resort for genuinely unavoidable local real overlap:
tiny seated/compliant compression, an unavoidable simplified gear-tooth proxy, or
an inclusion within a genuinely solid transmissive volume that cannot be hollowed.
Use exact `elem_a`/`elem_b` scope and a truthful required `reason`; never a broad
whole-part excuse, runner rammed into a wall, or shaft driven through solid material.
Prefer real clearance geometry even for gears. Confirm seating with contact/gap
evidence. Review inspects risky moving allowances at mid-range and checks the
connection-cleanliness evidence; shallow obviously benign seating needs no extra pass.

Use `HingePin`/`HingeHalfGeometry`, `SlideRail`/`SlideRailGeometry`, pinned/rotary
connectors, or `TelescopingSlideSpec`/`TelescopingMemberGeometry` for their intended
connections; the corresponding SDK topics document construction. A telescoping fit
needs both non-motion-axis containment and retained insertion at full extension;
projection containment alone does not prove collision clearance or support.

### `allow_overlap(link_a, link_b, *, reason, elem_a=None, elem_b=None) -> None`

### `allow_isolated_part(part, *, reason) -> None`

Declare intentionally loose parts individually, including every part in a loose group.

### `allow_coplanar_surfaces(link_a, link_b, *, reason, elem_a=None, elem_b=None) -> None`

Records intentional coplanarity for the warning-tier check.

## Common Assertions and Queries

Parts/joints accept objects or names; `elem_*` accepts named visuals or names on the
given part. Distances are metres, revolute values radians, prismatic values metres.
`axis` is a positive world axis (`x`, `y`, `z`); `axes` may combine them. `name`
overrides a recorded check name. Exact assertions return bool and record failures.
Drive a mimic's source rather than overriding its follower. `ctx.pose` restores on exit.

### `check(name, ok, details="") -> bool`

Record a custom blocking assertion; `fail(name, details)` and `warn(text)` are available.
`report()` returns the accumulated TestReport.

### `pose(joint_positions=None, **kwargs)`

Use `with ctx.pose({joint: value}): ...` for a temporary articulated configuration.

### `part_world_aabb(part) -> tuple[Vec3, Vec3] | None`

`link_world_aabb` is an alias. `part_element_world_aabb(part, *, elem)` scopes a visual.
`part_world_position`/`link_world_position` return world origins.

### `expect_contact(link_a, link_b, *, contact_tol=1e-6, elem_a=None, elem_b=None, name=None) -> bool`

Checks exact minimum separation, optionally on named visuals.

### `expect_gap(positive_link, negative_link, *, axis, min_gap=None, max_gap=None, max_penetration=None, positive_elem=None, negative_elem=None, elem_a=None, elem_b=None, name=None) -> bool`

Signed gap is positive.min[axis] - negative.max[axis]. `max_penetration` provides
the lower bound `-max_penetration`; `elem_a`/`elem_b` alias positive/negative selectors.

### `expect_overlap(link_a, link_b, *, axes="xy", min_overlap=0.0, elem_a=None, elem_b=None, name=None) -> bool`

Projected overlap only, not collision/contact proof.

### `expect_within(inner_link, outer_link, *, axes="xy", margin=0.0, inner_elem=None, outer_elem=None, elem_a=None, elem_b=None, name=None) -> bool`

Containment on selected axes. `elem_a`/`elem_b` alias inner/outer selectors. For sliders,
pair non-motion containment with overlap/gap and retained insertion on the motion axis.

### `expect_coupled_motion(follower, driver, *, sense="same", min_ratio=0.0, q0=None, q1=None, name=None) -> bool`

Checks follower FK change as the driver moves between samples. Sense is same/opposite;
min_ratio uses follower units per driver unit (metres/radian for rotary-to-linear),
not necessarily a dimensionless fraction. Leave it at 0 for direction-and-motion.
Default samples are driver limits, or 0..pi/2 for continuous joints. This checks
kinematic behavior, not physical force transmission or dynamic actuation; neither
implies a requirement to build/test inferred hidden contacts.

### `fail_if_parts_overlap_in_sampled_poses(*, max_pose_samples=128, overlap_tol=None, overlap_volume_tol=None, ignore_adjacent=False, ignore_fixed=True, name=None) -> bool`

Checks sampled motion poses, honoring allowances. Baseline rest QC is separate;
this QA assertion is not the candidate's v2 collision authority. For every other
structural/warning check, report type, tolerance and alias, use `testing_api`.
