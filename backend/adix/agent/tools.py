"""Tool Gateway for safe, scoped execution of agentic Windows operations."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import logging
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any
import weakref

from adix.builders import GameBuilder, WebBuilder
from .contracts import AgentAuthority, ToolCall, ToolResult
from .verification import MAX_FILE_BYTES, artifact_digests, inspect_project_structure, read_artifacts
from .permissions import (
    sanitize_observation,
    validate_authority,
    validate_folder_target,
    validate_safe_relpath,
)

if TYPE_CHECKING:
    from adix.store import Store
    from adix.workspace.manager import WorkspaceManager

logger = logging.getLogger("adix.agent.tools")

@dataclass(frozen=True)
class GatewayAttestation:
    task_id: str
    project_id: str
    attempt_id: str
    tool_name: str
    artifact_digests: tuple[tuple[str, str], ...]
    arguments_sha256: str
    output_sha256: str


_ATTESTATIONS: dict[int, tuple[weakref.ReferenceType, GatewayAttestation]] = {}


def _json_digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")).hexdigest()


def _seal_result(result: ToolResult, call: ToolCall, authority: AgentAuthority):
    output = result.output
    digests = output.get("artifact_digests", {}) if isinstance(output, dict) else {}
    seal = GatewayAttestation(authority.task_id, authority.project_id, authority.source_request_id,
                              call.tool_name, tuple(sorted(digests.items())), _json_digest(call.arguments),
                              _json_digest(output))
    key = id(result)
    _ATTESTATIONS[key] = (weakref.ref(result, lambda _ref: _ATTESTATIONS.pop(key, None)), seal)


def gateway_attestation(result: ToolResult, call: ToolCall) -> GatewayAttestation | None:
    """Identity proof stays in memory; diagnostic output fields cannot recreate it."""
    pair = _ATTESTATIONS.get(id(result))
    if not pair or pair[0]() is not result or not result.success:
        return None
    seal = pair[1]
    try:
        if (call.call_id != result.call_id or call.tool_name != result.tool_name or call.tool_name != seal.tool_name
                or _json_digest(call.arguments) != seal.arguments_sha256 or _json_digest(result.output) != seal.output_sha256):
            return None
    except (ValueError, TypeError, RecursionError):
        return None
    return seal


TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "list_files": {
        "name": "list_files",
        "description": "List files in the active project workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "subdirectory": {
                    "type": "string",
                    "description": "Optional relative subdirectory to inspect.",
                }
            },
        },
    },
    "read_file": {
        "name": "read_file",
        "description": "Read bounded text content from a workspace file.",
        "parameters": {
            "type": "object",
            "properties": {
                "rel_path": {
                    "type": "string",
                    "description": "Relative path to the file inside the project workspace.",
                },
                "max_bytes": {
                    "type": "integer",
                    "description": "Maximum bytes to read (default 100,000).",
                },
            },
            "required": ["rel_path"],
        },
    },
    "write_file": {
        "name": "write_file",
        "description": "Write text content to a file inside the project workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "rel_path": {
                    "type": "string",
                    "description": "Relative path for the new or updated file.",
                },
                "content": {
                    "type": "string",
                    "description": "Text content to write.",
                },
            },
            "required": ["rel_path", "content"],
        },
    },
    "create_project": {
        "name": "create_project",
        "description": "Scaffold a new project in the workspace from templates (web or game).",
        "parameters": {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "enum": ["web", "game"],
                    "description": "Project target type: web or game.",
                },
                "title": {
                    "type": "string",
                    "description": "Project title.",
                },
                "prompt": {
                    "type": "string",
                    "description": "Specification or theme description.",
                },
                "game_type": {
                    "type": "string",
                    "enum": ["snake", "space_shooter", "breakout"],
                    "description": "Game type if target is game.",
                },
            },
            "required": ["target", "title", "prompt"],
        },
    },
    "verify_project": {
        "name": "verify_project",
        "description": "Run bounded HTML/asset/canvas structural checks; browser and game behavior are not executed.",
        "parameters": {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "enum": ["web", "game"],
                    "description": "Project target type to verify.",
                }
            },
            "required": ["target"],
        },
    },
    "verify_template_behavior": {
        "name": "verify_template_behavior",
        "description": "Exercise only an exact trusted public showcase or Snake template in the separately qualified browser worker.",
        "parameters": {
            "type": "object",
            "properties": {
                "profile": {
                    "type": "string",
                    "enum": ["showcase_v1", "snake_v1"],
                }
            },
            "required": ["profile"],
            "additionalProperties": False,
        },
    },
    "open_workspace_folder": {
        "name": "open_workspace_folder",
        "description": "Open the project workspace folder in Windows File Explorer.",
        "parameters": {
            "type": "object",
            "properties": {
                "subpath": {
                    "type": "string",
                    "description": "Optional relative subfolder to open.",
                }
            },
        },
    },
    "get_task_status": {
        "name": "get_task_status",
        "description": "Retrieve current state and progress of the active task.",
        "parameters": {
            "type": "object",
            "properties": {},
        },
    },
    "organize_workspace": {
        "name": "organize_workspace",
        "description": "Organize workspace files into categorized subfolders (documents, code, media, data) and produce an organization manifest.",
        "parameters": {
            "type": "object",
            "properties": {
                "destination_dir": {
                    "type": "string",
                    "description": "Relative target subfolder for organized structure (default 'organized').",
                }
            },
        },
    },
    "summarize_document": {
        "name": "summarize_document",
        "description": "Read a workspace document, extract structured executive summary and key takeaways, and write a summary markdown report.",
        "parameters": {
            "type": "object",
            "properties": {
                "rel_path": {
                    "type": "string",
                    "description": "Relative path of document to summarize.",
                },
                "output_rel_path": {
                    "type": "string",
                    "description": "Optional relative path for saving markdown summary report.",
                },
            },
            "required": ["rel_path"],
        },
    },
}


class ToolGateway:
    """Secure, allowlisted gateway executing tools strictly within scoped authority."""

    def __init__(
        self,
        workspace_manager: WorkspaceManager,
        store: Store | None = None,
        source_auditor=None,
        browser_auditor=None,
    ) -> None:
        self.workspace = workspace_manager
        self.store = store
        self.source_auditor = source_auditor
        self.browser_auditor = browser_auditor

    def get_schemas(self, allowed_tools: set[str] | None = None) -> list[dict[str, Any]]:
        """Return schema definitions for permitted tools."""
        if allowed_tools is None:
            return list(TOOL_SCHEMAS.values())
        return [schema for name, schema in TOOL_SCHEMAS.items() if name in allowed_tools]

    async def dispatch(self, call: ToolCall, authority: AgentAuthority) -> ToolResult:
        """Validate authority and dispatch tool invocation safely."""
        try:
            authority.validate_context(workspace=self.workspace)
            validate_authority(authority, call.tool_name)
            authority.increment_step()

            handler_name = f"_handle_{call.tool_name}"
            handler = getattr(self, handler_name, None)
            if not handler:
                raise ValueError(f"Unknown or unimplemented tool: '{call.tool_name}'")

            args = call.arguments or {}
            with self.workspace.publication_scope(lambda: authority.publication_guard(workspace=self.workspace)):
                raw_output = await handler(authority, **args)
            authority.validate_context(workspace=self.workspace)
            safe_output = sanitize_observation(raw_output)
            if isinstance(safe_output, dict) and "artifact_digests" in safe_output:
                safe_output["attempt_id"] = authority.source_request_id
            result = ToolResult(
                call_id=call.call_id,
                tool_name=call.tool_name,
                success=True,
                output=safe_output,
            )
            _seal_result(result, call, authority)
            return result
        except Exception as exc:
            logger.warning("Tool %s failed: %s", call.tool_name, exc)
            return ToolResult(
                call_id=call.call_id,
                tool_name=call.tool_name,
                success=False,
                output=None,
                error=str(exc),
            )

    async def _handle_list_files(
        self, authority: AgentAuthority, subdirectory: str | None = None
    ) -> list[dict[str, Any]]:
        if subdirectory:
            rel = validate_safe_relpath(subdirectory)
        else:
            rel = ""
        files = self.workspace.list_files(authority.project_id)
        if rel:
            rel_prefix = rel.rstrip("/") + "/"
            files = [f for f in files if f.path.startswith(rel_prefix)]
        return [
            {"path": f.path, "size_bytes": f.size_bytes, "modified_at": f.modified_at}
            for f in files
        ]

    async def _handle_read_file(
        self, authority: AgentAuthority, rel_path: str, max_bytes: int = 100_000
    ) -> dict[str, Any]:
        safe_rel = validate_safe_relpath(rel_path)
        content = self.workspace.read_file(
            authority.project_id, safe_rel, max_bytes=min(max_bytes, 500_000)
        )
        return {"path": safe_rel, "content": content, "size_chars": len(content)}

    async def _handle_write_file(
        self, authority: AgentAuthority, rel_path: str, content: str
    ) -> dict[str, Any]:
        safe_rel = validate_safe_relpath(rel_path)
        if not isinstance(content, str):
            raise ValueError("File content must be a string.")
        size = len(content.encode("utf-8"))
        if size > MAX_FILE_BYTES:
            raise ValueError("Artifact content exceeds the bounded write allowance.")
        target_path = self.workspace.write_file(authority.project_id, safe_rel, content)
        return {
            "path": safe_rel,
            "bytes_written": size,
            "exists": target_path.is_file(),
            "artifact_digests": artifact_digests(self.workspace, authority.project_id, [safe_rel]),
        }

    async def _handle_create_project(
        self,
        authority: AgentAuthority,
        target: str,
        title: str,
        prompt: str,
        game_type: str | None = None,
    ) -> dict[str, Any]:
        if target == "web":
            written = WebBuilder.scaffold(self.workspace, authority.project_id, title, prompt)
        elif target == "game":
            written = GameBuilder.scaffold(
                self.workspace, authority.project_id, title, prompt, game_type=game_type
            )
        else:
            raise ValueError(f"Target '{target}' is unsupported for template scaffolding.")

        return {
            "target": target,
            "title": title,
            "files_created": written,
            "count": len(written),
            "artifact_digests": artifact_digests(self.workspace, authority.project_id, written),
        }

    async def _handle_verify_template_behavior(
        self, authority: AgentAuthority, profile: str
    ) -> dict[str, Any]:
        if not isinstance(profile, str) or profile not in {"showcase_v1", "snake_v1"}:
            raise ValueError("Trusted template browser profile is unsupported.")
        if self.browser_auditor is None:
            raise ValueError("Trusted template browser verification is unavailable.")
        return await self.browser_auditor.verify(authority, profile)

    async def _handle_verify_project(
        self, authority: AgentAuthority, target: str
    ) -> dict[str, Any]:
        if self.source_auditor is not None:
            return await self.source_auditor.verify(authority, target)
        return inspect_project_structure(self.workspace, authority.project_id, target)

    async def _handle_open_workspace_folder(
        self, authority: AgentAuthority, subpath: str | None = None
    ) -> dict[str, Any]:
        project_dir = self.workspace.get_project_dir(authority.project_id)
        if subpath:
            safe_rel = validate_safe_relpath(subpath)
            target = (project_dir / safe_rel).resolve()
            if not target.is_relative_to(project_dir):
                raise PermissionError("Target folder escapes project workspace.")
        else:
            target = project_dir

        validate_folder_target(target)

        # Open in Explorer without shell injection or executing binaries
        with authority.publication_guard(workspace=self.workspace):
            if hasattr(os, "startfile"):
                os.startfile(str(target))
            else:
                import subprocess
                subprocess.Popen(["explorer.exe", str(target)])

        return {"opened": True, "path": str(target)}

    async def _handle_get_task_status(
        self, authority: AgentAuthority
    ) -> dict[str, Any]:
        if not self.store:
            return {"task_id": authority.task_id, "status": "unknown"}
        task = self.store.get_task(authority.task_id)
        return task or {"task_id": authority.task_id, "status": "not_found"}

    async def _handle_organize_workspace(
        self, authority: AgentAuthority, destination_dir: str = "organized"
    ) -> dict[str, Any]:
        safe_dest = "/".join(part for part in validate_safe_relpath(destination_dir).split("/") if part)
        project_dir = Path(authority.project_root)

        categories = {
            "documents": {".txt", ".md", ".pdf", ".docx", ".doc", ".rtf"},
            "code": {".py", ".js", ".html", ".css", ".ts", ".json", ".rs", ".cpp", ".c", ".sh", ".ps1"},
            "media": {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".wav", ".mp3", ".mp4"},
            "data": {".csv", ".tsv", ".xml", ".sqlite", ".db", ".yaml", ".yml"},
        }

        def destination(rel):
            path = self.workspace.resolve_safe_path(authority.project_id, rel)
            if path != project_dir / rel:
                raise PermissionError("Aliased organization destinations are prohibited.")
            return path

        manifest_rel = f"{safe_dest}/organization_manifest.json"
        manifest_target = destination(manifest_rel)
        # Enumerate/read a bounded snapshot before any copy. Limit both directory
        # entries and bytes; scandir avoids building an unbounded recursive list.
        prepared, targets, total_bytes, entries_seen = [], set(), 0, 0
        pending = [project_dir] if project_dir.exists() else []
        while pending:
            with os.scandir(pending.pop()) as entries:
                for entry in entries:
                    entries_seen += 1
                    if entries_seen > 256:
                        raise ValueError("Organization exceeds the bounded entry allowance.")
                    rel = Path(entry.path).relative_to(project_dir).as_posix()
                    if rel == safe_dest or rel.startswith(f"{safe_dest}/") or rel == "organization_manifest.json":
                        continue
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
                    elif entry.is_file():
                        if len(prepared) >= 48:
                            raise ValueError("Organization exceeds the 48-file allowance.")
                        source_path = self.workspace.resolve_safe_path(authority.project_id, rel)
                        data, digest = read_artifacts(self.workspace, authority.project_id, [rel])[rel]
                        total_bytes += len(data)
                        if total_bytes > 3_000_000:
                            raise ValueError("Organization exceeds the 3 MB source allowance.")
                        category = next((name for name, extensions in categories.items()
                                         if source_path.suffix.lower() in extensions), "other")
                        target_rel = f"{safe_dest}/{category}/{source_path.name}"
                        target_path = destination(target_rel)
                        if target_path in targets or target_path == manifest_target:
                            raise ValueError("Organization has duplicate or conflicting destinations.")
                        targets.add(target_path)
                        prepared.append((rel, source_path, target_rel, target_path, category, data, digest))
                    elif entry.is_symlink():
                        raise PermissionError("Directory or dangling links cannot be organized.")
                    await asyncio.sleep(0)
                    authority.validate_context(workspace=self.workspace)
        source_ids = {(path.stat().st_dev, path.stat().st_ino) for _rel, path, *_rest in prepared}
        for path in [manifest_target, *targets]:
            if path.exists() and (path.stat().st_dev, path.stat().st_ino) in source_ids:
                raise PermissionError("Organization must preserve original file identities.")

        organized_files, observed_paths, expected_sources = [], [], {}
        counts: dict[str, int] = {}
        for rel, _source_path, target_rel, target_path, category, data, digest in sorted(prepared):
            await asyncio.sleep(0)
            authority.validate_context(workspace=self.workspace)
            if destination(target_rel) != target_path:
                raise PermissionError("Organization destination changed during execution.")
            self.workspace.write_file(authority.project_id, target_rel, data)
            observed_paths.extend([rel, target_rel])
            expected_sources[rel] = digest
            counts[category] = counts.get(category, 0) + 1
            organized_files.append({"original": rel, "organized": target_rel,
                                    "category": category, "size_bytes": len(data)})

        manifest = {
            "task_id": authority.task_id,
            "project_id": authority.project_id,
            "organized_at": datetime.now(timezone.utc).isoformat(),
            "destination": safe_dest,
            "total_files_organized": len(organized_files),
            "categories": counts,
            "files": organized_files,
        }
        authority.validate_context(workspace=self.workspace)
        if destination(manifest_rel) != manifest_target:
            raise PermissionError("Organization manifest destination changed during execution.")
        self.workspace.write_file(
            authority.project_id,
            manifest_rel,
            json.dumps(manifest, indent=2, ensure_ascii=False),
        )
        digests = artifact_digests(self.workspace, authority.project_id, [manifest_rel, *observed_paths])
        if any(digests[path] != digest for path, digest in expected_sources.items()):
            raise ValueError("Organization sources changed during execution.")

        return {
            "destination": safe_dest,
            "total_organized": len(organized_files),
            "categories": counts,
            "manifest_path": manifest_rel,
            "artifact_digests": digests,
        }

    async def _handle_summarize_document(
        self, authority: AgentAuthority, rel_path: str, output_rel_path: str | None = None
    ) -> dict[str, Any]:
        safe_rel = validate_safe_relpath(rel_path)
        source = read_artifacts(self.workspace, authority.project_id, [safe_rel])[safe_rel]
        content = source[0][:200_000].decode("utf-8", errors="replace")

        # Sanitize any prompt injection before passing into specialist or processing
        sanitized_content = sanitize_observation(content)

        from adix.specialists import DocumentSpecialist
        analysis = DocumentSpecialist.summarize(sanitized_content)

        stem = Path(safe_rel).stem
        target_out = validate_safe_relpath(output_rel_path) if output_rel_path else f"reports/{stem}_summary.md"
        source_path = self.workspace.resolve_safe_path(authority.project_id, safe_rel)
        output_path = self.workspace.resolve_safe_path(authority.project_id, target_out)
        if output_path == source_path or output_path.exists() and output_path.samefile(source_path):
            raise PermissionError("A document summary cannot overwrite its source.")

        markdown_report = (
            f"# Executive Summary: {stem}\n\n"
            f"**Source Document:** `{safe_rel}`  \n"
            f"**Word Count:** {analysis['word_count']} words | **Character Count:** {analysis['char_count']}\n\n"
            f"## Executive Overview\n\n{analysis['executive_summary']}\n\n"
            f"## Key Takeaways\n\n"
        )
        for takeaway in analysis["key_takeaways"]:
            markdown_report += f"- {takeaway}\n"

        markdown_report += "\n## Action Items\n\n"
        for item in analysis["action_items"]:
            markdown_report += f"- [ ] {item}\n"

        self.workspace.write_file(authority.project_id, target_out, markdown_report)
        digests = artifact_digests(self.workspace, authority.project_id, [safe_rel, target_out])
        if digests[safe_rel] != source[1]:
            raise ValueError("Document source changed during the observed operation.")

        return {
            "source_document": safe_rel,
            "summary_path": target_out,
            "word_count": analysis["word_count"],
            "takeaways_count": len(analysis["key_takeaways"]),
            "action_items_count": len(analysis["action_items"]),
            "artifact_digests": digests,
        }
