# Manipulation Task Bindings

## Manipulation tasks — author `tasks.json` (downstream operable-part labels)
The `blueprint` may carry an abstract `tasks` list (plain sentences, e.g. "Open the upper drawer."). When it does, YOU turn each into a concrete, machine-usable binding, because only you know the named visual elements and joints you actually built. Once `compile_model` reports SUCCESS, and BEFORE you stop, write the whole spec with `write_file(path="tasks.json", content=...)`. It is NOT a geometry edit: source compile stays green, but changing tasks invalidates the candidate and handoff note. The harness refreshes candidate/task validation at handoff; do not repeat geometry compile solely for tasks. If the blueprint has no tasks, do not invent operations and do not write `tasks.json`.

Shape — a JSON object with a `tasks` list; ONE entry per blueprint task, EVERY field below mandatory:
```json
{
  "schema_version": "2.0",
  "tasks": [
    {
      "task_id": "open_upper_drawer",
      "instruction": "Open the upper drawer.",
      "contact_target": {
        "link": "upper_drawer",
        "visuals": ["bar_pull"]
      },
      "target_joint": "upper_drawer_slide",
      "success": { "joint": "upper_drawer_slide", "to_fraction": 0.8 },
      "task_intent": "grasp_pull_prismatic"
    },
    {
      "task_id": "roll_cabinet_to_new_position",
      "instruction": "Push the cabinet across the floor to reposition it.",
      "contact_target": { "link": "cabinet_body", "visuals": ["push_bar"] },
      "target_joint": "__whole_body__",
      "success": { "joint": "__whole_body__", "to_value": 0.3 },
      "task_intent": "push_whole_body"
    }
  ]
}
```
- `contact_target.link` — the built moving link that owns the operated feature (for example the drawer, door, lid, knob, or pedal). Use the exact part/link name reported by `probe_model`.
- `contact_target.visuals` — a non-empty list of exact named visuals on that link. The list is one geometric union: include the minimal set of visual elements that together form the one real contact region, such as a pull bar plus its two mounts. Never include unrelated panel/tray/runner visuals to broaden the region, never use a scalar, and never write a `link::visual` string. A rigid handle/knob/grip remains one or more named visuals on its moving parent; do not create a fixed child link solely to make the annotation addressable. If the intended contact feature is unnamed, name its `part.visual(..., name=...)` entry.

### Serial-Grip Exception

Schema v2 supports `articulated_path` for a
real descendant grip that operates an ancestor joint. List every movable joint
from the grip up through the explicit target, nearest first; for a mixer this
can be `["handle_temp_joint", "handle_joint"]`. The gate and staged URDF must
match the entire chain. Without this field the first-movable/fixed-parent rule
below remains mandatory. Do not use it for unrelated or whole-body targets.
Describe the extra degree of freedom in the instruction/handoff; the declaration
does not itself implement a robot controller for its intermediate posture.

- `target_joint` — the joint that actually MOVES for this task: the first NON-fixed joint reached by walking UP fixed parents from `contact_target.link`. Use the exact joint name from `probe_model`. **When the task moves the OBJECT AS A WHOLE rather than any joint** — push a cart, roll a trolley or stand across the floor, reposition a mobile base — no such joint exists, so write the reserved `"__whole_body__"`. Its `contact_target.link` must be rigid with the root (the fixed-parent walk must reach NO movable joint), and the contact visuals still name where to push. Do NOT bind a move-the-whole-object task to a caster or wheel joint. Spinning `wheel_spin_0` is not "roll the cart across the floor" — and note the gate CANNOT catch this for you: `grasp_turn_crank` accepts any `continuous` joint, so a wheel passes it silently while the annotation tells a robot to grasp and turn a caster. Getting this right is on you, not the gate. Equally, do not reach for `"__whole_body__"` when a real joint moves — it is the answer for the free root only.
- `success` — completion threshold as a FRACTION of the joint's travel, never coordinates: `{"joint": <target_joint>, "to_fraction": <n in (0,1]>}` (0.8 = "80% open counts as done"). For a `continuous` joint use `{"joint": <target_joint>, "to_value": <radians>}`. For `"__whole_body__"` there is no travel range to take a fraction of, so give the distance the object must travel: `{"joint": "__whole_body__", "to_value": <metres, > 0>}` — unsigned; which way to push belongs in `instruction`. `joint` MUST equal `target_joint`.
- `task_intent` — the manipulation skill, chosen from EXACTLY this set: `grasp_pull_prismatic`, `grasp_swing_revolute`, `grasp_lift_lid`, `grasp_turn_crank`, `press_turn_switch`, `press_button`, `press_pedal_coupled`, `push_prismatic`, `push_whole_body`. Pick by affordance + joint type (drawer handle + prismatic → `grasp_pull_prismatic`; door + revolute → `grasp_swing_revolute`; a foot pedal that drives a coupled lid → `press_pedal_coupled`, whose `target_joint`/`success` read the PEDAL's own driver joint; "roll the cart to a new position" → `push_whole_body`, which is the ONLY intent that pairs with `"__whole_body__"` and pairs with nothing else).
- Emit ONE entry per blueprint task and no inferred extras. All four bound fields are mandatory for every entry — a missing or misaligned field is flagged by the deterministic P4 gate and sent back to you.

