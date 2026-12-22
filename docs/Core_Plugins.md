# Command reference

The full installation includes 384 operations. Use `math --list-plugins` to see what
is available locally, or `math inverse --help` for one operation. In the workspace,
press `Ctrl+F` to find a command and `Tab` to put its example in the editor.

The examples are calculator input. Brackets around an argument in a signature
make it optional. An ellipsis accepts more values. Scientific and Data refer to
the `scientific` and `data` extras. The `all` extra includes both.

[Algebra](#algebra) | [Arithmetic](#arithmetic) | [Calculus](#calculus) | [Charts](#charts) | [Comparisons and logic](#comparisons-and-logic) | [Complex numbers](#complex-numbers) | [Constants](#constants) | [Data analysis](#data-analysis) | [Data transformations](#data-transformations) | [Geometry](#geometry) | [Import and export](#import-and-export) | [Matrices](#matrices) | [Number theory](#number-theory) | [Statistics](#statistics) | [Trigonometry](#trigonometry) | [Unit conversions](#unit-conversions) | [Variables, functions and scripts](#variables-functions-and-scripts)

## Example files and values

Save the following as `measures.csv` and run `load_data measures.csv` before using
a named table. Results from table operations stay in memory for this process.

```csv
city,day,units,cost
A,Mon,2,5
B,Tue,4,8
A,Tue,6,13
B,Mon,8,16
```

Examples that read variables or functions assume `radius = 12` or
`def double x = multiply $x 2`. Export before using the matching import example.
For `run`, save one calculation per line in `budget.mathcli`. File commands write
to the paths shown. Review paths before pressing Enter.

## Algebra

| Usage | Try it | Install |
| --- | --- | --- |
| `ceil <x>` | `ceil -3.75` | Base |
| `exp <x>` | `exp 2` | Base |
| `floor <x>` | `floor -3.75` | Base |
| `mod <a> <b>` | `mod 17 5` | Base |
| `remainder <a> <b>` | `remainder 17 5` | Base |
| `round <x> [<digits>]` | `round 3.14159 3` | Base |
| `trunc <x>` | `trunc -3.75` | Base |

## Arithmetic

| Usage | Try it | Install |
| --- | --- | --- |
| `abs <n>` | `abs -12` | Base |
| `add <a> <b>` | `add 38 4` | Base |
| `divide <a> <b>` | `divide 126 3` | Base |
| `ln <n>` | `ln 2` | Base |
| `log <n> [<base>]` | `log 100 10` | Base |
| `log10 <n>` | `log10 1000` | Base |
| `multiply <a> <b>` | `multiply 6 7` | Base |
| `power <base> <exponent>` | `power 2 10` | Base |
| `sqrt <n>` | `sqrt 144` | Base |
| `subtract <a> <b>` | `subtract 50 8` | Base |

## Calculus

| Usage | Try it | Install |
| --- | --- | --- |
| `apart <expression> <variable>` | `apart '(2*x+3)/(x^2-1)' x` | Base |
| `arc_length <expression> <from> <to>` | `arc_length 'x^2' 0 1` | Scientific |
| `assume <expression> <assumptions>` | `assume 'sqrt(x^2)' 'x>0'` | Base |
| `cancel <expression>` | `cancel '(x^2-4)/(x-2)'` | Base |
| `charpoly <matrix> <variable>` | `charpoly '[[1,1],[1,0]]' t` | Base |
| `collect <expression> <variable>` | `collect 'a*x+b*x+2*x^2' x` | Base |
| `complete_square <expression> <variable>` | `complete_square '2*x^2-8*x+5' x` | Base |
| `complex_expand <expression>` | `complex_expand '(a+b*i)^3'` | Base |
| `derivative <expression> <variable>`<br>`derivative <coefficient> <exponent> <x>` | `derivative 'x^3 + 2*x' x` | Scientific |
| `derivative2 <expression> <variable>`<br>`derivative2 <coefficient> <exponent> <x>` | `derivative2 'x^3' x` | Scientific |
| `det_exact <matrix>` | `det_exact '[[a,b],[c,d]]'` | Base |
| `diff_exact <expression> <variable> [<order>]` | `diff_exact 'exp(a*x)*sin(x)' x 2` | Base |
| `directional_limit <expression> <variable> <point> <side>` | `directional_limit 'abs(x)/x' x 0 left` | Scientific |
| `divergence <x_values> <y_values>` | `divergence [0,1,4] [0,2,4]` | Base |
| `eigen_exact <matrix>` | `eigen_exact '[[1,1],[1,0]]'` | Base |
| `exact <expression>` | `exact '1/3 + sqrt(8)/4'` | Base |
| `expand <expression>` | `expand '(x+2)^3'` | Base |
| `expand_trig <expression>` | `expand_trig 'sin(2*x+y)'` | Base |
| `extrema <expression> <from> <to>` | `extrema 'x^3-3*x' -1.5 1.5` | Scientific |
| `factor <expression>` | `factor 'x^2-9'` | Base |
| `factor_complex <expression>` | `factor_complex 'x^4-1'` | Base |
| `function_table <expression> <from> <to> <steps>` | `function_table 'x^2-1' -2 2 4` | Scientific |
| `gradient <expression> <variables> ...` | `gradient 'x*y' x y` | Scientific |
| `hessian <expression> <x> <y> [<z>]` | `hessian 'x^2+3*x*y+y^2' x y` | Scientific |
| `implicit <expression> <from> <to>` | `implicit 'x^2+y^2=9' -4 4` | Scientific |
| `implicit_diff <equation> <dependent> <independent>` | `implicit_diff 'x^2+y^2=25' y x` | Base |
| `inequality <comparison> [<variable>]` | `inequality '(x-2)/(x+1) ≤ 0'` | Scientific |
| `inequality_exact <comparison> [<variable>]` | `inequality_exact 'x^2<2' x` | Base |
| `integral_exact <expression> <variable> <lower> <upper>` | `integral_exact 'exp(-x^2)' x -inf inf` | Base |
| `integrate <function> <lower> <upper>`<br>`integrate <coefficient> <exponent> <a> <b>` | `integrate 'x^2' 0 3` | Scientific |
| `integrate_symbolic <expression> <variable>`<br>`integrate_symbolic <coefficient> <exponent>` | `integrate_symbolic '2*x' x` | Base |
| `inverse_exact <matrix>` | `inverse_exact '[[1,2],[3,4]]'` | Base |
| `laplacian <expression> <variables> ...` | `laplacian 'x^2+y^2' x y` | Scientific |
| `limit <expression> <variable> <point>`<br>`limit <coefficient> <exponent> <point>` | `limit 'sin(x)/x' x 0` | Scientific |
| `limit_exact <expression> <variable> <point>` | `limit_exact '(1+1/x)^x' x inf` | Base |
| `nth_derivative <expression> <variable> <order>` | `nth_derivative 'x^5' x 3` | Scientific |
| `partial <expression> <variable> [<other_vars> ...]`<br>`partial <coefficient> <exponent> <x>` | `partial 'x^2*y' x` | Scientific |
| `poly_gcd <first> <second> <variable>` | `poly_gcd 'x^3-1' 'x^2-1' x` | Base |
| `polydiv <dividend> <divisor> <variable>` | `polydiv 'x^3+2*x+1' x-1 x` | Base |
| `precision <expression> [<digits>]` | `precision pi 50` | Base |
| `product_exact <expression> <variable> <lower> <upper>` | `product_exact k k 1 n` | Base |
| `product_over <expression> <variable> <start> <end>` | `product_over 'k' k 1 6` | Scientific |
| `rationalize <expression>` | `rationalize '1/(sqrt(3)+sqrt(2))'` | Base |
| `recurrence <expression> <initial> <steps>` | `recurrence '3.2*y*(1-y)' 0.2 8` | Scientific |
| `region <expression> <from> <to>` | `region 'x^2+y^2<=9; y>x' -4 4` | Scientific |
| `rk4 <expression> <x0> <y0> <end> <steps>` | `rk4 'x+y' 0 1 1 8` | Scientific |
| `roots_in <equation> <from> <to>` | `roots_in 'cos(x)=x' 0 1` | Scientific |
| `rref_exact <matrix>` | `rref_exact '[[2,1,1],[1,-1,0]]'` | Base |
| `series <start> <end> <step>` | `series 0 10 2` | Base |
| `series_exact <expression> <variable> <point> <order>` | `series_exact 'sin(x)/x' x 0 8` | Base |
| `simplify <expression>` | `simplify '(x^2-1)/(x-1)'` | Base |
| `slope_at <expression> <x>` | `slope_at 'x^3-2*x' 2` | Scientific |
| `slope_field <expression> <from> <to>` | `slope_field 'x-y' -3 3` | Scientific |
| `solve <equation> [<variable>]` | `solve 'x^3-1=0'` | Scientific |
| `solve_exact <equation> [<variable>]` | `solve_exact 'a*x^2+b*x+c=0' x` | Base |
| `solve_ode <slope> <y0> <x0> <x_end> <steps>` | `solve_ode 2 1 0 4 4` | Base |
| `solve_real <equation> [<variable>]` | `solve_real 'sin(x)=1/2' x` | Base |
| `solve_system <equations> <variables>` | `solve_system 'x+y=5; x*y=6' x,y` | Base |
| `substitute <expression> <replacements>` | `substitute 'a*x^2+b' 'a=1/3; b=2; x=3'` | Base |
| `sum_exact <expression> <variable> <lower> <upper>` | `sum_exact 'k^2' k 1 n` | Base |
| `summation <expression> <variable> <start> <end>` | `summation 'k^2' k 1 10` | Scientific |
| `surface <expression> <from> <to>` | `surface 'sin(x)*cos(y)' -4 4` | Scientific |
| `system <equations>` | `system '2x+y=5; x-y=1'` | Scientific |
| `tangent <expression> <x>` | `tangent 'x^2' 2` | Scientific |
| `taylor <expression> <variable> <point> <order>`<br>`taylor <function> <point> <terms>` | `taylor 'sin(x)' x 0 5` | Scientific |
| `together <expression>` | `together '1/x+1/(x+1)'` | Base |
| `trigsimp <expression>` | `trigsimp 'sin(x)^4-cos(x)^4'` | Base |

## Charts

| Usage | Try it | Install |
| --- | --- | --- |
| `plot <function> <start> <end>`<br>`plot <values> ...` | `plot sin -6 6` | Base |
| `plot_bar <values> ...` | `plot_bar 1 4 2 6 3 8` | Base |
| `plot_box <dataset> <column> [<label>]`<br>`plot_box <values> ...` | `plot_box measures cost` | Data |
| `plot_data <values> ...`<br>`plot_data <dataset> <x_column> <y_column>` | `plot_data 1 4 2 6 3 8` | Base |
| `plot_heatmap <dataset>`<br>`plot_heatmap <matrix>` | `plot_heatmap measures` | Data |
| `plot_hist <dataset> <column> [<bins>]`<br>`plot_hist <bins> <values> ...` | `plot_hist measures units 4` | Data |
| `plot_line <values> ...` | `plot_line 1 4 2 6 3 8` | Base |
| `plot_scatter <dataset> <x_column> <y_column>`<br>`plot_scatter <x_values> <y_values>` | `plot_scatter measures units cost` | Data |

## Comparisons and logic

| Usage | Try it | Install |
| --- | --- | --- |
| `and <a> <b>` | `and true false` | Base |
| `eq <a> <b>` | `eq 12 8` | Base |
| `gt <a> <b>` | `gt 12 8` | Base |
| `gte <a> <b>` | `gte 12 8` | Base |
| `if <condition> <then_value> <else_value>` | `if true 42 0` | Base |
| `is_bool <value>` | `is_bool true` | Base |
| `is_number <value>` | `is_number 42` | Base |
| `is_string <value>` | `is_string hello` | Base |
| `lt <a> <b>` | `lt 12 8` | Base |
| `lte <a> <b>` | `lte 12 8` | Base |
| `neq <a> <b>` | `neq 12 8` | Base |
| `not <value>` | `not false` | Base |
| `or <a> <b>` | `or true false` | Base |

## Complex numbers

| Usage | Try it | Install |
| --- | --- | --- |
| `cadd <z1_real> <z1_imag> <z2_real> <z2_imag>` | `cadd 3 4 1 2` | Base |
| `ccos <real> <imaginary>` | `ccos 3 4` | Base |
| `cdiv <z1_real> <z1_imag> <z2_real> <z2_imag>` | `cdiv 3 4 1 2` | Base |
| `cexp <real> <imaginary>` | `cexp 3 4` | Base |
| `cis <theta>` | `cis 1.5707963` | Base |
| `clog <real> <imaginary>` | `clog 3 4` | Base |
| `cmul <z1_real> <z1_imag> <z2_real> <z2_imag>` | `cmul 3 4 1 2` | Base |
| `complex <real> <imaginary>` | `complex 3 4` | Base |
| `complex_add <real1> <imag1> <real2> <imag2>` | `complex_add 3 4 1 2` | Base |
| `complex_conjugate <real> <imag>` | `complex_conjugate 3 4` | Base |
| `complex_divide <real1> <imag1> <real2> <imag2>` | `complex_divide 3 4 1 2` | Base |
| `complex_exp <real> <imag>` | `complex_exp 3 4` | Base |
| `complex_log <real> <imag>` | `complex_log 3 4` | Base |
| `complex_magnitude <real> <imag>` | `complex_magnitude 3 4` | Base |
| `complex_multiply <real1> <imag1> <real2> <imag2>` | `complex_multiply 3 4 1 2` | Base |
| `complex_phase <real> <imag>` | `complex_phase 3 4` | Base |
| `complex_power <real> <imag> <exponent>` | `complex_power 1 1 2` | Base |
| `complex_subtract <real1> <imag1> <real2> <imag2>` | `complex_subtract 3 4 1 2` | Base |
| `conjugate <real> <imaginary>` | `conjugate 3 4` | Base |
| `cpow <z_real> <z_imag> <n_real> <n_imag>` | `cpow 3 4 1 2` | Base |
| `cpower <real1> <imag1> <real2> <imag2>` | `cpower 3 4 1 2` | Base |
| `csin <real> <imaginary>` | `csin 3 4` | Base |
| `csqrt <real> <imaginary>` | `csqrt 3 4` | Base |
| `csub <z1_real> <z1_imag> <z2_real> <z2_imag>` | `csub 3 4 1 2` | Base |
| `ctan <real> <imag>` | `ctan 3 4` | Base |
| `from_polar <magnitude> <phase>` | `from_polar 2 1.5707963` | Base |
| `imag_part <real> <imaginary>` | `imag_part 3 4` | Base |
| `magnitude <real> <imaginary>` | `magnitude 3 4` | Base |
| `nth_roots <real> <imaginary> <degree>` | `nth_roots -1 0 4` | Scientific |
| `phase <real> <imaginary>` | `phase 3 4` | Base |
| `polar <real> <imaginary>` | `polar 3 4` | Base |
| `polar_to_rect <magnitude> <phase>` | `polar_to_rect 2 1.5707963` | Base |
| `real_part <real> <imaginary>` | `real_part 3 4` | Base |
| `rect_to_polar <real> <imag>` | `rect_to_polar 3 4` | Base |
| `rectangular <real> <imag>` | `rectangular 3 4` | Base |

## Constants

| Usage | Try it | Install |
| --- | --- | --- |
| `avogadro` | `avogadro` | Base |
| `boltzmann` | `boltzmann` | Base |
| `e` | `e` | Base |
| `electron_mass` | `electron_mass` | Base |
| `elementary_charge` | `elementary_charge` | Base |
| `euler_gamma` | `euler_gamma` | Base |
| `golden_ratio` | `golden_ratio` | Base |
| `gravitational_constant` | `gravitational_constant` | Base |
| `ln10` | `ln10` | Base |
| `ln2` | `ln2` | Base |
| `neutron_mass` | `neutron_mass` | Base |
| `pi` | `pi` | Base |
| `planck` | `planck` | Base |
| `proton_mass` | `proton_mass` | Base |
| `speed_of_light` | `speed_of_light` | Base |
| `sqrt2` | `sqrt2` | Base |
| `sqrt3` | `sqrt3` | Base |
| `tau` | `tau` | Base |

## Data analysis

| Usage | Try it | Install |
| --- | --- | --- |
| `correlation_matrix <dataset> [<method>]`<br>`correlation_matrix <x_values> <y_values>` | `correlation_matrix measures` | Data |
| `crosstab <dataset> <column1> <column2>` | `crosstab measures city day` | Data |
| `data_info <dataset>`<br>`data_info <values> ...` | `data_info measures` | Data |
| `describe_data <dataset>`<br>`describe_data <values> ...` | `describe_data measures` | Data |
| `detect_outliers <dataset> <column> [<threshold>]`<br>`detect_outliers <values> ...` | `detect_outliers measures cost` | Data |
| `groupby <dataset> <column> [<agg_func>]` | `groupby measures city sum` | Data |
| `list_datasets` | `list_datasets` | Data |
| `load_data <filepath> [<format>] [<name>]` | `load_data measures.csv` | Data |
| `missing_values <dataset>`<br>`missing_values <values> ...` | `missing_values measures` | Data |
| `pivot_table <dataset> <values> <index> [<columns>] [<aggfunc>]` | `pivot_table measures cost city day mean` | Data |
| `rolling_mean <window_size> <values> ...` | `rolling_mean 3 2 4 8 10 14` | Base |
| `save_data <dataset> <filepath> [<format>]`<br>`save_data <filepath> <values> ...` | `save_data measures results.csv` | Data |
| `time_series_analysis <values> ...` | `time_series_analysis 1 4 2 6 3 8` | Base |
| `unique_values <dataset> <column>`<br>`unique_values <values> ...` | `unique_values measures city` | Data |

## Data transformations

| Usage | Try it | Install |
| --- | --- | --- |
| `add_column <dataset> <column_name> <value> [<result_name>]`<br>`add_column <constant> <values> ...` | `add_column measures tax 0.08` | Data |
| `aggregate_data <dataset> <function>`<br>`aggregate_data <function> <values> ...` | `aggregate_data measures mean` | Data |
| `bin_data <dataset> <column> <bins> [<result_name>]` | `bin_data measures units 2` | Data |
| `drop_column <index> <values> ...` | `drop_column 1 2 4 6` | Base |
| `drop_nulls <dataset> [<result_name>]`<br>`drop_nulls <values> ...` | `drop_nulls measures` | Data |
| `fill_nulls <dataset> <value_or_method> [<result_name>]`<br>`fill_nulls <replacement> <values> ...` | `fill_nulls measures mean` | Data |
| `filter_data <dataset> <column> <operator> <value> [<result_name>]`<br>`filter_data <threshold> <values> ...` | `filter_data measures cost > 6` | Data |
| `merge_data <values> ...` | `merge_data [1,2] [3,4]` | Base |
| `normalize_data <dataset> [<method>] [<result_name>]`<br>`normalize_data <values> ...` | `normalize_data measures` | Data |
| `rename_column <dataset> <old_name> <new_name> [<result_name>]` | `rename_column measures cost price` | Data |
| `sample_data <dataset> <n> [<result_name>]`<br>`sample_data <n> <values> ...` | `sample_data measures 2` | Data |
| `select_columns <dataset> <columns> ...` | `select_columns measures city cost` | Data |
| `sort_data <dataset> <column> [<ascending>] [<result_name>]`<br>`sort_data <ascending> <values> ...` | `sort_data measures cost false` | Data |

## Geometry

| Usage | Try it | Install |
| --- | --- | --- |
| `area_circle <radius>` | `area_circle 5` | Base |
| `area_rectangle <length> <width>` | `area_rectangle 6 4` | Base |
| `area_regular_polygon <sides> <length>` | `area_regular_polygon 6 2` | Base |
| `area_square <side>` | `area_square 5` | Base |
| `area_triangle <base> <height>` | `area_triangle 6 4` | Base |
| `area_triangle_heron <a> <b> <c>` | `area_triangle_heron 3 4 5` | Base |
| `circumference <radius>` | `circumference 5` | Base |
| `distance <x1> <y1> <x2> <y2>` | `distance 1 1 4 5` | Base |
| `distance3d <x1> <y1> <z1> <x2> <y2> <z2>` | `distance3d 0 0 0 3 4 12` | Base |
| `perimeter_rectangle <length> <width>` | `perimeter_rectangle 6 4` | Base |
| `pythagorean <a> <b>` | `pythagorean 3 4` | Base |
| `pythagorean_side <hypotenuse> <side>` | `pythagorean_side 5 3` | Base |
| `surface_area_sphere <radius>` | `surface_area_sphere 5` | Base |
| `volume_cylinder <radius> <height>` | `volume_cylinder 6 4` | Base |
| `volume_sphere <radius>` | `volume_sphere 5` | Base |

## Import and export

| Usage | Try it | Install |
| --- | --- | --- |
| `export_funcs <filepath>` | `export_funcs functions.json` | Base |
| `export_session <filepath> [<format>]` | `export_session session.json` | Base |
| `export_vars <filepath>` | `export_vars variables.json` | Base |
| `import_funcs <filepath>` | `import_funcs functions.json` | Base |
| `import_session <filepath>` | `import_session session.json` | Base |
| `import_vars <filepath>` | `import_vars variables.json` | Base |

## Matrices

| Usage | Try it | Install |
| --- | --- | --- |
| `cross <u> <v>` | `cross [1,0,0] [0,1,0]` | Scientific |
| `det <matrix> ...` | `det 2 2 1 1 2` | Scientific or Data |
| `diagonal <values> ...` | `diagonal 2 4 6` | Scientific or Data |
| `dot <u> <v>` | `dot [1,2,3] [4,5,6]` | Scientific |
| `eigenvalues <matrix> ...` | `eigenvalues 2 2 1 1 2` | Scientific or Data |
| `eigenvectors <matrix> ...` | `eigenvectors 2 2 1 1 2` | Scientific or Data |
| `identity <n>` | `identity 3` | Scientific or Data |
| `inverse <matrix> ...` | `inverse 2 2 1 1 2` | Scientific or Data |
| `least_squares <augmented>` | `least_squares [[1,0,1],[1,1,2],[1,2,2]]` | Scientific |
| `linsolve <augmented>` | `linsolve [[2,1,5],[1,-1,1]]` | Scientific |
| `madd <matrices> ...` | `madd 2 2 1 2 3 4 5 6 7 8` | Scientific or Data |
| `matrix <rows> <cols> <values> ...` | `matrix 2 2 1 2 3 4` | Scientific or Data |
| `matrix_multiply <matrices> ...` | `matrix_multiply 2 2 1 2 3 4 2 1 5 6` | Scientific or Data |
| `matrix_power <matrix> <power>` | `matrix_power [[1,1],[1,0]] 6` | Scientific |
| `mmul <matrices> ...` | `mmul 2 2 1 2 3 4 2 1 5 6` | Scientific or Data |
| `norm <vector>` | `norm [3,4]` | Scientific |
| `null_space <matrix>` | `null_space [[1,2,3],[4,5,6]]` | Scientific |
| `ones <rows> <cols>` | `ones 2 3` | Scientific or Data |
| `polyroots <coefficients>` | `polyroots [1,0,0,-1]` | Scientific |
| `project <u> <v>` | `project [3,4] [1,1]` | Scientific |
| `pseudoinverse <matrix>` | `pseudoinverse [[1,2],[2,4]]` | Scientific |
| `rank <matrix> ...` | `rank 2 2 1 2 2 4` | Scientific or Data |
| `rref <matrix>` | `rref [[1,2,3],[4,5,6]]` | Scientific |
| `singular_values <matrix>` | `singular_values [[3,0],[0,2],[0,0]]` | Scientific |
| `spectrum <matrix>` | `spectrum [[0,-1],[1,0]]` | Scientific |
| `trace <matrix> ...` | `trace 2 2 1 1 2` | Scientific or Data |
| `transpose <matrix> ...` | `transpose 2 3 1 2 3 4 5 6` | Scientific or Data |
| `unit_vector <vector>` | `unit_vector [3,4]` | Scientific |
| `vector_angle <u> <v>` | `vector_angle [1,0] [0,1]` | Scientific |
| `zeros <rows> <cols>` | `zeros 2 3` | Scientific or Data |

## Number theory

| Usage | Try it | Install |
| --- | --- | --- |
| `bell_number <n>` | `bell_number 8` | Scientific |
| `binomial <n> <k>` | `binomial 6 2` | Scientific |
| `catalan <n>` | `catalan 8` | Scientific |
| `combinations <n> <r>` | `combinations 6 2` | Base |
| `digit_sum <n>` | `digit_sum 12345` | Base |
| `divisors <n>` | `divisors 12` | Scientific |
| `euler_phi <n>` | `euler_phi 12` | Scientific |
| `factorial <n>` | `factorial 5` | Base |
| `fibonacci <n>` | `fibonacci 10` | Base |
| `gcd <numbers> ...` | `gcd 84 126` | Base |
| `is_coprime <a> <b>` | `is_coprime 8 15` | Scientific |
| `is_even <n>` | `is_even 12` | Base |
| `is_odd <n>` | `is_odd 12` | Base |
| `is_perfect_square <n>` | `is_perfect_square 81` | Base |
| `is_prime <n>` | `is_prime 97` | Base |
| `lcm <numbers> ...` | `lcm 6 8` | Base |
| `mobius <n>` | `mobius 30` | Scientific |
| `mod_inverse <a> <m>` | `mod_inverse 3 11` | Scientific |
| `mod_power <base> <exponent> <modulus>` | `mod_power 2 10 7` | Scientific |
| `next_prime <n>` | `next_prime 8` | Scientific |
| `nth_prime <n>` | `nth_prime 8` | Scientific |
| `partition <n>` | `partition 8` | Scientific |
| `perfect_number <n>` | `perfect_number 28` | Scientific |
| `permutations <n> <r>` | `permutations 6 2` | Base |
| `prime_count <n>` | `prime_count 100` | Scientific |
| `prime_factors <n>` | `prime_factors 84` | Base |
| `reverse_number <n>` | `reverse_number 12345` | Base |
| `stirling <n> <k>` | `stirling 6 2` | Scientific |
| `totient <n>` | `totient 12` | Scientific |

## Statistics

| Usage | Try it | Install |
| --- | --- | --- |
| `binomial_cdf <k> <trials> <probability>` | `binomial_cdf 3 10 0.25` | Scientific |
| `binomial_pmf <k> <trials> <probability>` | `binomial_pmf 3 10 0.25` | Scientific |
| `correlation <n> <values> ...` | `correlation 3 1 2 3 2 4 6` | Scientific |
| `count <numbers> ...` | `count 2 4 4 6 9` | Base |
| `covariance <n> <values> ...` | `covariance 3 1 2 3 2 4 6` | Scientific |
| `future_value <principal> <monthly_deposit> <annual_percent> <months>` | `future_value 5000 100 5 60` | Scientific |
| `geometric_mean <numbers> ...` | `geometric_mean 2 4 4 6 9` | Base |
| `harmonic_mean <numbers> ...` | `harmonic_mean 2 4 4 6 9` | Base |
| `inv_normal <probability> [<mean>] [<std>]` | `inv_normal 0.975` | Scientific |
| `iqr <values> ...` | `iqr 2 4 4 6 9` | Scientific |
| `kurtosis <values> ...` | `kurtosis 2 4 4 6 9` | Scientific |
| `linear_regression <n> <values> ...` | `linear_regression 3 1 2 3 2 4 6` | Scientific |
| `loan_payment <principal> <annual_percent> <months>` | `loan_payment 10000 4 48` | Scientific |
| `max <numbers> ...` | `max 2 4 4 6 9` | Base |
| `mean <values> ...` | `mean 2 4 4 6 9` | Base |
| `median <values> ...` | `median 2 4 4 6 9` | Base |
| `min <numbers> ...` | `min 2 4 4 6 9` | Base |
| `mode <values> ...` | `mode 2 4 4 6 9` | Base |
| `normal_cdf <x> <mean> <std>` | `normal_cdf 1.96 0 1` | Scientific |
| `normal_interval <from> <to> [<mean>] [<std>]` | `normal_interval -1 1` | Scientific |
| `normal_pdf <x> <mean> <std>` | `normal_pdf 0 0 1` | Scientific |
| `percentile <percentile> <values> ...` | `percentile 90 2 4 7 9 12` | Scientific |
| `poisson_cdf <k> <rate>` | `poisson_cdf 2 3` | Scientific |
| `poisson_pmf <k> <rate>` | `poisson_pmf 2 3` | Scientific |
| `polyfit <x> <y> <degree>` | `polyfit [0,1,2,3] [1,2,5,10] 2` | Scientific |
| `pop_std_dev <numbers> ...` | `pop_std_dev 2 4 4 6 9` | Base |
| `pop_variance <numbers> ...` | `pop_variance 2 4 4 6 9` | Base |
| `product <numbers> ...` | `product 2 4 4 6 9` | Base |
| `quartiles <values> ...` | `quartiles 2 4 4 6 9` | Scientific |
| `range <values> ...` | `range 2 4 4 6 9` | Base |
| `skewness <values> ...` | `skewness 2 4 4 6 9` | Scientific |
| `std_dev <numbers> ...` | `std_dev 2 4 4 6 9` | Base |
| `stdev <values> ...` | `stdev 2 4 4 6 9` | Scientific |
| `sum <numbers> ...` | `sum 2 4 4 6 9` | Base |
| `ttest <mu> <values> ...` | `ttest 10 7 9 10 11 14` | Scientific |
| `variance <values> ...` | `variance 2 4 4 6 9` | Base |
| `zscore <value> <population> ...` | `zscore 7 2 4 6 8 10` | Scientific |

## Trigonometry

| Usage | Try it | Install |
| --- | --- | --- |
| `acos <x>` | `acos 0.5` | Base |
| `acosh <x>` | `acosh 2` | Base |
| `asin <x>` | `asin 0.5` | Base |
| `asinh <x>` | `asinh 0.5` | Base |
| `atan <x>` | `atan 0.5` | Base |
| `atan2 <y> <x>` | `atan2 1 1` | Base |
| `atanh <x>` | `atanh 0.5` | Base |
| `cos <angle>` | `cos pi` | Base |
| `cosh <x>` | `cosh 0.5` | Base |
| `sin <angle>` | `sin pi / 2` | Base |
| `sinh <x>` | `sinh 0.5` | Base |
| `tan <angle>` | `tan pi / 4` | Base |
| `tanh <x>` | `tanh 0.5` | Base |
| `to_degrees <radians>` | `to_degrees 1.5707963` | Base |
| `to_radians <degrees>` | `to_radians 90` | Base |

## Unit conversions

| Usage | Try it | Install |
| --- | --- | --- |
| `acres_to_square_meters <acres>` | `acres_to_square_meters 10` | Base |
| `bar_to_pascal <bar>` | `bar_to_pascal 10` | Base |
| `bytes_to_gb <bytes>` | `bytes_to_gb 1024` | Base |
| `bytes_to_kb <bytes>` | `bytes_to_kb 1024` | Base |
| `bytes_to_mb <bytes>` | `bytes_to_mb 1024` | Base |
| `bytes_to_tb <bytes>` | `bytes_to_tb 1024` | Base |
| `calories_to_joules <calories>` | `calories_to_joules 10` | Base |
| `celsius_to_fahrenheit <celsius>` | `celsius_to_fahrenheit 20` | Base |
| `celsius_to_kelvin <celsius>` | `celsius_to_kelvin 10` | Base |
| `centimeters_to_inches <centimeters>` | `centimeters_to_inches 10` | Base |
| `days_to_hours <days>` | `days_to_hours 10` | Base |
| `fahrenheit_to_celsius <fahrenheit>` | `fahrenheit_to_celsius 68` | Base |
| `fahrenheit_to_kelvin <fahrenheit>` | `fahrenheit_to_kelvin 10` | Base |
| `feet_to_meters <feet>` | `feet_to_meters 10` | Base |
| `fluid_ounces_to_milliliters <fluid_ounces>` | `fluid_ounces_to_milliliters 10` | Base |
| `gallons_to_liters <gallons>` | `gallons_to_liters 10` | Base |
| `gb_to_bytes <gb>` | `gb_to_bytes 10` | Base |
| `grams_to_ounces <grams>` | `grams_to_ounces 10` | Base |
| `grams_to_pounds <grams>` | `grams_to_pounds 10` | Base |
| `hours_to_seconds <hours>` | `hours_to_seconds 10` | Base |
| `inches_to_centimeters <inches>` | `inches_to_centimeters 10` | Base |
| `inches_to_meters <inches>` | `inches_to_meters 10` | Base |
| `joules_to_calories <joules>` | `joules_to_calories 10` | Base |
| `joules_to_kwh <joules>` | `joules_to_kwh 10` | Base |
| `kb_to_bytes <kb>` | `kb_to_bytes 10` | Base |
| `kelvin_to_celsius <kelvin>` | `kelvin_to_celsius 10` | Base |
| `kelvin_to_fahrenheit <kelvin>` | `kelvin_to_fahrenheit 10` | Base |
| `kilograms_to_pounds <kilograms>` | `kilograms_to_pounds 10` | Base |
| `kilometers_to_miles <kilometers>` | `kilometers_to_miles 10` | Base |
| `kph_to_mph <kilometers_per_hour>` | `kph_to_mph 10` | Base |
| `kwh_to_joules <kilowatt_hours>` | `kwh_to_joules 10` | Base |
| `liters_to_gallons <liters>` | `liters_to_gallons 10` | Base |
| `liters_to_quarts <liters>` | `liters_to_quarts 10` | Base |
| `mb_to_bytes <mb>` | `mb_to_bytes 10` | Base |
| `meters_to_feet <meters>` | `meters_to_feet 10` | Base |
| `meters_to_inches <meters>` | `meters_to_inches 10` | Base |
| `miles_to_kilometers <miles>` | `miles_to_kilometers 10` | Base |
| `milliliters_to_fluid_ounces <milliliters>` | `milliliters_to_fluid_ounces 10` | Base |
| `minutes_to_seconds <minutes>` | `minutes_to_seconds 10` | Base |
| `mph_to_kph <miles_per_hour>` | `mph_to_kph 10` | Base |
| `mph_to_mps <miles_per_hour>` | `mph_to_mps 10` | Base |
| `mps_to_mph <meters_per_second>` | `mps_to_mph 10` | Base |
| `ounces_to_grams <ounces>` | `ounces_to_grams 10` | Base |
| `pascal_to_bar <pascal>` | `pascal_to_bar 10` | Base |
| `pascal_to_psi <pascal>` | `pascal_to_psi 10` | Base |
| `pounds_to_grams <pounds>` | `pounds_to_grams 10` | Base |
| `pounds_to_kilograms <pounds>` | `pounds_to_kilograms 10` | Base |
| `psi_to_pascal <psi>` | `psi_to_pascal 10` | Base |
| `quarts_to_liters <quarts>` | `quarts_to_liters 10` | Base |
| `seconds_to_milliseconds <seconds>` | `seconds_to_milliseconds 10` | Base |
| `square_feet_to_square_meters <square_feet>` | `square_feet_to_square_meters 10` | Base |
| `square_meters_to_acres <square_meters>` | `square_meters_to_acres 10` | Base |
| `square_meters_to_square_feet <square_meters>` | `square_meters_to_square_feet 10` | Base |
| `tb_to_bytes <tb>` | `tb_to_bytes 10` | Base |
| `weeks_to_days <weeks>` | `weeks_to_days 10` | Base |
| `years_to_days <years>` | `years_to_days 10` | Base |

## Variables, functions and scripts

| Usage | Try it | Install |
| --- | --- | --- |
| `clear_vars [<persistent>]` | `clear_vars false` | Base |
| `def <definition> ...` | `def double x = multiply $x 2` | Base |
| `eval <script_content>` | `eval 'set x 7; multiply $x 6'` | Base |
| `funcs` | `funcs` | Base |
| `get <name>` | `get radius` | Base |
| `persist <name> [<value>]` | `persist tax 0.08` | Base |
| `run <script_path> [<verbose>]` | `run budget.mathcli` | Base |
| `set <name> <value>` | `set radius 12` | Base |
| `undef <name>` | `undef double` | Base |
| `unset <name>` | `unset radius` | Base |
| `vars` | `vars` | Base |

---

Rebuild with `python -m scripts.command_reference` from the checkout.
