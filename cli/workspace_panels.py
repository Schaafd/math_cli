"""Small read models shared by the full-screen panels and their key handlers."""

from __future__ import annotations

from dataclasses import dataclass

from core.user_functions import get_function_registry
from core.variables import get_variable_store
from utils.results import display_result


@dataclass(frozen=True)
class WorkspaceItem:
    group: str
    name: str
    display: str
    function: bool = False


def workspace_items() -> list[WorkspaceItem]:
    store = get_variable_store()
    visible = store.list_all()
    local = store.session_values()
    items = []
    if "ans" in visible:
        items.append(WorkspaceItem("Last answer", "ans", display_result(visible.pop("ans"))))
    for name in sorted(visible, key=lambda key: (key not in local, key.casefold())):
        group = "This session" if name in local else "Saved"
        items.append(WorkspaceItem(group, name, display_result(visible[name])))
    for name, fn in sorted(get_function_registry().list_all().items()):
        signature = f"{name}({', '.join(fn.parameters)})"
        items.append(WorkspaceItem("Functions", name, f"{signature} = {fn.body}", True))
    return items
