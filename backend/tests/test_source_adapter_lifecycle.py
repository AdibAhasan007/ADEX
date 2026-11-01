"""Synthetic source sessions only: cancellation never becomes late publication."""

import asyncio

import pytest

from adix.build_worker.task_adapter import SourceAuditAdapter, SourceAuditError
from test_source_task_adapter import Session, setup as setup


async def observed(event):
    await asyncio.wait_for(event.wait(), 1)


def reports(workspace, authority):
    return workspace.base_dir / authority.project_id / "reports"


class GatedSession(Session):
    def __init__(self, *, close_gate=False, cancel_failure=False, close_failure=False):
        super().__init__()
        self.entered = asyncio.Event()
        self.audit_release = asyncio.Event()
        self.closing = asyncio.Event()
        self.close_release = asyncio.Event()
        if not close_gate:
            self.close_release.set()
        self.cancel_failure = cancel_failure
        self.close_failure = close_failure
        self.cancel_seen = asyncio.Event()

    async def audit(self, request, *, validate_context):
        self.request = request
        validate_context()
        self.entered.set()
        try:
            await self.audit_release.wait()
        except asyncio.CancelledError:
            self.cancel_seen.set()
            if self.cancel_failure:
                raise SourceAuditError("source_cleanup_required") from None
            raise
        return await super().audit(request, validate_context=validate_context)

    async def close(self):
        self.closing.set()
        await self.close_release.wait()
        self.closed = True
        if self.close_failure:
            raise SourceAuditError("source_cleanup_required")


@pytest.mark.anyio
async def test_caller_cancellation_waits_for_session_cleanup_and_writes_no_report(setup):
    workspace, _, authority = setup
    session = GatedSession(close_gate=True)
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    try:
        await observed(session.entered)
        task.cancel()
        await observed(session.closing)
        assert not task.done() and not reports(workspace, authority).exists()
        session.close_release.set()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        assert session.closed and adapter._active is None
        assert not reports(workspace, authority).exists()
    finally:
        session.close_release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.anyio
async def test_repeated_caller_cancel_retains_busy_until_cleanup_then_allows_fresh_work(setup):
    workspace, _, authority = setup
    session = GatedSession(close_gate=True)
    ready = Session()
    queue = [session, ready]
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: queue.pop(0))
    task = asyncio.create_task(adapter.verify(authority, "web"))
    try:
        await observed(session.entered)
        task.cancel()
        await observed(session.closing)
        owned = adapter._active
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        with pytest.raises(SourceAuditError) as error:
            await adapter.verify(authority, "web")
        assert error.value.code == "source_audit_busy" and len(queue) == 1
        assert not reports(workspace, authority).exists()
        session.close_release.set()
        await asyncio.wait_for(asyncio.gather(owned, return_exceptions=True), 1)
        assert adapter._active is None
        value = await asyncio.wait_for(adapter.verify(authority, "web"), 1)
        assert value["verified"] and session.closed and ready.closed
        assert len(list(reports(workspace, authority).glob("*.json"))) == 1
    finally:
        session.close_release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.anyio
async def test_physical_cancel_fans_out_once_and_waits_for_cleanup_even_when_repeated(setup):
    workspace, _, authority = setup
    session = GatedSession(close_gate=True)
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    stops = []
    try:
        await observed(session.entered)
        stops.append(asyncio.create_task(adapter.cancel()))
        await observed(session.closing)
        stops.append(asyncio.create_task(adapter.cancel()))
        await asyncio.sleep(0)
        assert all(not stop.done() for stop in stops)
        assert not reports(workspace, authority).exists()
        session.close_release.set()
        assert await asyncio.wait_for(asyncio.gather(*stops), 1) == [True, True]
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        assert session.closed and adapter._active is None
        assert not reports(workspace, authority).exists()
        assert await adapter.cancel() is False
    finally:
        session.close_release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, *stops, return_exceptions=True)


@pytest.mark.anyio
async def test_busy_second_request_cannot_create_another_session(setup):
    workspace, _, authority = setup
    session = GatedSession()
    calls = []

    def create():
        calls.append(True)
        return session

    adapter = SourceAuditAdapter(workspace, session_factory=create)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    try:
        await observed(session.entered)
        with pytest.raises(SourceAuditError) as error:
            await adapter.verify(authority, "web")
        assert error.value.code == "source_audit_busy" and calls == [True]
        assert not reports(workspace, authority).exists()
        session.audit_release.set()
        value = await asyncio.wait_for(task, 1)
        assert value["verified"] and session.closed
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.anyio
async def test_close_cancels_active_session_and_permanently_denies_new_reads(setup, monkeypatch):
    workspace, _, authority = setup
    session = GatedSession()
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    try:
        await observed(session.entered)
        await asyncio.wait_for(adapter.close(), 1)
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, 1)
        assert session.closed and adapter._closed and adapter._active is None
        monkeypatch.setattr(
            adapter,
            "_snapshot",
            lambda *_args, **_kwargs: pytest.fail("Closed adapter cannot read source"),
        )
        with pytest.raises(SourceAuditError) as error:
            await adapter.verify(authority, "web")
        assert error.value.code == "source_authority_unavailable"
        assert not reports(workspace, authority).exists()
    finally:
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.anyio
async def test_audit_cleanup_failure_on_cancel_is_not_reported_as_successful_stop(setup):
    workspace, _, authority = setup
    session = GatedSession(cancel_failure=True)
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    await observed(session.entered)
    try:
        with pytest.raises(SourceAuditError) as error:
            await asyncio.wait_for(adapter.cancel(), 1)
        assert error.value.code in {"source_cleanup_required", "source_cleanup_pending"}
    finally:
        outcome = await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), 1)
    assert isinstance(outcome[0], SourceAuditError)
    assert session.closed and not reports(workspace, authority).exists()


@pytest.mark.anyio
async def test_close_cleanup_failure_cannot_be_a_successful_physical_stop(setup):
    workspace, _, authority = setup
    session = GatedSession(close_failure=True)
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    await observed(session.entered)
    try:
        with pytest.raises(SourceAuditError) as error:
            await asyncio.wait_for(adapter.cancel(), 1)
        assert error.value.code in {"source_cleanup_required", "source_cleanup_pending"}
    finally:
        outcome = await asyncio.wait_for(asyncio.gather(task, return_exceptions=True), 1)
    assert isinstance(outcome[0], SourceAuditError)
    assert session.closed and not reports(workspace, authority).exists()


@pytest.mark.anyio
async def test_successful_worker_payload_waits_for_close_and_cleanup_error_prevents_report(setup):
    workspace, _, authority = setup
    session = GatedSession(close_gate=True, close_failure=True)
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    try:
        await observed(session.entered)
        session.audit_release.set()
        await observed(session.closing)
        assert not reports(workspace, authority).exists()
        session.close_release.set()
        with pytest.raises(SourceAuditError) as error:
            await asyncio.wait_for(task, 1)
        assert error.value.code == "source_cleanup_required"
        assert not reports(workspace, authority).exists()
    finally:
        session.close_release.set()
        if not task.done():
            task.cancel()
        await asyncio.gather(task, return_exceptions=True)


@pytest.mark.anyio
async def test_caller_cancelled_cleanup_failure_remains_visible_to_later_stop(setup):
    workspace, _, authority = setup
    session = GatedSession(cancel_failure=True)
    adapter = SourceAuditAdapter(workspace, session_factory=lambda: session)
    task = asyncio.create_task(adapter.verify(authority, "web"))
    await observed(session.entered)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert adapter._active is None and session.closed
    with pytest.raises(SourceAuditError) as error:
        await adapter.cancel()
    assert error.value.code == "source_cleanup_required"
    with pytest.raises(SourceAuditError):
        await adapter.verify(authority, "web")
