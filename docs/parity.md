# Terminal and iPhone compatibility

The native development build regenerates its 384-command catalog from a pinned terminal revision. The Apple project is private. Its exchange suite runs the same calculations through Python and Swift. You can try the examples in the public [Field Guide](https://schaafd.github.io/math_cli_iOS/lab.html). Math Lab checks cover 102 editable examples, exact operations, rejected inputs, numerical tolerances and portable text plots. The Mac and iPhone share the Swift UI components for the Lab, the bounded formula grammar, the embedded engine and the offline speech editor. The full terminal installation adds the same formula tools. Select a notebook in the terminal or on iOS for persistent work. The Mac companion offers a separate scratchpad. Both clients can sync opt-in notebooks through a shared iCloud Drive folder.

## Guided practice

The terminal package owns `cli/lessons.json`. The native build copies the reviewed file into both Apple targets and rejects differing contents. The tests execute all three variations for each of the 14 lessons. A shared lesson ID means the same question, options and answer on each device. Progress and guidance preferences stay local.

To update the offline text from an approved copy of the public Field Guide, run `python scripts/refresh_field_guide.py /path/to/guide`. Pass `--check` to detect drift. The terminal reader includes the chapters and looks up examples in the installed command catalog. The illustrated version includes diagrams, screenshots and interactive controls.

## Historical baseline

These three earlier checks compare an older iOS checkout. Counts and differences in the tables below refer only to that snapshot.

| Check | What was checked | Result |
| --- | --- | --- |
| Command names | The [iPhone command list](../tests/fixtures/ios_commands.json) against a full terminal installation | All 232 documented names are present among the CLI's original 307 operations. Argument forms can differ. |
| Direct operation results | One sample each from 199 compiled [Swift operations](../tests/fixtures/swift_samples.json) compared with the terminal engine | 190 agree. Nine differences are recorded below. |
| Workflows | [23 portable cases](../tests/fixtures/portable_calculations.json) with 88 steps, including errors, formulas and previous results | Run by the terminal suite. This early check used the terminal runner. |

That Swift check compiles the operation definitions on macOS with Foundation and Accelerate. It calls the operations directly with argument tokens. The original checks did not exercise the Swift parser, rendering or storage.

## Nine differences in the samples

| Commands | Terminal behavior | Pinned Swift behavior |
| --- | --- | --- |
| `gallons_to_liters`, `liters_to_gallons` | Uses 3.785411784 liters per US gallon | Uses 3.78541 |
| `psi_to_pascal`, `pascal_to_psi` | Uses about 6894.757293 Pa per psi | Uses 6894.76 |
| `prime_factors 84` | Maps prime factors to exponents, `{2: 2, 3: 1, 7: 1}` | Returns the repeated factors as a list |
| `eigenvectors` | Eigenvectors are columns | Eigenvectors are rows. Sign and ordering can vary. |
| `integrate_symbolic 6 2` | `2*x**3` | `2.0*x^3.0 + C` |
| `polar 2 1.5` | Converts rectangular coordinates to magnitude and phase. Use `from_polar 2 1.5` for the Swift calculation. | Converts magnitude and phase to a complex value |
| `missing_values 1 0 2` | Zero is a measurement. Use `null` to mark missing data. | Counts the zero as missing |

The tests compare numbers with a relative tolerance of 1e-10, check text and boolean types, and use explicit expectations for the differences. The four unit conversions use a looser 5e-7 comparison to the rounded Swift samples. These are example results. Matching one input does not imply matching every argument, error or edge case.

## What to check on iPhone next

1. Run the portable cases through the iPhone input parser. Keep each case's state together and reset it between cases. `error` means the calculation must fail. A step without `value` only requires success. `complex` marks a real and imaginary pair.
2. Check omitted arguments. The CLI uses the natural logarithm for `log 100`. The pinned Swift operation defaults to base 10. Use `log 100 10`, `log10 100` or `ln 100` to specify the intended result.
3. Align matrix orientation, factor representation, integration constants, polar direction, precision and the treatment of zero. Check `fill_nulls` and `drop_nulls` alongside `missing_values`. Keep zero in ordinary numeric data.
4. Compare chart inputs and series data independently of rendering. The CLI draws terminal plots. The pinned Swift operations prepare summaries. Check sampling, loading, saving, grouping, pivoting and renaming with real tables. The pinned Swift `groupby` and `pivot_table` operations total their inputs, while the CLI groups named tables.
5. Exercise variables, functions, scripts and file operations on the device. Check reopening, importing and exporting a named session before promising file interchange.

The compiled registry contains 217 operation types with 215 distinct names. The last definitions of `is_prime` and `prime_factors` win in the comparison harness. The 16 omitted direct comparisons cover eight plot commands and `load_data`, `save_data`, `sample_data`, `rename_column`, `groupby`, `pivot_table`, `fill_nulls` and `drop_nulls`. Another 17 names in the guide concern workspace features outside this Swift registry.

## Reproduce the checks

Install `.[all,test]` in the terminal checkout. The first command uses the recorded [catalog](../tests/fixtures/ios_commands.json) and [Swift results](../tests/fixtures/swift_samples.json). It works without the iOS repository.

```sh
python -m pytest -q tests/test_ios_parity.py tests/test_swift_samples.py
```

On a Mac with a Swift toolchain and a trusted local checkout of `math_cli_iOS` at `f44acc453bc0e5de3a8670f99d0afe18ac8b8b47`, reproduce the recorded Swift values separately.

```sh
python scripts/check_swift_samples.py /path/to/math_cli_iOS
```

The script builds a temporary dispatcher and checks each sample against its saved Swift value. A report of 199 reproduced Swift results confirms the fixture. The 190 matches above are the separate terminal comparison. Review any changes on both platforms before updating expectations.
