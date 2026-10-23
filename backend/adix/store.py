import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_SETTINGS = {"language": "auto", "reduced_motion": False, "glow": 0.7, "voice_gender": "male"}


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
                    audio_path TEXT, created_at TEXT NOT NULL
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
            """)

            cols = [r["name"] for r in db.execute("PRAGMA table_info(tasks)")]
            if "artifacts_json" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN artifacts_json TEXT DEFAULT '[]'")
            if "updated_at" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN updated_at TEXT")
            if "project_id" not in cols:
                db.execute("ALTER TABLE tasks ADD COLUMN project_id TEXT")

            conv_cols = [r["name"] for r in db.execute("PRAGMA table_info(conversation)")]
            if "modules_json" not in conv_cols:
                db.execute("ALTER TABLE conversation ADD COLUMN modules_json TEXT DEFAULT '[]'")

            db.execute("UPDATE tasks SET status='interrupted', stage='Service restarted. Review before retrying.' WHERE status IN ('running','queued','paused')")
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
        artifacts_raw = row_dict.get("artifacts_json") or "[]"
        try:
            row_dict["artifacts"] = json.loads(artifacts_raw)
        except Exception:
            row_dict["artifacts"] = []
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
    ) -> dict | None:
        now_iso = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            updates = ["status = ?", "stage = ?", "updated_at = ?"]
            params: list[object] = [status, stage, now_iso]
            if artifacts is not None:
                updates.append("artifacts_json = ?")
                params.append(json.dumps(artifacts))
            if project_id is not None:
                updates.append("project_id = ?")
                params.append(project_id)
            params.append(task_id)
            db.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id = ?", tuple(params))
        return self.get_task(task_id)

    def get_next_queued_task(self) -> dict | None:
        with self.connection() as db:
            row = db.execute(
                "SELECT * FROM tasks WHERE status = 'queued' ORDER BY created_at ASC LIMIT 1"
            ).fetchone()
            if not row:
                return None
            return self._row_to_task(row)

    def stop(self, all_tasks=False):
        with self.connection() as db:
            query = "SELECT id FROM tasks WHERE status IN ('running','queued','paused')" if all_tasks else "SELECT id FROM tasks WHERE status='running' ORDER BY created_at LIMIT 1"
            ids = [row["id"] for row in db.execute(query)]
            for task_id in ids:
                db.execute("UPDATE tasks SET status='cancelled',stage='Stopped by physical control' WHERE id=?", (task_id,))
        return ids

    def create_task(self, title: str, stage: str = "Queued") -> dict:
        task_id = str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        with self.connection() as db:
            db.execute(
                "INSERT INTO tasks (id, title, status, stage, artifacts_json, created_at, updated_at) "
                "VALUES (?, ?, 'queued', ?, '[]', ?, ?)",
                (task_id, title, stage, created_at, created_at),
            )
        return {
            "id": task_id,
            "title": title,
            "status": "queued",
            "stage": stage,
            "artifacts": [],
            "created_at": created_at,
            "updated_at": created_at,
        }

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
    ) -> dict:
        msg_id = message_id or str(uuid.uuid4())
        created_at = datetime.now(timezone.utc).isoformat()
        mods = modules or []
        modules_raw = json.dumps(mods)
        with self.connection() as db:
            db.execute(
                "INSERT INTO conversation (id, role, text, language, verified, audio_path, created_at, modules_json) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (msg_id, role, text, language, 1 if verified else 0, audio_path, created_at, modules_raw),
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



