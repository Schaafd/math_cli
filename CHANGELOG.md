# Changelog

All notable changes to Math Zen will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.9.0] - 2026-12-23

### Added

- Learn Math Zen with `math learn` or `/learn`. Choose a pace, explore 42 examples and try 14 quick checks without changing your notebook.
- Read the Field Guide offline with `math guide --offline`, search with `math guide --find` or press G inside a lesson.
- Move between examples with diagrams for graphs, slopes, angles, percentages and fractions. Use plain text or screen reader mode for a text-only lesson.

## [0.8.0] - 2026-12-22

### Added

- Shared exact algebra, symbolic calculus, matrix operations and 1–250 significant digits. Try `math --exact '1/3 + 1/6'`.
- Dictate to an editable draft on a Mac with the latest companion. Use `math speak` with a typed phrase on other platforms.
- Math Lab now includes 102 editable examples. All 384 installed commands are available through the optional full MCP profile.

### Fixed

- Rounding near ties, cancelled denominators, undefined sequence terms and two-sided series at a corner.
- More consistent validation of local tables, notebooks and iCloud copies. Spreadsheet-oriented CSV labels and terminal control characters display as text.
- Nested scripts share execution and output limits.
- The source installer checks the newly installed calculator with ordinary and exact arithmetic. Multiple spelling suggestions no longer trigger a false update failure. If another tool owns a command, the installer leaves it in place.

## [0.7.0] - 2026-12-22

### Added

- Math Lab brings 45 new commands to the scientific installation. Solve real and complex equations, compare intervals, reduce systems, work with vectors, fit curves, evaluate calculus, explore sequences and plot implicit curves, surfaces, regions and direction fields.
- Open `math lab` in a shell or `/lab` on the tape. Choose a persistent guidance level with `/level`. Command output, notebook values and local MCP results remain independent of coaching.
- Use `math lab point` or `/lab point` to inspect a coordinate on any of the four new plots without changing the previous answer.

### Changed

- Plain comparisons now recognize worksheet notation. A single name followed by an equals sign still assigns a value.
- Two-sided finite limits check both directions. Use `directional_limit` for one side.
- Quadratics retain the exact discriminant until the square root. Sign charts count real roots and poles with multiplicity and expand the displayed precision when nearby endpoints would share a label.

## [0.6.0] - 2026-12-21

### Added

- Open the Math Zen Field Guide from the shell or either interactive calculator. Press Esc then G on the tape to jump to the command at the cursor. Use `--url` for a link without opening a browser.

## [0.5.0] - 2026-12-13

### Added
- Use `math share ivory`, `midnight` or `clear` with the Math Zen Mac companion for the same typeset equations as the phone. Export a transparent PNG, vector PDF or complete LaTeX file. Notebook selection and `--hide-results` apply before rendering.
- The Mac terminal export menu includes the three new styles. Text and SVG exports continue to work without the companion.

## [0.4.1] - 2026-12-13

### Changed
- Math CLI is now Math Zen. Use `math`, `math-zen` or `math-zen-mcp`. Existing commands, scripts and notebook formats keep working.
- Newly generated MCP profiles use `math-zen`. Existing profiles and the `math-cli` package remain compatible.
- New iCloud connections use the Math Zen folder. Existing Math CLI folders stay connected and the terminal asks you to choose if both names exist on a new device.

## [0.4.0] - 2026-12-13

### Added
- Run a local MCP server with a private scratchpad or connect a trusted client to the whole operation catalog. Named notebooks keep the tape and last answer across calls.
- Use iCloud Drive for notebook and history sync with iPhone. Check the Mac’s Apple Account with `math sync login`. If the account changes, sync pauses.
- Format equations and share chosen calculations on a napkin, receipt, printer paper or blueprint.
- A responsive calculation tape with live previews, syntax highlighting, a Tide palette, a full-width mode and a keyboard-accessible variable picker.
- Search by operation, prior input or result. Try the editable example for any of the 307 operations with Tab in operation search.
- Shell options `--plain`, `--version`, `--theme` and a filter for `--list-plugins`.
- A runnable command reference, portable calculation cases and a reproducible comparison with 199 sampled Swift operations.

### Changed
- Use one calculation engine in both interactive modes, scripts and the shell. Keep typed values through pipelines, including arrays and matrices.
- Plot directly in the tape, with chart dimensions based on the active panel and numeric coefficients from the workspace.
- Restore local variables, functions and the last answer with each saved session. Shared values remain available through `persist`.
- Keep basic charts dependency-free and test Python 3.11 through 3.15.

### Fixed
- Keep small differences visible when calculating correlations, covariance, regression and statistical tests with large offsets or very small units.
- Correct expression precedence, nested factorials, adjacent multiplication, whole-number validation, matrix calculations, statistics and unit conversions.
- Prevent interrupted saves and concurrent terminal writes from silently replacing work. Report persistence errors separately from calculation errors.
- Keep quoted labels intact, reject malformed arguments and scripts, and preserve meaningful precision when displaying answers.
- Include comparison fixtures in the source distribution. See [iPhone compatibility](docs/parity.md) for known differences.

## [0.3.0] - 2026-07-26

### Changed
- Require Python 3.11 or newer and bound dependency major versions.
- Make built-in duplicate operation ownership explicit and deterministic.
- Add the stable `math_cli_app` package entry point while retaining legacy modules.
- Split scientific, data, and plotting dependencies into optional extras and
  lazy-load them, reducing basic command startup time.
- Standardize CLI validation/domain errors as concise stderr messages with exit code 2.
- Broaden test coverage to the entry point, plugins, persistence, and interactive modules.

### Fixed
- Preserve complex, NumPy, and pandas results in persistent history and sessions.
- Write configuration, history, session, and variable data atomically.
- Prevent one-shot expression mode from creating configuration or session files.
- Keep the existing state file intact when a persistence write fails.

### Phase 3: Session Management & Personalization - 2025-10-16

#### Added
- **Configuration System** (`utils/config.py`)
  - Persistent user preferences stored in JSON format
  - Cross-platform config directory support (XDG_CONFIG_HOME on Unix, APPDATA on Windows)
  - Interactive `config` command for viewing and modifying settings
  - Default configuration with sensible defaults
  - Configuration file location: `~/.config/math_cli/config.json` (Unix) or `%APPDATA%/math_cli` (Windows)

- **Theme System** (`utils/themes.py`)
  - 8 built-in color themes: default, dark, light, high-contrast, ocean, forest, sunset, monochrome
  - Theme manager for easy theme switching
  - Interactive `theme` command for listing, setting, and previewing themes
  - Themes persisted in configuration file
  - Theme-aware color updates throughout the application

- **Persistent History Storage** (Enhanced `utils/history.py`)
  - Automatic save/load of calculation history across sessions
  - Timestamped entries with ISO format dates
  - Configurable history limit (default: 1000 entries)
  - History file location: `~/.config/math_cli/history.json`

- **Export Functionality**
  - Export to JSON: Full history with metadata and timestamps
  - Export to CSV: Spreadsheet-compatible format
  - Export to Markdown: Beautiful tables for documentation
  - Interactive `export` command: `export <format> <filepath>`

- **Bookmark System**
  - Save important results with custom names
  - Interactive bookmark management commands
  - Bookmarks persisted with history
  - Commands: `bookmark`, `bookmark save <index> <name>`, `bookmark get <name>`, `bookmark delete <name>`

- **Interactive Session Commands**
  - `config` - Show all configuration settings
  - `config set <key> <value>` - Update configuration
  - `config get <key>` - Get specific setting
  - `config reset` - Reset to defaults
  - `theme` - List available themes
  - `theme set <name>` - Change active theme
  - `theme preview <name>` - Preview theme colors
  - `export <format> <filepath>` - Export history
  - `bookmark` - List all bookmarks
  - `bookmark save <index> <name>` - Bookmark a result
  - `bookmark get <name>` - Retrieve bookmark value
  - `bookmark delete <name>` - Remove bookmark

#### Changed
- Visual system now uses dynamic theme-based colors
- History manager now persistent by default
- Configuration integrated throughout the application
- Help system updated with Phase 3 commands documentation

#### Technical Details
- **New Modules**:
  - `utils/config.py` - Configuration management (227 lines)
  - `utils/themes.py` - Theme system with 8 themes (377 lines)
  - Enhanced `utils/history.py` - Persistent storage and export (289 lines)

- **Modified Files**:
  - `cli/interactive_mode.py` - Added Phase 3 command handlers
  - `utils/visual.py` - Theme integration and dynamic colors
  - `.coveragerc` - Excluded Phase 3 UI modules

- **Configuration Options**:
  - `theme` - Active color theme
  - `colors_enabled` - Enable/disable colored output
  - `animations_enabled` - Enable/disable animations
  - `show_tips` - Show helpful tips
  - `show_toolbar` - Show bottom toolbar
  - `history_limit` - Maximum history entries
  - `auto_save_history` - Auto-save history
  - `date_format` - Timestamp format
  - `number_format` - Number display format
  - `decimal_places` - Decimal precision

#### Features
- Full personalization of Math Zen experience
- Persistent state across sessions
- Professional data export capabilities
- Powerful bookmark system for important results
- 8 beautiful themes for every preference
- Cross-platform configuration management

#### Testing
- All 20 tests passing (85.34% coverage)
- Manual testing of all Phase 3 features verified
- Theme switching confirmed working
- Export functionality tested
- Configuration persistence validated

---

### Phase 2: Interactive Features & Help System - 2025-10-16

#### Added
- **Smart Autocompletion System** (`cli/autocompletion.py`)
  - Custom prompt_toolkit completer for all 142+ operations
  - Parameter hints displayed in completion menu
  - Special command completion (help, history, chain, exit, quit)
  - Context-aware suggestions

- **Fuzzy Matching Engine**
  - Levenshtein distance algorithm for typo detection
  - Multi-strategy suggestion system (exact, prefix, fuzzy, substring)
  - Intelligent priority ranking of suggestions
  - Examples: "squrt" → "sqrt", "multiplicaton" → "multiply"

- **Advanced Help System** (`cli/help_system.py`)
  - Detailed help for individual operations: `help <operation>`
  - Search functionality: `help search:<query>`
  - Category browsing: `help category:<name>`
  - Related operation suggestions
  - Beautiful formatted panels and tables

- **Keyboard Shortcuts** (`cli/keybindings.py`)
  - Ctrl+L - Clear screen
  - Ctrl+D - Exit gracefully
  - Ctrl+C - Clear current input
  - Tab - Trigger autocompletion
  - ↑/↓ - Navigate history (via prompt_toolkit)

- **Bottom Toolbar**
  - Shows previous calculation result
  - Displays available keyboard shortcuts
  - Updates dynamically with context
  - Clean, unobtrusive design

- **Enhanced Help Commands**
  - `help <operation>` - Show detailed help for specific operation
  - `help search:<query>` - Search all operations
  - `help category:<name>` - Browse operations by category
  - All with rich formatted output

#### Changed
- Interactive mode now uses prompt_toolkit for input when available
- Error messages now use advanced fuzzy matching for better suggestions
- Help command enhanced with multiple modes (standard, detailed, search, category)
- Input prompts now include bottom toolbar with shortcuts and previous result

#### Technical Details
- **Dependencies Added**:
  - prompt_toolkit >= 3.0.0 (interactive features, autocompletion)
  - wcwidth (dependency of prompt_toolkit)

- **New Modules**:
  - `cli/autocompletion.py` - Autocompletion and fuzzy matching (270 lines)
  - `cli/help_system.py` - Advanced help system (260 lines)
  - `cli/keybindings.py` - Keyboard shortcuts and validation (140 lines)

- **Modified Files**:
  - `cli/interactive_mode.py` - Integrated prompt_toolkit
  - `requirements.txt` - Added prompt_toolkit
  - `README.md` - Documented Phase 2 features
  - `.coveragerc` - Excluded new UI modules

#### Features
- Graceful degradation: All Phase 2 features optional, falls back to Phase 1 if prompt_toolkit not available
- Backward compatible: No breaking changes to existing functionality
- Performance: <10ms additional startup time, no impact on calculations

#### Testing
- All 20 tests passing (90.13% coverage)
- Autocompletion tested and verified
- Help system tested (detailed, search, category modes)
- Fuzzy matching tested with various typos
- Keyboard shortcuts verified
- Backward compatibility confirmed

---

### Phase 1: Foundation & Visual Enhancement - 2025-10-16

#### Added
- **Visual Enhancement System** (`utils/visual.py`)
  - Rich library integration for terminal formatting
  - Animated welcome banner with ASCII art
  - Color-coded output for inputs, results, and errors
  - Success indicators with checkmarks
  - Loading spinners for long operations (framework ready)
  - Smart error messages with contextual suggestions

- **Enhanced Interactive Mode**
  - Beautiful color-highlighted prompts showing previous results
  - Rich-formatted help system with panels and tables
  - Visual history display in table format
  - Animated chain calculation steps with arrows
  - Contextual tips and helpful messages
  - Friendly goodbye messages

- **Accessibility Features**
  - `--no-color` flag to disable colored output
  - `--no-animations` flag to disable animations
  - Graceful degradation to plain text mode
  - Visual preferences system for user customization

- **Error Handling Improvements**
  - Rich-formatted error panels with borders
  - Suggestion system for unknown operations
  - Clear, friendly error messages
  - Contextual help for common mistakes

- **Number Formatting**
  - Comma separators for large numbers
  - Scientific notation for very large/small numbers
  - Intelligent rounding and precision display

- **Documentation**
  - requirements.txt for dependency management
  - Updated README with visual enhancement examples
  - Accessibility documentation
  - Installation guide with virtual environment setup

#### Changed
- Interactive mode now features colorful, animated interface by default
- History display upgraded from plain text to rich formatted tables
- Error messages now use rich panels instead of plain text
- Help command now displays beautifully formatted tables and panels
- Prompts now show previous results with visual formatting

#### Technical Details
- **Dependencies Added**:
  - rich >= 14.0.0 (terminal rendering library)
  - markdown-it-py (for markdown help content)
  - pygments (for syntax highlighting)

- **New Modules**:
  - `utils/visual.py` - Visual formatting utilities
  - Comprehensive color scheme system
  - Visual preferences management

- **Modified Files**:
  - `cli/interactive_mode.py` - Integrated visual enhancements
  - `math_cli.py` - Added accessibility flags
  - `README.md` - Updated with Phase 1 features

#### Testing
- All visual features tested and verified
- Accessibility mode (--no-color --no-animations) tested
- Interactive mode with colors and animations tested
- History display tested with formatted tables
- Error handling tested with rich panels

---

## [0.2.0] - 2025-09-28

### Added
- Comprehensive plugin system with 110+ mathematical operations
- 8 specialized plugin modules (statistics, geometry, complex numbers, etc.)
- Extended functionality across multiple mathematical domains

---

## [0.1.0] - Initial Release

### Added
- Basic mathematical operations (add, subtract, multiply, divide)
- Interactive mode with history and chain calculations
- Plugin architecture for extensibility
- Command-line interface
