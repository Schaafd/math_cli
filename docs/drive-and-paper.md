# Notebooks, Drive and paper

## Set up once

Math Zen uses the same notebook files and accounts as Math CLI. Existing connections keep their folder. Check the location with `math sync status` and select that same folder on your phone. A fresh setup uses **Math Zen**. If both folder names already exist, choose the correct private folder explicitly with `math sync on "<folder>"`. Do not merge the two folders by hand.

1. Back up any irreplaceable work. Run `math sync login` in Terminal. It checks the Mac’s Apple Account and opens System Settings if necessary. After signing in to iCloud Drive, run `math sync on`. This creates **iCloud Drive → Math Zen** and sends your existing notebooks there. Wait for Finder to finish uploading.
2. On iPhone or iPad, tap the notebook name, then **iCloud Drive → Sign in with Apple → Choose iCloud Drive folder**. Select that same folder in Files. The folder picker gives the app permission to work in that folder.
3. Enter `math --notebook Garden 'width = 12'`, then `math --notebook Garden 'width * 2'`. On iPhone, choose **Sync now**, open Garden and enter `ans + 1`. Back in Terminal, run `math sync now` and `math --notebook Garden 'ans + 1'`. Expect 26 after the files arrive.

The terminal saves and checks for changes when you open the interactive calculator or calculate in a notebook. An idle terminal can refresh with `/sync now`. Use `/sessions` to see all notebooks and `/session open Garden` to switch. The phone checks on return, after edits and about every 30 seconds while open. A successful local sync means the files are in the chosen folder. iCloud may still be transferring them. In Finder, use **Keep Downloaded** if the provider frequently evicts the folder.

`math sync status` shows the folder and last check. `math sync off` disconnects the terminal and leaves data in both locations. Disconnect on each device before removing Drive files. On other systems use `math sync on "/path/to/private folder"` with an existing, locally mirrored directory. The CLI does not handle Apple passwords or sign in to any service.

## Signing in

Regular calculations, local notebooks and MCP work without Apple sign-in. On macOS the command checks the system iCloud session for every exchange with iCloud Drive. A local digest of the account token prevents silently uploading to a different Apple Account. No account identifier is included in notebook files. If an older installation asks to confirm the account, check the folder with `math sync status` and run `math sync on` again (include the same path for a custom folder).

If you change Apple Accounts, check your local notebooks and the private destination before deliberately disconnecting and reconnecting. Connecting sends **all** notebooks. The iPhone app uses Sign in with Apple for sync and the Files picker to choose the shared folder. Sign in with Apple alone doesn’t grant file access or move a purchase. Free and Pro use the same sync rules. The iPhone’s App Store account restores purchases. Plain local folders on other systems are an offline file transport with no Apple login.

## Scope and conflicts

- Only connect a trusted private folder. The JSON files are readable by anyone with folder access. History can contain filenames, values and command arguments. Device-wide preferences, open datasets, drafts, shared variable stores and purchase state are separate. An explicit calculation containing a shared value can still reveal it.
- Each notebook has a durable ID, independent of its name. Two existing notebooks named Garden stay separate. Renaming does not duplicate the tape. A manual JSON import always creates a separate copy when it contains history.
- Calculations have unique IDs. Identical calculations from different devices both survive. Display order uses logical counters with a device ID tie-break, so the clocks on two devices need not agree. Per-variable, per-function, title and bookmark changes merge separately. Conflicting edits to the same value resolve by the highest counter and then writer ID. Inspect history before relying on a value changed concurrently.
- Clearing a notebook or deleting a row removes observed items on connected devices. An offline addition survives. A deleted notebook with unseen edits can return as **Recovered notebook**. Clearing the terminal's recent-history index alone does not erase notebooks. Missing files never mean delete.
- Work saves locally while offline. A malformed replica pauses sync and leaves original files in place. Reconnect the same folder to resume. Unsupported values remain subject to the iPhone engine's numeric and table limits. Keep an independent backup. Sync does not keep a versioned backup.
- Files named `mathcli-<book>-<writer>.json` contain versioned title, variable, function, row and bookmark fields. Only that writer replaces its file. Missing field text records an observed deletion. Avoid editing these files manually. Use `export_session` for a portable, independently editable copy.

## Choose exactly what leaves the notebook

`math share` and `/share` take a style, optional selection and optional filename. The default is the latest result from the current notebook. Use `--notebook NAME` to select a different one from the shell.

| Selection | Contents |
| --- | --- |
| last | Latest calculation |
| 3 | Third most recent calculation |
| 1-5 | Latest five in calculation order |
| bookmarks | Bookmarked rows in this notebook |
| history | Every calculation in this notebook |
| --equation 'x^2 + y^2' | Just the expression, without evaluation |

**napkin**, **receipt**, **printer** and **blueprint** write SVG by default. Name a `.png` for an image or `.pdf` for a multi-page document. These two formats use `rsvg-convert` locally (`brew install librsvg` on macOS). For example, `math share receipt history bill.pdf`. Add `--original` to a paper style for literal input or `--hide-results` to any style for a worksheet. An answer typed directly into the equation still appears. **pretty**, **plain**, **latex** and **markdown** print text or save to .txt, .txt, .tex and .md respectively. An existing output file is never silently replaced. For a very large notebook use a range or a text format. Art and text omit notebook names, timestamps, unrelated history, settings and variable stores. Review the selected commands and results themselves for private information.

`math format` typesets a string without executing it. Use `/format latex` for the latest calculation in the app. Typesetting is a display aid, not symbolic simplification. Use plain text for original calculator syntax.
