import asyncio

import pytest
from fastapi.testclient import TestClient

from adix.app import create_app
from adix.enterprise.department_workers import DEPARTMENT_DEFINITIONS, DepartmentWorkerManager
from adix.store import Store


def test_registry_contains_all_25_bounded_workers(tmp_path):
    manager = DepartmentWorkerManager(Store(tmp_path / "state.sqlite3"))

    async def run():
        await manager.start()
        try:
            workers = manager.get_workers()
            assert len(workers) == 25
            assert {worker["department_id"] for worker in workers} == set(range(1, 26))
            assert len(DEPARTMENT_DEFINITIONS) == 25
            assert all(worker["status"] == "idle" for worker in workers)
        finally:
            await manager.stop()

    asyncio.run(run())


def test_cycle_runs_safe_workers_and_blocks_high_impact_effects(tmp_path):
    manager = DepartmentWorkerManager(Store(tmp_path / "state.sqlite3"), poll_interval=0.01)

    async def run():
        await manager.start()
        try:
            cycle = manager.enqueue_cycle("Prepare the next product release")
            for _ in range(100):
                work = manager.get_work_items(limit=30)
                cycle_work = [item for item in work if item["source"] == "enterprise_cycle"]
                if len(cycle_work) == 25 and all(item["status"] in {"completed", "blocked"} for item in cycle_work):
                    break
                await asyncio.sleep(0.01)

            work = [item for item in manager.get_work_items(limit=30) if item["source"] == "enterprise_cycle"]
            assert len(work) == 25
            assert {item["status"] for item in work} == {"completed", "blocked"}
            assert any(item["status"] == "completed" for item in work)
            assert any(item["status"] == "blocked" and item["error_code"] == "approval_required" for item in work)
            assert all(item["result"]["side_effects"] == [] for item in work if item["result"])
            handoffs = [item for item in manager.get_handoffs(limit=30) if item["cycle_id"] == cycle["cycle_id"]]
            assert len(handoffs) == 24
            assert all(item["contract"]["side_effects_allowed"] is False for item in handoffs)
        finally:
            await manager.stop()

    asyncio.run(run())


def test_cancelled_work_cannot_be_completed_by_a_late_worker(tmp_path):
    manager = DepartmentWorkerManager(Store(tmp_path / "state.sqlite3"), poll_interval=0.01)

    async def run():
        await manager.start()
        try:
            work = manager.enqueue(2, "Cancel before execution")
            cancelled = manager.cancel(work["work_id"])
            assert cancelled["status"] == "cancelled"
            await asyncio.sleep(0.05)
            assert manager.get_work(work["work_id"])["status"] == "cancelled"
        finally:
            await manager.stop()

    asyncio.run(run())


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "state.sqlite3", manage_runtime=False)) as value:
        yield value


def test_enterprise_worker_api_exposes_registry_and_cycle(client):
    headers = {"X-Adix-Token": client.get("/api/session").json()["token"]}
    registry = client.get("/api/enterprise/workers", headers=headers)
    assert registry.status_code == 200
    assert registry.json()["department_count"] == 25
    assert registry.json()["runtime"] == "bounded_persisted_workers"

    cycle = client.post(
        "/api/enterprise/cycle",
        json={"goal": "Prepare a safe weekly operating review"},
        headers=headers,
    )
    assert cycle.status_code == 200
    assert cycle.json()["accepted"] is True
    assert cycle.json()["cycle"]["department_count"] == 25

    work = client.get("/api/enterprise/work?limit=30", headers=headers)
    assert work.status_code == 200
    assert len(work.json()["work"]) == 25
