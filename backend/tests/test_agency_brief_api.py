"""Agency document setup never grants task execution or uploads supplied client text."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import uuid
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient
import pytest

from adix.app import create_app
from test_pinned_enrollment_service import Identity


def document(**patch):
    return {"title": "Public fixture landing page", "language": "auto",
            "client_brief": "A synthetic bilingual website brief for a public test.",
            "included_scope": ["A landing page", "বাংলা ও English content"], "excluded_scope": ["Live payment processing"],
            "acceptance_criteria": ["Readable on a small screen", "Contact section is present"],
            "assumptions": ["Client supplies final text"], **patch}


@pytest.fixture
def setup(tmp_path):
    identity = Identity()
    identity.cancel, identity.close = AsyncMock(return_value=False), AsyncMock()
    app = create_app(tmp_path / "state.db", manage_runtime=False, owner_identity=identity)
    with TestClient(app) as client:
        app.state.ai_router.generate = AsyncMock(side_effect=AssertionError("Document save cannot invoke a model"))
        app.state.speech_router.synthesize = AsyncMock(side_effect=AssertionError("Document save cannot invoke speech"))
        headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
        yield app, client, identity, headers


def create(client, headers, *, request_id=None, content=None):
    response = client.post("/api/agency/briefs", headers=headers,
                           json={"request_id": request_id or str(uuid.uuid4()), "document": content or document()})
    assert response.status_code == 201, response.text
    return response.json()


def test_private_document_setup_requires_windows_identity_and_csrf(setup):
    _, client, identity, headers = setup
    identity.state = "expired"
    assert client.get("/api/agency/briefs").status_code == 403
    identity.state = "verified"
    assert client.post("/api/agency/briefs", json={"request_id": str(uuid.uuid4()), "document": document()}).status_code == 403
    assert client.get("/api/agency/briefs").json() == {"items": [], "next_cursor": None}
    assert client.post("/api/agency/briefs", headers={**headers, "Origin": "https://untrusted.invalid"},
                       json={"request_id": str(uuid.uuid4()), "document": document()}).status_code == 403


def test_supplied_brief_is_a_document_not_identity_or_queued_work(setup):
    app, client, _, headers = setup
    result = create(client, headers)
    assert str(uuid.UUID(result["brief_id"])) == result["brief_id"]
    assert result["revision"] == 1 and result["review"] is None and result["document"] == document()
    assert client.get("/api/agency/briefs").json()["items"][0]["brief_id"] == result["brief_id"]
    assert app.state.store.tasks() == []
    status = client.get("/api/snapshot").json()
    assert not status["voice"]["capturing"] and status["voice"]["command_authorization_ready"]
    app.state.ai_router.generate.assert_not_awaited()
    app.state.speech_router.synthesize.assert_not_awaited()


@pytest.mark.parametrize("patch", [{"document": {"title": "PRIVATE-CLIENT"}},
                                   {"source_request_id": "PRIVATE-CREDENTIAL"},
                                   {"document": document(client_brief="PRIVATE-CLIENT" * 12000)}])
def test_rejected_document_input_is_not_echoed_in_validation_errors(setup, patch):
    _, client, _, headers = setup
    body = {"request_id": str(uuid.uuid4()), "document": document(), **patch}
    response = client.post("/api/agency/briefs", headers=headers, json=body)
    assert response.status_code == 422
    assert "PRIVATE-CLIENT" not in response.text and "PRIVATE-CREDENTIAL" not in response.text


def test_document_request_idempotency_does_not_duplicate_records_or_change_payload(setup):
    _, client, _, headers = setup
    request_id = str(uuid.uuid4())
    first = create(client, headers, request_id=request_id)
    assert create(client, headers, request_id=request_id) == first
    changed = client.post("/api/agency/briefs", headers=headers,
                          json={"request_id": request_id, "document": document(title="Changed payload")})
    assert changed.status_code == 409
    assert len(client.get("/api/agency/briefs").json()["items"]) == 1


def test_review_binds_current_version_and_edits_keep_prior_review_and_history(setup):
    app, client, _, headers = setup
    first = create(client, headers)
    path = f"/api/agency/briefs/{first['brief_id']}"
    review = {"request_id": str(uuid.uuid4()), "expected_revision": 1, "digest": first["digest"], "confirmed": True}
    assert client.post(path + "/review", headers=headers, json={**review, "digest": "0" * 64}).status_code == 409
    accepted = client.post(path + "/review", headers=headers, json=review)
    assert accepted.status_code == 200
    assert accepted.json()["review"]["revision"] == 1
    saved = client.put(path, headers=headers, json={"request_id": str(uuid.uuid4()), "expected_revision": 1,
                                                   "document": document(title="Updated supplied scope")})
    assert saved.status_code == 200
    assert saved.json()["revision"] == 2 and saved.json()["review"] is None
    assert client.get(path + "/revisions/1").json()["review"]["revision"] == 1
    assert client.post(path + "/review", headers=headers, json={**review, "request_id": str(uuid.uuid4())}).status_code == 409
    assert len(client.get(path + "/revisions").json()["items"]) == 2
    assert app.state.store.tasks() == []
    assert client.post(path + "/execute", headers=headers, json={}).status_code == 403
    assert client.post(path + "/send", headers=headers, json={}).status_code == 403


def test_competing_edits_cannot_erase_newer_document(setup):
    _, client, _, headers = setup
    saved = create(client, headers)
    path = f"/api/agency/briefs/{saved['brief_id']}"
    def edit(title):
        return client.put(path, headers=headers, json={"request_id": str(uuid.uuid4()), "expected_revision": 1,
                                                       "document": document(title=title)}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = list(pool.map(edit, ["Concurrent scope A", "Concurrent scope B"]))
    assert sorted(statuses) == [200, 409]
    assert client.get(path).json()["revision"] == 2
    assert len(client.get(path + "/revisions").json()["items"]) == 2


def test_proposal_is_literal_supplied_text_not_rendered_html_ai_or_work_completion(setup):
    app, client, _, headers = setup
    saved = create(client, headers, content=document(client_brief="<script>public_test()</script> ![public](https://untrusted.invalid/image.png)"))
    exported = client.get(f"/api/agency/briefs/{saved['brief_id']}/proposal").json()
    assert exported["revision"] == 1 and exported["digest"] == saved["digest"]
    assert exported["media_type"] == "text/markdown" and exported["filename"].endswith(".md")
    assert "<script>" not in exported["content"] and "![public](https://" not in exported["content"]
    assert hashlib.sha256(exported["content"].encode("utf-8")).hexdigest() == exported["content_sha256"]
    assert app.state.store.tasks() == []
    app.state.ai_router.generate.assert_not_awaited()


def test_expired_setup_identity_cannot_read_client_content_and_does_not_delete_it(setup):
    _, client, identity, headers = setup
    saved = create(client, headers)
    path = f"/api/agency/briefs/{saved['brief_id']}"
    identity.state = "expired"
    for suffix in ("", "/revisions", "/revisions/1", "/proposal"):
        assert client.get(path + suffix).status_code == 403
    identity.state = "verified"
    assert client.get(path).json()["document"] == document()
    assert client.post("/api/control", headers=headers, json={"action": "unmute"}).status_code == 409


@pytest.mark.parametrize("asset", ["", "/nested.html", "/image.svg"])
def test_preview_documents_cannot_keep_the_private_app_origin(setup, asset):
    app, client, _, _ = setup
    app.state.workspace.write_file("public_preview", "index.html", "<!doctype html><html><body>Public</body></html>")
    app.state.workspace.write_file("public_preview", "nested.html", "<!doctype html><html><body>Nested public</body></html>")
    app.state.workspace.write_file("public_preview", "image.svg", '<svg xmlns="http://www.w3.org/2000/svg"></svg>')
    response = client.get("/api/builders/preview/public_preview" + asset)
    assert response.status_code == 200
    directives = [directive.strip() for directive in response.headers["content-security-policy"].split(";")]
    assert "sandbox allow-scripts" in directives
    assert "connect-src 'none'" in directives
    assert all("allow-same-origin" not in directive for directive in directives)
    assert client.get("/api/agency/briefs", headers={"Origin": "null"}).status_code == 403
