"""Controlled account administration from the application host."""

import argparse
import getpass
import re
import sys
import warnings
from typing import cast

from wavecounter.app import open_database
from wavecounter.auth import USERNAME_PATTERN, AccessError, Role, disable_user, provision_user
from wavecounter.config import Settings
from wavecounter.database import DatabaseError


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    create = commands.add_parser("create-user")
    create.add_argument("username")
    create.add_argument("--role", required=True, choices=("admin", "operator", "viewer"))
    disable = commands.add_parser("disable-user")
    disable.add_argument("username")
    args = parser.parse_args()
    if not re.fullmatch(USERNAME_PATTERN, args.username):
        parser.error(
            "Username must contain 1–64 lowercase letters, digits, dots, dashes or underscores."
        )
    try:
        if args.command == "create-user":
            with warnings.catch_warnings():
                warnings.simplefilter("error", getpass.GetPassWarning)
                entered = getpass.getpass("Password: ")
                if not 15 <= len(entered) <= 256:
                    parser.error("Use a password between 15 and 256 characters.")
                if entered != getpass.getpass("Confirm password: "):
                    parser.error("Passwords do not match.")
            provision_user(
                open_database(Settings.from_env()), args.username, entered, cast(Role, args.role)
            )
            print("Account created.")
        else:
            disable_user(open_database(Settings.from_env()), args.username)
            print("Account disabled and sessions revoked.")
    except (EOFError, KeyboardInterrupt, getpass.GetPassWarning):
        print("Use an interactive terminal with hidden password input.", file=sys.stderr)
        return 1
    except AccessError as error:
        print(
            "Account already exists." if error.status == 409 else "Account does not exist.",
            file=sys.stderr,
        )
        return 1
    except (DatabaseError, ValueError):
        print("WaveCounter database or configuration unavailable.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
