"""Validated snapshots of a calculator's variables and user functions."""

from __future__ import annotations

from dataclasses import asdict

from core.user_functions import FunctionRegistry, get_function_registry
from core.variables import get_variable_store
from utils.serialization import validate_entries


def snapshot(*, include_persistent: bool = False) -> dict:
    store = get_variable_store()
    functions = {}
    for name, function in get_function_registry().list_all().items():
        fields = asdict(function)
        fields.pop("name")
        functions[name] = fields
    return {
        "variables": store.list_all() if include_persistent else store.session_values(),
        "functions": functions,
    }


def validate_workspace(data: dict) -> None:
    """Validate the entire file first, including functions that appear after values."""
    if not isinstance(data, dict):
        raise ValueError("Expected a calculator workspace")
    variables = data.get("variables", {})
    definitions = data.get("functions", {})
    if not isinstance(variables, dict) or not all(
        isinstance(name, str) and name.isidentifier() for name in variables
    ):
        raise ValueError("Expected a mapping of variable names to values")
    if not isinstance(definitions, dict):
        raise ValueError("Expected a mapping of function names to definitions")
    registry = FunctionRegistry()
    for name, fields in definitions.items():
        if not isinstance(fields, dict) or not isinstance(fields.get("parameters", []), list):
            raise ValueError(f"Invalid function definition for {name}")
        if fields.get("description") is not None and not isinstance(fields["description"], str):
            raise ValueError(f"Invalid function description for {name}")
        registry.define(name, fields.get("parameters", []), fields.get("body", ""))
    if "history" in data:
        validate_entries(data["history"])
    if "name" in data and not isinstance(data["name"], str):
        raise ValueError("Expected a session name")


def restore(data: dict, *, replace: bool = False) -> None:
    """Restore data only. Previously entered commands are never evaluated on load."""
    validate_workspace(data)
    store = get_variable_store()
    registry = get_function_registry()
    if replace:
        store.clear_all()
        registry.clear_all()
    for name, value in data.get("variables", {}).items():
        store.set(name, value)
    for name, fields in data.get("functions", {}).items():
        registry.define(
            name, fields.get("parameters", []), fields["body"], fields.get("description")
        )
