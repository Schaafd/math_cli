"""Two independent stores, a disposable Drive folder and no Apple credentials."""

import json
import shutil
from pathlib import Path

import pytest

from cli.command_engine import MathCommandEngine
from cli.interactive_app import FullScreenInteractiveApp
from core.variables import get_variable_store
from math_cli import main
from utils import drive
from utils import notebook_sync as wire
from utils.history import HistoryManager
from utils.sessions import SessionManager


class Device:
    def __init__(self, home):
        self.sessions = SessionManager(home)
        self.history = HistoryManager(history_file=home / "history.json")

    def sync(self, *args):
        return drive.action(self.sessions, self.history, list(args or ["now"]))

    def connect(self, folder):
        self.sync("on", str(folder))

    def open(self, name):
        return self.sessions.load_session(name)

    def add(self, command, value, **variables):
        self.sessions.add_command(
            command, value, workspace={"variables": variables, "functions": {}, "answer": value}
        )


@pytest.fixture()
def devices(tmp_path):
    cloud = tmp_path / "Math Zen"
    cloud.mkdir()
    return Device(tmp_path / "Mac"), Device(tmp_path / "Phone"), cloud


def test_automatic_sync_extends_a_real_workspace(operations, devices, tmp_path):
    mac, phone, cloud = devices
    mac.sessions.create_session("Garden")
    engine = MathCommandEngine(
        operations,
        operations.get_operations_metadata(),
        session_manager=mac.sessions,
        history=mac.history,
    )
    get_variable_store().set("personal", 964731, persistent=True)
    engine.execute("x = 12")
    engine.execute("def double y = multiply $y 2")
    assert list(cloud.iterdir()) == []
    mac.connect(cloud)
    engine.execute("double $x")
    assert "964731" not in next(cloud.glob("*.json")).read_text()
    phone.connect(cloud)
    data = phone.open("Garden")
    assert data["workspace"]["answer"] == 24
    assert data["workspace"]["functions"]["double"]["body"] == "multiply $y 2"
    assert data["workspace"]["variables"] == {"x": 12}
    assert len(phone.history.history) == 3
    phone.history.bookmark_result(0, "Beds")
    phone.sync()
    mac.sync()
    assert mac.history.get_bookmark("Beds")["result"] == 24
    assert mac.history.delete_bookmark("Beds")
    mac.sync()
    phone.sync()
    assert not phone.history.bookmarks
    assert not phone.open("Garden")["commands"][-1].get("bookmarked")
    assert len(phone.history.history) == 3
    assert not (tmp_path / "injected").exists()


def test_concurrent_edits_converge_with_duplicates_and_renames(devices):
    mac, phone, cloud = devices
    mac.sessions.create_session("A")
    mac.add("2+2", 4)
    mac.connect(cloud)
    phone.connect(cloud)
    phone.open("A")
    mac.add("2+2", 4, x=2)
    phone.add("2+2", 4, y=3)
    phone.sessions.rename_session("A", "Estimate")
    phone.sync()
    mac.sync()
    phone.sync()
    before = {p: p.stat().st_mtime_ns for p in cloud.glob("*.json")}
    for device in mac, phone:
        device.sync()
        data = device.open("Estimate")
        assert len(data["commands"]) == 3
        assert len({r["id"] for r in data["commands"]}) == 3
        assert data["workspace"]["variables"] == {"x": 2, "y": 3}
    assert mac.open("Estimate")["commands"] == phone.open("Estimate")["commands"]
    assert before == {p: p.stat().st_mtime_ns for p in cloud.glob("*.json")}


def test_clear_does_not_delete_an_offline_addition(devices):
    mac, phone, cloud = devices
    mac.sessions.create_session("A")
    mac.add("2+2", 4)
    mac.connect(cloud)
    phone.connect(cloud)
    phone.open("A")
    mac.sessions.clear_current_session()
    phone.add("ans + 1", 5)
    mac.sync()
    phone.sync()
    mac.sync()
    for device in mac, phone:
        assert [x["result"] for x in device.open("A")["commands"]] == [5]
        assert [x["result"] for x in device.history.history] == [5]


def test_removing_a_book_offline_does_not_resurrect_it(devices):
    mac, phone, cloud = devices
    mac.sessions.create_session("First")
    mac.add("1", 1)
    mac.connect(cloud)
    phone.connect(cloud)
    phone.open("First")
    mac.sessions.create_session("Other")
    assert mac.sessions.delete_session("First")
    assert not mac.open("First")
    mac.sync()
    phone.sync()
    mac.sync()
    for device in mac, phone:
        assert device.sessions.get_session_names() == ["Other"]
        assert device.sessions.current_session["name"] == "Other"
        assert device.history.history == []
    for p in cloud.glob("*.json"):
        assert "First" not in p.read_text()


def test_distinct_books_with_identical_names_never_collapse(devices):
    mac, phone, cloud = devices
    for n, device in enumerate([mac, phone]):
        device.sessions.create_session("Scratchpad")
        device.add("x", n)
        device.connect(cloud)
    for device in mac, phone, mac:
        device.sync()
        assert sorted(device.sessions.get_session_names()) == ["Scratchpad", "Scratchpad (2)"]
        assert {
            device.open(s)["commands"][0]["result"] for s in device.sessions.get_session_names()
        } == {0, 1}


def test_malformed_replica_offline_and_retry(devices, tmp_path):
    mac, phone, cloud = devices
    mac.sessions.create_session("A")
    mac.add("run_script injected", 123)
    mac.connect(cloud)
    phone.connect(cloud)
    assert phone.open("A")["commands"][0]["result"] == 123
    file = next(cloud.glob("*.json"))
    backup = file.read_bytes()
    file.write_text("{")
    phone.add("3", 3)
    assert "paused" in drive.automatic(phone.sessions, phone.history)
    assert phone.open("A")["commands"][-1]["result"] == 3
    file.write_bytes(backup)
    phone.sync()
    mac.sync()
    assert len(mac.open("A")["commands"]) == 2
    mac.sync("off")
    assert "off" in mac.sync("status")
    shutil.rmtree(cloud)
    assert "paused" in drive.automatic(phone.sessions, phone.history)
    assert phone.open("A")["commands"][-1]["result"] == 3
    assert drive.automatic(mac.sessions, mac.history) == ""


def test_bad_cells_cannot_overwrite_local_notebooks(devices):
    mac, phone, cloud = devices
    mac.sessions.create_session("A")
    mac.add("1", 1)
    mac.connect(cloud)
    file = next(cloud.glob("*.json"))
    packet = json.loads(file.read_bytes())
    phone.sessions.create_session("Keep")
    phone.add("2", 2)
    for key, field in [
        ("v:x", '{"__math_cli_type__":"numpy.ndarray","dtype":"U999999999","data":[1]}'),
        ("r:" + "1" * 32, '{"command":1}'),
        ("f:bad", "{}"),
        ("../x", "4"),
        ("v:a", "{"),
        ("title", None),
        ("r:" + "2" * 32, '{"command":"1","command":"2","result":7}'),
    ]:
        bad = {
            **packet,
            "cells": {**packet["cells"], key: {"n": 99, "by": packet["writer"], "text": field}},
        }
        file.write_text(json.dumps(bad))
        with pytest.raises(ValueError):
            phone.connect(cloud)
        assert phone.sessions.get_session_names() == ["Keep"]
        assert phone.open("Keep")["commands"][0]["result"] == 2


def test_sync_rejects_symlink_and_keeps_non_notebook_files(devices, tmp_path):
    mac, _, cloud = devices
    mac.sessions.create_session("A")
    mac.connect(cloud)
    note = cloud / "notes.json"
    note.write_text("user data")
    path = next(cloud.glob("mathcli-*.json"))
    path.unlink()
    path.symlink_to(note)
    with pytest.raises(ValueError, match="regular"):
        mac.sync()
    assert note.read_text() == "user data"


def test_macos_default_path_and_shell_continuation(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(drive.sys, "platform", "darwin")
    monkeypatch.setattr(drive, "_icloud_identity", lambda: "apple-one")
    root = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
    root.mkdir(parents=True)
    assert main(["sync", "on"]) == 0
    assert main(["--notebook", "Plans", "radius = 12"]) == 0
    assert main(["--notebook", "Plans", "ans + 1"]) == 0
    assert "Result: 13" in capsys.readouterr().out
    assert len(list((root / "Math Zen").glob("*.json"))) == 1
    assert main(["sync", "off"]) == 0


def test_icloud_account_required_only_for_sync_and_never_leaks(tmp_path, monkeypatch):
    mac = Device(tmp_path / "Mac")
    monkeypatch.setattr(drive.sys, "platform", "darwin")
    monkeypatch.setattr(drive, "_icloud_identity", lambda: None)
    root = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs"
    root.mkdir(parents=True)
    assert "Sync off" in mac.sync("status")
    mac.sessions.create_session("Local")
    mac.add("2+3", "5")
    with pytest.raises(ValueError, match="Sign in"):
        mac.sync("on")
    assert not (root / "Math Zen").exists()
    folder = root / "Private"
    folder.mkdir()
    with pytest.raises(ValueError, match="Sign in"):
        mac.connect(folder)
    monkeypatch.setattr(drive, "_icloud_identity", lambda: "apple-one")
    assert "signed in" in mac.sync("login").lower()
    mac.connect(folder)
    saved = {p: p.read_bytes() for p in folder.iterdir()}
    assert saved and all(b"apple-one" not in item for item in saved.values())
    mac.add("7+2", "9")
    monkeypatch.setattr(drive, "_icloud_identity", lambda: "apple-two")
    assert "paused" in mac.sync("status")
    assert "paused" in drive.automatic(mac.sessions, mac.history)
    with pytest.raises(ValueError, match="account changed"):
        mac.connect(folder)
    assert saved == {p: p.read_bytes() for p in folder.iterdir()}
    mac.sync("off")
    assert "apple-one" not in drive._settings(mac.sessions).read_text()
    assert mac.open("Local")["commands"][-1]["command"] == "7+2"


def test_icloud_rechecks_before_apply_and_migrates_only_with_consent(tmp_path, monkeypatch):
    mac = Device(tmp_path / "Mac")
    mac.sessions.create_session("Local")
    mac.add("1", "1")
    monkeypatch.setattr(drive.sys, "platform", "darwin")
    folder = Path.home() / "Library/Mobile Documents/com~apple~CloudDocs/Old"
    folder.mkdir(parents=True)
    settings = drive._settings(mac.sessions)
    settings.write_text(json.dumps({"writer": "b" * 32, "folder": str(folder)}))
    monkeypatch.setattr(drive, "_icloud_identity", lambda: "apple-one")
    with pytest.raises(ValueError, match="sync on"):
        mac.sync()
    assert not list(folder.iterdir())
    ids = iter(["apple-one", "apple-two"])
    monkeypatch.setattr(drive, "_icloud_identity", lambda: next(ids, "apple-two"))
    with pytest.raises(ValueError, match="account changed"):
        mac.connect(folder)
    assert not list(folder.iterdir())
    monkeypatch.setattr(drive, "_icloud_identity", lambda: "apple-one")
    mac.connect(folder)
    assert len(list(folder.glob("*.json"))) == 1


def test_true_collision_is_rejected():
    one = {"title": {"n": 1, "by": "a" * 32, "text": "One"}}
    two = {"title": {"n": 1, "by": "a" * 32, "text": "Two"}}
    with pytest.raises(ValueError, match="Contradictory"):
        wire.merge(one, two)


def test_full_screen_notebook_actions(operations, tmp_path):
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    folder = tmp_path / "Cloud Drive"
    folder.mkdir()
    app.run_command(f'/sync on "{folder}"')
    app.run_command("pi * 2^2")
    app.run_command("/format pretty")
    assert "π × 2²" in app.output.text
    app.run_command(f'/share printer history "{tmp_path}/My listing.svg"')
    assert "LINE PRINTER" in (tmp_path / "My listing.svg").read_text()
    app.run_command("/sync off")
    assert "Sync off" in app.output.text


def test_legacy_rows_attach_to_existing_recents_and_bookmarks(devices):
    from utils.serialization import atomic_write_json

    mac, phone, cloud = devices
    sid = mac.sessions.create_session("Old")
    row = {"command": "1 + 1", "result": 2, "timestamp": "2025-01-01T11:00:03.123405"}
    data = mac.sessions.current_session
    data["commands"] = [dict(row, timestamp="2025-01-01T11:00:03.123999")]
    atomic_write_json(mac.sessions._get_session_file(sid), data)
    atomic_write_json(mac.history.history_file, {"history": [row], "bookmarks": {"Two": row}})
    mac.connect(cloud)
    assert len(mac.history.history) == 1
    phone.connect(cloud)
    assert phone.history.bookmarks["Two"]["result"] == 2
    assert len(phone.open("Old")["commands"]) == 1


def test_full_screen_refreshes_incoming_tape_and_syncs_shortcuts(operations, tmp_path):
    drive_folder = tmp_path / "Cloud"
    drive_folder.mkdir()
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    app.run_command("/session new Playground")
    app.run_command(f'/sync on "{drive_folder}"')
    app.run_command("7 * 2")
    app.bookmark_latest()
    phone = Device(tmp_path / "Phone")
    phone.connect(drive_folder)
    assert phone.open("Playground")["commands"][-1]["bookmarked"]
    phone.add("14 + 7", 21)
    phone.sync()
    app.run_command("ans + 1")
    assert app.engine.last_result == 22
    assert "14 + 7" in app.output.text
    assert app.output.text.count("= 22") == 1
    app.clear_current_session()
    phone.sync()
    assert phone.open("Playground")["commands"] == []
    app.run_command("/sync off")


def test_serialized_length_matches_the_checked_replica(devices, monkeypatch):
    mac, _, folder = devices
    mac.sessions.create_session("Équations")
    mac.add("π × 2²", 12.57)
    mac.connect(folder)
    path = next(folder.glob("*.json"))
    raw = path.read_bytes()
    data = json.loads(raw)
    assert raw == wire.packet_text(data).encode()
    monkeypatch.setattr(wire, "LIMIT", len(raw))
    mac.sync()
    assert path.read_bytes() == raw
    mac.add("1+1", 2)
    with pytest.raises(ValueError, match="32 MB"):
        mac.sync()
    assert path.read_bytes() == raw


def test_icloud_rename_reuses_a_legacy_folder_and_never_splits_it(tmp_path, monkeypatch):
    monkeypatch.setattr(drive.sys, "platform", "darwin")
    monkeypatch.setattr(drive, "_icloud_identity", lambda: "apple-one")
    root = drive._icloud_root()
    legacy, current = root / "Math CLI", root / "Math Zen"
    legacy.mkdir(parents=True)
    mac = Device(tmp_path / "Mac")
    mac.sessions.create_session("Home")
    mac.add("7*6", 42)
    mac.sync("on")
    assert not current.exists()
    files = {p: p.read_bytes() for p in legacy.glob("*.json")}
    assert len(files) == 1
    current.mkdir()
    mac.sync("on")
    mac.sync()
    assert not list(current.iterdir())
    assert files == {p: p.read_bytes() for p in legacy.glob("*.json")}
    fresh = Device(tmp_path / "Second")
    with pytest.raises(ValueError, match="both|Both"):
        fresh.sync("on")
    assert not drive._settings(fresh.sessions).exists()
    fresh.connect(legacy)
    assert fresh.open("Home")["commands"][0]["result"] == 42
