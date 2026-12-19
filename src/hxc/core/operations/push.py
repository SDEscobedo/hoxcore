"""Push the Git branch containing a registry."""

import os
import shlex
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional, Tuple

from hxc.utils.path_security import resolve_safe_path


class PushOperationError(Exception):
    """A registry branch could not be inspected or published."""

    warning: Optional[str] = None


class PushRepositoryError(PushOperationError):
    """The registry has no publishable Git branch."""


class PushRemoteError(PushOperationError):
    """The remote could not accept the branch or could not be reached."""


@dataclass
class PushResult:
    """Result shared by the CLI and MCP tool."""

    branch: str
    remote: str
    remote_branch: str
    count: int
    subjects: List[str]
    dry_run: bool
    warning: Optional[str]

    @property
    def message(self) -> str:
        """Describe the branch and its destination."""
        destination = f"branch {self.branch} to {self.remote}/{self.remote_branch}"
        if not self.count:
            return (
                f"Nothing to push. Branch {self.branch} is up to date with "
                f"{self.remote}/{self.remote_branch}."
            )
        verb = "Would push" if self.dry_run else "Pushed"
        return f"{verb} {self.count} commit(s) from {destination}."


class PushOperation:
    """Inspect or push only the current branch of the registry's repository."""

    TIMEOUT = 30
    PUSH_TIMEOUT = 300

    def __init__(self, registry_path: str):
        self.path = resolve_safe_path(registry_path, ".")
        self.env = {
            **os.environ,
            "LC_ALL": "C",
            "LANGUAGE": "C",
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_ASKPASS": "",
            "SSH_ASKPASS": "",
            "SSH_ASKPASS_REQUIRE": "never",
            "GCM_INTERACTIVE": "never",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_NO_LAZY_FETCH": "1",
        }

        # Use the repository found from the registry, even when invoked by a Git hook.
        for name in (
            "GIT_DIR",
            "GIT_WORK_TREE",
            "GIT_COMMON_DIR",
            "GIT_INDEX_FILE",
            "GIT_OBJECT_DIRECTORY",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES",
            "GIT_NAMESPACE",
            "GIT_PREFIX",
            "GIT_IMPLICIT_WORK_TREE",
        ):
            self.env.pop(name, None)

    def _git(self, *args: str, push: bool = False) -> subprocess.CompletedProcess:
        timeout = self.PUSH_TIMEOUT if push else self.TIMEOUT
        # Files avoid waiting for descendants that inherit Git's output handles.
        try:
            with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as error:
                result = subprocess.run(
                    [
                        "git",
                        "-c",
                        "core.askPass=",
                        "-c",
                        "credential.interactive=false",
                        *args,
                    ],
                    cwd=self.path,
                    env=self.env,
                    stdin=subprocess.DEVNULL,
                    stdout=output,
                    stderr=error,
                    timeout=timeout,
                    start_new_session=os.name == "posix",
                )
                output.seek(0)
                error.seek(0)
                result.stdout = (
                    output.read()
                    .decode("utf-8", errors="replace")
                    .replace("\r\n", "\n")
                )
                result.stderr = (
                    error.read().decode("utf-8", errors="replace").replace("\r\n", "\n")
                )
                return result
        except subprocess.TimeoutExpired:
            message = f"Git timed out after {timeout} seconds."
            if push:
                message += (
                    " The remote may or may not have received the commits."
                    " Run `hxc push --dry-run` to check."
                )
            raise PushOperationError(message) from None
        except OSError:
            raise PushOperationError(
                "Could not run Git in the registry directory."
            ) from None

    def _config(self, key: str) -> List[str]:
        result = self._git("config", "--null", "--get-all", key)
        if result.returncode == 1:
            return []
        if result.returncode:
            raise PushOperationError("Could not read Git configuration.")
        return result.stdout[:-1].split("\0")

    def _configure_ssh(self) -> None:
        command = self.env.get("GIT_SSH_COMMAND")
        if command is None:
            configured = self._config("core.sshCommand")
            command = (
                configured[-1]
                if configured
                else shlex.quote(self.env.get("GIT_SSH", "ssh"))
            )
        variant = self.env.get("GIT_SSH_VARIANT")
        if variant is None:
            configured_variant = self._config("ssh.variant")
            variant = configured_variant[-1] if configured_variant else ""
        batch = (
            "-batch"
            if variant.lower() in {"plink", "putty", "tortoiseplink"}
            else "-o BatchMode=yes"
        )
        self.env["GIT_SSH_COMMAND"] = f"{command} {batch}"

    @staticmethod
    def _check_remote(result: subprocess.CompletedProcess) -> None:
        if not result.returncode:
            return
        # Classify Git diagnostics without returning URLs or helper output.
        diagnostic = (result.stderr + "\n" + result.stdout).lower()
        if any(
            marker in diagnostic
            for marker in (
                "(non-fast-forward)",
                "(fetch first)",
                "(stale info)",
            )
        ):
            raise PushRemoteError(
                "The remote branch has commits the local branch lacks."
            )
        if any(
            marker in diagnostic
            for marker in (
                "authentication failed",
                "permission denied",
                "could not read username",
                "could not read password",
                "terminal prompts disabled",
                "http 401",
                "http 403",
                "returned error: 401",
                "returned error: 403",
                "authorization failed",
                "publickey",
            )
        ):
            raise PushRemoteError(
                "Authentication failed or access was denied by the remote."
            )
        if any(
            marker in diagnostic
            for marker in (
                "could not resolve",
                "unable to resolve",
                "failed to connect",
                "couldn't connect",
                "connection refused",
                "connection timed out",
                "network is unreachable",
                "no route to host",
                "connection reset",
                "connection closed",
                "could not connect",
                "operation timed out",
            )
        ):
            raise PushRemoteError(
                "Network unavailable or the Git remote could not be reached."
            )
        raise PushRemoteError(
            "Git could not complete the operation on the remote."
            " Run `git push` in the registry folder to see the details."
        )

    def _destination(self, branch: str, branch_ref: str) -> Tuple[str, str, bool]:
        result = self._git("remote")
        if result.returncode:
            raise PushRemoteError("Could not list Git remotes.")
        remotes = result.stdout.splitlines()
        if not remotes:
            raise PushRemoteError("The registry repository has no Git remote.")
        upstream = self._config(f"branch.{branch}.remote")
        merge = self._config(f"branch.{branch}.merge")
        if merge:
            if not (
                len(upstream) == len(merge) == 1
                and upstream[0] in remotes
                and merge[0].startswith("refs/heads/")
                and self._git("check-ref-format", merge[0]).returncode == 0
            ):
                raise PushRemoteError(
                    "The branch has an invalid or ambiguous Git upstream."
                )
            return upstream[0], merge[0], False
        if len(remotes) != 1:
            raise PushRemoteError(
                f"No upstream is configured. Available Git remotes: {', '.join(remotes)}."
            )
        return remotes[0], branch_ref, True

    def push(self, dry_run: bool = False) -> PushResult:
        """Report pending commits and, unless dry-running, publish the branch."""
        if not self.path.is_dir():
            raise PushRepositoryError("The registry directory does not exist.")
        inside = self._git("rev-parse", "--is-inside-work-tree")
        if inside.returncode or inside.stdout.strip() != "true":
            raise PushRepositoryError(
                "The registry is not in a Git repository work tree."
            )
        symbolic = self._git("symbolic-ref", "--quiet", "HEAD")
        if symbolic.returncode or not symbolic.stdout.startswith("refs/heads/"):
            raise PushRepositoryError(
                "HEAD is detached. Check out a branch before pushing."
            )
        branch_ref = symbolic.stdout.rstrip("\n")
        branch = branch_ref[len("refs/heads/") :]
        tip = self._git("rev-parse", "--verify", branch_ref)
        if tip.returncode:
            raise PushRepositoryError("The current branch has no commits.")
        status = self._git(
            "-c",
            "core.fsmonitor=false",
            "status",
            "--porcelain",
            "--untracked-files=normal",
        )
        if status.returncode:
            raise PushOperationError(
                "Could not check the repository for uncommitted changes."
            )
        warning = (
            "The repository has uncommitted changes. Push only publishes commits."
            if status.stdout
            else None
        )
        try:
            return self._push_branch(
                branch, branch_ref, tip.stdout.strip(), dry_run, warning
            )
        except PushOperationError as e:
            e.warning = warning
            raise

    def _push_branch(
        self,
        branch: str,
        branch_ref: str,
        tip: str,
        dry_run: bool,
        warning: Optional[str],
    ) -> PushResult:
        remote, target, set_upstream = self._destination(branch, branch_ref)
        urls = self._git("remote", "get-url", "--push", "--all", "--", remote)
        push_urls = urls.stdout.splitlines()
        if urls.returncode or len(push_urls) != 1:
            raise PushRemoteError("The Git remote must have exactly one push URL.")
        # ls-remote applies fetch URL rewrites to a URL already resolved for push.
        resolved = self._git("ls-remote", "--get-url", "--", push_urls[0])
        if resolved.returncode or resolved.stdout.rstrip("\n") != push_urls[0]:
            raise PushRemoteError(
                "The Git push URL resolves differently for remote inspection."
            )
        self._configure_ssh()
        advertised = self._git("ls-remote", "--refs", "--", push_urls[0], target)
        self._check_remote(advertised)
        remote_tip = next(
            (
                oid
                for oid, _, ref in (
                    line.partition("\t") for line in advertised.stdout.splitlines()
                )
                if ref == target
            ),
            None,
        )
        if (
            remote_tip
            and self._git("merge-base", "--is-ancestor", remote_tip, tip).returncode
        ):
            raise PushRemoteError(
                "The remote branch has commits the local branch lacks."
            )
        revision = f"{remote_tip}..{tip}" if remote_tip else tip
        log = self._git("log", "--no-show-signature", "--format=%s%x00", revision, "--")
        if log.returncode:
            raise PushOperationError("Could not list the commits to push.")
        subjects = [subject.lstrip("\n") for subject in log.stdout.split("\0")[:-1]]
        count = len(subjects)
        if not dry_run and (count or set_upstream):
            if self._git("rev-parse", "--verify", branch_ref).stdout.strip() != tip:
                raise PushOperationError("The local branch changed. Run push again.")
            args = ["--set-upstream"] if set_upstream else []
            result = self._git(
                "-c",
                f"remote.{remote}.mirror=false",
                "-c",
                "push.pushOption=",
                "push",
                "--porcelain",
                "--no-follow-tags",
                "--no-signed",
                "--recurse-submodules=no",
                *args,
                "--",
                remote,
                f"{branch_ref}:{target}",
                push=True,
            )
            self._check_remote(result)
            if any(line.startswith("=\t") for line in result.stdout.splitlines()):
                count = 0

        return PushResult(
            branch,
            remote,
            target[len("refs/heads/") :],
            count,
            subjects if dry_run else [],
            dry_run,
            warning,
        )
