"""Named calculation tapes, backed by atomic JSON files and a rebuildable index."""

from __future__ import annotations

import re
import shutil
import uuid
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any

from utils.serialization import (
    atomic_write_json,
    file_revision,
    load_json,
    state_lock,
    to_json_compatible,
    validate_entries,
)

_ID = re.compile(r"[0-9a-f]{8}")


def _merge_workspace(base: dict, local: dict, latest: dict) -> dict:
    """Apply this terminal's changes to the latest snapshot on disk.

    Each terminal keeps its own last answer. Only edited variables and functions
    should override a newer snapshot. Ask to reopen on a genuine write conflict.
    """
    missing = object()

    def same(a, b):
        if a is b:
            return True
        if a is missing or b is missing or type(a) is not type(b):
            return False
        return to_json_compatible(a) == to_json_compatible(b)

    merged = dict(local)
    for section in ("variables", "functions"):
        saved = latest.get(section, {})
        original = base.get(section, {})
        current = local.get(section, {})
        result = dict(saved)
        for key in original.keys() | current.keys():
            before = original.get(key, missing)
            value = current.get(key, missing)
            if same(before, value):
                continue
            remote = saved.get(key, missing)
            if not same(remote, before) and not same(remote, value):
                raise ValueError(
                    f"{key} changed in another terminal. Reopen this session before editing it."
                )
            if value is missing:
                result.pop(key, None)
            else:
                result[key] = value
        merged[section] = result
    return merged


class SessionManager:
    def __init__(self, config_dir: Path | None = None):
        if config_dir is None:
            from utils.config import get_config

            config_dir = get_config().config_dir
        self.config_dir = Path(config_dir)
        self.sessions_dir = self.config_dir / "sessions"
        self.index_file = self.sessions_dir / "index.json"
        self.current_session_id: str | None = None
        self.current_session: dict[str, Any] | None = None
        self.warning = ""
        self._revision = None
        self._local_workspace: dict | None = None
        with state_lock(self.index_file):
            self.index = self._load_index()
            if not self.index_file.exists():
                self._save_index()

    @staticmethod
    def _metadata(data):
        return {
            "name": data["name"],
            "created_at": data["created_at"],
            "updated_at": data["updated_at"],
            "command_count": len(data["commands"]),
        }

    def _get_session_file(self, session_id: str) -> Path:
        if not _ID.fullmatch(session_id):
            raise ValueError("Invalid session ID")
        return self.sessions_dir / f"{session_id}.json"

    def _read(self, session_id):
        data = load_json(self._get_session_file(session_id))
        if (
            not isinstance(data, dict)
            or data.get("id") != session_id
            or not all(isinstance(data.get(k), str) for k in ("name", "created_at", "updated_at"))
        ):
            raise ValueError("Invalid session data")
        validate_entries(data.get("commands"))
        if "workspace" in data:
            from core.workspace import validate_workspace

            validate_workspace(data["workspace"])
        return data

    def _load_index(self):
        if self.index_file.exists():
            try:
                data = load_json(self.index_file)
                if (
                    isinstance(data, dict)
                    and isinstance(data.get("sessions"), dict)
                    and all(
                        isinstance(sid, str)
                        and _ID.fullmatch(sid)
                        and isinstance(meta, dict)
                        and all(
                            isinstance(meta.get(k), str)
                            for k in ("name", "created_at", "updated_at")
                        )
                        and isinstance(meta.get("command_count"), int)
                        for sid, meta in data["sessions"].items()
                    )
                    and (data.get("last_active") is None or isinstance(data["last_active"], str))
                ):
                    return data
            except (TypeError, ValueError):
                pass
            # Session files are authoritative. Preserve the original broken index.
            backup = self.sessions_dir / f"index.{uuid.uuid4().hex[:8]}.bak"
            shutil.copy2(self.index_file, backup)
            self.warning = f"Recovered sessions. Previous index kept as {backup.name}."
        sessions = {}
        for path in self.sessions_dir.glob("????????.json"):
            try:
                sessions[path.stem] = self._metadata(self._read(path.stem))
            except (OSError, ValueError, TypeError):
                continue
        last = max(sessions, key=lambda sid: sessions[sid]["updated_at"], default=None)
        data = {"sessions": sessions, "last_active": last}
        atomic_write_json(self.index_file, data)
        return data

    def _save_index(self):
        atomic_write_json(self.index_file, self.index)

    @contextmanager
    def _transaction(self):
        with state_lock(self.index_file):
            self.index = self._load_index()
            yield

    def _find(self, identifier: str) -> str | None:
        if identifier in self.index["sessions"]:
            return identifier
        matches = [
            sid
            for sid, meta in self.index["sessions"].items()
            if meta["name"].casefold() == identifier.casefold()
        ]
        if len(matches) > 1:
            raise ValueError("Several sessions share that name. Use a session ID.")
        return matches[0] if matches else None

    def _activate(self, data):
        sid = data["id"]
        self.index["last_active"] = sid
        self.index["sessions"][sid] = self._metadata(data)
        self._save_index()
        self._select(data)

    def _select(self, data):
        sid = data["id"]
        self.current_session_id = sid
        self.current_session = data
        self._revision = file_revision(self._get_session_file(sid))

    def create_session(self, name: str | None = None, *, commands=None, workspace=None) -> str:
        with self._transaction():
            sid = uuid.uuid4().hex[:8]
            while self._get_session_file(sid).exists():
                sid = uuid.uuid4().hex[:8]
            base = (name or "").strip() or f"Session {len(self.index['sessions']) + 1}"
            name = base
            names = {item.casefold() for item in self.get_session_names()}
            suffix = 2
            while name.casefold() in names:
                name = f"{base} ({suffix})"
                suffix += 1
            now = datetime.now().isoformat()
            data = {
                "id": sid,
                "name": name,
                "created_at": now,
                "updated_at": now,
                "commands": commands or [],
            }
            validate_entries(data["commands"])
            # Reimporting a session must create independent history identities.
            data["commands"] = [{**row, "id": uuid.uuid4().hex} for row in data["commands"]]
            if workspace is not None:
                from core.workspace import validate_workspace

                validate_workspace(workspace)
                data["workspace"] = workspace
            atomic_write_json(self._get_session_file(sid), data, indent=None)
            self._activate(data)
            self._local_workspace = data.get("workspace")
            return sid

    def read_session(self, identifier: str) -> dict:
        """Read a snapshot without activating it or switching the terminal's workspace."""
        with self._transaction():
            sid = self._find(identifier)
            if sid is None:
                raise ValueError(f"No such notebook: {identifier}")
            return self._read(sid)

    def load_session(self, identifier: str):
        with self._transaction():
            sid = self._find(identifier)
            if sid is None:
                return None
            try:
                data = self._read(sid)
            except (OSError, ValueError, TypeError) as exc:
                self.warning = f"Could not read session {sid}. {exc}"
                return None
            self._activate(data)
            self._local_workspace = data.get("workspace")
            return data

    def _latest(self):
        sid = self.current_session_id
        if sid not in self.index["sessions"]:
            raise ValueError("This session was removed in another terminal")
        if file_revision(self._get_session_file(sid)) != self._revision:
            return self._read(sid)
        return self.current_session

    def _save(self, data):
        data["updated_at"] = datetime.now().isoformat()
        atomic_write_json(self._get_session_file(data["id"]), data, indent=None)
        self._activate(data)

    def save_current_session(self):
        if self.current_session:
            with self._transaction():
                if self._latest() is not self.current_session:
                    raise ValueError("The session changed in another terminal. Reopen it first.")
                self._save(self.current_session)

    def add_command(self, command: str, result: Any, *, workspace=None, entry_id=None):
        if not self.current_session:
            self.create_session()
        entry = {
            "command": command,
            "result": result,
            "timestamp": datetime.now().isoformat(),
            "id": entry_id or uuid.uuid4().hex,
        }
        with self._transaction():
            latest = self._latest()
            data = {**latest, "commands": [*latest["commands"], entry]}
            if workspace is not None:
                from core.workspace import validate_workspace

                validate_workspace(workspace)
                saved = latest.get("workspace")
                if saved is self._local_workspace:
                    data["workspace"] = workspace
                else:
                    data["workspace"] = _merge_workspace(
                        self._local_workspace or {}, workspace, saved or {}
                    )
            self._save(data)
            if workspace is not None:
                self._local_workspace = workspace

    def rename_session(self, identifier: str, new_name: str) -> bool:
        with self._transaction():
            sid = self._find(identifier)
            if not sid or not new_name.strip():
                return False
            if self._find(new_name.strip()) not in (sid, None):
                raise ValueError(f"Session name already in use: {new_name}")
            data = self._read(sid)
            data["name"] = new_name.strip()
            if sid == self.current_session_id:
                self._save(data)
            else:
                atomic_write_json(self._get_session_file(sid), data, indent=None)
                self.index["sessions"][sid] = self._metadata(data)
                self._save_index()
            return True

    def delete_session(self, identifier: str) -> bool:
        with self._transaction():
            sid = self._find(identifier)
            if not sid or sid == self.current_session_id:
                return False
            from utils.drive import remember_deletion

            remember_deletion(self, self._read(sid))
            self._get_session_file(sid).unlink(missing_ok=True)
            del self.index["sessions"][sid]
            if self.index.get("last_active") == sid:
                self.index["last_active"] = self.current_session_id
            self._save_index()
            return True

    def list_sessions(self):
        sessions = [
            {**meta, "id": sid, "is_active": sid == self.current_session_id}
            for sid, meta in self.index["sessions"].items()
        ]
        return sorted(sessions, key=lambda item: item["updated_at"], reverse=True)

    def get_current_session_info(self):
        if not self.current_session_id:
            return None
        return {"id": self.current_session_id, **self._metadata(self.current_session)}

    def get_current_commands(self):
        return self.current_session["commands"] if self.current_session else []

    def clear_current_session(self):
        if self.current_session:
            with self._transaction():
                current = self._latest()
                if current is not self.current_session:
                    raise ValueError("The session changed in another terminal. Reopen it first.")
                self._save({**current, "commands": [], "workspace": {}})
                self._local_workspace = self.current_session["workspace"]

    def restore_last_session(self):
        sid = self.index.get("last_active")
        return sid if sid and self.load_session(sid) else None

    def get_session_list_ordered(self):
        return [item["id"] for item in self.list_sessions()]

    def _switch(self, step):
        ordered = self.get_session_list_ordered()
        if len(ordered) <= 1 or self.current_session_id not in ordered:
            return None
        current = ordered.index(self.current_session_id)
        sid = ordered[(current + step) % len(ordered)]
        return sid if self.load_session(sid) else None

    def next_session(self):
        return self._switch(1)

    def previous_session(self):
        return self._switch(-1)

    def get_session_names(self):
        return [meta["name"] for meta in self.index["sessions"].values()]


_session_manager = None


def get_session_manager(config_dir: Path | None = None) -> SessionManager:
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager(config_dir)
    return _session_manager
