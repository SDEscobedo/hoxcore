# AGENTS.md

Guidance for AI coding agents (Claude Code, Codex, Cursor, Copilot and similar)
working in this repository. Humans should start with [README.md](README.md) and
[CONTRIBUTING.md](CONTRIBUTING.md); this file restates the parts an agent needs
and adds the conventions that are only visible in the code.

## Project at a glance

HoxCore (`hoxcore` on PyPI, CLI `hxc`) is a meta-manager: a file-based registry
of organizational entities stored as YAML files, with a CLI and an MCP server
on top of one shared core.

- Language: Python, `requires-python = ">=3.8"` (CI runs 3.11).
- Packaging: setuptools via `pyproject.toml`, `src/` layout.
- Runtime dependency: `pyyaml` only. Optional extras: `dev`, `mcp`.
- Entry points: `hxc = hxc.cli:main`, `hxc-mcp = hxc.mcp.server:main`.
- Entity types in code: `program`, `project`, `mission`, `action`
  (see `src/hxc/core/enums.py`). The README calls actions "Activities".

## Setup and commands

```bash
git checkout develop
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -e ".[dev]"             # add ,mcp for the optional MCP SDK
```

| Task | Command |
|---|---|
| Run the full test suite (what CI runs) | `pytest` |
| Run one file / one test | `pytest tests/commands/test_delete.py` / `pytest tests/commands/test_delete.py::test_name` |
| Format changed files | `black <files>` then `isort <files>` |
| Check formatting of changed files | `black --check <files>` and `isort --check-only <files>` |
| Smoke-test the CLI | `hxc --version`, `hxc --help`, `hxc <command> --help` |
| Inspect the MCP server | `hxc mcp --capabilities` |

Notes that save time:

- `pytest` options come from `[tool.pytest.ini_options]` in `pyproject.toml`
  (`-v --strict-markers --tb=short`, `testpaths = ["tests"]`). Only the markers
  `mcp`, `integration` and `unit` are registered; an unregistered marker fails
  the run.
- The suite needs `git` on `PATH`. Tests create throwaway registries and git
  repos under `tmp_path` and set the git author through fixtures (`git_env` in
  `tests/mcp/conftest.py`), so no global git identity is needed.
- The whole suite takes well under a minute; run it all before opening a PR.
- `black`, `isort`, `flake8` and `mypy` are configured in `pyproject.toml`, but
  CI does not enforce them and the existing tree is not fully clean under
  `flake8` or `mypy`. Run `black` and `isort` on the files you touch (as
  CONTRIBUTING asks). Do not reformat or "fix" untouched files: it buries the
  real change in noise.

## Repository layout

```
src/hxc/
  cli.py                 # argparse entry point; discovers and dispatches commands
  commands/              # CLI layer: one module per `hxc` subcommand
    base.py              # BaseCommand (register_subparser / execute)
    __init__.py          # @register_command registry + auto-discovery
    cmd_list.py          # the `list` command (file name avoids shadowing `list`)
  core/
    enums.py             # EntityType, EntityStatus, OutputFormat, SortField
    config.py            # ~/.hxc/config.json (user config, e.g. registry path)
    operations/          # shared business logic used by BOTH the CLI and MCP
  mcp/
    server.py            # MCPServer: tool/resource/prompt registration, JSON schemas
    tools.py             # MCP tool functions (*_tool) wrapping core operations
    resources.py         # hxc:// resources
    prompts.py           # MCP prompts
  utils/
    path_security.py     # resolve_safe_path & friends: keep paths inside the registry
    git.py               # git helpers and structured commit messages for registry changes
    helpers.py           # registry discovery (get_project_root), logging
  indexing.py            # deterministic snapshot indexing (build_index)
tests/
  commands/              # CLI tests, one file per command
  core/operations/       # operation tests, one file per operation
  mcp/                   # MCP server/tool tests; shared fixtures in conftest.py
  utils/, test_cli.py, test_indexing.py
standards/               # example entity model definition
docs/                    # static GitHub Pages site (HTML), deployed from master
.github/workflows/       # publish-develop.yml, publish.yml, deploy-docs.yml
```

## Architecture rules

- **Business logic lives in `src/hxc/core/operations/`.** CLI commands and MCP
  tools are thin adapters over the same operation classes, so both entry points
  behave identically. When you change behavior, change the operation and keep
  both adapters in step.
- **CLI commands** subclass `BaseCommand`, are decorated with
  `@register_command`, and implement `register_subparser` and `execute`.
  `execute` returns an `int` exit code and prints user-facing messages (the
  existing style uses ✅ / ❌ / ⚠️ prefixes). Modules in `src/hxc/commands/`
  are auto-discovered, so a new file there is a new command.
- **MCP tools** return a `dict` with a `success` boolean and never raise to the
  caller; errors go in an `error` string. Write tools are registered only when
  the server is not `read_only`. Destructive tools use the two-step
  confirmation pattern (`force=False` returns `confirmation_required`).
- **Registry resolution** follows the same order everywhere: explicit
  `--registry` / `registry_path`, then the configured path
  (`RegistryCommand.get_registry_path()`), then `get_project_root()`.
- **Path security:** any path built from user input must go through
  `hxc.utils.path_security` (`resolve_safe_path`, `get_safe_entity_path`) and
  `PathSecurityError` must be handled.
- **Git integration:** create/edit/delete operations commit to the *registry's*
  git repo through `hxc.utils.git.commit_entity_change`, and degrade gracefully
  when git or a repo is missing. Keep `--no-commit` / `use_git=False` working.

## Code conventions

- Stay compatible with Python 3.8: use `typing.List`, `Dict`, `Optional`, not
  `list[str]` or `X | None`; no `match` statements.
- Code must work on Linux, macOS and Windows (CI tests all three). Use
  `pathlib`, don't assume `/` separators or LF line endings, and remember that
  git marks object files read-only on Windows (see `tests/conftest.py`).
- `black` (line length 88, target py38) and `isort` (profile `black`).
- Type hints and docstrings on public functions, matching the surrounding code.
- Never edit the version by hand: `version` in `pyproject.toml`,
  `__version__` in `src/hxc/__init__.py` and `docs/js/version.js` are bumped by
  `publish.yml` on `master`. That is why `develop` can show an older version
  than `master`. Leave `src/hxc/__init__.py` formatting alone, since the
  release workflow edits that line with `sed`.

## Tests

- Every behavior change comes with tests in the matching place:
  `tests/core/operations/test_<op>.py` for operation logic,
  `tests/commands/test_<cmd>.py` for CLI behavior, `tests/mcp/test_tools_<op>.py`
  and `tests/mcp/test_server.py` for MCP.
- Build registries in `tmp_path` (or the existing fixtures); never touch the
  user's real `~/.hxc` config or a real registry. Patch
  `RegistryCommand.get_registry_path` or pass an explicit path, as existing
  tests do.
- `pytest` must pass in full before a PR is opened.

## Git flow (mandatory for agents)

This project uses a develop/master flow and its CI publishes packages, so the
branch rules matter:

- `develop` is the integration branch. A push to `develop` that touches
  `src/**`, `pyproject.toml` or `setup.py` runs the tests on three OSes and
  publishes a dev build to TestPyPI.
- `master` is production. A push to `master` that touches the same paths bumps
  the version, tags, creates a GitHub Release and publishes to PyPI. Changes
  under `docs/**` on `master` redeploy the GitHub Pages site.
- **Never push to `master` or `develop`, never force-push them, and never merge
  into them yourself.** All work lands through a pull request into `develop`
  that a maintainer reviews and merges. Releases (`develop` → `master`) are the
  maintainer's job.
- Branch from an up-to-date `develop`. Use the prefixes seen in the history:
  `feature/<short-name>` for new work and `fix/<short-name>` for bug fixes
  (for example `feature/S4-03-snapshot-index`,
  `fix/snapshot-windows-line-endings`).
- Commit messages follow Conventional Commits as in recent history: `feat:`,
  `fix:`, `test:`, `docs:`, `chore:` (scopes allowed, e.g. `fix(docs):`).
  Do not use `[skip ci]`; that marker is reserved for the release bot.
- Open the PR against `develop` (the repository default branch is `master`, so
  set the base explicitly).
- Do not modify `.github/workflows/` unless the task is explicitly about CI.

The step-by-step version is in `.claude/skills/git-flow-pr/SKILL.md`.

## Agent skills

Reusable, task-specific playbooks live in `.claude/skills/<name>/SKILL.md`
(the Agent Skills format: YAML front matter with `name` and `description`,
then Markdown instructions). Claude Code loads them automatically; other agents
can read them as plain Markdown.

| Skill | Use it when |
|---|---|
| [`git-flow-pr`](.claude/skills/git-flow-pr/SKILL.md) | Starting any change, committing, and opening a PR into `develop` |
| [`add-cli-command`](.claude/skills/add-cli-command/SKILL.md) | Adding a new `hxc` subcommand |
| [`add-mcp-tool`](.claude/skills/add-mcp-tool/SKILL.md) | Adding or changing a tool exposed by the MCP server |
| [`change-entity-field`](.claude/skills/change-entity-field/SKILL.md) | Adding, renaming or changing an entity property |

## Security

Do not open public issues for vulnerabilities; see [SECURITY.md](SECURITY.md).
Never commit credentials, tokens or `.env` files.
