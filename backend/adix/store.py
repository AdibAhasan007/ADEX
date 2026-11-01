import json
import math
import sqlite3
import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from .agent.task_spec import MAX_SPEC_BYTES, TaskSpec, parse_task_spec


DEFAULT_SETTINGS = {
    "language": "auto",
    "reduced_motion": False,
    "glow": 0.7,
    "voice_gender": "male",
    "live_voice": False,
    "owner_profile": {
        "full_name": "Adib Ahasan Chowdhury",
        "nickname": "Adib",
        "title_or_bio": "ADIX System Owner · Lead Engineer",
        "avatar_data": None,
    },
}


class Store:
    def __init__(self, path: Path):
        self.path = path
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, status TEXT NOT NULL,
                    stage TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS conversation (
                    id TEXT PRIMARY KEY, role TEXT NOT NULL, text TEXT NOT NULL,
                    language TEXT NOT NULL, verified INTEGER NOT NULL,
                    audio_path TEXT, created_at TEXT NOT NULL,
                    source TEXT NOT NULL DEFAULT 'pc'
                );
                CREATE TABLE IF NOT EXISTS core_memory (
                    id TEXT PRIMARY KEY, category TEXT NOT NULL, key TEXT NOT NULL,
                    fact TEXT NOT NULL, source TEXT NOT NULL, confidence REAL DEFAULT 1.0,
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS custom_skills (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL,
                    instructions TEXT NOT NULL, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS agency_deals (
                    id TEXT PRIMARY KEY, job_title TEXT NOT NULL, company_name TEXT NOT NULL,
                    quote TEXT, timeline TEXT, status TEXT NOT NULL, proposal_json TEXT NOT NULL,
                    task_id TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS remote_pairings (
                    id TEXT PRIMARY KEY, code_hash TEXT NOT NULL UNIQUE,
                    device_name TEXT NOT NULL, created_at REAL NOT NULL,
                    expires_at REAL NOT NULL, used_at REAL
                );
                CREATE TABLE IF NOT EXISTS remote_devices (
                    id TEXT PRIMARY KEY, device_name TEXT NOT NULL,
                    token_hash TEXT NOT NULL UNIQUE, created_at REAL NOT NULL,
                    expires_at REAL NOT NULL, last_seen_at REAL, revoked_at REAL
                );
                CREATE TABLE IF NOT EXISTS remote_notifications (
                    id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
                    level TEXT NOT NULL, created_at REAL NOT NULL, read_at REAL
                );
                CREATE TABLE IF NOT EXISTS remote_push_subscriptions (
                    id TEXT PRIMARY KEY, device_id TEXT NOT NULL, endpoint TEXT NOT NULL UNIQUE,
                    p256dh TEXT NOT NULL, auth TEXT NOT NULL, created_at REAL NOT NULL,
                    revoked_at REAL
                );
            """)

            cols = [r["name"] for r in db.execute("PRAGMA table_info(tasks)")]
            if "artifacts_json" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN artifacts_json TEXT DEFAULT '[]'")
            if "updated_at" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN updated_at TEXT")
            if "project_id" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN project_id TEXT")
            if "steps_json" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN steps_json TEXT DEFAULT '[]'")
            if "spec_json" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN spec_json TEXT")
            if "authority_generation" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN authority_generation INTEGER NOT NULL DEFAULT 0")
            for name, declaration in {
                "attempt_id": "TEXT", "lease_expires_at": "REAL", "error_code": "TEXT",
                "error_stage": "TEXT", "recovery_action": "TEXT", "verification_json": "TEXT DEFAULT '[]'",
            }.items():
                if name not in cols:
                    db.execute(f"ALTER TABLE tasks ADD COLUMN {name} {declaration}")

            conv_cols = [r["name"] for r in db.execute("PRAGMA table_info(conversation)")]
            if "modules_json" not in conv_cols:
                db.execute("ALTER TABLE conversation ADD COLUMN modules_json TEXT DEFAULT '[]'")
            if "source" not in conv_cols:
                db.execute("ALTER TABLE conversation ADD COLUMN source TEXT NOT NULL DEFAULT 'pc'")

            db.execute("UPDATE tasks SET status='interrupted', stage='Service restarted. Review before retrying.', authority_generation=authority_generation+1, lease_expires_at=NULL, error_code='service_restarted', error_stage='execution', recovery_action='Review saved outcomes and request fresh owner authorization.' WHERE status IN ('running','queued','paused','verifying')")
            db.execute(
                "UPDATE settings SET value=? WHERE key='language' AND value=?",
                (json.dumps("auto"), json.dumps("hi")),
            )

            # Seed default Core Memory for Adib if table is empty
            count = db.execute("SELECT count(*) as c FROM core_memory").fetchone()["c"]
            if count == 0:
                now_iso = datetime.now(timezone.utc).isoformat()
                defaults = [
                    ("adib_profile", "identity", "Adib — Lead Architect & Creator on Windows 11 Workstation", "system"),
                    ("adib_hardware", "workstation", "ASUS ROG Strix G16 (Intel Core i9-13980HX, NVIDIA GeForce RTX 4060 8GB VRAM, 16GB DDR5 RAM)", "telemetry"),
                    ("adib_languages", "languages", "Native Bengali (তপন / রেশমি) and English (Puck / Heart) only. Auto-detection supported.", "system"),
                    ("adib_behavior", "persona", "Direct, warm, respectful companion like JARVIS. Concise, empathetic, proactive.", "system"),
                    ("adib_security", "security", "Strict biometric voice verification (ECAPA2 DPAPI). Physical Stop button authoritative.", "security"),
                ]
                for key, cat, fact, src in defaults:
                    db.execute(
                        "INSERT INTO core_memory (id, category, key, fact, source, confidence, created_at, updated_at) "
                        "VALUES (?, ?, ?, ?, ?, 1.0, ?, ?)",
                        (str(uuid.uuid4()), cat, key, fact, src, now_iso, now_iso),
                    )

    @contextmanager
    def connection(self):
        with sqlite3.connect(self.path, timeout=5) as db:
            db.row_factory = sqlite3.Row
            yield db

    def create_remote_pairing(self, pairing_id: str, code_hash: str, device_name: str, expires_at: float):
        with self.connection() as db:
            db.execute(
                "INSERT INTO remote_pairings (id, code_hash, device_name, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                (pairing_id, code_hash, device_name, time.time(), expires_at),
            )

    def consume_remote_pairing(self, code_hash: str) -> dict | None:
        now = time.time()
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT id, device_name, expires_at FROM remote_pairings "
                "WHERE code_hash=? AND used_at IS NULL AND expires_at>?",
                (code_hash, now),
            ).fetchone()
            if row is None:
                return None
            db.execute("UPDATE remote_pairings SET used_at=? WHERE id=? AND used_at IS NULL", (now, row["id"]))
            return dict(row)

    def create_remote_device(
        self,
        device_id: str,
        device_name: str,
        token_hash: str,
        created_at: float,
        expires_at: float,
    ):
        with self.connection() as db:
            db.execute(
                "INSERT INTO remote_devices "
                "(id, device_name, token_hash, created_at, expires_at, last_seen_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (device_id, device_name, token_hash, created_at, expires_at, created_at),
            )

    def get_remote_device(self, token_hash: str) -> dict | None:
        with self.connection() as db:
            row = db.execute(
                "SELECT id AS device_id, device_name, created_at, expires_at, last_seen_at, revoked_at "
                "FROM remote_devices WHERE token_hash=?",
                (token_hash,),
            ).fetchone()
        return dict(row) if row is not None else None

    def touch_remote_device(self, device_id: str, last_seen_at: float):
        with self.connection() as db:
            db.execute(
                "UPDATE remote_devices SET last_seen_at=? WHERE id=? AND revoked_at IS NULL",
                (last_seen_at, device_id),
            )

    def revoke_remote_device(self, device_id: str, revoked_at: float) -> bool:
        with self.connection() as db:
            result = db.execute(
                "UPDATE remote_devices SET revoked_at=? WHERE id=? AND revoked_at IS NULL",
                (revoked_at, device_id),
            )
        return result.rowcount == 1

    def add_remote_notification(
        self,
        notification_id: str,
        title: str,
        body: str,
        level: str,
        created_at: float,
    ) -> str:
        with self.connection() as db:
            db.execute(
                "INSERT INTO remote_notifications (id, title, body, level, created_at) VALUES (?, ?, ?, ?, ?)",
                (notification_id, title, body, level, created_at),
            )
        return notification_id

    def remote_notifications(self, after_id: str | None = None, limit: int = 50) -> list[dict]:
        with self.connection() as db:
            if after_id:
                rows = db.execute(
                    "SELECT id, title, body, level, created_at, read_at FROM remote_notifications "
                    "WHERE created_at > COALESCE((SELECT created_at FROM remote_notifications WHERE id=?), 0) "
                    "ORDER BY created_at ASC LIMIT ?",
                    (after_id, limit),
                ).fetchall()
            else:
                rows = db.execute(
                    "SELECT id, title, body, level, created_at, read_at FROM remote_notifications "
                    "ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
        return [dict(row) for row in rows]

    def mark_remote_notifications_read(self, ids: list[str]):
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        with self.connection() as db:
            db.execute(
                f"UPDATE remote_notifications SET read_at=? WHERE id IN ({placeholders})",
                (time.time(), *ids),
            )

    def upsert_remote_push_subscription(
        self,
        subscription_id: str,
        device_id: str,
        endpoint: str,
        p256dh: str,
        auth: str,
        created_at: float,
    ):
        with self.connection() as db:
            db.execute(
                "INSERT INTO remote_push_subscriptions "
                "(id, device_id, endpoint, p256dh, auth, created_at, revoked_at) "
                "VALUES (?, ?, ?, ?, ?, ?, NULL) "
                "ON CONFLICT(endpoint) DO UPDATE SET device_id=excluded.device_id, "
                "p256dh=excluded.p256dh, auth=excluded.auth, created_at=excluded.created_at, revoked_at=NULL",
                (subscription_id, device_id, endpoint, p256dh, auth, created_at),
            )

    def remote_push_subscriptions(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute(
                "SELECT id, device_id, endpoint, p256dh, auth "
                "FROM remote_push_subscriptions WHERE revoked_at IS NULL"
            ).fetchall()
        return [dict(row) for row in rows]

    def revoke_remote_push_subscription(self, endpoint: str):
        with self.connection() as db:
            db.execute(
                "UPDATE remote_push_subscriptions SET revoked_at=? WHERE endpoint=?",
                (time.time(), endpoint),
            )

    def settings(self):
        with self.connection() as db:
            saved = {r["key"]: json.loads(r["value"]) for r in db.execute("SELECT key,value FROM settings")}
        return {**DEFAULT_SETTINGS, **saved, "owner_only": True, "typed_commands": False}

    def update_settings(self, patch: dict):
        with self.connection() as db:
            for key, value in patch.items():
                if key not in DEFAULT_SETTINGS:
                    raise ValueError("Not a preference")
                db.execute("INSERT INTO settings(key,value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, json.dumps(value)))
        return self.settings()

    def _row_to_task(self, row: sqlite3.Row | dict) -> dict:
        row_dict = dict(row)
        try:
            row_dict["verification_records"] = json.loads(row_dict.pop("verification_json", None) or "[]")
        except (ValueError, TypeError):
            row_dict["verification_records"] = []
        spec_raw = row_dict.pop("spec_json", None)
        row_dict.update(spec=None, execution_mode="legacy", spec_valid=True)
        if spec_raw is not None:
            try:
                if not isinstance(spec_raw, str) or len(spec_raw.encode("utf-8")) > MAX_SPEC_BYTES:
                    raise ValueError("Task specification exceeds its storage bound.")
                spec = parse_task_spec(json.loads(spec_raw))
                row_dict.update(spec=spec.to_dict(), execution_mode=spec.execution_mode)
            except (ValueError, TypeError, RecursionError):
                row_dict.update(execution_mode="invalid", spec_valid=False,
                                spec_error="Task specification is invalid; review before execution.")
        artifacts_raw = row_dict.get("artifacts_json") or "[]"
        try:
            row_dict["artifacts"] = json.loads(artifacts_raw)
        except Exception:
            row_dict["artifacts"] = []
        steps_raw = row_dict.get("steps_json") or "[]"
        try:
            row_dict["steps"] = json.loads(steps_raw)
        except Exception:
            row_dict["steps"] = []
        row_dict["updated_at"] = row_dict.get("updated_at") or row_dict["created_at"]
        row_dict["project_id"] = row_dict.get("project_id")
        return row_dict

    def tasks(self) -> list[dict]:
        with self.connection() as db:
            return [
                self._row_to_task(row)
                for row in db.execute("SELECT * FROM tasks ORDER BY created_at DESC, id DESC")
            ]

    def get_task(self, task_id: str) -> dict | None:
        with self.connection() as db:
            row = db.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
            if not row:
                return None
            return self._row_to_task(row)

    def update_task(
        self,
        task_id: str,
        status: str,
        stage: str,
        artifacts: list[str] | None = None,
        project_id: str | None = None,
        steps: list[dict] | None = None,
        expected_authority_generation: int | None = None,
        expected_attempt_id: str | None = None,
        expected_status: str | None = None,
        verification_records: list[dict] | None = None,
        error_code: str | None = None,
        error_stage: str | None = None,
        recovery_action: str | None = None,
    ) -> dict | None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            updates = ["status = ?", "stage = ?", "updated_at = ?"]
            params: list[object] = [status, stage, now_iso]
            if status in {"cancelled", "interrupted", "paused", "failed", "completed", "blocked"}:
                updates.append("authority_generation = authority_generation + 1")
            if artifacts is not None:
                updates.append("artifacts_json = ?")
                params.append(json.dumps(artifacts))
            if project_id is not None:
                updates.append("project_id = ?")
                params.append(project_id)
            if steps is not None:
                updates.append("steps_json = ?")
                params.append(json.dumps(steps, ensure_ascii=False))
            if verification_records is not None:
                updates.append("verification_json = ?")
                params.append(json.dumps(verification_records, ensure_ascii=False, allow_nan=False))
            for column, value in (("error_code", error_code), ("error_stage", error_stage), ("recovery_action", recovery_action)):
                if value is not None:
                    updates.append(f"{column} = ?")
                    params.append(value)
            params.append(task_id)
            generation_guard = ""
            if expected_authority_generation is not None:
                generation_guard = " AND authority_generation = ?"
                params.append(expected_authority_generation)
            if expected_attempt_id is not None:
                generation_guard += " AND attempt_id = ? AND lease_expires_at > ?"
                params.extend((expected_attempt_id, time.time()))
            if expected_status is not None:
                generation_guard += " AND status = ?"
                params.append(expected_status)
            # Cancellation is terminal. Keep this in the SQL predicate so a stale
            # worker in another thread cannot race a read/check and resurrect it.
            terminal_guard = (
                " AND status NOT IN ('cancelled','interrupted')"
                if status not in ("cancelled", "interrupted", "queued") else ""
            )
            db.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?{terminal_guard}{generation_guard}", tuple(params))
        return self.get_task(task_id)

    def resume_task(self, task_id: str) -> dict | None:
        """Safely resume an interrupted or failed task from its previous progress."""
        task = self.get_task(task_id)
        if not task:
            return None
        if task["status"] not in ("interrupted", "failed", "paused"):
            raise ValueError(f"Task '{task_id}' in state '{task['status']}' cannot be resumed.")
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            cursor = db.execute(
                "UPDATE tasks SET status = 'queued', stage = 'Awaiting fresh scoped authorization', updated_at = ?, authority_generation = authority_generation + 1, attempt_id=NULL,lease_expires_at=NULL,error_code=NULL,error_stage=NULL,recovery_action=NULL WHERE id = ? AND status IN ('interrupted','failed','paused') AND authority_generation=?",
                (now_iso, task_id, task["authority_generation"]),
            )
            if cursor.rowcount != 1:
                raise ValueError("Task state changed while resuming; review the current outcome.")
        return self.get_task(task_id)

    def get_next_queued_task(self) -> dict | None:
        with self.connection() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE status = 'queued' ORDER BY created_at ASC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            return self._row_to_task(row)

    def claim_task(self, task_id: str, attempt_id: str, project_id: str, *,
                   expected_generation: int, lease_expires_at: float) -> bool:
        """Reserve one worker lease; this method itself grants no owner authority."""
        try:
            valid_id = isinstance(attempt_id, str) and str(uuid.UUID(attempt_id)) == attempt_id
        except ValueError:
            valid_id = False
        if (not valid_id or type(expected_generation) is not int or expected_generation < 0
                or type(lease_expires_at) not in (int, float) or not math.isfinite(lease_expires_at)
                or not 0 < lease_expires_at - time.time() <= 600):
            raise ValueError("Invalid bounded task lease.")
        with self.connection() as db:
            cursor = db.execute(
                "UPDATE tasks SET status='running',stage='Authorized execution starting',attempt_id=?,lease_expires_at=?,project_id=?,error_code=NULL,error_stage=NULL,recovery_action=NULL,updated_at=? WHERE id=? AND status='queued' AND authority_generation=?",
                (attempt_id, lease_expires_at, project_id, datetime.now(timezone.utc).isoformat(), task_id, expected_generation),
            )
            return cursor.rowcount == 1

    def expire_task_leases(self, *, now: float | None = None) -> list[str]:
        now = time.time() if now is None else now
        with self.connection() as db:
            rows = db.execute("SELECT id FROM tasks WHERE status IN ('running','verifying') AND lease_expires_at IS NOT NULL AND lease_expires_at<=?", (now,)).fetchall()
            ids = [row["id"] for row in rows]
            for task_id in ids:
                db.execute("UPDATE tasks SET status='interrupted',stage='Execution lease expired. Review before retrying.',authority_generation=authority_generation+1,lease_expires_at=NULL,error_code='lease_expired',error_stage='execution',recovery_action='Review saved outcomes and request fresh owner authorization.' WHERE id=? AND status IN ('running','verifying') AND lease_expires_at<=?", (task_id, now))
            return ids

    def stop(self, all_tasks=False):
        with self.connection() as db:
            query = (
                "SELECT id FROM tasks WHERE status IN "
                "('running','queued','paused','verifying','blocked')"
                if all_tasks
                else "SELECT id FROM tasks WHERE status IN ('running','verifying') ORDER BY created_at LIMIT 1"
            )
            ids = [row["id"] for row in db.execute(query)]
            for task_id in ids:
                db.execute("UPDATE tasks SET status='cancelled',stage='Stopped by physical control',authority_generation=authority_generation+1 WHERE id=?", (task_id,))
        return ids

    def create_task(self, title: str, stage: str = "Queued", *, spec: TaskSpec | None = None) -> dict:
        encoded_spec = None if spec is None else json.dumps(parse_task_spec(spec).to_dict(), ensure_ascii=False, allow_nan=False)
        task_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            db.execute(
                "INSERT INTO tasks (id, title, status, stage, artifacts_json, created_at, updated_at, spec_json) "
                "VALUES (?, ?, 'queued', ?, '[]', ?, ?, ?)",
                (task_id, title, stage, created_at, created_at, encoded_spec),
            )
        return self.get_task(task_id)

    def conversation(self, limit: int = 50) -> list[dict]:
        with self.connection() as db:
            rows = db.execute(
                "SELECT * FROM conversation ORDER BY rowid ASC LIMIT ?",
                (limit,),
            )
            res = []
            for r in rows:
                mods = []
                if "modules_json" in r.keys() and r["modules_json"]:
                    try:
                        mods = json.loads(r["modules_json"])
                    except Exception:
                        mods = []
                res.append({
                    "id": r["id"],
                    "role": r["role"],
                    "text": r["text"],
                    "language": r["language"],
                    "verified": bool(r["verified"]),
                    "audio_path": r["audio_path"],
                    "audio_url": f"/api/conversation/audio/{r['id']}" if r["audio_path"] else None,
                    "created_at": r["created_at"],
                    "source": r["source"] or "pc",
                    "modules": mods,
                })
            return res

    def add_message(
        self,
        role: str,
        text: str,
        language: str = "en",
        verified: bool = True,
        audio_path: str | None = None,
        message_id: str | None = None,
        modules: list[dict] | None = None,
        source: str = "pc",
    ) -> dict:
        msg_id = message_id or str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        mods = modules or []
        modules_raw = json.dumps(mods)
        with self.connection() as db:
            db.execute(
                "INSERT INTO conversation (id, role, text, language, verified, audio_path, created_at, modules_json, source) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (msg_id, role, text, language, 1 if verified else 0, audio_path, created_at, modules_raw, source if source in {"pc", "phone"} else "pc"),
            )
        return {
            "id": msg_id,
            "role": role,
            "text": text,
            "language": language,
            "verified": verified,
            "audio_path": audio_path,
            "audio_url": f"/api/conversation/audio/{msg_id}" if audio_path else None,
            "created_at": created_at,
            "source": source if source in {"pc", "phone"} else "pc",
            "modules": mods,
        }

    def clear_conversation(self) -> None:
        with self.connection() as db:
            db.execute("DELETE FROM conversation")

    # --- Core Memory Management ---
    def get_core_memory(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM core_memory ORDER BY category ASC, updated_at DESC").fetchall()
            return [dict(r) for r in rows]

    def set_core_memory(self, key: str, fact: str, category: str = "personal", source: str = "user") -> dict:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            existing = db.execute("SELECT id FROM core_memory WHERE key = ?", (key,)).fetchone()
            if existing:
                mem_id = existing["id"]
                db.execute(
                    "UPDATE core_memory SET fact = ?, category = ?, source = ?, updated_at = ? WHERE id = ?",
                    (fact, category, source, now_iso, mem_id),
                )
            else:
                mem_id = str(uuid.uuid4())
                db.execute(
                    "INSERT INTO core_memory (id, category, key, fact, source, confidence, created_at, updated_at) "
                    "VALUES (?, ?, ?, ?, ?, 1.0, ?, ?)",
                    (mem_id, category, key, fact, source, now_iso, now_iso),
                )
        return {"id": mem_id, "key": key, "fact": fact, "category": category, "source": source, "updated_at": now_iso}

    def delete_core_memory(self, mem_id: str) -> bool:
        with self.connection() as db:
            cursor = db.execute("DELETE FROM core_memory WHERE id = ?", (mem_id,))
            return cursor.rowcount > 0

    # --- Custom Skills Management ---
    def get_custom_skills(self) -> list[dict]:
        with self.connection() as db:
            rows = db.execute("SELECT * FROM custom_skills ORDER BY created_at DESC").fetchall()
            return [dict(r) for r in rows]

    def add_custom_skill(self, name: str, description: str, instructions: str) -> dict:
        skill_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            db.execute(
                "INSERT INTO custom_skills (id, name, description, instructions, created_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (skill_id, name, description, instructions, created_at),
            )
        return {
            "id": skill_id,
            "name": name,
            "description": description,
            "instructions": instructions,
            "created_at": created_at,
        }

    def delete_custom_skill(self, skill_id: str) -> bool:
        with self.connection() as db:
            cursor = db.execute("DELETE FROM custom_skills WHERE id = ?", (skill_id,))
            return cursor.rowcount > 0

    # --- Agency Deals & Swarm Dispatch ---
    def save_deal(self, deal: dict) -> dict:
        now_iso = datetime.now(timezone.utc).isoformat()
        deal_id = deal.get("id") or str(uuid.uuid4())
        with self.connection() as db:
            db.execute(
                """
                INSERT INTO agency_deals (id, job_title, company_name, quote, timeline, status, proposal_json, task_id, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    job_title = excluded.job_title,
                    company_name = excluded.company_name,
                    quote = excluded.quote,
                    timeline = excluded.timeline,
                    status = excluded.status,
                    proposal_json = excluded.proposal_json,
                    task_id = excluded.task_id,
                    updated_at = excluded.updated_at
                """,
                (
                    deal_id,
                    deal["job_title"],
                    deal["company_name"],
                    deal.get("quote", ""),
                    deal.get("timeline", ""),
                    deal.get("status", "Active"),
                    json.dumps(deal.get("raw_proposal") or deal, ensure_ascii=False),
                    deal.get("task_id"),
                    deal.get("created_at") or now_iso,
                    now_iso,
                ),
            )
        return self.get_deal(deal_id)

    def get_deal(self, deal_id: str) -> dict | None:
        with self.connection() as db:
            row = db.execute("SELECT * FROM agency_deals WHERE id = ?", (deal_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["proposal"] = json.loads(d.get("proposal_json") or "{}")
            except Exception:
                d["proposal"] = {}
            return d

    def get_latest_deal(self) -> dict | None:
        with self.connection() as db:
            row = db.execute("SELECT * FROM agency_deals ORDER BY updated_at DESC, id DESC LIMIT 1").fetchone()
            if not row:
                return None
            d = dict(row)
            try:
                d["proposal"] = json.loads(d.get("proposal_json") or "{}")
            except Exception:
                d["proposal"] = {}
            return d
