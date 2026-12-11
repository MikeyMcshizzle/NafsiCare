"""The question bank: questions written by the consulting psychologist, one JSON file each.

The software never writes a question. It only decides when one applies. Approval works as for
checklists: a sibling `.approval.json` records the sha256 of the exact file, so any edit removes it.
"""

import hashlib
import json
from pathlib import Path

from app.core.config import get_settings
from app.engine.checklists import SLUG, ChecklistError, _text, approver_of

CATEGORIES = ("safety", "diagnostic", "reflection")  # The order they are asked in.
KINDS = {"always": (), "criterion_unknown": ("checklist", "criterion"),
         "criterion_conflict": ("checklist", "criterion"), "duration_unknown": ("checklist",)}
TOP = {"id", "title", "version", "placeholder", "questions"}
QUESTION = {"id", "text", "category", "trigger"}


def validate(data: dict, name: str, checklists: list[dict]) -> dict:
    try:
        if not isinstance(data, dict) or set(data) - TOP or not {"id", "title", "version", "questions"} <= set(data):
            raise ChecklistError("Needs id, title, version, questions and nothing else but 'placeholder'.")
        if not SLUG.match(str(data["id"])):
            raise ChecklistError("'id' must be lowercase letters, digits, - _ or .")
        _text(data["title"], "title")
        _text(data["version"], "version", 40)
        if not isinstance(data.get("placeholder", False), bool):
            raise ChecklistError("'placeholder' must be true or false.")
        items = data["questions"]
        if not isinstance(items, list) or not 1 <= len(items) <= 500:
            raise ChecklistError("'questions' must be a list of 1 to 500 items.")
        by_list = {c["id"]: {k["id"] for k in c["criteria"]} for c in checklists}
        for item in items:
            if not isinstance(item, dict) or set(item) != QUESTION:
                raise ChecklistError("Each question needs exactly id, text, category and trigger.")
            if not SLUG.match(str(item["id"])):
                raise ChecklistError(f"Question id '{item['id']}' is invalid.")
            _text(item["text"], "a question", 300)
            if item["category"] not in CATEGORIES:
                raise ChecklistError(f"Question {item['id']}: category must be one of {CATEGORIES}.")
            trigger = item["trigger"]
            if not isinstance(trigger, dict) or trigger.get("kind") not in KINDS:
                raise ChecklistError(f"Question {item['id']}: unknown trigger kind.")
            if set(trigger) != {"kind", *KINDS[trigger["kind"]]}:
                raise ChecklistError(f"Question {item['id']}: trigger needs {KINDS[trigger['kind']] or 'nothing more'}.")
            if "checklist" in trigger and trigger["checklist"] not in by_list:
                raise ChecklistError(f"Question {item['id']}: there is no checklist '{trigger['checklist']}'.")
            if "criterion" in trigger and trigger["criterion"] not in by_list[trigger["checklist"]]:
                raise ChecklistError(f"Question {item['id']}: checklist '{trigger['checklist']}' has no criterion '{trigger['criterion']}'.")
    except ChecklistError as error:
        raise ChecklistError(f"{name}: {error}") from None
    return data


def load_all(checklists: list[dict]) -> list[dict]:
    """Every question, flattened, with its file's approval. Raises ChecklistError if anything is bad."""
    folder = Path(get_settings().questions_dir)
    questions, files, ids = [], set(), set()
    for path in sorted(folder.glob("*.json")):
        if path.name.endswith(".approval.json"):
            continue
        raw = path.read_bytes()
        try:
            data = validate(json.loads(raw.decode("utf-8-sig")), path.name, checklists)
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise ChecklistError(f"{path.name}: not valid JSON text ({error}).") from None
        if data["id"] in files:
            raise ChecklistError(f"{path.name}: the id '{data['id']}' is used twice.")
        files.add(data["id"])
        digest = hashlib.sha256(raw).hexdigest()
        approver = approver_of(path, digest)
        for item in data["questions"]:
            if item["id"] in ids:
                raise ChecklistError(f"{path.name}: question id '{item['id']}' is used twice.")
            ids.add(item["id"])
            questions.append({**item, "file": path.name, "sha256": digest, "approved_by": approver,
                              "placeholder": data.get("placeholder", False)})
    return questions
