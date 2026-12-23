# The calculation tape

Start `math -i`. The session name and number of calculations appear at the top. Type in the editor at the bottom. Plain expressions show a live preview when the calculator can evaluate them without running a script, plugin or file command. Press Enter to calculate and record the result.

![Tide with a plotted signal and a preview in the editor](images/workspace.png)

## Learn Math Zen

On the tape, run `/learn` and press a number followed by Enter.
Choose **1** for Student, **2** for Grad Student, **3** for PhD or **4** for Math Whiz.
The first three resume at your first unchecked lesson. Math Whiz switches off hints and returns to the calculator.
Open the library with **L** or choose a topic directly, for example `/learn graph`.

| During a lesson | What happens |
| --- | --- |
| 1, 2, 3 | Compare variations. On a roomy terminal, watch the diagram move. |
| A, B, C | Answer the quick check. You can try again or move on. |
| D | Reveal the worked steps. |
| G | Read the matching section of the bundled guide. Press Enter to come back. |
| E, when shown | Put the example in the editor without running it. |
| N, P | Go forward or back. |
| L, M, Q | Browse the lesson library, pick another level or close practice. |

For a text reference use `math guide --offline`. To find a section, run `math guide --find fractions`.
At the shell, `math learn student --plain` prints the whole introductory path with answers.
Pipes and static output do not open a prompt or record progress.
Progress lives with the local tape settings. Notebook sync never copies your responses.

## Math Lab

Press **Esc then V** to open Speak to Calculate on a Mac. Review the expression and insert at your cursor. Use `/speak` for a new draft or `/speak x squared plus two` for a typed phrase. Voice entry cannot run a command. The reviewed input goes onto the tape when you press Return.

Enter `exact 1/3+1/6` for a fraction or `precision pi 100` for 100 significant digits. Use `/lab algebra` to find symbolic transformations, solvers and exact matrix tools.

Enter `/lab` to see the same ten topics as the Apple apps. Enter `/lab calculus`, `/lab matrices` or `/lab complex` to list examples. The 102 tools use the same inputs as **Example** on the phone. `/lab inequalities` and `/lab multivariable` also work as subject shortcuts. Enter `/lab derivative` to place an editable calculation on the tape. It only runs after Return. For a sign chart, enter `-1 < x^2 ≤ 9`. For a system, enter `2x+y=5; x-y=1`. Use explicit `solve 'x=3'` for a one-variable assignment-shaped equation.

Use `/lab point` to check coordinates without changing `ans` or recording a calculation. The syntax is `/lab point <plot type> '<formula>' <x> <y>`. Try `/lab point region 'x²+y²≤9; y>x' 0 3` for a point on the circle. Student and Grad Student show which conditions passed. You can also check a surface height, slope or difference between the two sides of an implicit equation using `surface`, `slope_field` or `implicit`.

Enter `/level` to list the four modes. Student includes methods and worked row operations. Grad Student shortens the explanation. PhD keeps numerical caveats. Math Whiz hides coaching, automatic suggestions and shortcut hints. `/help`, `/guide lab` and `/lab` remain available on demand. Settings are saved locally in the terminal preferences. Coaching stays out of synced history, plain output and MCP responses.

## Move around

| Keys | Action |
| --- | --- |
| Up / Down in the editor | Recall inputs in this session. Down past the newest input restores the draft. |
| Tab | Complete a command. In an empty editor, move to the next area. |
| Shift+Tab | Toggle argument hints. |
| Esc then G | Open the Field Guide for the current command, or the terminal chapter. Use `/guide` for the home page, `/guide --list` to browse chapters, or `/guide mean --url` for a link. |
| Ctrl+F | Search operations by name, category or description. |
| Up / Down in search | Select a match. |
| Enter in operation search | Insert the name. Inside a formula, put the cursor between the parentheses. |
| Tab in operation search | Place the worked example in the editor for review. |
| Ctrl+R | Search recent history across sessions by input or answer. Enter brings a calculation back to the editor. |
| Ctrl+G | Return to the editor. |
| Ctrl+C | Clear the current draft. |
| Esc then M | Toggle full-width mode. |
| Ctrl+D or Esc then Q | Quit. |

Click a tab to open it. Use `/variables` to browse the last answer, local variables, saved values and functions. Select one with the arrows and press Enter to insert it at the cursor. The sidebar becomes a separate panel when the window is narrower than 76 columns. Press Ctrl+G to switch back to the tape.

If a result is wrong, press Up, edit the expression and press Enter. A calculation that fails stays editable and leaves the last successful answer available.

## Organize calculations

| Command | Action |
| --- | --- |
| `/session new Travel` | Open a blank tape called Travel. |
| `/sessions` | Browse named sessions. Press Enter to open the selected one. |
| `/session open Travel` | Restore a tape, its last answer, local variables and functions. Use its short ID if names repeat. |
| `/session next` or `/session prev` | Cycle through sessions. |
| `/session rename Lisbon` | Rename the active session. |
| `/bookmark save 1 Fare` | Save the most recent shared history entry under a name. Entry numbers start at 1. |
| `/bookmark get Fare` | Insert the bookmarked command. |
| `/bookmark list` | List bookmarks. |
| `/history 2` | Insert the second most recent command. |
| `/clear` | Hide the current transcript. Reopening the session shows saved calculations again. |
| `/history clear` | Empty recent history. Session tapes and bookmarks remain. |
| `/session clear` | Remove this tape's calculations, local variables, functions and last answer. |
| `/session delete Lisbon` | Delete a saved session. |

`radius = 12` creates a session variable. `persist radius` shares the current value with other sessions. A new local value of the same name takes precedence. `unset radius` removes the visible binding, revealing any saved value underneath. `clear_vars` removes session variables. `clear_vars true` also deletes shared variables.

## Choose a layout

Run `math -i --theme tide` to preview the palette for one launch. `/themes` shows swatches. Choose with the arrows and press Enter to save. `/themes nord` saves a named theme directly.

Open `/settings` for an overview. Left and Right select a tab. Enter opens it. In a list, Up at the first item returns to the tabs. These shortcuts open individual sections directly.

| Command | Contents |
| --- | --- |
| `/settings themes` | Palette list |
| `/settings layout` | Panel width, gap, footer and hint controls |
| `/settings keys` | Keyboard shortcuts |
| `/settings behavior` | History limit, export location, focus order and grouping |
| `/settings reload` | Reread the full-screen configuration |

`/focus` hides or restores the sidebar for this launch. For a permanently simpler interface, start `math --classic-interactive`. Use `help` in the classic prompt to see its commands. Both prompts share the calculator and local tapes.

## Export the right scope

```text
export_session travel.json
export_session travel.md markdown
export_session travel.tex latex
import_session travel.json
```

Use JSON for a round trip. Session exports include the current tape, functions and visible variables, including persistent values. Importing a tape creates a separate session and restores the saved results without re-executing commands. A variables-only or functions-only import updates the current workspace.

```text
/export markdown ~/calculations.md
/export csv "recent calculations.csv"
/export json recent.json
```

`/export` covers recent history across sessions. The JSON and Markdown versions include bookmarks. Review the path and file contents before sharing. An existing destination can be replaced.

## Local storage

On macOS and Linux, settings and history live under `$XDG_CONFIG_HOME/math_cli`, normally `~/.config/math_cli`. Windows uses `%APPDATA%\math_cli`.

| File | Contents |
| --- | --- |
| `tui.json` | Full-screen settings and palettes |
| `config.json` | Classic prompt preferences |
| `history.json` | Shared recent calculations and bookmarks |
| `sessions/index.json` and `sessions/<id>.json` | Session list and individual tapes |
| `~/.mathcli/variables.json` | Shared variables, stored separately in the home directory |

Keep secrets out of saved input. Loaded datasets are process-local. Export them separately if you need the rows later. A save warning means the answer was calculated but some state could not be written. Check free space and the file path before quitting. If another terminal changed the same variable, reopen the session to see its saved value before editing again.

[Back to Math Zen](../README.md) · [Examples](user-interaction.md) · [Command reference](Core_Plugins.md)
