# Plugin discovery

1. The entry point registers existing directories passed with `--plugin-dir`. The [manager](../core/plugin_manager.py) discovers the built-in `plugins` modules in sorted order and skips the development template.
2. Each built-in module can declare `REQUIRED_DEPENDENCIES`. Missing dependencies leave the affected commands out of the active registry. Their metadata is still available to explain how to install the optional extra.
3. The manager registers concrete operation classes. `BUILTIN_OPERATION_OWNERS` chooses the preferred implementation when an optional module and a basic module share a name. The basic version remains usable without the extra.
4. External directories are scanned for `*_plugin.py` files. Templates, package initializers and module names that would collide with importable modules are skipped. The loader uses a separate module name and keeps `sys.path` unchanged.
5. Discovery reports import and registration problems on stderr. External plugins cannot replace an existing operation. Only load code you trust.
6. The command engine looks up names in the registry, then checks user-defined functions for the active session. Help, completion and the operation browser use the same metadata.

Use `math --list-plugins` for the public catalog, `math --list-plugins matrix` to narrow it and `math inverse --help` for a signature and example. In Python, the manager also exposes `get_duplicate_operations()` and `get_unavailable_plugins()` for diagnostics.

[Write a plugin](plugin-system.md) · [Architecture](package-structure.md)
