"""Autocompletion engine for math_cli using prompt_toolkit."""

import re
from collections.abc import Iterable
from typing import ClassVar

from prompt_toolkit.completion import Completer, Completion
from prompt_toolkit.document import Document


class MathOperationCompleter(Completer):
    """Custom completer for math operations with parameter hints."""

    default_commands: ClassVar[dict[str, str]] = {
        "/help": "Show help and shortcuts",
        "/guide": "Open the illustrated Field Guide",
        "/operations": "Browse math operations",
        "/history": "Show or manage history",
        "/variables": "Inspect saved values",
        "/focus": "Toggle a full-width calculation tape",
        "/settings": "Open settings",
        "/themes": "Open theme settings",
        "/sessions": "Manage sessions",
        "/session": "Session actions",
        "/bookmark": "Bookmark actions",
        "/export": "Export history",
        "/sync": "Connect notebooks to iCloud Drive",
        "/share": "Share a calculation or tape",
        "/format": "Typeset an equation",
        "/clear": "Clear workspace",
        "/quit": "Exit interactive mode",
        "/exit": "Exit interactive mode",
    }
    slash_arguments: ClassVar[dict[str, dict[str, str]]] = {
        "/sync": {
            "on": "Use iCloud Drive or a private folder",
            "now": "Refresh notebooks",
            "status": "Show connection",
            "off": "Disconnect and keep both copies",
        },
        "/format": {k: "Format an equation" for k in ("pretty", "plain", "latex", "markdown")},
        "/share": {
            "napkin": "Back of the napkin",
            "receipt": "Itemized receipt",
            "printer": "Green-bar printer",
            "blueprint": "Drafting table",
            "ivory": "Typeset • ivory PDF (Math Zen Mac)",
            "midnight": "Typeset • midnight PDF (Math Zen Mac)",
            "clear": "Typeset • transparent PNG (Math Zen Mac)",
            "pretty": "Readable text",
            "plain": "Original text",
            "latex": "LaTeX",
            "markdown": "Markdown with math",
        },
        "/settings": {
            "themes": "Choose a palette",
            "layout": "Adjust panel width and hints",
            "keys": "Review shortcuts",
            "behavior": "Check workspace preferences",
            "about": "Workspace overview",
            "reload": "Reread tui.json",
        },
        "/bookmark": {
            "list": "Show bookmarks",
            "save": "Save a history entry as a bookmark",
            "get": "Insert a saved bookmark",
            "delete": "Delete a bookmark",
        },
        "/export": {
            "markdown": "Export history as Markdown",
            "json": "Export history as JSON",
            "csv": "Export history as CSV",
        },
        "/history": {
            "clear": "Clear history",
        },
        "/session": {
            "current": "Show current session",
            "new": "Create a session",
            "open": "Open a session",
            "next": "Open next session",
            "prev": "Open previous session",
            "rename": "Rename current session",
            "delete": "Delete a session",
            "clear": "Clear current session",
        },
    }

    def __init__(
        self, operations_metadata: dict, session_manager=None, *, classic=False, themes=None
    ):
        """Initialize the completer with operations metadata.

        Args:
            operations_metadata: Dictionary of operation name -> operation info
            session_manager: Optional SessionManager for session name completion
        """
        self.operations_metadata = operations_metadata
        self.operation_names = sorted(
            name for name in operations_metadata if not name.startswith("_")
        )
        self.session_manager = session_manager

        self.app_commands = self.default_commands.copy()
        self.classic = classic
        self.themes = themes or {}
        if classic:
            shared = (
                "help",
                "guide",
                "history",
                "session",
                "sessions",
                "bookmark",
                "export",
                "sync",
                "format",
                "share",
                "quit",
                "exit",
            )
            self.app_commands = {"/" + name: self.app_commands["/" + name] for name in shared}
            self.app_commands.update(
                {
                    "/config": "View or change preferences",
                    "/theme": "Set or preview classic colors",
                    "/perf": "Review performance",
                }
            )
        self.special_commands = sorted(self.app_commands.keys())

    def get_completions(self, document: Document, complete_event) -> Iterable[Completion]:
        """Generate completions for the current input.

        Args:
            document: The current document/input
            complete_event: The completion event

        Yields:
            Completion objects for matching operations
        """
        # Get the text before the cursor
        text_before_cursor = document.text_before_cursor

        words = text_before_cursor.split()
        ends_with_space = bool(text_before_cursor and text_before_cursor[-1].isspace())

        if not words:
            return

        current_word = "" if ends_with_space else words[-1].lower()

        # Slash commands are reserved for app/control actions.
        if words[0].startswith("/"):
            yield from self._slash_completions(words, current_word, ends_with_space)
            return

        if self.classic:
            if "/" + words[0] in self.app_commands and (ends_with_space or len(words) > 1):
                yield from self._slash_completions(
                    ["/" + words[0], *words[1:]], current_word, ends_with_space
                )
                return
            if len(words) == 1 and current_word:
                for cmd, help_text in self.app_commands.items():
                    if cmd[1:].startswith(current_word):
                        yield Completion(
                            cmd[1:], start_position=-len(current_word), display_meta=help_text
                        )

        from cli.command_parser import format_operation_usage
        from core.user_functions import get_function_registry
        from core.variables import get_variable_store

        segment = text_before_cursor.rsplit("|", 1)[-1].lstrip()
        if segment.startswith("chain "):
            segment = segment[6:].lstrip()
        if not segment or ends_with_space:
            return
        match = re.search(r"\$?[^\W\d]\w*$|\$$", segment)
        if not match:
            return
        word = match[0]
        prefix = segment[: match.start()].rstrip()
        if word.startswith("$"):
            for name in sorted(get_variable_store().list_all()):
                if name.startswith(word[1:]):
                    yield Completion("$" + name, start_position=-len(word), display_meta="variable")
            return
        if prefix and prefix[-1] not in "-+*/×÷^%=,(":
            return
        for name, fn in get_function_registry().list_all().items():
            if name.startswith(word):
                yield Completion(
                    name, start_position=-len(word), display_meta=" ".join(fn.parameters)
                )
        for name in self.operation_names:
            if name.startswith(word.lower()):
                info = self.operations_metadata[name]
                usage = format_operation_usage(name, info).removeprefix(name).strip()
                meta = "  ·  ".join(filter(None, [usage, info.get("help", "")]))
                yield Completion(name, start_position=-len(word), display_meta=meta)

    def _slash_completions(
        self, words: list[str], current_word: str, ends_with_space: bool
    ) -> Iterable[Completion]:
        command = words[0].lower()
        token_index = len(words) if ends_with_space else len(words) - 1
        start_position = -len(current_word)

        if token_index == 0:
            for cmd, help_text in self.app_commands.items():
                if cmd.startswith(current_word):
                    yield Completion(
                        cmd, start_position=start_position, display=cmd, display_meta=help_text
                    )
            return

        if token_index == 1:
            if command == "/guide":
                from cli.field_guide import CHAPTERS

                for name, title in CHAPTERS.items():
                    if name.startswith(current_word):
                        yield Completion(name, start_position=start_position, display_meta=title)
                if not current_word:
                    return
            if command in {"/help", "/operations", "/guide"}:
                for name in self.operation_names:
                    if name.startswith(current_word):
                        yield Completion(
                            name,
                            start_position=start_position,
                            display_meta=self.operations_metadata[name].get("help", ""),
                        )
                return
            if command == "/themes":
                for name, theme in self.themes.items():
                    if name.startswith(current_word):
                        yield Completion(
                            name,
                            start_position=start_position,
                            display_meta=theme.get("description", ""),
                        )
                return
            for argument, help_text in self.slash_arguments.get(command, {}).items():
                if argument.startswith(current_word):
                    yield Completion(
                        argument,
                        start_position=start_position,
                        display=argument,
                        display_meta=help_text,
                    )
            return

        if command == "/share" and "--equation" not in words and token_index in (2, 3):
            choices = {"--hide-results": "Create a worksheet without answers"}
            if words[1] in {"napkin", "receipt", "printer", "blueprint"}:
                choices["--original"] = "Preserve calculator syntax"
            if token_index == 2:
                choices.update(
                    {
                        "last": "Latest result",
                        "history": "Entire current notebook",
                        "bookmarks": "Bookmarked calculations",
                        "--equation": "Format without running",
                    }
                )
            for value, hint in choices.items():
                if value not in words[2:] and value.startswith(current_word):
                    yield Completion(value, start_position=start_position, display_meta=hint)
            return

        if command == "/session" and len(words) >= 2 and words[1].lower() in {"open", "delete"}:
            for session_name in self._session_names():
                if session_name.lower().startswith(current_word.lower()):
                    yield Completion(
                        session_name,
                        start_position=start_position,
                        display=session_name,
                        display_meta="session",
                    )
            return

        if command == "/bookmark" and len(words) >= 2 and words[1].lower() in {"get", "delete"}:
            for bookmark_name in self._bookmark_names():
                if bookmark_name.lower().startswith(current_word.lower()):
                    yield Completion(
                        bookmark_name,
                        start_position=start_position,
                        display=bookmark_name,
                        display_meta="bookmark",
                    )

    def _session_names(self) -> list[str]:
        if not self.session_manager:
            return []
        try:
            return list(self.session_manager.get_session_names())
        except (OSError, RuntimeError, TypeError, ValueError, LookupError, AttributeError):
            return []

    def _bookmark_names(self) -> list[str]:
        if not self.session_manager:
            return []
        try:
            from utils.history import HistoryManager

            history = HistoryManager(history_file=self.session_manager.config_dir / "history.json")
            return sorted(history.list_bookmarks().keys())
        except (OSError, RuntimeError, TypeError, ValueError, LookupError, AttributeError):
            return []

    def _get_special_command_help(self, command: str) -> str:
        """Get help text for special commands.

        Args:
            command: The special command name

        Returns:
            Help text for the command
        """
        help_texts = {
            **self.app_commands,
            "chain": "Execute chained calculations",
        }
        return help_texts.get(command, "")


def get_fuzzy_matches(word: str, candidates: list[str], max_distance: int = 2) -> list[tuple]:
    """Find fuzzy matches for a word using Levenshtein distance.

    Args:
        word: The word to match
        candidates: List of candidate words
        max_distance: Maximum edit distance to consider

    Returns:
        List of (candidate, distance) tuples, sorted by distance
    """

    def levenshtein_distance(s1: str, s2: str) -> int:
        """Calculate Levenshtein distance between two strings."""
        if len(s1) < len(s2):
            return levenshtein_distance(s2, s1)

        if len(s2) == 0:
            return len(s1)

        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                # Cost of insertions, deletions, or substitutions
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row

        return previous_row[-1]

    matches = []
    word_lower = word.lower()

    for candidate in candidates:
        distance = levenshtein_distance(word_lower, candidate.lower())
        if distance <= max_distance:
            matches.append((candidate, distance))

    # Sort by distance (closest first)
    matches.sort(key=lambda x: x[1])

    return matches


def suggest_corrections(
    unknown_op: str, operations_metadata: dict, max_suggestions: int = 3
) -> list[str]:
    """Suggest corrections for an unknown operation.

    Args:
        unknown_op: The unknown operation name
        operations_metadata: Dictionary of valid operations
        max_suggestions: Maximum number of suggestions to return

    Returns:
        List of suggested operation names
    """
    # Get fuzzy matches with a reasonable max distance
    max_distance = min(3, max(1, len(unknown_op) // 3))
    matches = get_fuzzy_matches(
        unknown_op, list(operations_metadata.keys()), max_distance=max_distance
    )

    # Also check for prefix matches (higher priority)
    prefix_matches = [
        op
        for op in operations_metadata
        if op.lower().startswith(unknown_op[:3].lower()) and len(unknown_op) >= 3
    ]

    # Check for substring matches (also useful)
    substring_matches = [
        op
        for op in operations_metadata
        if unknown_op.lower() in op.lower() and op not in prefix_matches
    ]

    # Combine and deduplicate, prioritizing close matches
    suggestions = []

    # Add very close fuzzy matches first (distance <= 2)
    for match, distance in matches:
        if distance <= 2 and match not in suggestions and len(suggestions) < max_suggestions:
            suggestions.append(match)

    # Add prefix matches
    for match in prefix_matches[:max_suggestions]:
        if match not in suggestions and len(suggestions) < max_suggestions:
            suggestions.append(match)

    # Add remaining fuzzy matches
    for match, distance in matches:
        if match not in suggestions and len(suggestions) < max_suggestions:
            suggestions.append(match)

    # Add substring matches as last resort
    for match in substring_matches[:max_suggestions]:
        if match not in suggestions and len(suggestions) < max_suggestions:
            suggestions.append(match)

    return suggestions[:max_suggestions]


def get_parameter_hint(operation: str, operations_metadata: dict) -> str:
    """Get a parameter hint string for an operation.

    Args:
        operation: The operation name
        operations_metadata: Dictionary of operation metadata

    Returns:
        A formatted parameter hint string
    """
    if operation not in operations_metadata:
        return ""

    op_info = operations_metadata[operation]
    args = op_info["args"]

    if not args:
        return f"{operation} - {op_info['help']}"

    args_str = " ".join(f"<{arg}>" for arg in args)

    if op_info.get("variadic", False):
        args_str += " ..."

    return f"{operation} {args_str} - {op_info['help']}"
