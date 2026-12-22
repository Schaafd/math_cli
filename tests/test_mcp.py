"""The actual stdio transport, including protocol framing and isolated workers."""

import asyncio
import json
import os
import sys
from pathlib import Path

import pytest

from math_cli import main
from utils.sessions import SessionManager

mcp = pytest.importorskip("mcp")


def client(*args):
    env = {name: os.environ[name] for name in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "APPDATA")}
    params = mcp.StdioServerParameters(
        command=sys.executable, args=["-m", "math_cli_app", *args], env=env
    )
    return mcp.Client(params, read_timeout_seconds=30)


async def call(connection, name, **arguments):
    result = await connection.call_tool(name, arguments)
    assert not result.is_error, result.content
    return result.structured_content


def test_mcp_config_does_not_enable_privileged_tools_by_accident(capsys):
    assert main(["mcp", "config"]) == 0
    entry = json.loads(capsys.readouterr().out)["mcpServers"]["math-zen"]
    assert Path(entry["command"]).is_absolute()
    assert "--full-access" not in entry["args"]
    assert main(["mcp", "--full-access", "config"]) == 0
    assert "--full-access" in json.loads(capsys.readouterr().out)["mcpServers"]["math-zen"]["args"]
    assert main(["mcp", "config", "--listen", "0.0.0.0"]) != 0
    assert main(["mcp", "config", "--all-tools"]) != 0
    assert main(["--plugin-dir", ".", "mcp", "config"]) != 0


def test_stdio_scratch_is_private_and_recovers_from_errors(tmp_path):
    async def scenario():
        async with client("mcp") as connection:
            tools = {t.name for t in (await connection.list_tools()).tools}
            assert tools == {
                "search_operations",
                "describe_operation",
                "calculate",
                "format_equation",
            }
            result = await call(connection, "calculate", expression="sqrt(144)+2^3")
            assert result["value"] == 20
            for text in ["ans", "$secret", "test = 1", "run private.math", "export_vars x", "1/0"]:
                problem = await connection.call_tool("calculate", {"expression": text})
                assert problem.is_error
            formatted = await call(connection, "format_equation", expression="pi*x^2")
            assert "π" in formatted["text"] and "²" in formatted["text"]
            assert (await connection.call_tool("list_notebooks", {})).is_error
            assert (await call(connection, "calculate", expression="2+2"))["value"] == 4

    assert main(["--notebook", "Private", "persist secret 19"]) == 0
    asyncio.run(scenario())
    assert not (tmp_path / "x").exists()


def test_full_stdio_runs_the_catalog_batches_notebooks_and_paper(operations):
    names = {key for key in operations.get_operations_metadata() if not key.startswith("_")}

    async def scenario():
        async with client("mcp", "--full-access") as connection:
            found = []
            while True:
                page = await call(connection, "search_operations", offset=len(found), limit=90)
                found.extend(item["name"] for item in page["operations"])
                if len(found) >= page["total"]:
                    break
                assert page["operations"]
            assert set(found) == names and len(names) >= 352
            help_item = await call(connection, "describe_operation", operation="mean")
            assert help_item["example"].startswith("mean ")
            out = await call(connection, "run_operation", operation="mean", arguments=[2, 6, 7])
            assert out["value"] == 5
            pipeline = await call(connection, "calculate", expression="add 5 4 | multiply 3")
            assert pipeline["value"] == 27
            bad = await connection.call_tool("run_operation", {"operation": "add | clear_vars"})
            assert bad.is_error
            assert (await call(connection, "list_notebooks"))["total"] == 0
            seq = await call(
                connection,
                "calculate_sequence",
                commands=["x = 4", "x^2", "ans+1"],
                notebook="Demo",
            )
            assert seq["results"][-1]["value"] == 17
            assert (await call(connection, "calculate", expression="ans+2", notebook="Demo"))[
                "value"
            ] == 19
            assert (await call(connection, "list_notebooks"))["notebooks"][0]["name"] == "Demo"
            saved = await call(connection, "read_history", notebook="Demo", limit=1)
            assert saved["entries"][0]["command"] == "ans+2" and saved["total"] == 4
            card = await call(connection, "share_calculations", notebook="Demo", style="napkin")
            assert "<svg" in card["text"] and card["mime_type"] == "image/svg+xml"
            sync = await call(connection, "sync_notebooks", action="status")
            assert "Sync off" in sync["status"]
            assert (await connection.call_tool("sync_notebooks", {"action": "on"})).is_error
            assert (await connection.call_tool("read_history", {"notebook": "missing"})).is_error
            assert (
                await connection.call_tool("read_history", {"notebook": "Demo", "limit": -1})
            ).is_error
            assert (await call(connection, "list_notebooks"))["total"] == 1

    asyncio.run(scenario())
    assert len(SessionManager().load_session("Demo")["commands"]) == 4


def test_individual_catalog_and_trusted_plugin_stdout_are_framed(tmp_path):
    plugin = tmp_path / "plugin"
    plugin.mkdir()
    (plugin / "sample_plugin.py").write_text(
        "from core.base_operations import MathOperation\n"
        "print('noisy plugin import')\n"
        "class Twice(MathOperation):\n"
        "    name, args, help = 'twice_number', ['x'], 'Double a number'\n"
        "    @staticmethod\n"
        "    def execute(x):\n"
        "        print('noisy execution')\n"
        "        return 2 * int(x)\n"
    )

    async def scenario():
        async with client("--plugin-dir", str(plugin), "mcp", "--full-access", "--all-tools") as c:
            tools = {tool.name for tool in (await c.list_tools()).tools}
            assert "math_twice_number" in tools and "math_mean" in tools and len(tools) >= 317
            assert (await call(c, "math_twice_number", arguments=[21]))["value"] == 42
            assert (await call(c, "math_mean", arguments=[22, 20]))["value"] == 21
            assert (await call(c, "math_pi"))["value"] == pytest.approx(3.141592653589793)

    asyncio.run(scenario())


def test_stdio_usage_and_symbolic_details_match_the_calculator():
    async def scenario():
        async with client("mcp", "--full-access", "--all-tools") as c:
            tools = {item.name: item for item in (await c.list_tools()).tools}
            exact = await call(c, "describe_operation", operation="exact")
            assert exact["usage"] == "exact <expression>"
            assert tools["math_exact"].description.startswith("exact <expression>. ")
            assert all("__math_cli_type__" not in (t.description or "") for t in tools.values())
            derivative = await call(c, "describe_operation", operation="derivative")
            assert derivative["usage"] == (
                "derivative <expression> <variable> or derivative <coefficient> <exponent> <x>"
            )
            half = await call(c, "math_exact", arguments=["1/2"])
            assert half == {
                "display": "1/2",
                "value": "1/2",
                "decimal": "0.5",
                "tex": r"\frac{1}{2}",
            }
            third = await call(c, "calculate", expression="exact 1/3")
            assert third["approximation"].startswith("0.3333") and "decimal" not in third
            rows = await call(
                c,
                "calculate_sequence",
                commands=["cancel '(x^2-1)/(x-1)'", "substitute ans 'x=2'"],
            )
            reduced, final = rows["results"]
            assert "x - 1 ≠ 0" in reduced["note"] and reduced["value"] == "x + 1"
            assert "operand" not in reduced and final["value"] == "3"
            # The engine can carry a domain through steps without sending
            # internal operands to clients.
            invalid = await c.call_tool(
                "calculate_sequence",
                {"commands": ["cancel '(x^2-1)/(x-1)'", "substitute ans 'x=1'"]},
            )
            assert invalid.is_error

    asyncio.run(scenario())
