"""Opt-in folder sync for the terminal, including iCloud Drive on macOS."""

from __future__ import annotations

import hashlib
import subprocess  # nosec B404
import sys
import uuid
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from utils import notebook_sync as wire
from utils.serialization import (
    atomic_text_file,
    atomic_write_json,
    checked_json,
    load_json,
    read_local,
    state_lock,
)


def _settings(manager):
    return manager.config_dir / "drive.json"


def _read_settings(manager):
    path = _settings(manager)
    if not path.exists():
        return {}
    settings = load_json(path)
    if (
        not isinstance(settings, dict)
        or not wire.identifier(settings.get("writer"))
        or not isinstance(settings.get("folder", ""), str)
    ):
        raise ValueError("Check drive.json before continuing")
    return settings


def _icloud_root() -> Path:
    return Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"


def _icloud_identity() -> str | None:
    """Ask Foundation for this Mac's iCloud session. Never ask for a password."""
    if sys.platform != "darwin":
        return None
    # Run a constant Foundation expression. No path, command text or user
    # argument is interpolated. Only a one-way digest goes into local settings.
    script = """
        ObjC.import("Foundation");
        const token = $.NSFileManager.defaultManager.ubiquityIdentityToken;
        token.isNil() ? "" : $.NSKeyedArchiver.archivedDataWithRootObject(token)
            .base64EncodedStringWithOptions(0).js;
    """
    try:
        result = subprocess.run(  # nosec B603
            ["/usr/bin/osascript", "-l", "JavaScript", "-e", script],
            capture_output=True,
            timeout=5,
            check=True,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError("Cannot verify this Mac’s iCloud login. Check System Settings.") from error
    token = result.stdout.strip()
    return hashlib.sha256(b"MathCLI.iCloud.v1\0" + token).hexdigest() if token else None


def _login() -> str:
    if sys.platform != "darwin":
        return "On a Mac, sign in to iCloud Drive in System Settings. Local folders work offline."
    if _icloud_identity() and _icloud_root().is_dir():
        return "Apple Account signed in · iCloud Drive is available · sync on to connect"
    try:
        # Open Apple Account settings only at the user's request.
        subprocess.run(  # nosec B603
            [
                "/usr/bin/open",
                "x-apple.systempreferences:com.apple.systempreferences.AppleIDSettings",
            ],
            check=True,
            capture_output=True,
            timeout=5,
        )
    except (OSError, subprocess.SubprocessError):
        return "Open System Settings → Apple Account and enable iCloud Drive, then use sync on."
    return "Sign in and enable iCloud Drive in System Settings, then use sync on."


def _check_account(folder: Path, settings: dict, *, connect: bool = False) -> None:
    saved = settings.get("icloud")
    if not saved and not (
        sys.platform == "darwin" and folder.is_relative_to(_icloud_root().resolve())
    ):
        # Explicit local transport (including removable drives) is offline.
        return
    if not saved and not connect:
        raise ValueError("Confirm your Apple Account with sync on for this folder")
    current = _icloud_identity()
    if not current:
        raise ValueError("Sign in to iCloud Drive first. Use sync login on your Mac.")
    if saved and saved != current:
        raise ValueError("Apple account changed. Check your notebooks before sync off and sync on.")
    if connect:
        settings["icloud"] = current


def _folder(path: str | None, saved: str | None = None) -> Path:
    if path:
        folder = Path(path).expanduser().absolute()
        if not folder.is_dir():
            raise ValueError("Choose an existing private folder for Math Zen")
    else:
        root = _icloud_root()
        if sys.platform != "darwin" or not root.is_dir():
            raise ValueError(
                "Enable iCloud Drive with sync login on your Mac or use sync on <folder>"
            )
        # A previous installation may already be sharing the original
        # directory. Reuse it in place so the phone's bookmark keeps working.
        current, legacy = root / "Math Zen", root / "Math CLI"
        folder = current
        if saved in {str(current), str(legacy)}:
            folder = Path(saved)
        elif legacy.exists():
            if current.exists():
                raise ValueError(
                    "Both Math Zen and Math CLI folders exist. Use sync on <folder> "
                    "to choose the one you use on your phone."
                )
            folder = legacy
    if folder.is_symlink() or folder == Path.home() or folder.parent == folder:
        raise ValueError("Choose a dedicated private folder")
    if sys.platform == "darwin" and folder.resolve() == _icloud_root().resolve():
        raise ValueError("Choose a dedicated private folder inside iCloud Drive")
    return folder.resolve()


def action(manager, history, args: list[str]) -> str:
    op = args[0] if args else "status"
    if args == ["login"]:
        return _login()
    if op not in {"on", "off", "status", "now"} or len(args) > (2 if op == "on" else 1):
        raise ValueError("Usage: sync login | on [folder] | now | status | off")
    with state_lock(_settings(manager)):
        settings = _read_settings(manager)
        if op == "off":
            if settings:
                settings.pop("folder", None)
                settings.pop("icloud", None)
                settings.pop("checked", None)
                atomic_write_json(_settings(manager), settings)
            return "Sync off · local notebooks and Drive files kept"
        if op == "on":
            folder = _folder(args[1] if len(args) == 2 else None, settings.get("folder"))
            if settings.get("folder") and settings["folder"] != str(folder):
                raise ValueError("Turn sync off before connecting a different folder")
            config = manager.config_dir.resolve()
            if folder == config or config in folder.parents or folder in config.parents:
                raise ValueError("Choose a folder separate from the local calculator settings")
            _check_account(folder, settings, connect=True)
            if len(args) == 1:
                folder.mkdir(mode=0o700, exist_ok=True)
            settings.setdefault("writer", uuid.uuid4().hex)
            settings["folder"] = str(folder)
            atomic_write_json(_settings(manager), settings)
        if not settings.get("folder"):
            if op == "now":
                raise ValueError("Sync is off. Use sync on [folder] first.")
            return "Sync off · sync on connects all notebooks to iCloud Drive"
        if op != "on":
            try:
                folder = Path(settings["folder"])
                if folder.resolve() != folder:
                    raise ValueError("Drive folder moved or replaced. Check its location.")
                _check_account(folder, settings)
            except ValueError as error:
                if op == "status":
                    return f"Sync paused · {error}"
                raise
        if op == "status":
            return (
                f"Sync on · {settings['folder']} · last check {settings.get('checked', 'pending')}"
            )
        result = _synchronize(manager, history, settings)
        settings["checked"] = datetime.now().astimezone().isoformat(timespec="seconds")
        atomic_write_json(_settings(manager), settings)
        return result + " · " + settings["folder"]


def automatic(manager, history) -> str:
    """An unavailable provider must never block calculation or local saves."""
    try:
        if _settings(manager).exists() and _read_settings(manager).get("folder"):
            action(manager, history, ["now"])
    except (OSError, ValueError, TypeError, RuntimeError, LookupError, ArithmeticError) as exc:
        return f"Sync paused · {exc}"
    return ""


def remember_deletion(manager, data):
    """Queue observed removals even when offline. Absence alone is not deletion."""
    if not data.get("sync"):
        return
    packet = data["sync"]["packet"]
    writer = _read_settings(manager).get("writer")
    if not writer:
        return
    cells = wire.edit(packet["cells"], {}, {}, writer)
    deleted = wire.revision(packet["book"], writer, cells)
    atomic_write_json(manager.sessions_dir / "removed" / (deleted["book"] + ".json"), deleted)


def _read_files(folder: Path):
    if not folder.is_dir() or folder.is_symlink():
        raise ValueError("Drive folder unavailable. Reconnect it and run sync now.")
    replicas = defaultdict(dict)
    size = 0
    for path in folder.iterdir():
        if path.name.startswith(".mathcli-") and path.name.endswith(".json.icloud"):
            raise ValueError("Download the sync folder in Finder, then retry")
        match = wire.FILE.fullmatch(path.name)
        if not match:
            continue
        if path.is_symlink() or not path.is_file():
            raise ValueError("Unexpected Drive file. Only regular notebook files are supported.")
        book_id, writer = match.groups()
        file_size = path.stat().st_size
        size += file_size
        if size > 256 * 1024 * 1024 or (book_id not in replicas and len(replicas) >= 500):
            raise ValueError("Choose a smaller sync folder")
        if file_size > wire.LIMIT:
            raise ValueError("Drive notebook exceeds 32 MB")
        try:
            raw = read_local(path, wire.LIMIT)
            if len(raw) != file_size:
                raise ValueError("Sync file changed during import")
            packet = checked_json(raw)
            wire.validate(packet, book_id, writer)
        except (ValueError, RecursionError) as exc:
            raise ValueError(f"Could not read {path.name}. Original notebooks kept.") from exc
        replicas[book_id][writer] = packet["cells"]
    return replicas


def _match_history(data, history):
    """Link old terminal entries once. New entries already share a row ID."""
    if history is None:
        return
    if not data.get("sync"):
        # Older versions wrote Recents immediately before the tape, with a
        # separate timestamp. Match each orphan at most once, never by text alone.
        from bisect import bisect_right

        orphans = defaultdict(list)
        for recent in history.history:
            if not recent.get("id") and recent.get("timestamp"):
                orphans[recent["command"]].append(recent["timestamp"])
        for times in orphans.values():
            times.sort()
        linked = {}
        for row in data["commands"]:
            times = orphans.get(row["command"])
            if not times or row.get("id") or not row.get("timestamp"):
                continue
            pos = bisect_right(times, row["timestamp"]) - 1
            if pos < 0:
                continue
            try:
                gap = datetime.fromisoformat(row["timestamp"]) - datetime.fromisoformat(times[pos])
            except (ValueError, TypeError):
                continue
            if 0 <= gap.total_seconds() < 1:
                row["id"] = uuid.uuid4().hex
                linked[row["command"], times.pop(pos)] = row["id"]
        for entry in [*history.history, *history.bookmarks.values()]:
            uid = linked.get((entry["command"], entry.get("timestamp")))
            if uid and not entry.get("id"):
                entry["id"] = uid
    by_id = {r.get("id"): r for r in data["commands"] if r.get("id")}
    seen = data.get("sync", {}).get("seen", {})
    pins = {row.get("id"): label for label, row in history.bookmarks.items() if row.get("id")}
    for uid, row in by_id.items():
        if uid in pins:
            row.update(bookmarked=True, bookmark_name=pins[uid])
        elif history.persistent and "b:" + uid in seen:
            row.pop("bookmarked", None)
            row.pop("bookmark_name", None)


def _unique(title, used):
    name = title
    suffix = 2
    while name.casefold() in used:
        name = f"{title[:500]} ({suffix})"
        suffix += 1
    used.add(name.casefold())
    return name


def _synchronize(manager, history, settings):
    folder, writer = Path(settings["folder"]), settings["writer"]
    remote = _read_files(folder)
    now = datetime.now().astimezone().replace(tzinfo=None).isoformat()
    with manager._transaction():
        had_selection = manager.current_session_id is not None
        originals = {}
        for sid in manager.index["sessions"]:
            data = manager._read(sid)
            saved = data.get("sync", {})
            uid = saved["packet"]["book"] if saved else uuid.uuid4().hex
            if uid in originals:
                raise ValueError("Two local notebooks have the same identity")
            originals[uid] = data
        if len(set(originals) | set(remote)) > 500:
            raise ValueError("Sync supports up to 500 notebooks")
        removed = manager.sessions_dir / "removed"
        graves = {}
        for path in removed.glob("*.json"):
            grave = load_json(path)
            wire.validate(grave, path.stem)
            if path.stem not in originals:
                graves[path.stem] = grave
        changes, publish = [], []
        used = set()
        # Retain local titles first, then disambiguate same-name imports.
        order = list(originals) + sorted((set(remote) | set(graves)) - set(originals))
        if history is not None and history.persistent:
            if history.warning:
                raise ValueError(history.warning)
            history._load_history()
        for uid in order:
            original = originals.get(uid)
            base = graves.get(uid, {}).get("cells", {})
            if original:
                state = original.get("sync", {})
                if state:
                    wire.validate(state["packet"], uid)
                    base = state["packet"]["cells"]
                _match_history(original, history)
                local = wire.fields(original, base)
                local_cells = wire.edit(base, state.get("seen", {}), local, writer)
            else:
                local_cells = base
            replicas = remote[uid]
            cells = wire.merge(local_cells, *replicas.values())
            packet = wire.revision(uid, writer, cells)
            if original and cells == local_cells:
                # Keep native types, precision and timestamps when no remote
                # fields won. A repeated sync should never rewrite a notebook.
                new = dict(original)
            else:
                new = wire.project(cells)
            if new:
                new["name"] = _unique(new["name"], used)
                if original:
                    sid = original["id"]
                else:
                    sid = uuid.uuid4().hex[:8]
                    while manager._get_session_file(sid).exists():
                        sid = uuid.uuid4().hex[:8]
                new.update(
                    id=sid,
                    created_at=original["created_at"] if original else now,
                    updated_at=now,
                    sync=wire.baseline(packet, new),
                )
            if (
                original
                and new
                and original.get("sync") == new["sync"]
                and original["name"] == new["name"]
            ):
                pass
            elif (
                original
                or new
                or (uid in graves and (packet != graves[uid] or replicas.get(writer) != cells))
            ):
                changes.append((original, new, packet))
            if replicas.get(writer) != cells and (original or new or uid in graves):
                publish.append(packet)

        # Validate the complete batch before modifying local notebooks. Save
        # stable IDs first, so a failed cloud write can be retried idempotently.
        if changes or publish:
            _check_account(folder, settings)
        for old, new, packet in changes:
            grave = removed / (packet["book"] + ".json")
            if new:
                atomic_write_json(manager._get_session_file(new["id"]), new, indent=None)
                manager.index["sessions"][new["id"]] = manager._metadata(new)
                grave.unlink(missing_ok=True)
            else:
                if old or packet != graves.get(packet["book"]):
                    atomic_write_json(grave, packet, indent=None)
                if old:
                    manager._get_session_file(old["id"]).unlink()
                    manager.index["sessions"].pop(old["id"])
        index = manager.index
        if index["last_active"] not in index["sessions"]:
            index["last_active"] = next(iter(index["sessions"]), None)
        if changes:
            manager._save_index()
        current = manager.current_session_id
        if current:
            current = current if current in index["sessions"] else index["last_active"]
            if current:
                if (
                    manager.current_session_id != current
                    or manager._latest() is not manager.current_session
                ):
                    data = manager._read(current)
                    manager._select(data)
                    manager._local_workspace = data.get("workspace")
            else:
                manager.current_session_id = manager.current_session = None
        if history is not None and changes:
            history.merge_notebooks(changes)
    if publish:
        _check_account(folder, settings)
    for packet in publish:
        path = folder / f"mathcli-{packet['book']}-{writer}.json"
        if path.is_symlink():
            raise ValueError("A sync file was replaced by a link")
        # Use the exact compact encoding whose byte length passed validation.
        with atomic_text_file(path) as handle:
            handle.write(wire.packet_text(packet))
    if not manager.current_session and had_selection:
        manager.create_session("Scratchpad")
    count = len(manager.index["sessions"])
    total = sum(item["command_count"] for item in manager.index["sessions"].values())
    return f"Synced · {count} notebooks · {total} calculations"
