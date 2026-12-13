"""A recent-first history, shared across local terminal sessions."""

from __future__ import annotations

import csv
import uuid
from html import escape
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from utils.results import display_result
from utils.serialization import (
    atomic_text_file,
    atomic_write_json,
    file_revision,
    load_json,
    state_lock,
    validate_entries,
)


def _cell(value) -> str:
    return (
        escape(display_result(value), quote=False)
        .replace("\\", "\\\\")
        .replace("|", r"\|")
        .replace("`", "&#96;")
        .replace("\r\n", "\n")
        .replace("\n", "<br>")
    )


class HistoryManager:
    def __init__(self, max_entries=100, persistent=True, history_file: Path | None = None):
        self.history = []
        self.max_entries = max(1, max_entries)
        self.persistent = persistent
        self.bookmarks = {}
        self.history_file = None
        self.warning = ""
        self._revision = None
        if persistent:
            if history_file is None:
                from utils.config import get_config

                history_file = get_config().config_dir / "history.json"
            self.history_file = Path(history_file)
            try:
                self._load_history()
            except (OSError, TypeError, ValueError) as exc:
                self.warning = f"Cannot load history. Original file preserved. {exc}"

    def _load_history(self):
        revision = file_revision(self.history_file)
        if revision is None:
            self._revision = None
            self.history, self.bookmarks = [], {}
            return
        data = load_json(self.history_file)
        if not isinstance(data, dict) or not isinstance(data.get("bookmarks", {}), dict):
            raise ValueError("Expected a history file")
        entries = data.get("history")
        bookmarks = data.get("bookmarks", {})
        validate_entries(entries)
        validate_entries(list(bookmarks.values()))
        self.history = entries[: self.max_entries]
        self.bookmarks = bookmarks
        self._revision = revision

    @contextmanager
    def _edit(self):
        if not self.persistent:
            yield
            return
        if self.warning:
            # Keep calculating in memory without overwriting an unreadable file.
            yield
            raise ValueError(self.warning)
        with state_lock(self.history_file):
            if self._revision != file_revision(self.history_file):
                self._load_history()
            yield
            atomic_write_json(
                self.history_file,
                {"history": self.history, "bookmarks": self.bookmarks},
                indent=None,
            )
            self._revision = file_revision(self.history_file)

    def merge_notebooks(self, changes):
        """Reflect synced rows in Recents without re-adding cleared local rows."""
        with self._edit():
            added = []
            for old, new, packet in changes:
                base = (old or {}).get("sync", {}).get("packet", {}).get("cells", {})
                previous = {key[2:] for key in base if key.startswith("r:")}
                previous.update(r.get("id") for r in (old or {}).get("commands", []))
                previous.update(
                    key[2:]
                    for key, version in packet["cells"].items()
                    if key.startswith("r:") and "text" not in version
                )
                previous.discard(None)
                current = {r["id"]: r for r in (new or {}).get("commands", [])}
                self.history = [
                    current.get(item.get("id"), item)
                    for item in self.history
                    if item.get("id") not in previous or item.get("id") in current
                ]
                known = {r.get("id") for r in self.history}
                for name, row in list(self.bookmarks.items()):
                    if row.get("id") in previous:
                        del self.bookmarks[name]
                for uid, row in current.items():
                    if uid not in known and "r:" + uid not in base:
                        added.append(row)
                    if row.get("bookmarked"):
                        title = row.get("bookmark_name") or row["command"]
                        label, n = title, 2
                        while label in self.bookmarks:
                            label, n = f"{title} ({n})", n + 1
                        self.bookmarks[label] = row.copy()
            if added:
                self.history = sorted(
                    [*reversed(added), *self.history],
                    key=lambda r: r.get("timestamp", ""),
                    reverse=True,
                )[: self.max_entries]

    def add_entry(self, command, result, *, entry_id=None):
        entry = {
            "command": command,
            "result": result,
            "timestamp": datetime.now().isoformat(),
            "id": entry_id or uuid.uuid4().hex,
        }
        with self._edit():
            self.history.insert(0, entry)
            del self.history[self.max_entries :]

    def get_entry(self, index):
        return self.history[index] if 0 <= index < len(self.history) else None

    def get_all_entries(self):
        return self.history

    def clear(self):
        with self._edit():
            self.history = []

    def bookmark_result(self, index: int, name: str):
        # Resolve against the list the user saw, before another terminal's additions.
        entry = self.get_entry(index)
        if entry is None or not name.strip():
            raise ValueError("No such history entry or missing bookmark name")
        with self._edit():
            self.bookmarks[name] = entry.copy()

    def get_bookmark(self, name: str):
        return self.bookmarks.get(name)

    def list_bookmarks(self):
        return self.bookmarks.copy()

    def delete_bookmark(self, name: str) -> bool:
        if name not in self.bookmarks:
            return False
        with self._edit():
            return self.bookmarks.pop(name, None) is not None

    def export_to_json(self, filepath: Path) -> bool:
        try:
            atomic_write_json(
                filepath,
                {
                    "exported_at": datetime.now().isoformat(),
                    "total_entries": len(self.history),
                    "history": self.history,
                    "bookmarks": self.bookmarks,
                },
            )
            return True
        except OSError:
            return False

    def export_to_csv(self, filepath: Path) -> bool:
        try:
            with atomic_text_file(filepath) as handle:
                writer = csv.writer(handle)
                writer.writerow(["Timestamp", "Command", "Result"])
                for entry in reversed(self.history):
                    writer.writerow([entry.get("timestamp", ""), entry["command"], entry["result"]])
            return True
        except OSError:
            return False

    def export_to_markdown(self, filepath: Path) -> bool:
        lines = [
            "# Math Zen Calculation History",
            "",
            f"Exported {datetime.now():%Y-%m-%d %H:%M:%S} · {len(self.history)} calculations",
            "",
            "## Calculations",
            "",
            "| Timestamp | Command | Result |",
            "|---|---|---|",
        ]
        for entry in reversed(self.history):
            timestamp = entry.get("timestamp", "")
            try:
                timestamp = datetime.fromisoformat(timestamp).strftime("%Y-%m-%d %H:%M")
            except ValueError:
                pass
            lines.append(
                f"| {_cell(timestamp)} | `{_cell(entry['command'])}` | {_cell(entry['result'])} |"
            )
        if self.bookmarks:
            lines.extend(["", "## Bookmarks", "", "| Name | Command | Result |", "|---|---|---|"])
            for name, entry in self.bookmarks.items():
                lines.append(
                    f"| {_cell(name)} | `{_cell(entry['command'])}` | {_cell(entry['result'])} |"
                )
        try:
            with atomic_text_file(filepath) as handle:
                handle.write("\n".join(lines) + "\n")
            return True
        except OSError:
            return False

    def __len__(self):
        return len(self.history)
