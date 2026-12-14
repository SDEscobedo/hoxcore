---
name: change-entity-field
description: Add, rename, remove or change the meaning of a property on HoxCore entities (programs, projects, missions, actions) and update every place that knows the field list. Use when asked for a new entity property, a new status or type value, or a change to how an existing field is validated, edited or displayed.
---

# Changing an entity field

Entity properties are not defined in one schema. Several modules keep their own
list of known fields, and they must stay in agreement or the CLI and MCP
server will disagree (for example `hxc get` rejecting a field that
`hxc edit` can set). Work on a `feature/` branch from `develop` (see the
`git-flow-pr` skill).

## 1. Find every place that knows the field

Pick an existing field of the same kind (scalar such as `due_date`, list such
as `related`, or list-of-dicts such as `repositories`) and search for it:

```bash
grep -rn '"due_date"' src/ standards/
grep -rn '"related"' src/ standards/
```

On the current code that search covers these places; check them all:

| Concern | Location |
|---|---|
| Allowed values for `type` / `status` | `src/hxc/core/enums.py` (`EntityType`, `EntityStatus`); `SortField` for sortable fields |
| Creation (`hxc create`, `create_entity`) | `CreateOperation.create_entity` in `src/hxc/core/operations/create.py`, `src/hxc/commands/create.py` |
| Editing | `src/hxc/core/operations/edit.py` (e.g. `scalar_mappings`), `SCALAR_FIELDS` / `LIST_FIELDS` / `COMPLEX_FIELDS` in `src/hxc/commands/edit.py` |
| Reading a single property | `SCALAR_PROPERTIES` / `LIST_PROPERTIES` / `COMPLEX_PROPERTIES` in `src/hxc/core/operations/get.py`, and the field lists in `src/hxc/commands/get.py` |
| Display | field lists in `src/hxc/commands/show.py` |
| Listing, filtering, sorting | `src/hxc/core/operations/list.py`, `src/hxc/commands/cmd_list.py` |
| Validation | `src/hxc/core/operations/validate.py` (`REQUIRED_FIELDS`, status and relationship checks) |
| Snapshot indexing | `src/hxc/indexing.py` (relationship fields `parent`, `children`, `related`; reuses `ValidateOperation.validate_entities`) |
| MCP input schemas | `create_entity` / `edit_entity` entries in `MCPServer._get_tool_schema` (`src/hxc/mcp/server.py`) and the matching `*_tool` signatures in `src/hxc/mcp/tools.py` |
| Reference model | `standards/model_definition_example.yml` |
| User docs | `README.md`, and `docs/*.html` if the field is documented there |

Not every change touches every row; a display-only field may need only some of
them. Decide deliberately and mention in the PR which ones you left alone.

## 2. Keep compatibility

- Existing registries are plain YAML files on users' disks. A new field must be
  optional, and code must cope with files that lack it.
- Renaming or removing a field breaks existing registries; don't do it without
  an explicit request, and if asked, keep reading the old name.
- Changing what `hxc.indexing.build_index` emits can require bumping
  `INDEX_MODEL_VERSION` / `FORMAT_VERSION`; ask before changing those, because
  callers depend on explicit version mismatches.
- Edits made through the CLI and MCP must produce the same file content and the
  same git commit behavior.

## 3. Tests

Add or update tests next to each layer you touched:
`tests/core/operations/test_{create,edit,get,list,validate}.py`,
`tests/commands/test_<cmd>.py`, `tests/mcp/test_tools_<area>.py` and
`tests/test_indexing.py`. Include a registry file without the new field to
prove backward compatibility.

## 4. Verify and open the PR

`black` and `isort` on touched files, full `pytest`, then a quick manual run
in a scratch registry, for example:

```bash
hxc init /tmp/scratch-registry
hxc create project "Field test" --registry /tmp/scratch-registry
hxc show <uid-or-id> --registry /tmp/scratch-registry
```

Without a git identity configured, the scratch registry still works; `hxc`
reports that files were created but not committed.

Commit with `feat:` (new field) or `fix:` and open the PR into `develop`.
