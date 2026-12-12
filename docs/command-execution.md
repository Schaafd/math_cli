# How calculations run

```mermaid
flowchart TD
    Shell[One-shot command] --> Engine[MathCommandEngine]
    Tape[Full-screen tape] --> UI{Slash command?}
    UI -->|Yes| Panel[Workspace action]
    UI -->|No| Engine
    Prompt[Classic prompt] --> Engine
    Script[ScriptRunner] --> Engine
    Engine --> Step[Split unquoted pipes]
    Step --> Expr[Expression parser]
    Step --> Op[Operation and arguments]
    Expr --> Evaluate[Arithmetic and name lookup]
    Expr --> Call[Function call]
    Call --> Registry[PluginManager]
    Op --> Registry
    Registry --> Value[Typed value]
    Evaluate --> Value
    Value -->|Another stage| Step
    Value -->|Last stage| Result[CommandExecution]
    Result --> Display[Format for the active interface]
    Result -->|Recorded calculation| Store[History and session snapshot]
```

## Syntax

`cli/expression.py` tokenizes numeric input and parses it with operator precedence. Postfix factorial binds tighter than exponentiation. Powers associate to the right, so `2^3^2` gives 512. A leading minus applies after a power, so `-2^2` gives −4. Adjacent factors such as `2π` and `3(4+1)` have multiplication precedence. Use parentheses when grouping is ambiguous.

In a command, `multiply $price 3` resolves the named variable. In an expression, `price * 3` also works. A pipe passes the prior result to the next operation without converting it to display text. Explicit `$` and `ans` references control its position. Quotes protect spaces and pipes. A function definition stores the pipeline after its equals sign as the body.

## Execution and errors

`MathCommandEngine` keeps the prior answer until all stages succeed. Earlier explicit side effects, such as writing a file, can still occur before a later stage fails. The preview is separate. It evaluates short numeric expressions using a small set of built-ins, without writing history or invoking plugins supplied by the user.

One-shot calculations use `record_history=False`. Interactive commands save history and session snapshots independently. If a write fails, `CommandExecution.warning` preserves the result alongside an explanation of what could not be saved. Reopening a session restores its snapshot and never reruns the tape.

## Numerical behavior

Integers remain exact for integer arithmetic within the display and operation limits. Functions that require whole numbers reject fractional inputs. Factorial accepts 0 through 170. Trigonometric functions use radians. Bare `log` uses the natural base. Specify the base explicitly when sharing calculations.

Floating-point operations use the underlying Python and scientific-library types. Display formatting can hide the last rounding bit of a short decimal. `--plain` and calculations using `ans` use the underlying value. The terminal limits very large powers, combinatorial counts, polynomial expansions, matrix sizes and prime searches to keep input mistakes manageable.

[Examples](user-interaction.md) · [Architecture](package-structure.md)
