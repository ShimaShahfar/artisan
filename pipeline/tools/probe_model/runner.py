from __future__ import annotations

import importlib
import io
import json
import sys
import traceback
from contextlib import ExitStack, chdir, redirect_stderr, redirect_stdout
from pathlib import Path
from typing import Any

from pipeline.compiler import load_model_globals
from pipeline.inspection_namespace import inspection_namespace
from pipeline.tools.probe_model.helpers import ProbeLookupError, ProbeSession
from sdk._core.v0._mesh.rotary import RotaryConnectorSpec
from sdk._core.v0.assets import (
    activate_asset_session,
    asset_session_for_script,
    get_active_asset_session,
)
from sdk._core.v0.placement import Anchor, FrameRef, RigidFrame
from sdk._core.v0.types import (
    Articulation,
    Box,
    Cylinder,
    Inertia,
    Inertial,
    Material,
    Mesh,
    Mimic,
    MotionLimits,
    Origin,
    Sphere,
    Visual,
)

MAX_ARRAY_ELEMENTS = 4096
MAX_RESULT_DEPTH = 32
SDK_RESULT_FIELDS: dict[type, tuple[str, ...]] = {
    Box: ("size",),
    Cylinder: ("radius", "length"),
    Sphere: ("radius",),
    Inertia: ("ixx", "ixy", "ixz", "iyy", "iyz", "izz"),
    Inertial: ("mass", "inertia", "origin"),
    MotionLimits: ("lower", "upper", "effort", "velocity"),
    Material: (
        "name",
        "rgba",
        "material_class",
        "metallic",
        "roughness",
        "emissive",
        "texture",
        "texture_set",
        "transmission",
        "ior",
        "attenuation_color",
        "attenuation_distance",
    ),
    Visual: ("name", "visual_uid", "origin", "geometry", "material"),
    Mesh: (
        "name",
        "filename",
        "scale",
        "source_geometry",
        "source_transform",
        "materialized_path",
        "collision_decomposition",
        "collision_cavity",
        "anchor_sidecar",
    ),
    RotaryConnectorSpec: (
        "mount_mode",
        "shaft_diameter",
        "bearing_length",
        "housing_outer_diameter",
        "radial_clearance",
        "axial_clearance",
        "mount_length",
        "mount_fit_clearance",
        "shaft_profile",
        "shaft_radius",
        "bearing_bore_diameter",
        "consumer_bore_diameter",
    ),
}


class _EmitContractError(RuntimeError):
    pass


def _named_reference(value: object) -> dict[str, Any]:
    if isinstance(value, (str, int)):
        return {"name": value}
    return {"type": type(value).__name__, "name": getattr(value, "name", None)}


def _jsonable(value: Any, *, depth: int = 0) -> Any:
    if depth > MAX_RESULT_DEPTH:
        raise TypeError("Probe result is not JSON serializable: nesting exceeds 32 levels")

    def convert(item: Any) -> Any:
        return _jsonable(item, depth=depth + 1)

    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, dict):
        return {str(key): convert(val) for key, val in value.items()}
    if isinstance(value, (list, tuple)):
        return [convert(item) for item in value]
    if isinstance(value, RigidFrame):
        return {"position": convert(value.position), "basis": convert(value.basis)}
    if isinstance(value, FrameRef):
        return {"kind": value.kind, "owner": _named_reference(value.owner)}
    if isinstance(value, Anchor):
        return {
            "kind": value.kind,
            "pose": convert(value.pose),
            "frame": convert(value.frame),
            "subject": _named_reference(value.subject),
            "subject_pose": convert(value.subject_pose),
            "local_pose": convert(value.local_pose),
        }
    for known_type, fields in SDK_RESULT_FIELDS.items():
        if isinstance(value, known_type):
            result: dict[str, Any] = {"kind": known_type.__name__}
            result.update({key: convert(getattr(value, key)) for key in fields})
            if isinstance(value, Mesh):
                result["collision_primitive_count"] = len(value.collision_primitives or ())
                result["collision_fallback_primitive_count"] = len(
                    value.collision_fallback_primitives or ()
                )
            return result
    if isinstance(value, Mimic):
        return {
            "kind": "Mimic",
            "joint": value.joint,
            "multiplier": value.multiplier,
            "offset": value.offset,
            "linear_multiplier": value.linear_multiplier,
            "poly": convert(value.poly[:16]),
            "poly_coefficient_count": len(value.poly),
            "poly_truncated": len(value.poly) > 16,
        }
    if isinstance(value, Articulation):
        limits = value.motion_limits
        mimic = value.mimic
        return {
            "kind": "articulation",
            "name": value.name,
            "type": value.articulation_type.value,
            "parent": value.parent,
            "child": value.child,
            "origin": convert(value.origin),
            "axis": convert(value.axis),
            "limits": convert(limits),
            "mimic": convert(mimic),
        }
    if isinstance(value, Origin):
        return {
            "xyz": [float(v) for v in value.xyz],
            "rpy": [float(v) for v in value.rpy],
        }
    import numpy as np

    if isinstance(value, np.ndarray):
        if value.size > MAX_ARRAY_ELEMENTS:
            raise TypeError(
                "Probe result is not JSON serializable: NumPy array exceeds "
                f"{MAX_ARRAY_ELEMENTS} elements; emit selected measurements instead"
            )
        return convert(value.tolist())
    if isinstance(value, np.generic):
        return convert(value.item())
    if type(value).__name__ == "Bnd_Box" and type(value).__module__.startswith("OCP."):
        from OCP.Bnd import Bnd_Box

        if isinstance(value, Bnd_Box):
            if value.IsVoid():
                return {"kind": "Bnd_Box", "empty": True}
            if value.IsOpen():
                raise TypeError(
                    "Open Bnd_Box is not JSON serializable as finite bounds; "
                    "emit aabb(part(...)) or finite clipped coordinates instead"
                )
            bounds = value.Get()
            return {
                "kind": "Bnd_Box",
                "empty": False,
                "min": convert(bounds[:3]),
                "max": convert(bounds[3:]),
            }
    return value


def _bind_private_mesh_paths(object_model: object, private_root: Path) -> None:
    for part in getattr(object_model, "parts", ()):
        for element in (*part.visuals, *part.collisions):
            geometry = element.geometry
            if isinstance(geometry, Mesh):
                path = Path(
                    geometry.materialized_path or private_root / geometry.filename
                ).resolve()
                if not path.is_relative_to(private_root):
                    raise ValueError("Inspection mesh is outside its private snapshot")
                object.__setattr__(geometry, "filename", str(path))


def _payload(
    *,
    ok: bool,
    result: Any = None,
    error_type: str | None = None,
    message: str | None = None,
    stdout: str = "",
    stderr: str = "",
    traceback_text: str | None = None,
) -> dict[str, Any]:
    output: dict[str, Any] = {
        "ok": ok,
    }
    if ok:
        output["result"] = result
    else:
        output["error"] = {
            "type": str(error_type or "unknown_error"),
            "message": str(message or "Unknown probe_model failure"),
        }
        if traceback_text:
            output["error"]["traceback"] = traceback_text
    if stdout:
        output["stdout"] = stdout
    if stderr:
        output["stderr"] = stderr
    return output


def _asset_root_from_globals(globals_dict: dict[str, Any], *, file_path: Path) -> Path:
    assets = globals_dict.get("ASSETS")
    asset_root = getattr(assets, "asset_root", None)
    if asset_root is not None:
        return Path(asset_root).resolve()
    asset_session = get_active_asset_session()
    if asset_session is not None:
        return asset_session.asset_root
    return file_path.parent.resolve()


def main() -> int:
    raw = sys.stdin.read()
    stdout_buffer = io.StringIO()
    stderr_buffer = io.StringIO()
    try:
        request = json.loads(raw)
        if not isinstance(request, dict):
            raise ValueError("probe_model runner input must be a JSON object")
        file_path = Path(str(request["file_path"])).resolve()
        code = str(request["code"])
        sdk_package = str(request.get("sdk_package") or "sdk")
    except Exception as exc:
        payload = _payload(
            ok=False,
            error_type="invalid_request",
            message=str(exc),
        )
        sys.stdout.write(json.dumps(payload))
        return 0

    emitted_value: Any = None
    emit_count = 0

    def emit(value: Any) -> None:
        nonlocal emit_count, emitted_value
        emit_count += 1
        if emit_count > 1:
            raise _EmitContractError("emit(value) must be called exactly once")
        emitted_value = value

    stage = "load"
    try:
        with ExitStack() as stack:
            from sdk.runtime.accepted_inspection import accepted_inspection

            stack.enter_context(accepted_inspection(file_path, request.get("accepted_candidate")))
            stack.enter_context(activate_asset_session(asset_session_for_script(file_path)))
            snapshot = request.get("inspection_snapshot")
            private_root = original_root = None
            if snapshot is not None:
                from sdk.runtime.inspection import private_snapshot, stable_snapshot_paths

                object_model, private_root, original_root = stack.enter_context(
                    private_snapshot(file_path, snapshot, sdk_package=sdk_package)
                )
                _bind_private_mesh_paths(object_model, private_root)
                globals_dict = {"object_model": object_model}
            else:
                globals_dict = load_model_globals(file_path, sdk_package=sdk_package)
                object_model = globals_dict.get("object_model")
            if object_model is None:
                raise ValueError("Loaded script did not define `object_model`")
            sdk_module = importlib.import_module(sdk_package)
            test_context_type = getattr(sdk_module, "TestContext")
            asset_root = private_root or _asset_root_from_globals(
                globals_dict,
                file_path=file_path,
            )
            ctx = test_context_type(object_model, asset_root=asset_root)
            session = ProbeSession(object_model, ctx, workspace_root=file_path.parent)
            namespace = inspection_namespace(
                object_model, ctx, name="__probe_model__", model_path=file_path
            )
            namespace["Origin"] = getattr(sdk_module, "Origin")
            namespace.update(session.build_namespace(emit=emit))
            stage = "exec"
            compiled = compile(code, str(file_path.with_suffix(".probe.py")), "exec")

            with (
                chdir(file_path.parent),
                redirect_stdout(stdout_buffer),
                redirect_stderr(stderr_buffer),
            ):
                exec(compiled, namespace, namespace)
            if emit_count == 0:
                raise _EmitContractError("emit(value) was not called")
            emitted_value = _jsonable(emitted_value)
            if private_root is not None and original_root is not None:
                emitted_value = stable_snapshot_paths(emitted_value, private_root, original_root)
            json.dumps(emitted_value)
            payload = _payload(
                ok=True,
                result=emitted_value,
                stdout=stdout_buffer.getvalue(),
                stderr=stderr_buffer.getvalue(),
            )
            stage = "snapshot_validation" if snapshot is not None else "exec"
    except ProbeLookupError as exc:
        payload = _payload(
            ok=False,
            error_type="lookup_failure",
            message=str(exc),
            stdout=stdout_buffer.getvalue(),
            stderr=stderr_buffer.getvalue(),
        )
    except _EmitContractError as exc:
        payload = _payload(
            ok=False,
            error_type="emit_contract",
            message=str(exc),
            stdout=stdout_buffer.getvalue(),
            stderr=stderr_buffer.getvalue(),
        )
    except TypeError as exc:
        if "not JSON serializable" in str(exc):
            payload = _payload(
                ok=False,
                error_type="non_serializable_result",
                message=str(exc),
                stdout=stdout_buffer.getvalue(),
                stderr=stderr_buffer.getvalue(),
            )
        else:
            payload = _payload(
                ok=False,
                error_type="snippet_exception",
                message=str(exc),
                stdout=stdout_buffer.getvalue(),
                stderr=stderr_buffer.getvalue(),
                traceback_text=traceback.format_exc(),
            )
    except Exception as exc:
        error_type = (
            "snapshot_integrity"
            if stage == "snapshot_validation"
            else "snippet_exception"
            if stage == "exec"
            else "load_failure"
        )
        payload = _payload(
            ok=False,
            error_type=error_type,
            message=str(exc),
            stdout=stdout_buffer.getvalue(),
            stderr=stderr_buffer.getvalue(),
            traceback_text=traceback.format_exc(),
        )

    sys.stdout.write(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
