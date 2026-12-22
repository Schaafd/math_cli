"""Editable examples for search, terminal help and the classic prompt.

These are calculator input, never shell commands. Selecting an example only
fills the editor. Data examples use measures.csv with city, day, units and cost.
"""

import shlex

from core.symbolic_catalog import FORMS, NEW

# Keep operations with the same shape together. Every example is exercised
# through the command engine in tests/test_examples.py.
_ARGUMENTS = {
    "surface": "'sin(x)*cos(y)' -4 4",
    "implicit": "'x^2+y^2=9' -4 4",
    "region": "'x^2+y^2<=9; y>x' -4 4",
    "slope_field": "'x-y' -3 3",
    "solve": "'x^3-1=0'",
    "inequality": "'(x-2)/(x+1) ≤ 0'",
    "polyroots": "[1,0,0,-1]",
    "nth_roots": "-1 0 4",
    "system": "'2x+y=5; x-y=1'",
    "rref": "[[1,2,3],[4,5,6]]",
    "linsolve": "[[2,1,5],[1,-1,1]]",
    "least_squares": "[[1,0,1],[1,1,2],[1,2,2]]",
    "null_space": "[[1,2,3],[4,5,6]]",
    "pseudoinverse": "[[1,2],[2,4]]",
    "singular_values": "[[3,0],[0,2],[0,0]]",
    "matrix_power": "[[1,1],[1,0]] 6",
    "spectrum": "[[0,-1],[1,0]]",
    "dot": "[1,2,3] [4,5,6]",
    "cross": "[1,0,0] [0,1,0]",
    "norm": "[3,4]",
    "unit_vector": "[3,4]",
    "project": "[3,4] [1,1]",
    "vector_angle": "[1,0] [0,1]",
    "polyfit": "[0,1,2,3] [1,2,5,10] 2",
    "nth_derivative": "'x^5' x 3",
    "hessian": "'x^2+3*x*y+y^2' x y",
    "slope_at": "'x^3-2*x' 2",
    "tangent": "'x^2' 2",
    "arc_length": "'x^2' 0 1",
    "roots_in": "'cos(x)=x' 0 1",
    "extrema": "'x^3-3*x' -1.5 1.5",
    "directional_limit": "'abs(x)/x' x 0 left",
    "summation": "'k^2' k 1 10",
    "product_over": "'k' k 1 6",
    "function_table": "'x^2-1' -2 2 4",
    "recurrence": "'3.2*y*(1-y)' 0.2 8",
    "rk4": "'x+y' 0 1 1 8",
    "binomial_pmf": "3 10 0.25",
    "binomial_cdf": "3 10 0.25",
    "poisson_pmf": "2 3",
    "poisson_cdf": "2 3",
    "inv_normal": "0.975",
    "normal_interval": "-1 1",
    "loan_payment": "10000 4 48",
    "future_value": "5000 100 5 60",
    "abs": "-12",
    "add": "38 4",
    "subtract": "50 8",
    "multiply": "6 7",
    "divide": "126 3",
    "power": "2 10",
    "sqrt": "144",
    "exp": "2",
    "log": "100 10",
    "log10": "1000",
    "ln": "2",
    "round": "3.14159 3",
    "to_radians": "90",
    "to_degrees": "1.5707963",
    "atan2": "1 1",
    "sin": "pi / 2",
    "cos": "pi",
    "tan": "pi / 4",
    "acosh": "2",
    "factorial": "5",
    "fibonacci": "10",
    "gcd": "84 126",
    "lcm": "6 8",
    "is_prime": "97",
    "prime_factors": "84",
    "is_coprime": "8 15",
    "mobius": "30",
    "perfect_number": "28",
    "mod_inverse": "3 11",
    "mod_power": "2 10 7",
    "prime_count": "100",
    "is_perfect_square": "81",
    "normal_cdf": "1.96 0 1",
    "normal_pdf": "0 0 1",
    "percentile": "90 2 4 7 9 12",
    "ttest": "10 7 9 10 11 14",
    "zscore": "7 2 4 6 8 10",
    "pythagorean_side": "5 3",
    "distance": "1 1 4 5",
    "distance3d": "0 0 0 3 4 12",
    "area_regular_polygon": "6 2",
    "area_triangle_heron": "3 4 5",
    "complex_power": "1 1 2",
    "cis": "1.5707963",
    "if": "true 42 0",
    "not": "false",
    "is_bool": "true",
    "is_number": "42",
    "is_string": "hello",
    "identity": "3",
    "matrix": "2 2 1 2 3 4",
    "diagonal": "2 4 6",
    "madd": "2 2 1 2 3 4 5 6 7 8",
    "transpose": "2 3 1 2 3 4 5 6",
    "rank": "2 2 1 2 2 4",
    "derivative": "'x^3 + 2*x' x",
    "derivative2": "'x^3' x",
    "integrate": "'x^2' 0 3",
    "integrate_symbolic": "'2*x' x",
    "laplacian": "'x^2+y^2' x y",
    "partial": "'x^2*y' x",
    "gradient": "'x*y' x y",
    "limit": "'sin(x)/x' x 0",
    "taylor": "'sin(x)' x 0 5",
    "factor": "'x^2-9'",
    "expand": "'(x+2)^3'",
    "simplify": "'(x^2-1)/(x-1)'",
    "series": "0 10 2",
    "solve_ode": "2 1 0 4 4",
    "divergence": "[0,1,4] [0,2,4]",
    "merge_data": "[1,2] [3,4]",
    "rolling_mean": "3 2 4 8 10 14",
    "drop_column": "1 2 4 6",
    "plot": "sin -6 6",
    "plot_hist": "measures units 4",
    "plot_scatter": "measures units cost",
    "plot_box": "measures cost",
    "load_data": "measures.csv",
    "save_data": "measures results.csv",
    "add_column": "measures tax 0.08",
    "rename_column": "measures cost price",
    "pivot_table": "measures cost city day mean",
    "select_columns": "measures city cost",
    "filter_data": "measures cost > 6",
    "sort_data": "measures cost false",
    "fill_nulls": "measures mean",
    "bin_data": "measures units 2",
    "crosstab": "measures city day",
    "unique_values": "measures city",
    "groupby": "measures city sum",
    "detect_outliers": "measures cost",
    "sample_data": "measures 2",
    "aggregate_data": "measures mean",
    "def": "double x = multiply $x 2",
    "undef": "double",
    "set": "radius 12",
    "persist": "tax 0.08",
    "clear_vars": "false",
    "run": "budget.mathcli",
    "eval": "'set x 7; multiply $x 6'",
    "celsius_to_fahrenheit": "20",
    "fahrenheit_to_celsius": "68",
}

_GROUPS = [
    ("ceil floor trunc", "-3.75"),
    ("asin acos atan sinh cosh tanh asinh atanh", "0.5"),
    ("mod remainder", "17 5"),
    ("eq neq gte gt lte lt", "12 8"),
    ("and or", "true false"),
    ("combinations permutations binomial stirling", "6 2"),
    ("nth_prime next_prime bell_number partition catalan", "8"),
    ("digit_sum reverse_number", "12345"),
    ("divisors euler_phi totient is_even is_odd", "12"),
    ("correlation covariance linear_regression", "3 1 2 3 2 4 6"),
    ("plot_data plot_line plot_bar time_series_analysis", "1 4 2 6 3 8"),
    ("zeros ones", "2 3"),
    ("mmul matrix_multiply", "2 2 1 2 3 4 2 1 5 6"),
    ("det inverse eigenvalues eigenvectors trace", "2 2 1 1 2"),
    ("volume_cylinder area_triangle area_rectangle perimeter_rectangle", "6 4"),
    ("pythagorean", "3 4"),
    ("polar_to_rect from_polar", "2 1.5707963"),
    ("get unset", "radius"),
    (
        "describe_data data_info drop_nulls missing_values normalize_data correlation_matrix plot_heatmap",
        "measures",
    ),
    ("export_vars import_vars", "variables.json"),
    ("export_funcs import_funcs", "functions.json"),
    ("export_session import_session", "session.json"),
]
for _names, _sample in _GROUPS:
    _ARGUMENTS.update(dict.fromkeys(_names.split(), _sample))


for _name in NEW:
    _ARGUMENTS[_name] = shlex.join(FORMS[_name].sample)


def example_for(name: str, info: dict) -> str | None:
    """Return a copyable example when the command has a known useful input."""
    if not info.get("args"):
        return name
    args = _ARGUMENTS.get(name)
    if args is None:
        category = info.get("category", "")
        if category == "statistics":
            args = "2 4 4 6 9"
        elif category == "geometry":
            args = "5"
        elif category == "conversion":
            args = "1024" if name.startswith("bytes_to") else "10"
        elif category in {"complex", "complex_numbers"}:
            args = "3 4 1 2" if len(info["args"]) == 4 else "3 4"
        else:
            return None
    return f"{name} {args}"
