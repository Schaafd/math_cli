# Everyday calculations

Enter these examples in `math -i`. At the shell, quote the entire calculation if it includes operators, parentheses, references or pipes.

## Split a bill

```text
bill = 84
people = 3
tip = 0.2
bill * (1 + tip) / people
round ans 2
```

The share is 33.6. A bare variable works in a formula. In an operation, prefix the name with `$`, as in `divide $bill $people`.

## Reuse a calculation

```text
def per_person total n = divide $total $n
per_person 84 3
per_person(84,3) + 2
```

The two results are 28 and 30. Use `funcs` to inspect definitions and `undef per_person` to remove one.

## Chain steps

```text
mean 4 8 12 | multiply 3
add 4 2 | divide 48 $
series 1 5 1 | mean
```

The answers are 24, 8 and 3. A pipe sends the previous value to the first argument by default. Put `$` or `ans` at a particular position to choose another argument. A list or matrix keeps its type as it travels between steps.

## Plot a signal

```text
gain = 2
period = 2π
plot "gain*sin(x)" -6.28 6.28
plot_bar 2 -3 4 6
```

Angles use radians. In a plot formula, `x` always denotes the horizontal axis. Other numeric variables can be coefficients. For the widest plot, enter `/focus` before plotting. A plot is saved as text at its original dimensions. Recall and rerun it after resizing to use the new width.

## Work with a matrix

Install either the scientific or the data extra for matrices.

```text
A = matrix 2 2 1 2 3 4
det $A
matrix_multiply $A [[5],[6]]
inverse [[2,1],[1,2]]
```

The determinant is −2. Multiplying by the column vector gives 17 and 39. For the dimension form, supply the row count, column count and entries in row order.

## Differentiate and integrate

Use the scientific extra for calculus.

```text
derivative '3x^2 + 2x' x
integrate 'x^2' 0 3
derivative 3 2 5
```

The first calculation returns `6*x + 2`. The definite integral is 9. The numeric form of the derivative evaluates the derivative of `3x^2` at 5 and returns 30. Quote formulas containing spaces. The [compatibility guide](parity.md) covers the numeric forms shared with the iPhone operations.

## Explore data

With the data extra, try a short list first.

```text
normalize_data 2 4 6
missing_values 0 1 null 3
rolling_mean 3 2 4 8 10 14
plot_hist 4 1 2 2 3 4 5 6
```

Zero is a value. In inline lists, `null`, `none`, `na` and `nan` mark missing values for `missing_values`, `drop_nulls` and `fill_nulls`.

For a file round trip, choose a new path before running the next example. `save_data` writes the values under a `value` column so the first sample survives a reload.

```text
save_data readings.csv 2 5 7 9
load_data readings.csv
describe_data readings
plot_box readings value
```

For grouping and pivoting, use the [sample table](Core_Plugins.md#example-files-and-values) and try `groupby measures city sum`.

## Run a file

Save this as `budget.mathcli`.

```text
# One calculation per line
price = 20
count = 6
price * count
ans * 1.08
```

Run `math run budget.mathcli` from the shell, or add `true` to see each step. The last result is 129.6. The script uses a local variable scope. File actions and explicit persistent writes can outlive that scope. Run scripts you trust.

[Interactive guide](interactive-mode.md) · [Full command reference](Core_Plugins.md)
