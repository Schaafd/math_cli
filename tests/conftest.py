"""Keep every test (including the legacy clear/persist tests) out of the user's home."""

import pytest

from core import user_functions, variables
from core.plugin_manager import PluginManager
from utils import config, data_io, exporters, sessions


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    for name in ("HOME", "USERPROFILE", "APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.setenv(name, str(tmp_path))
    for module, name in (
        (variables, "_variable_store"),
        (user_functions, "_function_registry"),
        (sessions, "_session_manager"),
        (exporters, "_session_manager"),
        (config, "_config_instance"),
        (data_io, "_data_manager"),
    ):
        monkeypatch.setattr(module, name, None)


@pytest.fixture
def operations():
    manager = PluginManager()
    manager.discover_plugins()
    return manager
