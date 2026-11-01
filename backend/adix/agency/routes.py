"""Exact local document endpoints; admission stays in the existing setup boundary."""

from fastapi import HTTPException, Query

from .briefs import AgencyBriefError, BriefCreateRequest, BriefUpdateRequest, BriefReviewRequest


def install_routes(app):
    def call(method, *args, **kwargs):
        try:
            return method(*args, **kwargs)
        except AgencyBriefError as error:
            status = (404 if error.code in {"brief_not_found", "brief_revision_not_found"} else
                      409 if error.code in {"brief_request_reused", "brief_revision_conflict"} else
                      503 if error.code == "brief_storage_invalid" else 400)
            raise HTTPException(status, f"Agency document unavailable ({error.code}).") from None

    @app.get("/api/agency/briefs")
    def list_briefs(limit: int = Query(default=20, ge=1, le=50), before: int | None = Query(default=None, ge=1, le=9_223_372_036_854_775_807)):
        return call(app.state.agency_briefs.list_briefs, limit, before)

    @app.post("/api/agency/briefs", status_code=201)
    def create_brief(body: BriefCreateRequest):
        return call(app.state.agency_briefs.create, body.request_id, body.document.model_dump())

    @app.get("/api/agency/briefs/{brief_id}")
    def get_brief(brief_id: str):
        return call(app.state.agency_briefs.get, brief_id)

    @app.put("/api/agency/briefs/{brief_id}")
    def update_brief(brief_id: str, body: BriefUpdateRequest):
        return call(app.state.agency_briefs.update, brief_id, body.request_id, body.expected_revision, body.document.model_dump())

    @app.get("/api/agency/briefs/{brief_id}/revisions")
    def brief_revisions(brief_id: str, limit: int = Query(default=20, ge=1, le=50), before: int | None = Query(default=None, ge=1, le=1000)):
        return call(app.state.agency_briefs.revisions, brief_id, limit, before)

    @app.get("/api/agency/briefs/{brief_id}/revisions/{revision}")
    def get_brief_revision(brief_id: str, revision: int):
        return call(app.state.agency_briefs.get, brief_id, revision)

    @app.post("/api/agency/briefs/{brief_id}/review")
    def review_brief(brief_id: str, body: BriefReviewRequest):
        return call(app.state.agency_briefs.review, brief_id, body.request_id, body.expected_revision, body.digest, body.confirmed)

    @app.get("/api/agency/briefs/{brief_id}/proposal")
    def get_proposal(brief_id: str, revision: int | None = Query(default=None, ge=1, le=1000)):
        return call(app.state.agency_briefs.proposal, brief_id, revision)
