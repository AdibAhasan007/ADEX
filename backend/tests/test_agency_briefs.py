"""Local agency documents preserve history and never become execution grants."""

from concurrent.futures import ThreadPoolExecutor
import json
import uuid

import pytest

from adix.agency.briefs import AgencyBriefError
from adix.agency.repository import AgencyBriefs
from adix.store import Store
from test_agency_brief_api import document


def request_id():
    return str(uuid.uuid4())


def test_additive_repository_preserves_existing_settings_tasks_and_documents(tmp_path):
    path = tmp_path / "state.db"
    store = Store(path)
    store.update_settings({"language": "bn"})
    task = store.create_task("Existing untouched task")
    repo = AgencyBriefs(path)
    first = repo.create(request_id(), document())
    assert store.get_task(task["id"])["status"] == "queued"
    assert store.settings()["language"] == "bn"
    assert AgencyBriefs(path).get(first["brief_id"]) == first
    assert store.get_task(task["id"])["status"] == "queued"


def test_revisions_reviews_and_idempotent_responses_survive_restart(tmp_path):
    repo = AgencyBriefs(tmp_path / "state.db")
    token = request_id()
    first = repo.create(token, document())
    assert repo.create(token, document()) == first
    reviewed = repo.review(first["brief_id"], request_id(), 1, first["digest"], True)
    second = repo.update(first["brief_id"], request_id(), 1, document(title="Revised public scope"))
    assert second["revision"] == 2 and second["review"] is None
    assert repo.get(first["brief_id"], 1) == reviewed
    assert repo.create(token, document()) == first
    with pytest.raises(AgencyBriefError):
        repo.review(first["brief_id"], request_id(), 1, first["digest"], True)
    restored = AgencyBriefs(repo.path)
    assert restored.get(first["brief_id"]) == second
    assert restored.get(first["brief_id"], 1) == reviewed


@pytest.mark.parametrize("patch", [
    {"title": ""}, {"language": "hi"}, {"client_brief": 1}, {"included_scope": []},
    {"acceptance_criteria": [""]}, {"assumptions": ["\x00"]}, {"excluded_scope": ["x"] * 13},
    {"title": "line\nbreak"}, {"client_brief": "x" * 12001}, {"model": "unapproved"},
])
def test_invalid_documents_are_rejected_without_any_saved_head(tmp_path, patch):
    repo = AgencyBriefs(tmp_path / "state.db")
    with pytest.raises(AgencyBriefError):
        repo.create(request_id(), document(**patch))
    assert repo.list_briefs()["items"] == []


def test_request_uuid_cannot_be_reused_for_changed_operation_or_payload(tmp_path):
    repo = AgencyBriefs(tmp_path / "state.db")
    token = request_id()
    first = repo.create(token, document())
    with pytest.raises(AgencyBriefError) as error:
        repo.create(token, document(title="Different document"))
    assert error.value.code == "brief_request_reused"
    with pytest.raises(AgencyBriefError):
        repo.update(first["brief_id"], token, 1, document())
    assert repo.get(first["brief_id"])["revision"] == 1


def test_atomic_competing_edits_admit_only_one_revision(tmp_path):
    repo = AgencyBriefs(tmp_path / "state.db")
    first = repo.create(request_id(), document())
    def edit(name):
        try:
            return repo.update(first["brief_id"], request_id(), 1, document(title=name))["revision"]
        except AgencyBriefError as error:
            return error.code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(edit, ["Scope A", "Scope B"]), key=str) == [2, "brief_revision_conflict"]
    assert len(repo.revisions(first["brief_id"])["items"]) == 2


def test_bounded_list_and_history_pagination_without_duplicate_rows(tmp_path):
    repo = AgencyBriefs(tmp_path / "state.db")
    ids = {repo.create(request_id(), document(title=f"Scope {index}"))["brief_id"] for index in range(3)}
    one = repo.list_briefs(limit=2)
    two = repo.list_briefs(limit=2, before=one["next_cursor"])
    assert {row["brief_id"] for row in one["items"] + two["items"]} == ids
    assert len(one["items"]) == 2 and len(two["items"]) == 1 and two["next_cursor"] is None
    with pytest.raises(AgencyBriefError):
        repo.list_briefs(limit=1000)


def test_corrupt_stored_document_fails_without_reset_or_private_error(tmp_path):
    repo = AgencyBriefs(tmp_path / "state.db")
    first = repo.create(request_id(), document())
    with repo.connection() as db:
        db.execute("UPDATE agency_brief_revisions SET document_json=? WHERE brief_id=?", (json.dumps(["PRIVATE-CONTENT"]), first["brief_id"]))
    with pytest.raises(AgencyBriefError) as error:
        AgencyBriefs(repo.path).get(first["brief_id"])
    assert "PRIVATE" not in str(error.value)
    with repo.connection() as db:
        assert json.loads(db.execute("SELECT document_json FROM agency_brief_revisions WHERE brief_id=?", (first["brief_id"],)).fetchone()[0]) == ["PRIVATE-CONTENT"]
