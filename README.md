# HoxCore

<p align="center">
    <img src="https://raw.githubusercontent.com/SDEscobedo/hoxcore/refs/heads/master/images/hoxcore_logo.svg" alt="Hoxcore" width="400">
</p>


## What is HoxCore?

HoxCore is a **meta-manager** — a low-level tool that centralizes the core metadata of organizational objects into a single, unified registry. Rather than managing execution or visualization directly, HoxCore acts as the foundational layer that independent software can build upon.

### Organizational Object Types

HoxCore handles four categories of objects:

| Type | Orientation | Description |
|---|---|---|
| **Projects** | Goal-oriented | Has a defined finalization point; decoupled from execution |
| **Missions** | Event-oriented | Linked to execution; tied to a specific occurrence or execution window |
| **Activities** | Action-oriented | No definite end; represents indefinite, ongoing progression |
| **Programs** | Container | Groups and organizes Projects, Missions, and/or Activities |

### Design Philosophy

HoxCore is intentionally minimal and low-level. It owns the metadata — everything else is up to you. Independent tools can be built on top of HoxCore for visualization, reporting, dashboards, or richer management interfaces, all reading from the same single source of truth.

## Installation

### From PyPI

```bash
pip install hoxcore
```

### For Development

```bash
# Clone the repository
git clone https://github.com/SDEscobedo/hoxcore
cd hoxcore

# Create a virtual environment (optional but recommended)
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install in development mode
pip install -e .
```

## Usage

HoxCore manages your projects using a simple file-based system. It operates on a **Registry** (a directory on your disk) that holds various **Entities** (Programs, Projects, Missions, or Actions) stored as individual files. This mental model allows you to maintain full control over your data while using simple CLI commands to organize your workflow.

### Available Commands

| Command | Description |
| :--- | :--- |
| `init` | Initialize a new registry |
| `create` | Create a new entity (project, program, mission, action) |
| `list` | List entities with optional filters |
| `show` | Show full details of a specific entity |
| `get` | Get a specific property from an entity |
| `edit` | Edit properties of an entity |
| `delete` | Delete an entity from the registry |
| `push` | Push the registry repository’s current Git branch |
| `validate` | Validate registry integrity |
| `registry` | Manage registry location |
| `mcp` | Start the MCP server for LLM access |

### Quick Start Guide

#### 1. Initialize a Registry

Set up your first registry to start storing entities.

```bash
# Initialize a registry in the current directory
hxc init

# Initialize in a specific directory
hxc init ~/my-registry

# Initialize without git integration
hxc init --no-git
```

#### 2. Create Entities
   
Add projects, programs, missions, or actions to your registry.

```bash
# Create a basic project
hxc create project "My First Project"

# Create a project with a description, tags, and due date
hxc create project "API Redesign" --description "Redesign the public API" --tags backend api --due-date 2025-06-01

# Create a program (container for projects)
hxc create program "Q2 Initiatives"

# Create a mission (execution-oriented, time-bound)
hxc create mission "Deploy v2.0"

# Create an action (ongoing, no end date)
hxc create action "Monitor system health"
```
#### 3.  List and Inspect
   
View your registry content and drill down into details.

```bash
# List all projects
hxc list project

# List all entities in the registry
hxc list all

# Filter by status or tag
hxc list project --status active
hxc list project --tag backend

# Show full details of a specific entity
hxc show <uid>

# Get a specific property
hxc get <uid> status
```

#### 4. Edit and Delete
   
Update or remove entities as your tasks progress.

```bash
# Change status or add a tag
hxc edit <uid> --set-status completed
hxc edit <uid> --add-tag backend

# Set a new due date
hxc edit <uid> --set-due-date 2025-06-01

# Delete an entity (prompts for confirmation)
hxc delete <uid>

# Delete immediately without prompt
hxc delete <uid> --force

# Prevent automatic commit after deletion
hxc delete <uid> --no-commit
```

#### Push Registry Commits

```bash
hxc push --dry-run
hxc push --registry ~/registries/work
```

Dry run queries the push destination for the current branch tip and lists pending
commit subjects without updating either repository. Push publishes the entire
current branch, including commits outside the registry folder when the registry
is inside a larger repository. With no upstream, it uses the sole configured
remote and sets the upstream. Uncommitted changes trigger a warning. Push
stops if the remote has commits missing locally and runs without prompting for
credentials.

**Getting Help**

If you need more information about a specific command or general flags:

```bash
# General help
hxc --help

# Command-specific help
hxc create --help
hxc list --help
```

---

## MCP Server (Model Context Protocol)

HoxCore includes a built-in MCP server that exposes registry functionality to LLMs through a standardized interface. This allows AI assistants (like Claude) to interact with your HoxCore registries directly.

### Starting the Server

```bash
# Start with the default or configured registry
hxc mcp

# Start with a specific registry path
hxc mcp --registry /path/to/your/registry

# Specify transport (currently only stdio is supported)
hxc mcp --transport stdio

# Show server capabilities (tools, resources, prompts) without starting
hxc mcp --capabilities

# Start in read-only mode — write tools are not exposed to the LLM
hxc mcp --read-only
```
You can also start the server programmatically:

```python
from hxc.mcp.server import create_server

# Normal mode (all tools)
server = create_server(registry_path="/path/to/registry")
server.run_stdio()

# Read-only mode (write tools omitted)
server = create_server(registry_path="/path/to/registry", read_only=True)
server.run_stdio()
```

### Connecting to Claude (or other MCP-compatible clients)

Add HoxCore to your MCP client configuration. For Claude Desktop, update your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "hoxcore": {
      "command": "hxc",
      "args": ["mcp", "--registry", "/path/to/your/registry"]
    }
  }
}
```
To restrict the assistant to read-only access, add `"--read-only"` to the args list:

```json
{
  "mcpServers": {
    "hoxcore": {
      "command": "hxc",
      "args": ["mcp", "--registry", "/path/to/your/registry", "--read-only"]
    }
  }
}
```

### Available Tools

The MCP server exposes tools that an LLM can call. Start with `--read-only` to expose only read tools.
 
| Tool | Type | Description |
|---|---|---|
| `list_entities` | Read | List entities in the registry, with optional filters for type, status, tags, category, and parent |
| `get_entity` | Read | Retrieve a specific entity by its ID or UID |
| `search_entities` | Read | Full-text search across entity titles and descriptions |
| `get_entity_property` | Read | Fetch a specific property from an entity, with support for list indexing and key filtering |
| `create_entity` | Write | Create a new entity (program, project, mission, or action) in the registry |
| `edit_entity` | Write | Update scalar fields or incrementally add/remove tags on an existing entity |
| `delete_entity` | Write | Delete an entity; requires a two-step confirmation (`force=false` first, then `force=true`) |
| `push_registry` | Write | Push the current Git branch, or list pending commits with `dry_run: true` |

### Available Resources

Resources are accessible via `hxc://` URIs:

| URI | Description |
|---|---|
| `hxc://entity/{identifier}` | A specific entity by ID or UID (YAML) |
| `hxc://entities/{type}` | All entities of a given type (JSON) |
| `hxc://hierarchy/{identifier}` | Entity hierarchy and relationships (JSON) |
| `hxc://registry/stats` | Registry statistics and overview (JSON) |
| `hxc://search?q={query}` | Search results for a query (JSON) |

### Extending the Server

You can register custom tools, resources, and prompts at runtime:

```python
from hxc.mcp.server import create_server

server = create_server()

# Register a custom tool
def my_tool(registry_path=None, **kwargs):
    """My custom tool description."""
    return {"result": "..."}

server.register_tool("my_tool", my_tool)

# Register a custom prompt
server.register_prompt({
    "name": "my_prompt",
    "description": "A helpful prompt template",
    "arguments": [
        {"name": "context", "description": "Context for the prompt", "required": True}
    ]
})

server.run_stdio()
```

---

## Contributing

Contributions are welcome! Please see [CONTRIBUTING](CONTRIBUTING.md) for details on our development workflow, including branch naming and test requirements.


## Deterministic snapshot indexing

`from hxc.indexing import build_index` extracts a complete mapping of relative
canonical file names to bytes without filesystem, Git, SQLite or SaaS database
access. Use `build_index(files, index_model_version=1, format_version=1)`. The
returned `IndexSnapshot` exposes normalized entities/relationships, explicit
versions, bounded structured diagnostics and `valid`; `to_dict()` is JSON-compatible.
Identical bytes/versions give identical output independent of mapping order.
Invalid snapshots have no partial entity/relationship result. Version mismatches
are explicit diagnostic failures, never an implicit model fallback.

Limits: 128 files, 128 KiB/file, 1 MiB total, YAML depth 16 / 10,000 events per
file, no aliases or duplicate/non-string keys, JSON-compatible values only.
Diagnostics are capped at 100 entries with 256-character messages. The native
`.gitignore` entry accepts either LF or CRLF line endings; additional ignore rules
remain unsupported. `index.db` is
not canonical content and is rejected. Diagnostics can contain domain values;
applications must not log them as sanitized telemetry. Returned dictionaries are
detached from the input, but callers should treat the result as a snapshot.

This API reuses `ValidateOperation.validate_entities` domain rules. Core preserves
its warning behavior for unresolved related links; closed references, reciprocal
hierarchy, organization permissions and current-actor checks remain application
policy. Native CLI initialization/operations retain their isolated SQLite behavior;
this additive API does not remove or disable an index used by existing commands.
