import os
import shutil
import stat
import sys
from pathlib import Path

import pytest

# Add the src directory to the Python path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


def _remove_readonly(func, path, excinfo):
    """
    Error handler for shutil.rmtree on Windows.

    Git marks object files inside .git/objects/ as read-only after writing
    them. On Windows, shutil.rmtree cannot delete read-only files, so pytest's
    tmp_path teardown raises PermissionError: [WinError 5].

    This handler clears the read-only bit and retries the failed operation.
    """
    os.chmod(path, stat.S_IWRITE)
    func(path)


@pytest.fixture(autouse=True)
def _patch_tmp_path_cleanup(tmp_path_factory, monkeypatch):
    """
    Ensure temporary directories are removed safely on all platforms.

    Replaces shutil.rmtree with a version that always passes the
    _remove_readonly error handler, preventing PermissionError failures
    during teardown on Windows when .git directories are present.
    """
    original_rmtree = shutil.rmtree

    def safe_rmtree(path, ignore_errors=False, onerror=None, **kwargs):
        # If the caller already supplied an error handler, respect it.
        # Otherwise inject our read-only fix so Windows .git cleanup works.
        if onerror is None and not ignore_errors:
            onerror = _remove_readonly
        return original_rmtree(
            path, ignore_errors=ignore_errors, onerror=onerror, **kwargs
        )

    monkeypatch.setattr(shutil, "rmtree", safe_rmtree)


@pytest.fixture
def push_git(monkeypatch):
    """Run Git with isolated configuration for push tests."""
    import subprocess

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for role in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv(f"GIT_{role}_NAME", "Push Test")
        monkeypatch.setenv(f"GIT_{role}_EMAIL", "push@example.test")

    def git(path, *args):
        return subprocess.check_output(
            ["git", "-C", str(path), *args], text=True
        ).strip()

    return git


@pytest.fixture
def push_repositories(tmp_path, push_git):
    """Create a work tree on a custom branch and an empty bare remote."""
    local = tmp_path / "local"
    remote = tmp_path / "remote.git"
    local.mkdir()
    remote.mkdir()
    push_git(local, "init")
    push_git(local, "symbolic-ref", "HEAD", "refs/heads/work/topic")
    push_git(local, "commit", "--allow-empty", "-m", "First change")
    push_git(remote, "init", "--bare")
    push_git(local, "remote", "add", "backup", str(remote))
    return local, remote
