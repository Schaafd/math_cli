"""Regression tests for local state, interrupted writes and typed exports."""

import json

import pytest

from cli.command_engine import MathCommandEngine
from cli.interactive_app import FullScreenInteractiveApp
from core.user_functions import get_function_registry
from core.variables import VariableStore, get_variable_store
from utils.history import HistoryManager
from utils.serialization import atomic_write_json, load_json
from utils.sessions import SessionManager


@pytest.fixture
def app(operations):
    return FullScreenInteractiveApp(operations, operations.get_operations_metadata())


def test_session_recovers_variables_functions_and_answer_after_restart(app, operations):
    app.run_command("/session new Trip")
    app.run_command("persist tax 0.06")
    app.run_command("def double x = multiply $x 2")
    app.run_command("fare = 20")
    app.run_command("double 6")
    app.run_command("/session new Home")
    assert not get_variable_store().has("fare")
    assert not get_function_registry().exists("double")
    assert get_variable_store().get("tax") == pytest.approx(0.06)
    app.run_command("fare = 3")
    app.run_command("/session open Trip")
    assert app.engine.last_result == 12
    assert app.engine.execute("double(fare) + ans").result == 52
    get_variable_store().clear_all()
    get_function_registry().clear_all()
    sessions = SessionManager(app.session_manager.config_dir)
    reopened = MathCommandEngine(operations, app.operations_metadata, session_manager=sessions)
    assert reopened.execute("double(fare) + ans").result == 92
    assert reopened.execute("tax * 100").result == 6


def test_session_clear_resets_locals_but_keeps_persistent_variables(app):
    app.run_command("persist rate 2")
    app.run_command("x = 10")
    app.run_command("def f z = add $z 1")
    app.run_command("/session clear")
    assert app.engine.last_result is None
    assert not get_variable_store().has("x")
    assert not get_function_registry().exists("f")
    assert get_variable_store().get("rate") == 2


def test_persist_existing_value_and_reload_in_separate_store(app, tmp_path):
    app.run_command("cost = 5.25")
    app.run_command("persist cost")
    fresh = VariableStore()
    fresh.set_persistence_path(tmp_path / ".mathcli" / "variables.json")
    assert fresh.get("cost") == 5.25
    app.run_command("/session new Estimate")
    assert app.engine.execute("cost * 2").result == 10.5


def test_late_bad_import_does_not_partially_overwrite_locals(operations, tmp_path):
    file = tmp_path / "broken.json"
    atomic_write_json(file, {"variables": {"n": 9}, "functions": {"bad": {"body": ""}}})
    store = get_variable_store()
    store.set("n", 2)
    with pytest.raises(ValueError):
        operations.execute_operation("import_session", str(file))
    assert store.get("n") == 2


@pytest.mark.parametrize(
    "operation,payload",
    [
        ("import_session", []),
        ("import_session", {"history": [{}]}),
        ("import_session", {"unrelated": 5}),
        ("import_vars", ["x"]),
        ("import_funcs", {"f": "bad"}),
        ("import_vars", {"": 3}),
        ("import_funcs", {"f": {"parameters": "abc", "body": "12"}}),
    ],
)
def test_malformed_imports_raise_readable_errors(operations, tmp_path, operation, payload):
    file = tmp_path / "state.json"
    atomic_write_json(file, payload)
    with pytest.raises(ValueError):
        operations.execute_operation(operation, str(file))


def test_json_exports_keep_types_and_commands(app, operations, tmp_path):
    np = pytest.importorskip("numpy")
    app.run_command("/session new Complex")
    app.run_command("z = complex(3,4)")
    app.run_command("A = identity(2)")
    app.run_command("abs(z)")
    for op in ["export_vars", "export_session"]:
        app.run_command(f"{op} {tmp_path}/{op}.json")
        assert app.engine.last_result == 5
    app.run_command(f"/export json {tmp_path}/history.json")
    history = load_json(tmp_path / "history.json")["history"]
    assert any(isinstance(item["result"], np.ndarray) for item in history)
    data = load_json(tmp_path / "export_session.json")
    assert data["variables"]["z"] == 3 + 4j
    assert np.array_equal(data["variables"]["A"], np.eye(2))
    assert data["history"][-1]["command"] == "abs(z)"
    app.run_command("/session new New")
    app.run_command(f"import_vars {tmp_path}/export_vars.json")
    assert app.engine.execute("abs(z)").result == 5
    app.run_command("/session new Other")
    app.run_command(f"import_session {tmp_path}/export_session.json")
    assert app.engine.last_result == 5
    assert "z = complex(3,4)" in app.output.text
    assert app.engine.execute("trace(A) + ans").result == 7


def test_history_json_is_strict_even_for_missing_values(tmp_path):
    history = HistoryManager(persistent=False)
    history.add_entry("a", {"missing": float("nan")})
    file = tmp_path / "out.json"
    assert history.export_to_json(file)
    json.loads(file.read_text(), parse_constant=lambda value: pytest.fail(f"Invalid JSON {value}"))


def test_markdown_export_preserves_chains_and_multiline_results(tmp_path):
    history = HistoryManager(persistent=False)
    history.add_entry("2 | add 5", "a\nb")
    file = tmp_path / "out.md"
    assert history.export_to_markdown(file)
    text = file.read_text()
    assert r"2 \| add 5" in text
    assert "a<br>b" in text


def test_save_failure_still_displays_calculation_and_reports_unsaved(app, monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise OSError("Disk full")

    monkeypatch.setattr("utils.sessions.atomic_write_json", fail)
    app.run_command("7*6")
    assert "42" in app.output.text and "Disk full" in app.output.text
    assert app.engine.last_result == 42
    assert not app.status.startswith("Saved")
    assert not capsys.readouterr().out


def test_persist_failure_does_not_claim_success_or_change_old_value(monkeypatch, tmp_path):
    store = get_variable_store()
    store.set("price", 5, persistent=True)

    def fail(*args, **kwargs):
        raise OSError("Disk full")

    monkeypatch.setattr("core.variables.atomic_write_json", fail)
    with pytest.raises(OSError, match="Disk full"):
        store.set("price", 9, persistent=True)
    assert store.get("price") == 5


@pytest.mark.parametrize("bad_file", ["{", "[]", '{"history":[{}]}'])
def test_bad_history_is_not_lost_on_next_calculation(operations, tmp_path, bad_file):
    file = tmp_path / "history.json"
    file.write_text(bad_file)
    engine = MathCommandEngine(
        operations, operations.get_operations_metadata(), history=HistoryManager(history_file=file)
    )
    execution = engine.execute("6*7")
    assert execution.result == 42
    assert "history" in execution.warning.lower()
    assert file.read_text() == bad_file


def test_recover_valid_sessions_when_index_is_broken(tmp_path):
    first = SessionManager(tmp_path)
    sid = first.create_session("Recover")
    first.add_command("4*5", 20)
    first.index_file.write_text('{"sessions": ["corrupt"]}')
    reopened = SessionManager(tmp_path)
    assert "Recover" in reopened.get_session_names()
    assert reopened.load_session(sid)["commands"][0]["result"] == 20


def test_failed_switch_preserves_active_session(tmp_path):
    sessions = SessionManager(tmp_path)
    sid = sessions.create_session("Broken")
    active = sessions.create_session("Good")
    file = sessions.sessions_dir / f"{sid}.json"
    file.write_text('{"commands": "oops"}')
    assert sessions.load_session("Broken") is None
    assert sessions.current_session_id == active
    assert file.read_text() == '{"commands": "oops"}'


def test_two_terminals_do_not_erase_each_others_history_and_bookmarks(tmp_path):
    file = tmp_path / "history.json"
    first = HistoryManager(history_file=file)
    second = HistoryManager(history_file=file)
    first.add_entry("1", 1)
    second.add_entry("2", 2)
    first.bookmark_result(0, "one")
    all_entries = HistoryManager(history_file=file)
    assert [item["result"] for item in all_entries.get_all_entries()] == [2, 1]
    assert all_entries.get_bookmark("one")["result"] == 1


def test_two_terminals_do_not_erase_sessions_or_calculations(tmp_path):
    first, second = SessionManager(tmp_path), SessionManager(tmp_path)
    a = first.create_session("A")
    b = second.create_session("B")
    assert set(SessionManager(tmp_path).get_session_names()) == {"A", "B"}
    assert second.load_session(a)
    first.add_command("1", 1)
    second.add_command("2", 2)
    fresh = SessionManager(tmp_path)
    assert fresh.load_session(b)
    assert [e["result"] for e in fresh.load_session(a)["commands"]] == [1, 2]


def test_concurrent_tabs_merge_new_values_and_functions_without_reverting_edits(tmp_path):
    import numpy as np

    first, second = SessionManager(tmp_path), SessionManager(tmp_path)
    shared = {"variables": {"x": 1, "v": np.array([2, 3])}, "functions": {}}
    sid = first.create_session("Trip", workspace=shared)
    second.load_session(sid)
    f = {"parameters": ["x"], "body": "multiply $x 2"}
    first.add_command("x = 2", 2, workspace={"variables": {"x": 2}, "functions": {"double": f}})
    local = {"variables": {**shared["variables"], "fare": 10}, "functions": {}}
    second.add_command("fare = 10", 10, workspace=local)
    second.add_command("2*2", 4, workspace=local)
    saved = SessionManager(tmp_path).load_session(sid)
    assert saved["workspace"]["variables"] == {"x": 2, "fare": 10}
    assert saved["workspace"]["functions"] == {"double": f}
    assert len(saved["commands"]) == 3


def test_conflicting_edits_do_not_silently_override_the_same_variable(tmp_path):
    first, second = SessionManager(tmp_path), SessionManager(tmp_path)
    sid = first.create_session("Trip", workspace={"variables": {"fare": 7}})
    second.load_session(sid)
    first.add_command("fare = 20", 20, workspace={"variables": {"fare": 20}})
    with pytest.raises(ValueError, match="fare"):
        second.add_command("fare = 10", 10, workspace={"variables": {"fare": 10}})
    assert SessionManager(tmp_path).load_session(sid)["workspace"]["variables"]["fare"] == 20


def test_edit_after_mid_session_corruption_keeps_original_file(tmp_path):
    path = tmp_path / "history.json"
    history = HistoryManager(history_file=path)
    history.add_entry("2", 2)
    path.write_text("truncated data")
    for number in (3, 4):
        with pytest.raises(ValueError):
            history.add_entry(str(number), number)
        assert path.read_text() == "truncated data"


def test_failed_session_write_does_not_claim_command_in_saved_data(tmp_path, monkeypatch):
    session = SessionManager(tmp_path)
    sid = session.create_session("Short")

    def fail(*args, **kwargs):
        raise OSError("Disk full")

    monkeypatch.setattr("utils.sessions.atomic_write_json", fail)
    with pytest.raises(OSError):
        session.add_command("3+3", 6)
    assert session.get_current_commands() == []
    assert session.current_session_id == sid


def test_session_creation_rejects_invalid_workspace_before_saving(tmp_path):
    manager = SessionManager(tmp_path)
    with pytest.raises(ValueError):
        manager.create_session("Invalid", workspace={"variables": ["x"]})
    assert not manager.get_session_names()


def test_legacy_persisted_answer_never_deleted_by_opening_session(operations, tmp_path):
    path = tmp_path / ".mathcli" / "variables.json"
    atomic_write_json(path, {"ans": 21, "rate": 3})
    engine = MathCommandEngine(operations, operations.get_operations_metadata())
    assert engine.last_result is None
    assert load_json(path) == {"ans": 21, "rate": 3}
    assert not get_variable_store().has("ans")


def test_unreadable_persistent_variables_warn_in_workspace(operations, tmp_path):
    path = tmp_path / ".mathcli" / "variables.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("invalid data")
    app = FullScreenInteractiveApp(operations, operations.get_operations_metadata())
    assert "variables" in app.status
    app.run_command("4 + 2")
    assert app.engine.last_result == 6
    assert path.read_text() == "invalid data"


@pytest.mark.parametrize("bad", ['{"history_limit":"all"}', '{"history_limit":-2}', "[]", "{"])
def test_bad_classic_config_is_preserved_until_explicit_reset(tmp_path, bad, capsys):
    from utils.config import ConfigManager

    path = tmp_path / "math_cli" / "config.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(bad)
    cfg = ConfigManager()
    assert cfg.warning and not capsys.readouterr().out
    assert cfg.get("history_limit") == cfg.defaults["history_limit"]
    assert not cfg.set("show_tips", False)
    assert path.read_text() == bad
    assert cfg.get("show_tips") is True
    assert cfg.reset()
    assert load_json(path) == cfg.defaults


def test_config_does_not_activate_invalid_or_unsaved_settings(monkeypatch):
    from utils.config import ConfigManager

    config = ConfigManager()
    original = config.get_all()
    assert not config.update({"history_limit": "all", "show_tips": False})
    assert config.get_all() == original

    def fail(*args):
        raise OSError("Disk full")

    monkeypatch.setattr("utils.config.atomic_write_json", fail)
    assert not config.set("show_tips", False)
    assert config.get_all() == original


def test_markdown_session_keeps_literal_commands_and_multiline_values(app, tmp_path):
    path = tmp_path / "session.md"
    app.run_command("/session new Totals")
    app.run_command("rate = 0.1 + 0.2")
    app.run_command("def per_person n = divide 84 $n")
    app.run_command('set label "summer `sale`"')
    app.run_command("plot sin -3 3")
    app.run_command(f"export_session {path} markdown")
    text = path.read_text()
    assert "Totals" in text
    assert "0.30000000000000004" not in text
    assert "summer `sale`" in text
    assert "```" in text and "Plotted sin" in text
    assert "per_person" in text


def test_latex_session_escapes_commands_and_keeps_functions(app, tmp_path):
    path = tmp_path / "session.tex"
    app.run_command("unit_cost = 4")
    app.run_command('set label "A&B_10% #1"')
    app.run_command("def with_fee n = add $n 2")
    app.run_command("with_fee 5")
    app.run_command(f"export_session {path} latex")
    text = path.read_text()
    assert r"unit\_cost" in text and r"\$n" in text
    assert r"A\&B\_10\% \#1" in text and "Functions" in text
    assert "'command':" not in text and "'timestamp':" not in text
    assert " = 7" in text


def test_quoted_home_path_for_export_uses_users_home(tmp_path, app, monkeypatch):
    workspace = tmp_path / "work"
    workspace.mkdir()
    monkeypatch.chdir(workspace)
    app.run_command("x = 23")
    app.run_command('export_vars "~/saved work.json"')
    assert load_json(tmp_path / "saved work.json")["x"] == 23
    assert not (workspace / "~").exists()


def test_removing_session_override_leaves_saved_value_intact(tmp_path):
    store = VariableStore()
    path = tmp_path / "variables.json"
    store.set_persistence_path(str(path))
    store.set("rate", 10, persistent=True)
    store.set("rate", 15)
    assert store.get("rate") == 15
    store.delete("rate")
    assert store.get("rate") == 10
    assert load_json(path)["rate"] == 10
    store.delete("rate")
    assert not store.has("rate")
    assert "rate" not in load_json(path)


def test_single_session_avoids_comparing_large_saved_values(tmp_path, monkeypatch):
    from utils import sessions

    def unexpected(*args):
        pytest.fail("No concurrent edit to merge")

    store = SessionManager(tmp_path)
    store.create_session("One writer")
    monkeypatch.setattr(sessions, "_merge_workspace", unexpected)
    store.add_command("a = 4", 4, workspace={"variables": {"a": 4}})
    store.add_command("a + 3", 7, workspace={"variables": {"a": 4}})
