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
from datetime import datetime
import csv
import getpass
import sys

from app import audit
from app.auth import store
from app.clinical.alerts import NAIROBI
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


def check_checklists() -> int:
    from app.engine import checklists

    try:
        found = checklists.load_all()
    except (OSError, ValueError) as error:
        print(f"Error: the checklists cannot be used. {error}", file=sys.stderr)
        return 1
    for item in found:
        state = "PLACEHOLDER (test content)" if item["placeholder"] else (
            f"approved by {item['approved_by']}" if item["approved_by"] else "NOT APPROVED")
        print(f"{item['id']}  {item['framework']}  v{item['version']}  {item['sha256'][:12]}  {state}")
    print(f"{len(found)} checklists, {len(checklists.vocabulary(found))} finding labels.")
    return 0


def check_questions() -> int:
    from app.engine import checklists, questions

    try:
        found = questions.load_all(checklists.load_all())
    except (OSError, ValueError) as error:
        print(f"Error: the question bank cannot be used. {error}", file=sys.stderr)
        return 1
    for name in sorted({q["file"] for q in found}):
        mine = [q for q in found if q["file"] == name]
        state = "PLACEHOLDER (test content)" if mine[0]["placeholder"] else (
            f"approved by {mine[0]['approved_by']}" if mine[0]["approved_by"] else "NOT APPROVED")
        print(f"{name}  {len(mine)} questions  {mine[0]['sha256'][:12]}  {state}")
    print(f"{len(found)} questions.")
    return 0


def verify_log() -> int:
    with store.connect() as db:
        rows, broken = audit.verify(db)
    if broken:
        print(f"BROKEN: row {broken} does not fit the chain ({rows} rows checked).", file=sys.stderr)
        return 1
    print(f"The audit log is intact ({rows} rows checked).")
    return 0


def log_head() -> int:
    with store.connect() as db:
        rows, digest = audit.head(db)
    print(f"rows: {rows}\nhead: {digest}")
    print("Copy these somewhere outside this server and note the date.")
    return 0


def show_log() -> int:
    patient = input("Patient id (blank for all): ").strip()
    limit = input("How many of the latest rows (default 50): ").strip() or "50"
    if not (limit.isdigit() and (not patient or patient.isdigit())):
        print("Error: enter whole numbers.", file=sys.stderr)
        return 1
    query = (
        "SELECT audit_log.*, users.email FROM audit_log "
        "LEFT JOIN users ON users.id = audit_log.actor_id "
        + ("WHERE patient_id = ? " if patient else "")
        + "ORDER BY audit_log.id DESC LIMIT ?"
    )
    values = ([int(patient)] if patient else []) + [int(limit)]
    with store.connect() as db:
        for row in reversed(db.execute(query, values).fetchall()):
            when = datetime.fromtimestamp(row["at"], NAIROBI).strftime("%Y-%m-%d %H:%M:%S")
            print(
                f"{row['id']:>6} {when} {row['email'] or row['actor_role']:<28} "
                f"{row['action']:<24} {row['target_type'] or '':<8} {row['target_id'] or '':<6} "
                f"patient={row['patient_id'] or '-'}"
            )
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
            "check-checklists",
            "check-questions",
            "verify-log",
            "log-head",
            "show-log",
        ],
    )
    command = parser.parse_args().command
    if command == "check-terms":
        return check_terms()
    if command == "check-checklists":
        return check_checklists()
    if command == "check-questions":
        return check_questions()

    store.init_db()
    if command in {"verify-log": verify_log, "log-head": log_head, "show-log": show_log}:
        return {"verify-log": verify_log, "log-head": log_head, "show-log": show_log}[command]()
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
