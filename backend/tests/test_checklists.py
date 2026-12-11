import copy
import hashlib
import json

import pytest

from app.core.config import get_settings
from app.engine import checklists
from app.engine.checklists import ChecklistError, validate

GOOD = {
    "id": "zztest-x", "title": "t", "framework": "icd", "diagnosis": "zztest", "version": "1", "min_met": 1,
    "criteria": [{"id": "c1", "label": "L", "finding_labels": ["zztest.one"]}],
}


def bad(**change):
    data = copy.deepcopy(GOOD)
    data.update(change)
    with pytest.raises(ChecklistError):
        validate(data, "f.json")


def test_good_file_passes_and_bad_ones_fail():
    assert validate(copy.deepcopy(GOOD), "f.json")
    bad(framework="pdm")
    bad(min_met=2)
    bad(min_met=True)
    bad(extra="x")
    bad(id="Bad Id")
    bad(icd11_code="a long description copied from a manual")
    bad(duration_days=0)
    bad(criteria=[])
    bad(criteria=[{"id": "c1", "label": "L", "finding_labels": []}])
    bad(criteria=[{"id": "c1", "label": "L", "finding_labels": ["x"]}] * 2)


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "checklists_dir", str(tmp_path))
    path = tmp_path / "zztest_x.json"
    path.write_text(json.dumps(GOOD), "utf-8")
    return path


def approve(path, digest=None):
    digest = digest or hashlib.sha256(path.read_bytes()).hexdigest()
    path.with_suffix(".approval.json").write_text(
        json.dumps({"approved_by": "Dr Test", "approved_on": "2026-12-01", "sha256": digest}), "utf-8")


def test_approval_is_tied_to_the_exact_file(folder):
    assert checklists.load_all()[0]["approved_by"] is None
    approve(folder)
    assert checklists.load_all()[0]["approved_by"] == "Dr Test"
    folder.write_text(json.dumps({**GOOD, "title": "edited"}), "utf-8")  # any edit removes approval
    assert checklists.load_all()[0]["approved_by"] is None


def test_wrong_hash_or_broken_approval_means_not_approved(folder):
    approve(folder, "0" * 64)
    assert checklists.load_all()[0]["approved_by"] is None
    folder.with_suffix(".approval.json").write_text("not json", "utf-8")
    assert checklists.load_all()[0]["approved_by"] is None


def test_broken_or_duplicate_files_stop_loading(folder, tmp_path):
    (tmp_path / "second.json").write_text(json.dumps(GOOD), "utf-8")
    with pytest.raises(ChecklistError):
        checklists.load_all()
    (tmp_path / "second.json").write_text("{nope", "utf-8")
    with pytest.raises(ChecklistError):
        checklists.load_all()


def test_shipped_checklists_are_valid_and_marked_placeholder():
    found = checklists.load_all()
    assert found and all(c["placeholder"] for c in found)
