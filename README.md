# Math Zen

Run a calculation from the shell, or open a live tape and keep working with the answers.

```sh
math 'sqrt(16) + 2^3'
math --plain 'add 7 2 | multiply 4'
math -i
```

![Math Zen showing a sine curve, an operations browser and an answer preview](docs/images/workspace.png)

[Interactive guide](docs/interactive-mode.md) · [Command reference](docs/Core_Plugins.md) · [Workflows](docs/user-interaction.md) · [iPhone compatibility](docs/parity.md)

## Learn by doing

Run `math learn`, enter `/learn` on the tape, or type `learn` at the classic prompt.
Choose Student for a step-by-step introduction, Grad Student for a shorter path
through graphs and matrices, PhD for precision and domain checks, or Math Whiz to
go straight to work. All 14 lessons remain available at every level.

```sh
math learn --list
math learn graph
math learn fractions --plain
math guide --offline graphs#trace
math guide --find slope
```

Choose a variation, answer the quick check and press **G** for the matching offline section.
The tape can place an example in the editor with **E**. You decide when to run it.
Only your level and checked lesson names are stored locally. Practice leaves `ans` and notebooks alone.
See the [lesson controls](docs/interactive-mode.md#learn-math-zen).

## Open the [Math Zen Field Guide](https://schaafd.github.io/math_cli_iOS/)

Run `math guide` to open the illustrated manual, `math guide --list` for a chapter list or `math guide mean` for a worked example. Press **Esc then G** on the tape to jump from the current operation to its reference. Use `/guide graphs` in either interactive mode. In SSH, redirected output and screen reader mode you get the URL. Use `--url` for just the link or `--open` to ask for a browser.

## Install

Use Python 3.11 or newer. From a local checkout, install `math` and `math-zen` with [uv](https://docs.astral.sh/uv/).

```sh
uv tool install --editable '.[all]'
math --version
math --help
```

If your shell already has a `math` command, use `math-zen`. Existing `math-cli` and `math-cli-mcp` commands still work. The Python distribution remains `math-cli` so updates keep using the same installation. A checkout installed in editable mode follows source changes. After dependency changes, run `./update.sh` on macOS or Linux to reinstall and check the commands. The installer tries uv, pipx and then a user-level pip installation.

If the installer reports that a command already exists, leave that tool in place. You can install Math Zen in a separate virtual environment and use its `math-zen` command.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[all]'
```

| Install target | Includes |
| --- | --- |
| `.` | 276 operations including arithmetic, exact algebra, high precision, statistics, conversions and scripts |
| `.[scientific]` | 357 operations including Math Lab, matrices, symbolic calculus, advanced statistics and number theory |
| `.[data]` | 318 operations including matrices, table operations, additional charts and list-based data tools |
| `.[mcp]` | The base operations plus the local MCP server |
| `.[all]` | All 384 operations and the local MCP server |

The `plot` extra is still available for existing installations. Use `math --list-plugins` for the exact set available on your machine.

## Keep the fraction or choose the digits

Type a calculation directly, or use a command from the Algebra section of Math Lab. Quote expressions with spaces, powers or parentheses to keep your shell from interpreting them.

```sh
math --exact '1/3 + 1/6'
math --digits 60 'sqrt(2)'
math factor 'x^4-1'
math solve_exact 'x^2=2' x
math diff_exact 'exp(a*x)*sin(x)' x 2
math integral_exact 'exp(-x^2)' x -inf inf
math det_exact '[[a,b],[c,d]]'
math "exact '1/7' | precision 50"
```

`exact` keeps decimals as rational numbers. `precision` accepts 1 to 250 significant digits. Start from a formula or an exact result to use those digits. A rounded input has already lost information. Ordinary scientific functions and plots still use floating point. Check the displayed domain conditions before reusing an answer. Large expansions, unsupported functions and results that cannot be verified within the calculator’s limits can return an error.

For a reusable fraction, try `ratio = exact 1/3` and then `exact '$ratio^2 + 2*ans'` on the tape. Decimal precision rounds a tie to the even last digit. Use `cbrt(-8)` for the real cube root. A fractional power follows the principal complex branch. Calculus uses a real axis. Check both sides at corners. For instance, `series_exact 'abs(x)' x 0 5` needs a different center.

When a symbolic step cancels a denominator, Math Zen keeps the original input for the next symbolic step. For example, `math "cancel '(x^2-1)/(x-1)' | substitute 'x=1'"` reports the excluded point. The shorter answer alone cannot describe the hole. Use the original command when working from copied text or a reopened notebook. An assumption such as `x>0` applies to the step that declares it.

## Speak into a draft

On a Mac with Math Zen installed, `math speak` opens a local review panel. Press Start and allow microphone and speech recognition access. The panel uses on-device US English recognition. Confirm the formula to return it to the terminal. Press **Esc then V** on the tape to insert at the cursor. In either interactive mode, use `/speak` to prepare a draft. Nothing runs until you press Return.

Try `math speak 'one third plus one sixth'` with a typed phrase on any platform. The phrase `half plus a quarter` gives `3/4`. The identity `sine squared x plus cosine squared x` gives `1`. Use `math speak --insert 'x squared equals two'` to get the reviewed expression alone. If recognition is unavailable, type a phrase in the panel or enter your expression normally.

## Explore Math Lab

Install the scientific or all extras. Use `math lab` to see the same ten topics and 102 tools as the app. Try `math lab matrices` or `math lab complex` for editable examples. Inside `math -i`, `/lab system` loads an editable problem. Press Return to run it. Select the amount of coaching with `/level student`, `/level grad`, `/level phd` or `/level whiz`. The choice stays local to the tape. All four levels have the same math.

```sh
math 'x^2 - 5x + 6 = 0'
math inequality '(x-2)/(x+1) ≤ 0'
math system '2x+y=5; x-y=1'
math derivative 'sin(x^2)' x
math roots_in 'cos(x)=x' 0 1
math region 'x^2+y^2<=9; y>x' -4 4
math surface 'sin(x)*cos(y)' -4 4
math lab point surface 'sin(x)*cos(y)' pi/2 0
math lab point region 'x^2+y^2<=9; y>x' 0 3
math rk4 'x+y' 0 1 1 8
```

Use `math lab point` to check a surface height, an implicit curve, a slope field or a region directly. The two examples above give **z = 1** and **Inside**. This check leaves `ans` and history untouched.

Try `math solve '2^(x+1)=8'` for the real solution 2 or `math inequality '0<=log(x,2)<3'` for [1, 8). Keep the exponential or logarithm on one side and a constant or a matching function on the other. For limits of rational functions, use `inf` or `-inf` at the end of the command.

Quote comparisons in the shell. A single `x = 3` assigns a value. `x2 = 9` sets a variable named x2, while `x² = 9` and `x^2 = 9` both give −3 and 3. Use `solve 'x=3'` or `x==3` to ask for a solution. Use `solve` for polynomial and rational equations through degree 12 and `roots_in` for a numerical search on a finite interval. Clustered roots, discontinuities and rapid oscillations need a closer look. Angles are in radians. Read the [Math Lab guide](https://schaafd.github.io/math_cli_iOS/lab.html) for conventions and limits.

## Continue on iPhone

Check your Mac’s Apple Account with `math sync login`, then run `math sync on`. In the iPhone app, tap the notebook name → **iCloud Drive → Sign in with Apple → Choose iCloud Drive folder**. Pick **iCloud Drive → Math Zen** using the same Apple Account. Upgrading from Math CLI? Keep using the folder shown by `math sync status`. Use a private folder. Turning this on syncs all notebooks, their history, bookmarks, local values, functions and deletions. Sync is off by default.

~~~sh
math --notebook Garden 'width = 12'
math --notebook Garden 'width * 2'
math sync status
math --notebook Garden 'ans + 1'
~~~

An ordinary one-shot calculation still leaves no history. In the full-screen or classic calculator, try `/sync status`, `/sync now`, `/sessions` and `/session open Garden`. [How sync handles offline edits and privacy](docs/drive-and-paper.md).

## Connect a local MCP client

```sh
math mcp config
math mcp config --full-access
```

Copy one entry into a trusted client. It starts the calculator on demand over standard input and output. The default is an isolated arithmetic scratchpad. Full access includes commands that can change files and notebooks. Use `--all-tools` with full access to list every operation individually. [Setup, examples and access boundaries](docs/local-mcp.md).

After updating, reconnect the MCP client so it reloads the tool descriptions. An exact calculation returns the plain `value` and `display`, plus `tex` when available. Check `decimal` for an exact equivalent, `approximation` for a rounded one and `note` for conditions such as an excluded root. Keep related symbolic steps in one `calculate_sequence` request to retain the original domain.

## Send a calculation

~~~sh
math format 'sqrt(81) + 2^3'
math format latex 'pi * radius^2'
math share napkin --equation 'a^2 + b^2 = c^2'
math --notebook Garden share receipt history garden.svg
math --notebook Garden share printer 1-2
math --notebook Garden share blueprint
math --notebook Garden share printer history --hide-results worksheet.svg
math --notebook Garden share markdown 1-2
~~~

On macOS, the [native Math Zen companion](https://schaafd.github.io/math_cli_iOS/terminal.html#mac) is available to private testers separately. If you have a trusted build, place it in `~/Applications` or `/Applications`. You can use typed voice phrases and export LaTeX source without it. The **Ivory**, **Midnight** and **Clear** styles use the same offline LaTeX renderer as the phone. Choose PDF for a multipage notebook, transparent PNG for a slide, or a full `.tex` document for editing. The older `math share latex` command still prints a source fragment on any platform. No TeX installation is required to render the images or PDFs.

```sh
math share ivory --equation '(1 + sqrt(5))/2' ratio.pdf
math share clear --equation '\int_0^\pi \sin(x)\,dx = 2' integral.png
math --notebook Garden share midnight 1-2 --hide-results worksheet.pdf
math --notebook Garden share ivory last selected.tex
```

Only the chosen expressions and requested answers go to the local app. Math Zen does not evaluate them during export. Very long histories can be split into ranges of up to 500 rows. If a PNG would lose later pages, choose a PDF or a smaller range.

Paper styles default to a self-contained SVG. Use `--original` to keep calculator syntax and `--hide-results` for a worksheet. In the interactive calculator, open **Export** or type `/share napkin`. Only the requested calculations and answers appear. See `math share --help` for ranges and text formats.

For PNG and PDF, install `rsvg-convert` first (`brew install librsvg` on Mac or the `librsvg2-bin` package on Ubuntu). Then try `math --notebook Garden share napkin last card.png` for an image or `math --notebook Garden share printer history --hide-results worksheet.pdf` for a printable worksheet.

## Start with the tape

Open `math -i` and enter each line separately. The editor previews simple calculations. Enter records the result.

```text
price = 84
tax = 0.075
price * (1 + tax)
ans / 3
```

The last two lines give `90.3` and `30.1`. Up and Down recall previous calculations and restore your draft when you return to the end. A failed calculation stays in the editor so you can correct it.

| To… | Use |
| --- | --- |
| Find an operation by name or description | `Ctrl+F`, then type `square root` |
| Insert its name or try a worked example | Enter for the name, Tab for the example |
| Find a previous input or result | `Ctrl+R` |
| Return to the calculation | `Ctrl+G` |
| Insert a value or a function | `/variables`, then arrows and Enter |
| Use the whole terminal for the tape | `/focus` or Esc then M |
| See shortcuts or one operation | `/help` or `/help derivative` |
| Leave the workspace | `Ctrl+D` or `/quit` |

Tide is the default palette for new installations. Preview it with `math -i --theme tide`. Choose `/themes tide` to save it, or use `/themes` to browse all 11 palettes. Existing preferences stay in place when you preview.

For a line-by-line prompt use `math --classic-interactive`. For accessibility, try `math -i --high-contrast`, `math -i --no-color` or `math -i --screen-reader`. Screen reader mode uses the line prompt. The shell and the workspace respect `NO_COLOR`.

## Calculate at the shell

Quote expressions so the shell leaves `*`, `$`, `!` and `|` alone.

```sh
math '2π + 3!'
math 'mean 4 8 12 | multiply 3'
math 'matrix 2 2 1 2 3 4 | det'
math derivative 'x^3 + 2*x' x
math plot 'sin(x) + 0.25*cos(3*x)' -6 6
math --list-plugins conversion
math log --help
```

Use `--plain` in shell pipelines. It prints the underlying value without decoration or display rounding. Diagnostics go to stderr. Invalid input exits with status 2, environment failures with 1, and an interrupt with 130.

## Keep your work

Use `/session new Kitchen` to open a named tape. Reopen it with `/session open Kitchen`. Each session keeps its own commands, answer, variables and functions. Use `persist tax 0.075` for a value shared across sessions. Loaded tables live in memory, so save the data itself with `save_data`.

```text
export_session kitchen.json
export_session kitchen.md markdown
import_session kitchen.json
```

For local table or notebook imports, choose an original file up to 32 MiB. Copy a linked file locally and check any duplicate field names before retrying. Importing a notebook does not replay its commands. Text that could be read as a spreadsheet formula gains a leading apostrophe in a CSV. Use JSON to keep the raw labels.

Scripts are limited to 64 KiB each, 12 nested calls, 1,024 total steps and 2 MB of output. Split longer jobs and check existing output before retrying. Only run scripts and plugins you trust.

An imported tape opens as a separate session. `/export` exports the recent history across sessions, which can include unrelated work. Review exported files before sharing. The [interactive guide](docs/interactive-mode.md#local-storage) explains where local files live.

## Develop and test

```sh
uv sync --frozen --all-extras
uv run --frozen --all-extras python -m pytest -q
uv run --frozen --all-extras python -m scripts.command_reference
```

For a release, run `python3 scripts/check_local.py` from a trusted, clean commit on macOS or Linux. Use Python 3.11 or newer, Git and uv. If needed, run `uv python install 3.11 3.12 3.13 3.14 3.15` first. Each version runs in a temporary checkout with its own environment and empty home. The script checks the locked dependencies, syntax, lint, types, security, tests and coverage. Python 3.11 also verifies the source archive and an installed wheel. Python 3.13 exercises the full MCP catalog. The first run can download packages. Use `--python 3.13` to run just one version or `--report /path/to/new-file.json` to retain a receipt outside the checkout.

Hosted checks are opt-in. Dispatch the **ci** workflow manually or set the repository variable `MATH_ZEN_HOSTED_CHECKS` to `true` for pushes and pull requests when hosted minutes are available. The local command runs only when you start it. Review changes before running them on your machine, especially contributions from others.

Without uv, install `.[all,test,dev]` in a virtual environment. The comparison fixtures, including real Swift examples, run with pytest on the terminal side. See [the comparison procedure](docs/parity.md) for the optional Swift check on macOS.

[Architecture](docs/package-structure.md) · [How calculations run](docs/command-execution.md) · [Write a plugin](docs/plugin-system.md) · [Changelog](CHANGELOG.md)
