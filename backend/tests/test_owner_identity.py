import asyncio
import json

import pytest


class Worker:
    pid = 1_999_999_999

    def __init__(self, report=b'{"state":"verified"}', *, delayed=False, code=0):
        self.report, self.code = report, code
        self.returncode = None
        self.finished = asyncio.Event()
        if not delayed:
            self.finished.set()

    async def communicate(self):
        await self.finished.wait()
        if self.returncode is None:
            self.returncode = self.code
        return self.report, b"private native diagnostics must not be published"

    def terminate(self):
        self.returncode = -15
        self.finished.set()

    def kill(self):
        self.returncode = -9
        self.finished.set()


def controller(worker=None, *, available=True, ready=True):
    from adix.owner.checks import OwnerIdentityChecks

    now = [100.0]
    session = [ready]
    checks = OwnerIdentityChecks(
        availability=lambda: available,
        session_check=lambda: session[0],
        clock=lambda: now[0],
    )
    calls = []

    async def spawn(*args, **kwargs):
        calls.append((args, kwargs))
        return worker or Worker()

    checks.spawn = spawn
    return checks, now, session, calls


def test_verified_identity_is_temporary_read_only_status_and_never_persisted():
    async def scenario():
        checks, now, session, calls = controller()
        assert checks.snapshot()["state"] == "not_checked" and not calls
        assert checks.start()["state"] == "checking"
        await checks.task
        status = checks.snapshot()
        assert status["state"] == "verified" and status["checked_at"] and status["expires_at"]
        assert set(status) == {"state", "message", "available", "checked_at", "expires_at"}
        assert "-S" in calls[0][0] and "adix.owner.worker" in calls[0][0]
        assert "Voice" not in calls[0][1]["env"]["PYTHONPATH"]
        now[0] += checks.ttl_seconds + 1
        assert checks.snapshot()["state"] == "expired"
        assert "expires_at" not in checks.snapshot()
        restarted, _, _, _ = controller()
        assert restarted.snapshot()["state"] == "not_checked"
        await checks.close()

    asyncio.run(scenario())


@pytest.mark.parametrize("state", ["cancelled", "failed", "unavailable"])
def test_worker_non_success_has_no_identity_evidence(state):
    async def scenario():
        checks, _, _, _ = controller(Worker(json.dumps({"state": state}).encode()))
        checks.start()
        await checks.task
        status = checks.snapshot()
        assert status["state"] == state
        assert "checked_at" not in status and "expires_at" not in status

    asyncio.run(scenario())


@pytest.mark.parametrize(
    "payload,code",
    [
        (b'{"state":"verified","proof":"private"}', 0),
        (b'{"state":true}', 0),
        (b'{"state":"allowed"}', 0),
        (b'not json private content', 0),
        (b'x' * 4097, 0),
        (b'{"state":"verified"}', 1),
    ],
)
def test_invalid_or_unsuccessful_worker_output_fails_closed_without_raw_data(payload, code):
    async def scenario():
        checks, _, _, _ = controller(Worker(payload, code=code))
        checks.start()
        await checks.task
        status = checks.snapshot()
        assert status["state"] == "failed"
        assert "private" not in json.dumps(status) and "checked_at" not in status

    asyncio.run(scenario())


def test_observed_lock_invalidates_success_and_lock_before_result_rejects_it():
    async def scenario():
        checks, now, session, _ = controller()
        checks.start()
        await checks.task
        session[0] = False
        assert checks.snapshot()["state"] == "expired"
        now[0] += 31
        with pytest.raises(ValueError, match="unlocked"):
            checks.start()
        session[0] = True
        worker = Worker(delayed=True)

        async def spawn(*args, **kwargs):
            return worker

        checks.spawn = spawn
        checks.start()
        while checks.process is None:
            await asyncio.sleep(0)
        session[0] = False
        worker.finished.set()
        await checks.task
        assert checks.snapshot()["state"] == "failed"

    asyncio.run(scenario())


def test_unavailable_platform_never_spawns_and_duplicate_or_rapid_checks_are_rejected():
    async def scenario():
        unsupported, _, _, calls = controller(available=False)
        assert unsupported.snapshot()["state"] == "unavailable"
        with pytest.raises(ValueError):
            unsupported.start()
        assert not calls
        checks, now, _, calls = controller(Worker(delayed=True))
        checks.start()
        with pytest.raises(ValueError, match="already"):
            checks.start()
        await checks.cancel()
        with pytest.raises(ValueError, match="Wait"):
            checks.start()
        now[0] += 31
        checks.start()
        await checks.close()
        assert checks.snapshot()["state"] == "cancelled"

    asyncio.run(scenario())


def test_timeout_and_repeated_stop_reap_only_the_owned_worker():
    async def scenario():
        worker = Worker(delayed=True)
        checks, now, _, _ = controller(worker)
        checks.timeout_seconds = .01
        checks.start()
        await checks.task
        assert checks.snapshot()["state"] == "failed"
        assert "timed out" in checks.snapshot()["message"]
        assert worker.returncode is not None and checks.process is None
        now[0] += 31
        worker = Worker(delayed=True)

        async def spawn(*args, **kwargs):
            return worker

        checks.spawn = spawn
        checks.start()
        while checks.process is None:
            await asyncio.sleep(0)
        await asyncio.gather(checks.cancel(), checks.cancel())
        assert checks.snapshot()["state"] == "cancelled"
        assert worker.returncode is not None and checks.process is None

    asyncio.run(scenario())


def test_stop_during_spawn_waits_for_the_owned_handle_and_rejects_late_success():
    async def scenario():
        checks, _, _, _ = controller()
        spawned = asyncio.Event()
        release = asyncio.Event()
        worker = Worker(delayed=True)

        async def spawn(*args, **kwargs):
            spawned.set()
            await release.wait()
            return worker

        checks.spawn = spawn
        checks.start()
        await spawned.wait()
        stopping = asyncio.create_task(checks.cancel())
        await asyncio.sleep(0)
        assert not stopping.done()
        release.set()
        await stopping
        assert worker.returncode is not None and checks.process is None
        assert checks.snapshot()["state"] == "cancelled"

    asyncio.run(scenario())
