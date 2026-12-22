import importlib
import importlib.util
import inspect
import pkgutil
import sys
from pathlib import Path
from typing import Dict, List, Type, Any
from core.arguments import coerce_argument_value
from core.numbers import require_number
from core.base_operations import MathOperation, NumericOperation


BUILTIN_OPERATION_OWNERS = {
    "combinations": "plugins.number_theory_plugin",
    "factorial": "plugins.number_theory_plugin",
    "fibonacci": "plugins.number_theory_plugin",
    "gcd": "plugins.number_theory_plugin",
    "is_prime": "plugins.number_theory_plugin",
    "lcm": "plugins.number_theory_plugin",
    "mean": "plugins.statistics_plugin",
    "median": "plugins.statistics_plugin",
    "mode": "plugins.statistics_plugin",
    "permutations": "plugins.number_theory_plugin",
    "prime_factors": "plugins.number_theory_plugin",
    "range": "plugins.statistics_plugin",
    "variance": "plugins.statistics_plugin",
}

OPTIONAL_DEPENDENCY_NAMES = {
    "numpy",
    "pandas",
    "scipy",
    "sympy",
}


class PluginManager:
    """Manages math operation plugins."""

    def __init__(self):
        self.operations: Dict[str, Type[MathOperation]] = {}
        self.plugin_dirs: List[Path] = []
        self.duplicate_operations: Dict[str, List[str]] = {}
        self.unavailable_plugins: Dict[str, str] = {}
        self._optional_operations: dict[str, tuple[dict, str]] = {}
        self._function_calls: list[str] = []

    def register_operation(self, operation_class: Type[MathOperation]) -> None:
        """Register a math operation."""
        if not issubclass(operation_class, MathOperation):
            raise TypeError(f"{operation_class.__name__} is not a subclass of MathOperation")

        if not operation_class.name:
            raise ValueError(f"Operation {operation_class.__name__} does not have a name")

        existing_operation = self.operations.get(operation_class.name)
        if existing_operation is not None:
            previous = f"{existing_operation.__module__}.{existing_operation.__name__}"
            current = f"{operation_class.__module__}.{operation_class.__name__}"
            self.duplicate_operations.setdefault(operation_class.name, [previous])
            if current not in self.duplicate_operations[operation_class.name]:
                self.duplicate_operations[operation_class.name].append(current)

            existing_is_builtin = existing_operation.__module__.startswith("plugins.")
            current_is_builtin = operation_class.__module__.startswith("plugins.")
            if existing_is_builtin and current_is_builtin:
                preferred_module = BUILTIN_OPERATION_OWNERS.get(operation_class.name)
                if preferred_module is None:
                    return
                if existing_operation.__module__ == preferred_module:
                    return
                if operation_class.__module__ != preferred_module:
                    return
            else:
                raise ValueError(
                    f"Operation name '{operation_class.name}' is already registered by {previous}"
                )

        self.operations[operation_class.name] = operation_class

    def add_plugin_directory(self, directory: str) -> None:
        """Add a directory to search for plugins."""
        path = Path(directory).resolve()
        if path not in self.plugin_dirs and path.is_dir():
            self.plugin_dirs.append(path)

    def discover_plugins(self) -> None:
        """Discover and load plugins from the plugins directory."""
        # First load built-in plugins
        self._load_plugins_from_module("plugins")

        # Then load from additional plugin directories
        for plugin_dir in self.plugin_dirs:
            self._load_external_plugins(plugin_dir)

    def _load_external_plugins(self, plugin_dir: Path) -> None:
        """Safely load plugins from a user-specified directory."""

        for module_path in plugin_dir.glob("*.py"):
            if not module_path.is_file():
                continue
            if module_path.name in {"__init__.py", "plugin_template.py"}:
                continue
            if not module_path.name.endswith("_plugin.py"):
                continue

            module_name = module_path.stem

            if self._is_name_conflicting(module_name):
                print(
                    f"Skipping plugin {module_path.name}: name collides with existing module",
                    file=sys.stderr,
                )
                continue

            try:
                module = self._import_module_from_path(module_path)
            except ImportError as e:
                print(f"Error importing plugin {module_path.name}: {e}", file=sys.stderr)
                continue

            self._register_operations_from_module(module)

    def _is_name_conflicting(self, module_name: str) -> bool:
        """Return True if the module name collides with stdlib or project modules."""

        try:
            spec = importlib.util.find_spec(module_name)
        except (ImportError, AttributeError, ValueError):
            return False

        if spec is None:
            return False

        origin = getattr(spec, "origin", None)
        if origin in (None, "built-in", "frozen"):
            return True

        try:
            origin_path = Path(origin).resolve()
        except (TypeError, OSError):
            return True

        project_root = Path(__file__).resolve().parent.parent
        if project_root in origin_path.parents:
            return True

        return True

    def _import_module_from_path(self, module_path: Path):
        """Import a module from the given path without altering sys.path."""

        unique_name = (
            f"math_cli.external_plugins.{module_path.stem}_{abs(hash(module_path.resolve()))}"
        )
        spec = importlib.util.spec_from_file_location(unique_name, module_path)

        if not spec or not spec.loader:
            raise ImportError("Unable to create module spec")

        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)  # type: ignore[union-attr]
        except Exception as exc:  # pragma: no cover - importlib surfaces various errors
            raise ImportError(exc) from exc

        return module

    def _load_plugins_from_module(self, module_name: str) -> None:
        """Load plugins from a specific module."""
        try:
            module = importlib.import_module(module_name)
            discovered_modules = sorted(
                pkgutil.iter_modules(module.__path__, module.__name__ + "."),
                key=lambda item: item.name,
            )
            for _, submodule_name, ispkg in discovered_modules:
                if submodule_name.endswith(".plugin_template"):
                    continue
                if not ispkg:  # Only process modules, not packages
                    try:
                        submodule = importlib.import_module(submodule_name)
                        requirements = getattr(submodule, "REQUIRED_DEPENDENCIES", ())
                        missing = [
                            requirement
                            for requirement in requirements
                            if importlib.util.find_spec(requirement) is None
                        ]
                        if missing:
                            self.unavailable_plugins[submodule_name] = ", ".join(missing)
                            extra = "data" if "pandas" in requirements else "scientific"
                            for cls in self._operation_classes(submodule):
                                hint = f"{cls.name} requires {', '.join(missing)}. Install math-cli[{extra}] or math-cli[all]."
                                self._optional_operations[cls.name] = (cls.get_metadata(), hint)
                            continue
                        self._register_operations_from_module(submodule)
                    except ModuleNotFoundError as e:
                        missing_name = (e.name or "").split(".", 1)[0]
                        if missing_name in OPTIONAL_DEPENDENCY_NAMES:
                            self.unavailable_plugins[submodule_name] = missing_name
                            continue
                        print(f"Error importing {submodule_name}: {e}", file=sys.stderr)
                    except Exception as e:
                        print(f"Error importing {submodule_name}: {e}", file=sys.stderr)
        except Exception as e:
            print(f"Error importing {module_name}: {e}", file=sys.stderr)

    @staticmethod
    def _operation_classes(module):
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, MathOperation) and cls not in (MathOperation, NumericOperation):
                yield cls

    def _register_operations_from_module(self, module) -> None:
        for operation in self._operation_classes(module):
            try:
                self.register_operation(operation)
            except (TypeError, ValueError) as exc:
                print(f"Error registering operation from {module.__name__}: {exc}", file=sys.stderr)

    def unavailable_operation(self, name: str) -> tuple[dict, str] | None:
        """Expose the help for optional commands without hiding fallback implementations."""
        return None if name in self.operations else self._optional_operations.get(name)

    def get_operations_metadata(self) -> Dict:
        """Return metadata for all registered operations."""
        return {name: op.get_metadata() for name, op in self.operations.items()}

    def get_duplicate_operations(self) -> Dict[str, List[str]]:
        """Return operation names that were defined by multiple plugin classes."""
        return {name: owners[:] for name, owners in self.duplicate_operations.items()}

    def get_unavailable_plugins(self) -> Dict[str, str]:
        """Return built-in plugin modules skipped for missing optional dependencies."""

        return dict(self.unavailable_plugins)

    @staticmethod
    def _resolve(value: Any) -> Any:
        if isinstance(value, str) and value.startswith("$") and value[1:].isidentifier():
            from core.variables import get_variable_store

            try:
                return get_variable_store().get(value)
            except NameError as exc:
                raise ValueError(f"Unknown variable: {value}") from exc
        return coerce_argument_value(value)

    def execute_operation(self, operation_name: str, *args, **kwargs):
        """Resolve values at call time, preserving names and unevaluated function bodies."""
        operation = self.operations.get(operation_name)
        if getattr(operation, "preserve_literals", False):
            # A decimal literal must reach the exact parser unchanged, even
            # if it happens to look like a binary floating-point token.
            args = tuple(
                self._resolve(arg) if isinstance(arg, str) and arg.startswith("$") else arg
                for arg in args
            )
        elif operation_name == "def" and args:
            if args[0] in self.operations:
                raise ValueError(f"Cannot redefine built-in operation '{args[0]}'")
        else:
            literal_name = operation_name in {"get", "unset", "set", "persist", "undef"}
            args = tuple(
                arg if literal_name and i == 0 else self._resolve(arg) for i, arg in enumerate(args)
            )
            kwargs = {
                key: value if literal_name and key == "name" else self._resolve(value)
                for key, value in kwargs.items()
            }

        if operation is not None:
            numeric = issubclass(operation, NumericOperation)
            if numeric:
                variadic = operation.variadic or any(arg.startswith("*") for arg in operation.args)
                if variadic and args and isinstance(args[-1], (list, tuple)):
                    args = (*args[:-1], *args[-1])
                operation.validate(*args, *kwargs.values())
            if operation.__module__ == "plugins.script_plugin":
                kwargs["manager"] = self
            result = operation.execute(*args, **kwargs)
            if numeric and type(result) in (int, float, complex):
                require_number(result, "Result")
            return result

        return self._call_function(operation_name, args)

    def _call_function(self, name: str, args: tuple) -> Any:
        from cli.command_engine import MathCommandEngine
        from core.user_functions import get_function_registry
        from core.variables import get_variable_store

        function = get_function_registry().get(name)
        if function is None:
            missing = self.unavailable_operation(name)
            if missing:
                raise ValueError(missing[1])
            raise ValueError(f"Unknown operation: {name}")
        if name in self._function_calls:
            raise ValueError(f"Recursive call to '{name}'")
        expected = len(function.parameters)
        if len(args) != expected:
            raise ValueError(f"Function '{name}' expects {expected} argument(s), got {len(args)}")

        store = get_variable_store()
        store.push_scope()
        self._function_calls.append(name)
        try:
            for param, arg in zip(function.parameters, args):
                store.set(param, arg)
            engine = MathCommandEngine(self, self.get_operations_metadata(), record_history=False)
            return engine.execute(function.body).result
        finally:
            self._function_calls.pop()
            store.pop_scope()
