# Calculator components

```mermaid
classDiagram
    FullScreenInteractiveApp --> MathCommandEngine
    FullScreenInteractiveApp --> TUIConfig
    ScriptRunner --> MathCommandEngine
    MathCommandEngine --> PluginManager
    MathCommandEngine --> Expression
    MathCommandEngine --> CommandExecution
    MathCommandEngine --> SessionManager
    MathCommandEngine --> HistoryManager
    MathCommandEngine --> VariableStore
    PluginManager --> FunctionRegistry
    PluginManager --> MathOperation
    MathOperation <|-- NumericOperation

    class MathCommandEngine {
        execute(raw_input)
        preview(source)
        restore_answer()
    }
    class PluginManager {
        discover_plugins()
        register_operation(operation_class)
        execute_operation(operation_name, args)
        get_operations_metadata()
    }
    class MathOperation {
        name
        args
        category
        help
        alternate_args
        get_metadata()
        execute()
    }
    class CommandExecution {
        command
        result
        kind
        warning
    }
    class SessionManager {
        create_session(name)
        load_session(identifier)
        add_command(command, result)
    }
```

The session manager in [utils/sessions.py](../utils/sessions.py) owns local saved tapes. The separate export helper in [utils/exporters.py](../utils/exporters.py) handles user-chosen files. Both use the workspace snapshot format. See [execution flow](command-execution.md) and [plugin discovery](plugin-loading.md).
