# Local calculator server

Install from the checkout with `uv tool install --editable '.[all]'` or `python -m pip install -e '.[all]'`. The smaller `mcp` extra adds the server to a base install. Run `math mcp --help` to check the command.

## Choose a client profile

| Command | What the client can do |
| --- | --- |
| `math mcp config` | Search the catalog, look up syntax, typeset text and evaluate short scalar arithmetic in an empty workspace. |
| `math mcp config --full-access` | Use every installed calculator operation, including data files, scripts, exports, notebooks and an already configured Drive connection. |
| `math mcp config --full-access --all-tools` | Add a separate tool for each operation. For clients with a small tool budget use the preceding profile and dispatch by name. |

Paste the generated entry into the client's MCP configuration. Merge the `math-zen` entry if there's already an `mcpServers` object. The absolute interpreter path works from GUI apps that don't inherit shell setup. Regenerate the entry after moving or reinstalling the environment. For a client that asks for a program and arguments, choose `math-zen-mcp` and the flags above, omitting `config`. The client starts and stops the process. Starting the server from a terminal will wait silently for protocol input. End it with Control-D.

The server uses the [official MCP Python SDK](https://py.sdk.modelcontextprotocol.io/servers/tools/) over stdio. No network service, login, API key or background daemon is needed. No app or website receives access automatically.

**Grant full access only to clients you trust.** The server runs as your local user. A connected client can request data, run Math Zen scripts, overwrite files through calculator operations and cause synced edits or deletions. It might send results to its own model provider. Review tool requests and your client's privacy settings. No tool launches an arbitrary shell. A Python plugin itself is trusted local code. If you need one, supply a reviewed `--plugin-dir /absolute/path` at server launch. It cannot be added through a tool call.

Previously configured clients can keep their old server label and command. Rename that entry in place if you prefer the new label. Register the server only once per client.

## Try a calculation

| Tool | Example arguments |
| --- | --- |
| `search_operations` | `{"query":"matrix","limit":5}` |
| `describe_operation` | `{"operation":"mean"}` |
| `calculate` | `{"expression":"sqrt(144) + 2^3"}` |
| `format_equation` | `{"expression":"pi * x^2","style":"latex"}` |
| `run_operation` | `{"operation":"mean","arguments":[2,6,7]}` |
| `calculate_sequence` | `{"commands":["radius = 4","pi * radius^2"],"notebook":"Garden"}` |
| `list_notebooks` | `{"offset":0,"limit":10}` |
| `read_history` | `{"notebook":"Garden","limit":2}` |
| `share_calculations` | `{"notebook":"Garden","style":"receipt","selection":"1-2"}` |
| `sync_notebooks` | `{"action":"status"}` |
| `math_mean` (individual mode) | `{"arguments":[2,6,7]}` |

Only the first four tools are available in scratch mode. Search includes the installed catalog for reference. A numeric preview can’t run scripts or read private values. In full access mode the compact dispatcher accepts all operations with arguments in calculator order. The same results are returned as structured JSON and readable text. Arrays, complex values and tables use the calculator’s typed JSON format.

Each request uses a fresh worker. For calculations sharing a loaded table or temporary values, put up to 100 commands in one `calculate_sequence` call. A failure stops the batch and keeps earlier changes. A notebook name or ID selects and saves that notebook, including its last answer. A new name creates a notebook. Omitting the notebook leaves calculations off the tape. Explicit file and persistence commands can still write in full mode. Use absolute paths for files, since clients may launch in another directory.

History pages run newest first. `share_calculations` returns SVG or text to the client without sending it to anyone. Use `hide_results: true` for worksheets. The server cannot sign in or choose a new sync destination. Run [sync setup](drive-and-paper.md) in Terminal. Then `sync_notebooks` can check status or run `now`.

Requests are limited to 128 KB and responses to 2 MB. Each worker has 45 seconds. Inspect notebook or file changes before retrying a timed-out command. To revoke access, remove the client entry and stop its server process.
