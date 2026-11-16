from __future__ import annotations

import builtins
from pathlib import Path
from types import ModuleType
from typing import Any


def inspection_namespace(
    object_model: object, ctx: object, *, name: str, model_path: Path
) -> dict[str, Any]:
    model_module = ModuleType("model")
    model_module.__file__ = str(model_path)
    model_module.object_model = object_model
    original_import = builtins.__import__

    def import_for_inspection(
        module_name: str,
        globals: dict[str, Any] | None = None,
        locals: dict[str, Any] | None = None,
        fromlist: tuple[str, ...] = (),
        level: int = 0,
    ) -> Any:
        if level == 0 and module_name == "model":
            return model_module
        return original_import(module_name, globals, locals, fromlist, level)

    local_builtins = dict(vars(builtins))
    local_builtins["__import__"] = import_for_inspection
    return {
        "__name__": name,
        "__file__": str(model_path),
        "__builtins__": local_builtins,
        "object_model": object_model,
        "ctx": ctx,
    }
