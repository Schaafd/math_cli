# Write a plugin

A plugin is a Python file ending in `_plugin.py`. Put it in a directory you trust, separate from the built-in `plugins` package. Math Zen imports it into the current process. It has the same file access as your account.

Save the following as `extensions/triangle_plugin.py`.

```python
import math

from core.base_operations import NumericOperation


class DiagonalLengthOperation(NumericOperation):
    name = "diagonal_length"
    args = ["width", "height"]
    category = "geometry"
    help = "Find the diagonal of a rectangle from its width and height"

    @classmethod
    def execute(cls, width, height):
        if width < 0 or height < 0:
            raise ValueError("Both lengths must be non-negative")
        return math.hypot(width, height)
```

Try the new operation from the shell.

```sh
math --plugin-dir ./extensions diagonal_length 3 4
math --plugin-dir ./extensions diagonal_length --help
math --plugin-dir ./extensions -i
```

The first command gives 5. In the workspace, press Ctrl+F and search for `diagonal`. Pass `--plugin-dir` again for each extra directory.

## Operation contract

Use `NumericOperation` for numeric arguments or `MathOperation` for general input. Pick a unique command name in snake case. Use `args = ["x", "?base"]` for an optional argument, or `args = ["*values"]` for a nonempty list of arguments. Match the parameters and defaults in `execute`. Include a short description in `help`.

Return the calculated value. Let the active interface format it. Raise `ValueError` with a specific message when an argument is invalid. Import dependencies through the installed environment. External plugin directories are not added to the module search path.

For built-in changes, add tests under `tests/`, provide a runnable example in `cli/examples.py` and regenerate the [reference](Core_Plugins.md) with `python -m scripts.command_reference`.

[Discovery rules](plugin-loading.md) · [Execution flow](command-execution.md)
