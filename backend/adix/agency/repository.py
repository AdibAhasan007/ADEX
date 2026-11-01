"""Additive append-only scope documents in the selected database; no task dispatch."""

from contextlib import contextmanager
from datetime import datetime, timezone
from functools import wraps
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import uuid

from .briefs import AgencyBriefError, MAX_DOCUMENT_BYTES, canonical, checked_document, digest_document, proposal_markdown


def _safe(operation):
    @wraps(operation)
    def call(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except AgencyBriefError:
            raise
        except (sqlite3.Error, OSError, ValueError, TypeError, KeyError, RecursionError):
            raise AgencyBriefError("brief_storage_invalid") from None
    return call


def _id(value):
    try:
        if not isinstance(value, str) or str(uuid.UUID(value)) != value:
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise AgencyBriefError("brief_identifier_invalid") from None
    return value


def _number(value, maximum=1000):
    if type(value) is not int or not 1 <= value <= maximum:
        raise AgencyBriefError("brief_revision_invalid")
    return value


def _stamp():
    return datetime.now(timezone.utc).isoformat()


def _time(value):
    if not isinstance(value, str) or len(value) > 40 or datetime.fromisoformat(value).tzinfo is None:
        raise AgencyBriefError("brief_storage_invalid")
    return value


class AgencyBriefs:
    @_safe
    def __init__(self, database):
        self.path = Path(database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS agency_brief_heads (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT, brief_id TEXT UNIQUE NOT NULL,
                    current_revision INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agency_brief_revisions (
                    brief_id TEXT NOT NULL, revision INTEGER NOT NULL, document_json TEXT NOT NULL,
                    digest TEXT NOT NULL, created_at TEXT NOT NULL, PRIMARY KEY(brief_id,revision)
                );
                CREATE TABLE IF NOT EXISTS agency_brief_reviews (
                    brief_id TEXT NOT NULL, revision INTEGER NOT NULL, digest TEXT NOT NULL,
                    reviewed_at TEXT NOT NULL, PRIMARY KEY(brief_id,revision)
                );
                CREATE TABLE IF NOT EXISTS agency_document_requests (
                    request_id TEXT PRIMARY KEY, operation TEXT NOT NULL, payload_sha TEXT NOT NULL,
                    brief_id TEXT NOT NULL, revision INTEGER NOT NULL, response_json TEXT NOT NULL
                );
            """)

    @contextmanager
    def connection(self, *, write=False):
        with sqlite3.connect(self.path, timeout=5) as db:
            db.row_factory = sqlite3.Row
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db

    def _version(self, db, brief_id, revision=None):
        if revision is None:
            head = db.execute("SELECT current_revision FROM agency_brief_heads WHERE brief_id=?", (brief_id,)).fetchone()
            if head is None:
                raise AgencyBriefError("brief_not_found")
            revision = head["current_revision"]
        _number(revision)
        row = db.execute("SELECT brief_id,revision,digest,created_at,CASE WHEN length(document_json)<=65536 THEN document_json ELSE NULL END AS document_json FROM agency_brief_revisions WHERE brief_id=? AND revision=?", (brief_id, revision)).fetchone()
        if row is None:
            raise AgencyBriefError("brief_revision_not_found")
        raw = row["document_json"]
        if not isinstance(raw, str) or len(raw.encode("utf-8")) > MAX_DOCUMENT_BYTES:
            raise AgencyBriefError("brief_storage_invalid")
        document = checked_document(json.loads(raw))
        if row["digest"] != digest_document(document):
            raise AgencyBriefError("brief_storage_invalid")
        review_row = db.execute("SELECT revision,digest,reviewed_at FROM agency_brief_reviews WHERE brief_id=? AND revision=?", (brief_id, revision)).fetchone()
        review = None
        if review_row:
            review = dict(review_row)
            if review["digest"] != row["digest"]:
                raise AgencyBriefError("brief_storage_invalid")
            _time(review["reviewed_at"])
        return {"brief_id": brief_id, "revision": revision, "digest": row["digest"], "document": document,
                "created_at": _time(row["created_at"]), "review": review}

    def _replay(self, db, request_id, operation, payload):
        request_id = _id(request_id)
        payload_sha = hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()
        row = db.execute("SELECT operation,payload_sha,brief_id,revision,CASE WHEN length(response_json)<=131072 THEN response_json ELSE NULL END AS response_json FROM agency_document_requests WHERE request_id=?", (request_id,)).fetchone()
        if row is None:
            return None, payload_sha
        if row["operation"] != operation or row["payload_sha"] != payload_sha:
            raise AgencyBriefError("brief_request_reused")
        raw = row["response_json"]
        if not isinstance(raw, str) or len(raw.encode("utf-8")) > 131072:
            raise AgencyBriefError("brief_storage_invalid")
        saved = json.loads(raw)
        actual = self._version(db, _id(row["brief_id"]), row["revision"])
        if (not isinstance(saved, dict) or saved.keys() != actual.keys()
                or any(saved[key] != actual[key] for key in actual if key != "review")
                or saved["review"] is not None and saved["review"] != actual["review"]):
            raise AgencyBriefError("brief_storage_invalid")
        return saved, payload_sha

    @staticmethod
    def _remember(db, request_id, operation, payload_sha, version):
        db.execute("INSERT INTO agency_document_requests VALUES (?,?,?,?,?,?)", (request_id, operation, payload_sha,
                   version["brief_id"], version["revision"], canonical(version)))

    @_safe
    def create(self, request_id, document):
        document = checked_document(document)
        with self.connection(write=True) as db:
            saved, payload_sha = self._replay(db, request_id, "create", {"document": document})
            if saved is not None:
                return saved
            brief_id = str(uuid.uuid4())
            db.execute("INSERT INTO agency_brief_heads(brief_id,current_revision) VALUES (?,1)", (brief_id,))
            db.execute("INSERT INTO agency_brief_revisions VALUES (?,1,?,?,?)", (brief_id, canonical(document), digest_document(document), _stamp()))
            version = self._version(db, brief_id)
            self._remember(db, request_id, "create", payload_sha, version)
            return version

    @_safe
    def get(self, brief_id, revision=None):
        brief_id = _id(brief_id)
        if revision is not None:
            _number(revision)
        with self.connection() as db:
            return self._version(db, brief_id, revision)

    @_safe
    def update(self, brief_id, request_id, expected_revision, document):
        brief_id, expected_revision = _id(brief_id), _number(expected_revision)
        document = checked_document(document)
        with self.connection(write=True) as db:
            saved, payload_sha = self._replay(db, request_id, "update", {"brief_id": brief_id, "expected_revision": expected_revision, "document": document})
            if saved is not None:
                return saved
            current = self._version(db, brief_id)
            if current["revision"] != expected_revision:
                raise AgencyBriefError("brief_revision_conflict")
            revision = _number(expected_revision + 1)
            changed = db.execute("UPDATE agency_brief_heads SET current_revision=? WHERE brief_id=? AND current_revision=?", (revision, brief_id, expected_revision))
            if changed.rowcount != 1:
                raise AgencyBriefError("brief_revision_conflict")
            db.execute("INSERT INTO agency_brief_revisions VALUES (?,?,?,?,?)", (brief_id, revision, canonical(document), digest_document(document), _stamp()))
            version = self._version(db, brief_id, revision)
            self._remember(db, request_id, "update", payload_sha, version)
            return version

    @_safe
    def review(self, brief_id, request_id, expected_revision, digest, confirmed):
        brief_id, expected_revision = _id(brief_id), _number(expected_revision)
        if confirmed is not True or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise AgencyBriefError("brief_review_invalid")
        with self.connection(write=True) as db:
            saved, payload_sha = self._replay(db, request_id, "review", {"brief_id": brief_id, "expected_revision": expected_revision, "digest": digest, "confirmed": True})
            if saved is not None:
                return saved
            current = self._version(db, brief_id)
            if current["revision"] != expected_revision or current["digest"] != digest:
                raise AgencyBriefError("brief_revision_conflict")
            db.execute("INSERT OR IGNORE INTO agency_brief_reviews VALUES (?,?,?,?)", (brief_id, expected_revision, digest, _stamp()))
            version = self._version(db, brief_id)
            self._remember(db, request_id, "review", payload_sha, version)
            return version

    @_safe
    def list_briefs(self, limit=20, before=None):
        _number(limit, 50)
        if before is not None:
            _number(before, 9_223_372_036_854_775_807)
        with self.connection() as db:
            rows = db.execute("SELECT seq,brief_id FROM agency_brief_heads WHERE (? IS NULL OR seq<?) ORDER BY seq DESC LIMIT ?", (before, before, limit + 1)).fetchall()
            items = []
            for row in rows[:limit]:
                version = self._version(db, _id(row["brief_id"]))
                items.append({"brief_id": version["brief_id"], "title": version["document"]["title"], "language": version["document"]["language"],
                              "revision": version["revision"], "digest": version["digest"], "created_at": version["created_at"], "reviewed": version["review"] is not None})
            return {"items": items, "next_cursor": rows[limit - 1]["seq"] if len(rows) > limit else None}

    @_safe
    def revisions(self, brief_id, limit=20, before=None):
        brief_id = _id(brief_id)
        _number(limit, 50)
        if before is not None:
            _number(before)
        with self.connection() as db:
            self._version(db, brief_id)
            rows = db.execute("SELECT revision FROM agency_brief_revisions WHERE brief_id=? AND (? IS NULL OR revision<?) ORDER BY revision DESC LIMIT ?", (brief_id, before, before, limit + 1)).fetchall()
            items = []
            for row in rows[:limit]:
                version = self._version(db, brief_id, row["revision"])
                items.append({key: version[key] for key in ("revision", "digest", "created_at") } | {"reviewed": version["review"] is not None})
            return {"items": items, "next_cursor": rows[limit - 1]["revision"] if len(rows) > limit else None}

    @_safe
    def proposal(self, brief_id, revision=None):
        version = self.get(brief_id, revision)
        content = proposal_markdown(version)
        return {"brief_id": version["brief_id"], "revision": version["revision"], "digest": version["digest"],
                "filename": f"adex-scope-{version['brief_id']}-r{version['revision']}.md", "media_type": "text/markdown", "content": content,
                "content_sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()}
