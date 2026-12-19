---
name: add-cli-command
description: Add a new `hxc` subcommand to HoxCore the way existing commands are built, with its shared core operation, CLI adapter, tests and docs. Use when asked to add or substantially rework a CLI command.
---

# Adding an `hxc` CLI command

Work on a `feature/` branch from `develop` (see the `git-flow-pr` skill).

## How commands are wired

- `src/hxc/cli.py` builds the argparse parser. It calls
  `get_available_commands()` from `src/hxc/commands/__init__.py`, which imports
  every module in `src/hxc/commands/` (except `base`) so their
  `@register_command` decorators run. A new module there is picked up with no
  other registration step.
- Each command is a `BaseCommand` subclass (`src/hxc/commands/base.py`) with
  class attributes `name` and `help` and two classmethods:
  `register_subparser(cls, subparsers)` and `execute(cls, args) -> int`.
- If the module name would shadow a builtin, prefix it (the `list` command
  lives in `cmd_list.py`); the command name comes from `name`, not the file.

## Steps

1. **Put the logic in a core operation** if the command does more than
   formatting output. Add `src/hxc/core/operations/<op>.py` with an
   `<Op>Operation` class taking `registry_path`, plus an `<Op>OperationError`
   base exception and specific subclasses. Export them from
   `src/hxc/core/operations/__init__.py` (import and `__all__`). Use
   `hxc.utils.path_security.resolve_safe_path` for every path derived from
   input, and `hxc.utils.git.commit_entity_change` if the command modifies
   entities (with a way to skip committing).
2. **Add the CLI adapter** in `src/hxc/commands/<name>.py`, modelled on an
   existing command such as `delete.py`:

   ```python
   from hxc.commands import register_command
   from hxc.commands.base import BaseCommand


   @register_command
   class FooCommand(BaseCommand):
       name = "foo"
       help = "One-line help shown in `hxc --help`"

       @classmethod
       def register_subparser(cls, subparsers):
           parser = super().register_subparser(subparsers)
           parser.add_argument(
               "--registry",
               help="Path to registry (defaults to current or configured registry)",
           )
           return parser

       @classmethod
       def execute(cls, args):
           ...
           return 0
   ```

   - Resolve the registry in the usual order: `args.registry`, then
     `RegistryCommand.get_registry_path()`, then
     `hxc.utils.helpers.get_project_root()`.
   - Catch the operation's exceptions and `PathSecurityError`, print a clear
     message (existing commands prefix errors with ❌, success with ✅,
     warnings with ⚠️) and return `1`; return `0` on success. Don't let
     exceptions escape `execute`.
   - Reuse `EntityType`, `EntityStatus`, `OutputFormat` and `SortField` from
     `hxc.core.enums` for choices and validation instead of new string lists.
3. **Decide on MCP parity.** If an LLM should be able to do the same thing,
   add a matching tool with the `add-mcp-tool` skill, calling the same
   operation.
4. **Tests:**
   - `tests/core/operations/test_<op>.py` for the operation.
   - `tests/commands/test_<name>.py` for the command. Existing tests call
     `hxc.cli.main([...])` and assert on the exit code and printed output, with
     registries built in `tmp_path`; patch
     `RegistryCommand.get_registry_path` instead of touching `~/.hxc`.
   - Cover the error paths (missing registry, bad input, path escape attempts).
5. **Docs:** add the command to the "Available Commands" table and the usage
   examples in `README.md`. The static site page `docs/cli-reference.html` can
   be updated in the same PR; it is only deployed when `docs/**` reaches
   `master`.
6. **Verify:** `black` and `isort` on the files you touched, `pytest` for the
   full suite, and a manual check such as `hxc foo --help`.
7. Commit (`feat: add hxc foo command`, `test: ...`) and open the PR into
   `develop` per `git-flow-pr`.
