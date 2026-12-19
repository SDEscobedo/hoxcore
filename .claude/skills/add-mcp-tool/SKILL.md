---
name: add-mcp-tool
description: Add or change a tool exposed by the HoxCore MCP server (`hxc mcp` / `hxc-mcp`), keeping it in parity with the CLI, safe in read-only mode, and covered by tests. Use when asked to expose new registry functionality to LLMs or to change an existing MCP tool's inputs or outputs.
---

# Adding or changing an MCP tool

Work on a `feature/` branch from `develop` (see the `git-flow-pr` skill).

## Where things live

| Piece | Location |
|---|---|
| Tool function (`<name>_tool`) | `src/hxc/mcp/tools.py` |
| Registration (read vs write) | `MCPServer._register_tools` in `src/hxc/mcp/server.py` |
| JSON input schema | `schemas` dict in `MCPServer._get_tool_schema` in `src/hxc/mcp/server.py` |
| Shared business logic | `src/hxc/core/operations/` |
| Package exports (optional, for the main tools) | `src/hxc/mcp/__init__.py` |
| User docs | "Available Tools" table in `README.md` |
| Tests | `tests/mcp/test_tools_<area>.py`, `tests/mcp/test_server.py`, fixtures in `tests/mcp/conftest.py` |

## Rules the existing tools follow

- **Reuse the core operation** that the CLI uses. The tool only translates
  arguments and results; it must not reimplement logic, so CLI and MCP behave
  the same.
- **Return a `dict`, never raise.** Successful calls return
  `{"success": True, ...}`; failures return `{"success": False, "error": "..."}`
  and usually echo the identifying input (for example `"identifier"`). Catch the
  operation's errors, `PathSecurityError` (as `"Security error: ..."`) and a
  final `Exception` (as `"Unexpected error: ..."`).
- **Accept `registry_path: Optional[str] = None`** as the last parameter and
  resolve it with the module's `_get_registry_path` helper. The server injects
  the configured path when the caller omits it.
- **Docstring matters:** `tools/list` uses the function's docstring as the
  tool description shown to the LLM. Describe arguments and return shape.
- **Read vs write:** tools that only read go in the base `self._tools` dict
  (always registered). Tools that create, modify or delete anything, or change
  configuration, go in the `if not self.read_only:` block so `--read-only`
  hides them.
- **Destructive tools confirm first:** follow `delete_entity_tool`. With the
  default `force=False` it returns `success: False`,
  `confirmation_required: True` and a message, and does nothing; only
  `force=True` acts.
- **Git:** write tools accept `use_git: bool = True` and pass it through to the
  operation, reporting `git_committed` in the result.
- **Python keywords:** if an argument name clashes with a Python keyword, remap
  it in `MCPServer._handle_call_tool` as is done for `property` to
  `property_name`.

## Steps

1. Add or update the operation in `src/hxc/core/operations/` if needed (see
   the `add-cli-command` skill for the operation pattern).
2. Write `<name>_tool(...)` in `src/hxc/mcp/tools.py` next to related tools.
3. Import it in `src/hxc/mcp/server.py` and register it under its public name
   (without the `_tool` suffix) in the read or write group.
4. Add its input schema to `_get_tool_schema` (`type`, `properties` with
   descriptions, `required`). A missing entry silently falls back to an empty
   schema, which leaves the LLM guessing.
5. Update the "Available Tools" table in `README.md` (name, Read/Write,
   description).
6. Tests:
   - Behavior of the tool function in `tests/mcp/test_tools_<area>.py`,
     including error results and path-escape attempts, using the
     `temp_registry`, `git_registry` and `git_env` fixtures from
     `tests/mcp/conftest.py`.
   - Server wiring: the tool appears in `tools/list` with its schema, and a
     `tools/call` request returns the JSON-encoded result.
   - For write tools, assert they are absent when
     `MCPServer(registry_path, read_only=True)` (see the read-only tests in
     `tests/mcp/test_tools_registry.py`).
7. Verify: `black` and `isort` on touched files, full `pytest`, and
   `hxc mcp --capabilities --registry <a test registry>` to see the tool list,
   plus the same with `--read-only` for write tools.
8. Commit (`feat: add <name> MCP tool`) and open the PR into `develop`.
