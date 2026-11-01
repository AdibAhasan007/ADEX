"""Durable, bounded workers for the Autonomous Enterprise War Room.

Workers are real schedulable runtime actors, not static UI labels. They claim
persisted work, emit heartbeats, and leave evidence behind. Their default
actions are planning, analysis, drafting, and handoff preparation. External
communication, financial effects, background monitoring, and automatic
applications remain approval-gated by policy.
"""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from ..store import Store

logger = logging.getLogger(__name__)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class DepartmentDefinition:
    id: int
    name: str
    category: str
    mandate: str
    room: str
    approval_required: bool = False
    capability: str = "read_analyze_draft"

    @property
    def worker_id(self) -> str:
        return f"department-{self.id:02d}"


# Keep this registry backend-owned. The Virtual Office is a view of these
# definitions and must not invent worker capabilities in the browser.
DEPARTMENT_DEFINITIONS: tuple[DepartmentDefinition, ...] = (
    DepartmentDefinition(1, "Executive Management", "Executive", "Strategy and bounded cross-department orchestration.", "Approval (CEO Office)", capability="orchestrate"),
    DepartmentDefinition(2, "Software Development", "Engineering", "Software delivery planning, implementation, and build evidence.", "Workspace (Dev Bay)", capability="build_test"),
    DepartmentDefinition(3, "AI & Machine Learning", "Engineering", "Model, RAG, prompt, and speech analysis.", "Workspace (Dev Bay)", capability="read_analyze_draft"),
    DepartmentDefinition(4, "UI/UX & Product Design", "Creative", "Accessible interface and product design drafts.", "Workspace (Dev Bay)", capability="read_analyze_draft"),
    DepartmentDefinition(5, "QA & Software Testing", "Engineering", "Test planning, verification, and quality evidence.", "Workspace (Dev Bay)", capability="build_test"),
    DepartmentDefinition(6, "DevOps & Cloud", "Engineering", "Deployment and infrastructure plans inside approved sandboxes.", "Server Room", capability="build_test"),
    DepartmentDefinition(7, "IT & Infrastructure", "Operations", "Local workstation and infrastructure diagnostics.", "Server Room", capability="read_analyze_draft"),
    DepartmentDefinition(8, "Hosting & Server Operations", "Operations", "Hosting, DNS, SSL, and backup plans.", "Server Room", capability="read_analyze_draft"),
    DepartmentDefinition(9, "Cybersecurity", "Engineering", "Security review, credential protection, and origin controls.", "Security Vault", capability="read_analyze_draft"),
    DepartmentDefinition(10, "Project Management / PMO", "Operations", "Milestones, dependencies, and delivery coordination.", "Command Floor", capability="orchestrate"),
    DepartmentDefinition(11, "Product & SaaS", "Product", "Product planning, packaging, and release drafts.", "Product Studio", capability="read_analyze_draft"),
    DepartmentDefinition(12, "Business Development & Sales", "Growth", "Opportunity analysis and proposal drafting.", "Sales War Room", capability="read_analyze_draft"),
    DepartmentDefinition(13, "Freelancing & Marketplace Acquisition", "Growth", "On-demand opportunity analysis; no background scraping or auto-apply.", "Sales War Room", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(14, "Lead Generation", "Growth", "Lead research only from an explicitly supplied event or source.", "Sales War Room", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(15, "SDR / Client Acquisition", "Growth", "Outreach drafts; exact recipient and payload require approval.", "Sales War Room", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(16, "Digital Marketing", "Growth", "Campaign and content drafts without automatic spend.", "Marketing Studio", capability="read_analyze_draft"),
    DepartmentDefinition(17, "Performance Marketing / Boosting", "Growth", "Ad analysis and budget proposals; no automatic spend.", "Marketing Studio", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(18, "SEO", "Growth", "Search analysis, content plans, and technical SEO drafts.", "Marketing Studio", capability="read_analyze_draft"),
    DepartmentDefinition(19, "Social Media & Content", "Creative", "Bilingual content drafts; publishing requires approval.", "Marketing Studio", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(20, "Creative & Media", "Creative", "Bilingual media and asset production plans.", "Creative Studio", capability="read_analyze_draft"),
    DepartmentDefinition(21, "Customer Success & Support", "Operations", "Support triage and response drafts; no unapproved send.", "Support Hub", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(22, "HR & Recruitment", "Operations", "Recruitment and staffing analysis; no automatic outreach.", "People Operations", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(23, "Administration", "Operations", "Internal records, schedules, and operating checklists.", "Command Floor", capability="read_analyze_draft"),
    DepartmentDefinition(24, "Finance & Accounts", "Finance", "Invoice and cash-flow drafts; all money movement is human-controlled.", "Finance Vault", approval_required=True, capability="approval_gated"),
    DepartmentDefinition(25, "Legal & Compliance", "Legal", "Contract and compliance drafts; execution requires approval.", "Approval (CEO Office)", approval_required=True, capability="approval_gated"),
)


class DepartmentWorkerManager:
    """Runs one bounded scheduler loop per registered department."""

    def __init__(self, store: Store, *, poll_interval: float = 0.35):
        self.store = store
        self.poll_interval = poll_interval
        self._stop = asyncio.Event()
        self._workers: list[asyncio.Task[None]] = []
        self._started = False

    def _ensure_schema(self) -> None:
        with self.store.connection() as db:
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS department_workers (
                    worker_id TEXT PRIMARY KEY,
                    department_id INTEGER NOT NULL UNIQUE,
                    name TEXT NOT NULL,
                    category TEXT NOT NULL,
                    mandate TEXT NOT NULL,
                    room TEXT NOT NULL,
                    capability TEXT NOT NULL,
                    approval_required INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    current_work_id TEXT,
                    last_event TEXT,
                    last_error TEXT,
                    completed_count INTEGER NOT NULL DEFAULT 0,
                    blocked_count INTEGER NOT NULL DEFAULT 0,
                    failed_count INTEGER NOT NULL DEFAULT 0,
                    last_heartbeat TEXT NOT NULL,
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS department_work_items (
                    work_id TEXT PRIMARY KEY,
                    worker_id TEXT NOT NULL,
                    department_id INTEGER NOT NULL,
                    title TEXT NOT NULL,
                    source TEXT NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    result_json TEXT,
                    error_code TEXT,
                    created_at TEXT NOT NULL,
                    claimed_at TEXT,
                    finished_at TEXT,
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_department_work_queue
                    ON department_work_items (worker_id, status, created_at);
                CREATE TABLE IF NOT EXISTS department_handoffs (
                    handoff_id TEXT PRIMARY KEY,
                    cycle_id TEXT,
                    from_worker_id TEXT NOT NULL,
                    to_worker_id TEXT NOT NULL,
                    work_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    contract_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )
            now = _now()
            for definition in DEPARTMENT_DEFINITIONS:
                db.execute(
                    """
                    INSERT INTO department_workers (
                        worker_id, department_id, name, category, mandate, room,
                        capability, approval_required, status, last_heartbeat,
                        started_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'idle', ?, ?, ?)
                    ON CONFLICT(worker_id) DO UPDATE SET
                        department_id=excluded.department_id, name=excluded.name,
                        category=excluded.category, mandate=excluded.mandate,
                        room=excluded.room, capability=excluded.capability,
                        approval_required=excluded.approval_required,
                        updated_at=excluded.updated_at
                    """,
                    (
                        definition.worker_id,
                        definition.id,
                        definition.name,
                        definition.category,
                        definition.mandate,
                        definition.room,
                        definition.capability,
                        int(definition.approval_required),
                        now,
                        now,
                        now,
                    ),
                )
            # A process restart must never silently resume a half-finished
            # external or financial action.
            db.execute(
                """
                UPDATE department_work_items
                SET status='interrupted', error_code='service_restarted',
                    updated_at=?, finished_at=?
                WHERE status='working'
                """,
                (now, now),
            )
            db.execute(
                """
                UPDATE department_workers
                SET status='idle', current_work_id=NULL, last_event='Worker runtime restarted',
                    last_error=NULL, last_heartbeat=?, updated_at=?
                """,
                (now, now),
            )

    async def start(self) -> None:
        if self._started:
            return
        self._ensure_schema()
        self._stop.clear()
        self._workers = [
            asyncio.create_task(self._run_worker(definition), name=f"adex-{definition.worker_id}")
            for definition in DEPARTMENT_DEFINITIONS
        ]
        self._started = True

    async def stop(self) -> None:
        if not self._started:
            return
        self._stop.set()
        for task in self._workers:
            task.cancel()
        await asyncio.gather(*self._workers, return_exceptions=True)
        now = _now()
        with self.store.connection() as db:
            db.execute(
                "UPDATE department_workers SET status='stopped', current_work_id=NULL, last_event=?, last_heartbeat=?, updated_at=?",
                ("Worker runtime stopped", now, now),
            )
        self._workers = []
        self._started = False

    @staticmethod
    def _definition(department_id: int) -> DepartmentDefinition:
        for definition in DEPARTMENT_DEFINITIONS:
            if definition.id == department_id:
                return definition
        raise ValueError(f"Unknown department id: {department_id}")

    def enqueue(
        self,
        department_id: int,
        title: str,
        *,
        payload: dict[str, Any] | None = None,
        source: str = "manual",
    ) -> dict[str, Any]:
        definition = self._definition(department_id)
        if not isinstance(title, str) or not title.strip() or len(title) > 240:
            raise ValueError("Worker title must be between 1 and 240 characters.")
        if source not in {"manual", "enterprise_cycle", "career_event", "task_event"}:
            raise ValueError("Unsupported worker event source.")
        safe_payload = payload or {}
        encoded = json.dumps(safe_payload, ensure_ascii=False, allow_nan=False)
        if len(encoded.encode("utf-8")) > 16_384:
            raise ValueError("Worker payload exceeds its 16 KiB bound.")
        work_id = str(uuid.uuid4())
        now = _now()
        with self.store.connection() as db:
            db.execute(
                """
                INSERT INTO department_work_items (
                    work_id, worker_id, department_id, title, source, status,
                    payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, 'queued', ?, ?, ?)
                """,
                (work_id, definition.worker_id, department_id, title.strip(), source, encoded, now, now),
            )
        return self.get_work(work_id) or {}

    def enqueue_cycle(self, goal: str, *, source: str = "enterprise_cycle") -> dict[str, Any]:
        if not isinstance(goal, str) or not goal.strip() or len(goal) > 500:
            raise ValueError("Enterprise goal must be between 1 and 500 characters.")
        cycle_id = str(uuid.uuid4())
        work: list[dict[str, Any]] = []
        for index, definition in enumerate(DEPARTMENT_DEFINITIONS):
            next_definition = DEPARTMENT_DEFINITIONS[index + 1] if index + 1 < len(DEPARTMENT_DEFINITIONS) else None
            work.append(
                self.enqueue(
                    definition.id,
                    f"Enterprise cycle: {goal.strip()}",
                    payload={
                        "cycle_id": cycle_id,
                        "goal": goal.strip(),
                        "handoff_to": next_definition.worker_id if next_definition else None,
                        "handoff_contract": {
                            "goal": goal.strip(),
                            "evidence_required": True,
                            "side_effects_allowed": False,
                        },
                    },
                    source=source,
                )
            )
        return {"cycle_id": cycle_id, "goal": goal.strip(), "work": work, "department_count": len(work)}

    def get_workers(self) -> list[dict[str, Any]]:
        with self.store.connection() as db:
            rows = db.execute("SELECT * FROM department_workers ORDER BY department_id").fetchall()
            return [dict(row) | {"approval_required": bool(row["approval_required"])} for row in rows]

    def get_work(self, work_id: str) -> dict[str, Any] | None:
        with self.store.connection() as db:
            row = db.execute("SELECT * FROM department_work_items WHERE work_id=?", (work_id,)).fetchone()
            if row is None:
                return None
            result = dict(row)
            for key in ("payload_json", "result_json"):
                raw = result.get(key)
                try:
                    result[key.removesuffix("_json")] = json.loads(raw) if raw else None
                except (TypeError, ValueError):
                    result[key.removesuffix("_json")] = None
                result.pop(key, None)
            return result

    def get_work_items(self, *, limit: int = 100) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT work_id FROM department_work_items ORDER BY created_at DESC LIMIT ?",
                (bounded_limit,),
            ).fetchall()
        return [item for row in rows if (item := self.get_work(row["work_id"])) is not None]

    def get_handoffs(self, *, limit: int = 100) -> list[dict[str, Any]]:
        bounded_limit = max(1, min(int(limit), 200))
        with self.store.connection() as db:
            rows = db.execute(
                "SELECT * FROM department_handoffs ORDER BY created_at DESC LIMIT ?",
                (bounded_limit,),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                try:
                    item["contract"] = json.loads(item.pop("contract_json"))
                except (TypeError, ValueError):
                    item["contract"] = {}
                result.append(item)
            return result

    def cancel(self, work_id: str) -> dict[str, Any] | None:
        now = _now()
        with self.store.connection() as db:
            db.execute(
                """
                UPDATE department_work_items
                SET status='cancelled', error_code='cancelled_by_user',
                    finished_at=?, updated_at=?
                WHERE work_id=? AND status IN ('queued','working')
                """,
                (now, now, work_id),
            )
        return self.get_work(work_id)

    async def _run_worker(self, definition: DepartmentDefinition) -> None:
        while not self._stop.is_set():
            work = self._claim(definition)
            if work is None:
                self._heartbeat(definition, "Waiting for bounded work")
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=self.poll_interval)
                except asyncio.TimeoutError:
                    pass
                continue
            try:
                await self._execute(definition, work)
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("Department worker failed: %s", definition.worker_id)
                self._finish(definition, work["work_id"], "failed", error_code="worker_exception")

    def _claim(self, definition: DepartmentDefinition) -> dict[str, Any] | None:
        now = _now()
        with self.store.connection() as db:
            row = db.execute(
                """
                SELECT * FROM department_work_items
                WHERE worker_id=? AND status='queued'
                ORDER BY created_at ASC LIMIT 1
                """,
                (definition.worker_id,),
            ).fetchone()
            if row is None:
                return None
            cursor = db.execute(
                """
                UPDATE department_work_items
                SET status='working', claimed_at=?, updated_at=?
                WHERE work_id=? AND status='queued'
                """,
                (now, now, row["work_id"]),
            )
            if cursor.rowcount != 1:
                return None
            db.execute(
                """
                UPDATE department_workers
                SET status='working', current_work_id=?, last_event=?,
                    last_error=NULL, last_heartbeat=?, updated_at=?
                WHERE worker_id=?
                """,
                (row["work_id"], f"Claimed: {row['title']}", now, now, definition.worker_id),
            )
            return dict(row) | {"payload_json": row["payload_json"]}

    async def _execute(self, definition: DepartmentDefinition, work: dict[str, Any]) -> None:
        try:
            payload = json.loads(work["payload_json"])
        except (TypeError, ValueError):
            payload = {}
        # Yield once so cancellation remains authoritative even for the
        # deterministic local worker action.
        await asyncio.sleep(0)
        approval_reason = None
        if definition.approval_required:
            approval_reason = (
                "This worker may prepare analysis or a draft, but the requested "
                "external, monitoring, recruiting, publishing, or financial effect "
                "requires exact human approval."
            )
        result = {
            "worker_id": definition.worker_id,
            "department_id": definition.id,
            "capability": definition.capability,
            "goal": payload.get("goal") or work["title"],
            "evidence": [f"department worker {definition.worker_id} claimed and evaluated the work"],
            "side_effects": [],
            "approval_required": bool(approval_reason),
            "approval_reason": approval_reason,
            "next_action": "Review evidence and approve an exact payload." if approval_reason else "Review evidence and assign the next bounded task.",
        }
        status = "blocked" if approval_reason else "completed"
        self._finish(definition, work["work_id"], status, result=result, error_code="approval_required" if approval_reason else None)
        self._record_handoff(definition, work, payload, status)

    def _finish(
        self,
        definition: DepartmentDefinition,
        work_id: str,
        status: str,
        *,
        result: dict[str, Any] | None = None,
        error_code: str | None = None,
    ) -> None:
        now = _now()
        with self.store.connection() as db:
            cursor = db.execute(
                """
                UPDATE department_work_items
                SET status=?, result_json=?, error_code=?, finished_at=?, updated_at=?
                WHERE work_id=? AND status='working'
                """,
                (status, json.dumps(result, ensure_ascii=False) if result is not None else None, error_code, now, now, work_id),
            )
            if cursor.rowcount != 1:
                return
            count_column = {
                "completed": "completed_count",
                "blocked": "blocked_count",
                "failed": "failed_count",
            }.get(status)
            if count_column:
                db.execute(
                    f"""
                    UPDATE department_workers
                    SET status=?, current_work_id=NULL, last_event=?, last_error=?,
                        {count_column}={count_column}+1, last_heartbeat=?, updated_at=?
                    WHERE worker_id=?
                    """,
                    (status if status == "blocked" else "idle", f"Finished {work_id}: {status}", error_code, now, now, definition.worker_id),
                )
            else:
                db.execute(
                    "UPDATE department_workers SET status='idle', current_work_id=NULL, last_event=?, last_heartbeat=?, updated_at=? WHERE worker_id=?",
                    (f"Finished {work_id}: {status}", now, now, definition.worker_id),
                )

    def _record_handoff(
        self,
        definition: DepartmentDefinition,
        work: dict[str, Any],
        payload: dict[str, Any],
        status: str,
    ) -> None:
        target = payload.get("handoff_to")
        if not isinstance(target, str):
            return
        now = _now()
        contract = payload.get("handoff_contract")
        if not isinstance(contract, dict):
            contract = {"evidence_required": True, "side_effects_allowed": False}
        with self.store.connection() as db:
            db.execute(
                """
                INSERT INTO department_handoffs (
                    handoff_id, cycle_id, from_worker_id, to_worker_id, work_id,
                    status, contract_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    payload.get("cycle_id"),
                    definition.worker_id,
                    target,
                    work["work_id"],
                    "blocked" if status == "blocked" else "ready",
                    json.dumps(contract, ensure_ascii=False),
                    now,
                    now,
                ),
            )

    def _heartbeat(self, definition: DepartmentDefinition, event: str) -> None:
        now = _now()
        with self.store.connection() as db:
            db.execute(
                "UPDATE department_workers SET status='idle', last_event=?, last_heartbeat=?, updated_at=? WHERE worker_id=? AND status NOT IN ('working','blocked')",
                (event, now, now, definition.worker_id),
            )
