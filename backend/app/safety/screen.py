"""Match a session note against the risk term list.

This only reports whether a listed term was found. "no_match" never means a person is
safe: indirect wording, new slang and misspellings are missed. Matches are not dismissed
for negation ("denies ..."), so the clinician judges every one.

A list counts as approved only while the approval file records the exact file contents
that were approved. Any edit to the list removes the approval.
"""

import csv
import hashlib
import io
import json
import logging
import unicodedata
from pathlib import Path

from app.core.config import get_settings

LANGUAGES = {"en", "sw", "sheng"}
CATEGORIES = {"suicide", "self_harm"}
IGNORED = set("'‘’ʼ`")  # So that ng'ombe and ngombe read the same.

log = logging.getLogger(__name__)


def words(text: str) -> list[tuple[str, int, int]]:
    """Split text into (comparable word, start, end), with positions in the original."""
    found, current, start, end = [], "", 0, 0
    for index, char in enumerate(text):
        plain = "".join(
            c
            for c in unicodedata.normalize("NFKD", char).casefold()
            if c not in IGNORED and unicodedata.category(c) not in ("Mn", "Cf")
        )
        if not plain:  # Accents, apostrophes and invisible characters do not split words.
            continue
        if plain.isalnum():
            if not current:
                start = index
            current, end = current + plain, index + 1
        elif current:
            found.append((current, start, end))
            current = ""
    if current:
        found.append((current, start, end))
    return found


def load_terms() -> tuple[list[dict], str, str | None]:
    """Return (terms, file digest, approver). Raise if the list cannot be fully trusted."""
    path = Path(get_settings().risk_terms_path)
    raw = path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if reader.fieldnames != ["language", "category", "term"]:
        raise ValueError("The first line must be: language,category,term")
    terms = []
    for row in reader:
        line = reader.line_num
        if None in row or None in row.values():
            raise ValueError(f"Line {line} needs exactly three columns.")
        language = row["language"].strip().lower()
        category = row["category"].strip().lower()
        tokens = [word for word, _, _ in words(row["term"])]
        if language not in LANGUAGES:
            raise ValueError(f"Line {line}: language must be en, sw or sheng.")
        if category not in CATEGORIES:
            raise ValueError(f"Line {line}: category must be suicide or self_harm.")
        if not tokens:
            raise ValueError(f"Line {line}: the term is empty.")
        terms.append(
            {"language": language, "category": category, "term": row["term"].strip(), "tokens": tokens}
        )
    if not terms:
        raise ValueError("The term list is empty.")
    digest = hashlib.sha256(raw).hexdigest()
    return terms, digest, approver_of(path, digest)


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


def screen(fields: dict[str, str]) -> dict:
    """Screen named pieces of text. Any failure is reported as "failed", never as no match."""
    try:
        terms, digest, approver = load_terms()
        matches = []
        for field, text in fields.items():
            tokens = words(text)
            plain = [word for word, _, _ in tokens]
            for term in terms:
                size = len(term["tokens"])
                for i in range(len(plain) - size + 1):
                    if plain[i : i + size] == term["tokens"]:
                        start, end = tokens[i][1], tokens[i + size - 1][2]
                        matches.append(
                            {
                                "field": field,
                                "start": start,
                                "end": end,
                                "excerpt": text[start:end],
                                "term": term["term"],
                                "language": term["language"],
                                "category": term["category"],
                            }
                        )
        return {
            "status": "matched" if matches else "no_match",
            "list_digest": digest,
            "list_approved": approver is not None,
            "matches": matches,
        }
    except Exception as error:  # The note must still be saved, marked as not screened.
        # Only the error type is logged, so that no note text can reach the log.
        log.error("Risk screen failed: %s", type(error).__name__)
        return {"status": "failed", "list_digest": None, "list_approved": False, "matches": []}
