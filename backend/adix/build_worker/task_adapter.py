"""Scoped source-as-data audit for the existing structural verification tool."""

import asyncio
import hashlib
import os
from pathlib import Path
import stat
import uuid

from ..agent.contracts import AgentAuthority
from ..agent.verification import inspect_project_structure
from .audit_pin import AuditPinError, load_audit_pin, qualification_ready
from .source_contracts import (
    SourceContractError,
    canonical,
    create_snapshot,
    declared_paths,
    make_request,
    valid_path,
    validate_result,
)
from .source_session import SourceAuditSession
from .transport import DockerTransport, WorkerTransportError


class SourceAuditError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Scoped source audit unavailable ({code}).")


def _indirect(path):
    value = path.lstat()
    return (
        path.is_symlink()
        or getattr(path, "is_junction", lambda: False)()
        or bool(
            getattr(value, "st_file_attributes", 0)
            & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 1024)
        )
    )


class SourceAuditAdapter:
    def __init__(
        self,
        workspace,
        journal_root=None,
        *,
        session_factory=None,
        pin_loader=load_audit_pin,
        qualified=qualification_ready,
    ):
        self.workspace = workspace
        self._journal_root = (
            Path(journal_root)
            if journal_root is not None
            else workspace.base_dir.parent / "source-audit-journal"
        )
        self._factory, self._pin_loader, self._qualified = session_factory, pin_loader, qualified
        self._active, self._epoch, self._closed = None, 0, False
        self._cleanup_failure = None

    def _authorize(self, authority, epoch):
        if self._cleanup_failure is not None:
            raise SourceAuditError(self._cleanup_failure)
        if not isinstance(authority, AgentAuthority) or self._closed or epoch != self._epoch:
            raise SourceAuditError("source_authority_unavailable")
        authority.validate_context(workspace=self.workspace)
        if "verify_project" not in authority.allowed_tools or authority.steps_executed < 1:
            raise SourceAuditError("source_authority_unavailable")

    def _read_one(self, root, relative, *, authorize):
        authorize()
        relative = valid_path(relative)
        path = root
        for component in relative.split("/"):
            authorize()
            path = path / component
            if _indirect(path):
                raise SourceAuditError("source_alias_denied")
        before = path.lstat()
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_nlink != 1
            or not 1 <= before.st_size <= 32768
            or path.resolve() != root / relative
        ):
            raise SourceAuditError("source_file_unavailable")
        authorize()
        with path.open("rb") as stream:
            opened = os.fstat(stream.fileno())
            if (opened.st_dev, opened.st_ino, opened.st_nlink) != (before.st_dev, before.st_ino, 1):
                raise SourceAuditError("source_changed")
            authorize()
            raw = stream.read(32769)
            final_open = os.fstat(stream.fileno())
        again = root
        for component in relative.split("/"):
            again /= component
            if _indirect(again):
                raise SourceAuditError("source_alias_denied")
        after = path.lstat()
        authorize()

        def identity(value):
            return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_nlink)

        if (
            len(raw) != before.st_size
            or identity(before) != identity(after)
            or identity(before) != identity(final_open)
        ):
            raise SourceAuditError("source_changed")
        return raw

    def _snapshot(self, authority, *, authorize):
        authorize()
        root = self.workspace.base_dir / authority.project_id
        if (
            not root.is_dir()
            or _indirect(root)
            or root.resolve() != root
            or str(root) != authority.project_root
        ):
            raise SourceAuditError("source_project_unavailable")
        index = self._read_one(root, "index.html", authorize=authorize)
        paths = declared_paths(index)
        if not 1 <= len(paths) <= 16:
            raise SourceAuditError("source_snapshot_invalid")
        files, total = {}, 0
        for relative in paths:
            authorize()
            raw = self._read_one(root, relative, authorize=authorize)
            total += len(raw)
            if total > 131072:
                raise SourceAuditError("source_snapshot_invalid")
            files[relative] = raw
        if files.get("index.html") != index:
            raise SourceAuditError("source_changed")
        return create_snapshot(files)

    def _session(self):
        if self._factory is not None:
            return self._factory()
        pin = self._pin_loader()
        if pin is None or not self._qualified(pin):
            raise SourceAuditError("source_profile_unavailable")
        return SourceAuditSession(DockerTransport(input_limit=262144), pin, self._journal_root)

    async def verify(self, authority, target):
        epoch = self._epoch
        self._authorize(authority, epoch)
        if target not in {"web", "game"}:
            raise SourceAuditError("source_target_unsupported")
        if self._active is not None:
            raise SourceAuditError("source_audit_busy")
        operation = asyncio.create_task(self._verify(authority, target, epoch))
        self._active = operation
        try:
            return await asyncio.shield(operation)
        except asyncio.CancelledError:
            if not operation.done() and not operation.cancelling():
                operation.cancel()
            await asyncio.wait({operation}, timeout=30)
            raise
        finally:
            if operation.done():
                self._done(operation)
            else:
                operation.add_done_callback(self._done)

    def _done(self, operation):
        if self._active is operation:
            self._active = None
        if not operation.cancelled():
            failure = operation.exception()
            code = getattr(failure, "code", None)
            if code in {"source_cleanup_required", "source_cleanup_pending", "worker_cli_cleanup_pending", "worker_cleanup_required"}:
                self._cleanup_failure = code

    async def _verify(self, authority, target, epoch):
        session = None
        try:
            self._authorize(authority, epoch)
            session = self._session()
            self._authorize(authority, epoch)
            def authorize():
                self._authorize(authority, epoch)
            snapshot = self._snapshot(authority, authorize=authorize)
            spec = authority._registry.specification(authority)
            binding = {
                "task_id": authority.task_id,
                "project_id": authority.project_id,
                "attempt_id": authority.source_request_id,
                "source_request_id": spec.source_request_id,
                "scope_id": authority.scope_id,
                "goal_sha256": authority.goal_sha256,
                "spec_sha256": hashlib.sha256(canonical(spec.to_dict())).hexdigest(),
                "cancel_generation": authority.cancel_generation,
                "task_generation": authority.task_generation,
            }
            request = make_request(str(uuid.uuid4()), binding, target, snapshot)

            def validate():
                self._authorize(authority, epoch)
                if self._snapshot(authority, authorize=authorize) != snapshot:
                    raise SourceAuditError("source_changed")

            result = await session.audit(request, validate_context=validate)
            result = validate_result(canonical(result), request)
            await session.close()
            session = None
            validate()
            source_files = {item.path: item for item in snapshot.files}

            def read_source(paths):
                # Recheck current files through the same per-read authority and
                # alias guards; the existing parser receives immutable bytes.
                validate()
                return {path: (source_files[path].data(), source_files[path].sha256) for path in paths}

            structure = inspect_project_structure(
                self.workspace, authority.project_id, target, read_source=read_source
            )
            expected = {item.path: item.sha256 for item in snapshot.files}
            if (
                structure["artifact_digests"] != expected
                or structure["verified"] != result["verified"]
            ):
                raise SourceAuditError("source_parent_verification_failed")
            report = {
                "schema_version": 1,
                "scope": "source_as_data_structural_only",
                "result": result,
            }
            report_bytes = canonical(report)
            if len(report_bytes) > 65536:
                raise SourceAuditError("source_report_too_large")
            report_path = (
                f"reports/source-audit-{authority.source_request_id}-{request.run_id}.json"
            )
            with self.workspace.publication_scope(
                lambda: authority.publication_guard(workspace=self.workspace)
            ):
                validate()
                self.workspace.write_file(authority.project_id, report_path, report_bytes)
            self._authorize(authority, epoch)
            return {
                **structure,
                "report_path": report_path,
                "report_sha256": hashlib.sha256(report_bytes).hexdigest(),
                "source_audit": {
                    "protocol": "source-audit-v1",
                    "run_id": request.run_id,
                    "snapshot_sha256": snapshot.sha256,
                },
            }
        except (SourceContractError, AuditPinError, WorkerTransportError) as error:
            raise SourceAuditError(error.code) from None
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            if isinstance(error, SourceAuditError):
                raise
            raise SourceAuditError("source_audit_failed") from None
        finally:
            if session is not None:
                await session.close()

    async def cancel(self):
        self._epoch += 1
        operation = self._active
        if operation is None:
            if self._cleanup_failure is not None:
                raise SourceAuditError(self._cleanup_failure)
            return False
        if not operation.done() and not operation.cancelling():
            operation.cancel()
        await asyncio.wait({operation}, timeout=30)
        if not operation.done():
            raise SourceAuditError("source_cleanup_pending")
        self._done(operation)
        if not operation.cancelled():
            failure = operation.exception()
            if failure is not None:
                raise failure
        return True

    async def close(self):
        self._closed = True
        try:
            await self.cancel()
        except Exception:
            pass
