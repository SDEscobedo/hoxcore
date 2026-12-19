from hxc.cli import main
from hxc.mcp.tools import push_registry_tool


def test_cli_mcp_parity(push_repositories, capsys):
    local, _ = push_repositories
    registry = str(local)
    args = ["push", "--registry", registry]

    preview = push_registry_tool(dry_run=True, registry_path=registry)
    assert preview["success"]
    assert preview["count"] == 1
    assert preview["subjects"] == ["First change"]
    assert main([*args, "--dry-run"]) == 0
    output = capsys.readouterr().out
    assert preview["message"] in output
    assert preview["subjects"][0] in output

    result = push_registry_tool(registry_path=registry)
    assert result["success"]
    assert result["count"] == 1
    assert result["remote_branch"] == "work/topic"
    assert main(args) == 0
    assert "Nothing to push" in capsys.readouterr().out


def test_push_registry_error(tmp_path, capsys):
    registry = str(tmp_path)
    result = push_registry_tool(registry_path=registry)
    assert result["success"] is False
    assert "not in a Git repository" in result["error"]
    assert main(["push", "--registry", registry]) == 1
    assert result["error"] in capsys.readouterr().out
