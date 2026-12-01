"""Administrator commands for accounts. There is no public sign-up.

    python -m app.manage create-user
    python -m app.manage reset-password
    python -m app.manage disable-user
    python -m app.manage enable-user
    python -m app.manage set-role
    python -m app.manage assign-supervisor
    python -m app.manage check-terms
"""

import argparse
import csv
import getpass
import sys

from app.auth import store
from app.safety.screen import LANGUAGES, load_terms


def ask_new_password() -> str:
    password = getpass.getpass("New password (typing stays hidden): ")
    if password != getpass.getpass("Repeat password: "):
        raise ValueError("The passwords do not match.")
    return password


def check_terms() -> int:
    try:
        terms, digest, approver = load_terms()
    except (OSError, ValueError, csv.Error) as error:
        print(f"Error: the risk screen cannot use this list. {error}", file=sys.stderr)
        return 1
    for language in sorted(LANGUAGES):
        print(f"{language}: {sum(t['language'] == language for t in terms)} terms")
    print(f"sha256: {digest}")
    print(f"Approved by: {approver}" if approver else "NOT APPROVED")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.manage", description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "create-user",
            "reset-password",
            "disable-user",
            "enable-user",
            "set-role",
            "assign-supervisor",
            "check-terms",
        ],
    )
    command = parser.parse_args().command
    if command == "check-terms":
        return check_terms()

    store.init_db()
    try:
        email = input("Email: ")
        if command == "create-user":
            name = input("Full name: ")
            store.create_user(email, name, ask_new_password())
        elif command == "reset-password":
            store.reset_password(email, ask_new_password())
        elif command == "set-role":
            store.set_role(email, input("Role (clinician or supervisor): ").strip().lower())
        elif command == "assign-supervisor":
            store.assign_supervisor(email, input("Supervisor's email: "))
        else:
            store.set_active(email, command == "enable-user")
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print("Done.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
