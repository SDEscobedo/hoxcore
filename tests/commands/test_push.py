from hxc.cli import main


def test_push_from_registry_subfolder_warns_about_uncommitted_changes(
    push_repositories, push_git, capsys
):
    local, remote = push_repositories
    registry = local / "registry"
    registry.mkdir()
    (registry / "draft.yml").write_text("draft")
    args = ["push", "--registry", str(registry)]

    assert main([*args, "--dry-run"]) == 0
    preview = capsys.readouterr().out
    assert "Would push 1 commit(s)" in preview
    assert "First change" in preview
    assert push_git(remote, "for-each-ref") == ""

    assert main(args) == 0
    output = capsys.readouterr().out
    assert "uncommitted changes" in output
    assert "Pushed 1 commit(s) from branch work/topic to backup/work/topic" in output
    assert push_git(remote, "ls-tree", "-r", "refs/heads/work/topic") == ""

    assert main(args) == 0
    assert "Nothing to push" in capsys.readouterr().out


def test_push_outside_git_and_missing_registry(tmp_path, capsys):
    assert main(["push", "--registry", str(tmp_path / "missing")]) == 1
    assert "directory does not exist" in capsys.readouterr().out
    assert main(["push", "--registry", str(tmp_path)]) == 1
    assert "not in a Git repository" in capsys.readouterr().out
