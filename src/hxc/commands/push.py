"""CLI adapter for publishing a registry branch."""

import argparse

from hxc.commands import register_command
from hxc.commands.base import BaseCommand
from hxc.commands.registry import RegistryCommand
from hxc.core.operations import PushOperation, PushOperationError
from hxc.utils.helpers import get_project_root
from hxc.utils.path_security import PathSecurityError


@register_command
class PushCommand(BaseCommand):
    """Push the branch containing the registry."""

    name = "push"
    help = "Push the registry's current Git branch"

    @classmethod
    def register_subparser(cls, subparsers) -> argparse.ArgumentParser:
        parser = super().register_subparser(subparsers)
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="List pending commits without pushing",
        )
        parser.add_argument(
            "--registry",
            help="Path to registry (defaults to current or configured registry)",
        )
        return parser

    @classmethod
    def execute(cls, args: argparse.Namespace) -> int:
        try:
            registry = (
                args.registry
                or RegistryCommand.get_registry_path()
                or get_project_root()
            )
            if not registry:
                raise PushOperationError("No registry found. Specify --registry.")
            result = PushOperation(registry).push(dry_run=args.dry_run)
        except PushOperationError as e:
            if e.warning:
                print(f"⚠️  {e.warning}")
            print(f"❌ {e}")
            return 1
        except PathSecurityError as e:
            print(f"❌ Security error: {e}")
            return 1
        except (OSError, ValueError, RuntimeError):
            print("❌ Could not resolve the registry directory.")
            return 1

        if result.warning:
            print(f"⚠️  {result.warning}")
        print(f"✅ {result.message}")
        for subject in result.subjects:
            print(f"  {subject}")
        return 0
