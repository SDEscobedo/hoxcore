import subprocess

import pytest

from hxc.core.operations import (
    PushOperation,
    PushOperationError,
    PushRemoteError,
    PushRepositoryError,
)


def test_preview_and_first_push(push_repositories, push_git):
    local, remote = push_repositories
    push_git(local, "commit", "--allow-empty", "-m", "Second change")
    operation = PushOperation(str(local))
    git_files = {
        path.relative_to(local): path.read_bytes()
        for path in (local / ".git").rglob("*")
        if path.is_file()
    }

    preview = operation.push(dry_run=True)
    assert preview.count == 2
    assert preview.subjects == ["Second change", "First change"]
    assert {
        path.relative_to(local): path.read_bytes()
        for path in (local / ".git").rglob("*")
        if path.is_file()
    } == git_files
    assert push_git(remote, "for-each-ref") == ""

    result = operation.push()
    assert (result.count, result.remote, result.remote_branch) == (
        2,
        "backup",
        "work/topic",
    )
    assert push_git(local, "rev-parse", "@{upstream}") == push_git(
        remote, "rev-parse", "refs/heads/work/topic"
    )
    assert operation.push().count == 0


def test_only_current_branch_goes_to_named_upstream(push_repositories, push_git):
    local, remote = push_repositories
    push_git(local, "push", "-u", "backup", "HEAD:refs/heads/published")
    push_git(local, "commit", "--allow-empty", "-m", "Pending")
    push_git(local, "config", "branch.work/topic.pushRemote", "other")
    push_git(local, "config", "remote.backup.mirror", "true")
    push_git(local, "config", "remote.backup.push", "refs/heads/*:refs/heads/*")
    push_git(local, "config", "push.default", "matching")
    push_git(local, "config", "push.followTags", "true")
    push_git(local, "branch", "other-branch")
    push_git(local, "tag", "-a", "v1", "-m", "Test tag")

    result = PushOperation(str(local)).push()
    assert (result.count, result.remote, result.remote_branch) == (
        1,
        "backup",
        "published",
    )
    assert (
        push_git(remote, "for-each-ref", "--format=%(refname)")
        == "refs/heads/published"
    )
    assert push_git(remote, "rev-parse", "refs/heads/published") == push_git(
        local, "rev-parse", "HEAD"
    )


def test_live_remote_divergence_with_stale_tracking(push_repositories, push_git):
    local, remote = push_repositories
    operation = PushOperation(str(local))
    operation.push()
    initial = push_git(local, "rev-parse", "HEAD")
    push_git(remote, "symbolic-ref", "HEAD", "refs/heads/work/topic")
    peer = local.parent / "peer"
    push_git(local, "clone", str(remote), str(peer))
    push_git(peer, "commit", "--allow-empty", "-m", "Remote change")
    push_git(peer, "push")
    push_git(local, "commit", "--allow-empty", "-m", "Local change")
    assert push_git(local, "rev-parse", "@{upstream}") == initial

    for dry_run in (True, False):
        with pytest.raises(PushRemoteError, match="remote branch has commits"):
            operation.push(dry_run=dry_run)
    assert push_git(remote, "log", "-1", "--format=%s") == "Remote change"


def test_remote_changes_between_inspection_and_push(
    push_repositories, push_git, monkeypatch
):
    local, remote = push_repositories
    operation = PushOperation(str(local))
    operation.push()
    push_git(remote, "symbolic-ref", "HEAD", "refs/heads/work/topic")
    peer = local.parent / "peer"
    push_git(local, "clone", str(remote), str(peer))
    push_git(peer, "commit", "--allow-empty", "-m", "Remote change")
    push_git(local, "commit", "--allow-empty", "-m", "Local change")
    git = operation._git

    def advance_remote(*args, **kwargs):
        if "push" in args and "--porcelain" in args:
            push_git(peer, "push")
        return git(*args, **kwargs)

    monkeypatch.setattr(operation, "_git", advance_remote)
    with pytest.raises(PushRemoteError, match="remote branch has commits"):
        operation.push()


def test_detached_and_unborn_branch(push_repositories, push_git):
    local, _ = push_repositories
    operation = PushOperation(str(local))
    push_git(local, "checkout", "--detach")
    with pytest.raises(PushRepositoryError, match="HEAD is detached"):
        operation.push()
    push_git(local, "symbolic-ref", "HEAD", "refs/heads/unborn")
    with pytest.raises(PushRepositoryError, match="branch has no commits"):
        operation.push()


def test_remote_selection_errors(push_repositories, push_git):
    local, remote = push_repositories
    operation = PushOperation(str(local))
    push_git(local, "remote", "add", "second", str(remote))
    with pytest.raises(PushRemoteError, match="backup, second"):
        operation.push()
    push_git(local, "remote", "remove", "second")
    push_git(local, "remote", "remove", "backup")
    with pytest.raises(PushRemoteError, match="no Git remote"):
        operation.push()


def test_preview_uses_push_url_and_existing_untracked_remote_branch(
    push_repositories, push_git
):
    local, remote = push_repositories
    push_git(local, "remote", "set-url", "--push", "backup", str(remote))
    push_git(local, "remote", "set-url", "backup", str(local / "missing"))
    push_git(local, "push", "backup", "HEAD:refs/heads/work/topic")
    push_git(local, "update-ref", "-d", "refs/remotes/backup/work/topic")
    operation = PushOperation(str(local))
    assert operation.push(dry_run=True).count == 0
    assert operation.push().count == 0
    assert push_git(local, "config", "branch.work/topic.remote") == "backup"


@pytest.mark.parametrize(
    ("diagnostic", "message"),
    [
        ("Authentication failed", "Authentication failed"),
        ("Could not resolve host", "Network unavailable"),
    ],
)
def test_remote_errors_are_classified_and_credentials_hidden(
    push_repositories, monkeypatch, diagnostic, message
):
    local, _ = push_repositories
    operation = PushOperation(str(local))
    git = operation._git

    def fail_remote(*args):
        if args[:2] == ("ls-remote", "--refs"):
            return subprocess.CompletedProcess(
                args,
                128,
                "",
                f"fatal: {diagnostic} for https://user:secret@example.test",
            )
        return git(*args)

    monkeypatch.setattr(operation, "_git", fail_remote)
    with pytest.raises(PushRemoteError, match=message) as failure:
        operation.push()
    assert "secret" not in str(failure.value)


@pytest.mark.parametrize("custom_ssh", ["GIT_SSH_COMMAND", "core.sshCommand"])
def test_noninteractive_environment_and_timeout(
    push_repositories, push_git, monkeypatch, custom_ssh
):
    local, _ = push_repositories
    if custom_ssh == "GIT_SSH_COMMAND":
        monkeypatch.setenv(custom_ssh, "ssh -F custom-config")
    else:
        monkeypatch.delenv("GIT_SSH_COMMAND", raising=False)
        push_git(local, "config", custom_ssh, "ssh -F custom-config")
    operation = PushOperation(str(local))
    operation._configure_ssh()

    def timeout(args, **kwargs):
        env = kwargs["env"]
        assert env["GIT_SSH_COMMAND"] == "ssh -F custom-config -o BatchMode=yes"
        assert env["LC_ALL"] == "C"
        assert env["GIT_TERMINAL_PROMPT"] == "0"
        assert env["GIT_ASKPASS"] == ""
        assert env["SSH_ASKPASS_REQUIRE"] == "never"
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert kwargs["timeout"] == 30
        raise subprocess.TimeoutExpired(args, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(PushOperationError, match="Git timed out after 30 seconds"):
        operation.push()


@pytest.mark.parametrize("times_out", [True, False])
def test_push_failure_guidance(push_repositories, monkeypatch, times_out):
    local, _ = push_repositories
    run = subprocess.run

    def fail_push(args, **kwargs):
        if "push" in args and "--porcelain" in args:
            assert kwargs["timeout"] == 300
            if times_out:
                raise subprocess.TimeoutExpired(args, kwargs["timeout"])
            kwargs["stderr"].write(
                b"hook declined push to https://user:secret@example.test\n"
            )
            return subprocess.CompletedProcess(args, 1)
        assert kwargs["timeout"] == 30
        return run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", fail_push)
    operation = PushOperation(str(local))
    if times_out:
        with pytest.raises(
            PushOperationError, match="Git timed out after 300 seconds"
        ) as failure:
            operation.push()
        assert "may or may not have received the commits" in str(failure.value)
        assert "Run `hxc push --dry-run` to check." in str(failure.value)
    else:
        with pytest.raises(PushRemoteError, match="Git could not complete") as failure:
            operation.push()
        assert "Run `git push` in the registry folder to see the details." in str(
            failure.value
        )
        assert "hook declined" not in str(failure.value)
        assert "secret" not in str(failure.value)
