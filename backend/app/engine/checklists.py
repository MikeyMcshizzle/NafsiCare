"""Diagnostic checklists written by the consulting psychologist, one JSON file each.

A checklist holds the psychologist's own wording, never text copied from DSM-5-TR, the ICD-11
manual or PDM-2. A file counts as approved only while its `.approval.json` records the exact
file contents that were approved; any edit removes the approval, as with the risk term list.
Files marked `"placeholder": true` are invented test content and are never clinical.
"""

import hashlib
import json
import re
from pathlib import Path

from app.core.config import get_settings

FRAMEWORKS = ("dsm", "icd")  # The order they are shown in. Never ranked.
SLUG = re.compile(r"^[a-z0-9][a-z0-9_.-]{0,59}$")
TOP = {"id", "title", "framework", "diagnosis", "version", "placeholder", "icd11_code",
       "criteria", "min_met", "duration_days", "rule_outs"}
CRITERION = {"id", "label", "finding_labels", "essential"}


class ChecklistError(ValueError):
    """A checklist file cannot be trusted. The message names the file."""


def _text(value, name, limit=200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ChecklistError(f"{name} must be short text.")
    return value.strip()


def validate(data: dict, name: str) -> dict:
    try:
        if not isinstance(data, dict) or set(data) - TOP:
            raise ChecklistError(f"Unknown or missing fields: {sorted(set(data) - TOP) if isinstance(data, dict) else 'not an object'}.")
        for key in ("id", "title", "framework", "diagnosis", "version", "criteria", "min_met"):
            if key not in data:
                raise ChecklistError(f"Missing '{key}'.")
        if not SLUG.match(str(data["id"])) or not SLUG.match(str(data["diagnosis"])):
            raise ChecklistError("'id' and 'diagnosis' must be lowercase letters, digits, - _ or .")
        if data["framework"] not in FRAMEWORKS:
            raise ChecklistError("'framework' must be dsm or icd.")
        _text(data["title"], "title")
        _text(data["version"], "version", 40)
        code = data.get("icd11_code")
        if code is not None and not re.fullmatch(r"[A-Z0-9.]{2,12}", str(code)):
            raise ChecklistError("'icd11_code' is only a code, such as 6A70.")
        if not isinstance(data.get("placeholder", False), bool):
            raise ChecklistError("'placeholder' must be true or false.")
        criteria = data["criteria"]
        if not isinstance(criteria, list) or not 1 <= len(criteria) <= 40:
            raise ChecklistError("'criteria' must be a list of 1 to 40 items.")
        seen = set()
        for item in criteria:
            if not isinstance(item, dict) or set(item) - CRITERION or not {"id", "label", "finding_labels"} <= set(item):
                raise ChecklistError("Each criterion needs id, label and finding_labels (and may have essential).")
            if not SLUG.match(str(item["id"])) or item["id"] in seen:
                raise ChecklistError(f"Criterion id '{item['id']}' is invalid or repeated.")
            seen.add(item["id"])
            _text(item["label"], "a criterion label")
            labels = item["finding_labels"]
            if not isinstance(labels, list) or not labels or not all(SLUG.match(str(x)) for x in labels):
                raise ChecklistError(f"Criterion {item['id']}: finding_labels must be a list of label ids.")
            if not isinstance(item.get("essential", False), bool):
                raise ChecklistError(f"Criterion {item['id']}: 'essential' must be true or false.")
        if not isinstance(data["min_met"], int) or isinstance(data["min_met"], bool) or not 1 <= data["min_met"] <= len(criteria):
            raise ChecklistError("'min_met' must be between 1 and the number of criteria.")
        days = data.get("duration_days")
        if days is not None and (not isinstance(days, int) or isinstance(days, bool) or not 1 <= days <= 3650):
            raise ChecklistError("'duration_days' must be a whole number of days, or left out.")
        outs = data.get("rule_outs", [])
        if not isinstance(outs, list) or len(outs) > 40:
            raise ChecklistError("'rule_outs' must be a list.")
        for item in outs:
            _text(item, "a rule-out")
    except ChecklistError as error:
        raise ChecklistError(f"{name}: {error}") from None
    return data


def approver_of(path: Path, digest: str) -> str | None:
    """A missing or unreadable approval file means "not approved"."""
    try:
        approval = json.loads(path.with_suffix(".approval.json").read_text("utf-8-sig"))
        name = approval["approved_by"].strip()
        if name and approval["approved_on"].strip() and approval["sha256"].lower() == digest:
            return name
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None


def load_all() -> list[dict]:
    """Every checklist in the folder, validated. Raises ChecklistError if any file is bad."""
    folder = Path(get_settings().checklists_dir)
    loaded, ids = [], set()
    for path in sorted(folder.glob("*.json")):
        if path.name.endswith(".approval.json"):
            continue
        raw = path.read_bytes()
        try:
            data = validate(json.loads(raw.decode("utf-8-sig")), path.name)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ChecklistError(f"{path.name}: not valid JSON text ({error}).") from None
        if data["id"] in ids:
            raise ChecklistError(f"{path.name}: the id '{data['id']}' is used twice.")
        ids.add(data["id"])
        digest = hashlib.sha256(raw).hexdigest()
        loaded.append({**data, "placeholder": data.get("placeholder", False), "sha256": digest,
                       "approved_by": approver_of(path, digest), "file": path.name})
    return loaded


def vocabulary(checklists: list[dict]) -> set[str]:
    """The only finding labels that may be recorded."""
    return {label for c in checklists for item in c["criteria"] for label in item["finding_labels"]}
