"""Scoped browser reports for exact trusted templates; never arbitrary source."""

import hashlib
import uuid

from ..agent.contracts import AgentAuthority
from .browser_contracts import PROFILES, make_browser_request, validate_browser_result
from .browser_pin import BrowserPinError, load_browser_pin, qualification_ready
from .browser_session import BrowserSession
from .browser_transport import BrowserDockerTransport
from .qualification import QualificationError
from .source_contracts import SourceContractError, canonical, make_request
from .task_adapter import SourceAuditAdapter, SourceAuditError
from .transport import WorkerTransportError


class BrowserAuditAdapter(SourceAuditAdapter):
    def __init__(self, workspace, journal_root=None, *, session_factory=None,
                 pin_loader=load_browser_pin, qualified=qualification_ready):
        super().__init__(workspace, journal_root or workspace.base_dir.parent / "browser-audit-journal",
                         session_factory=session_factory, pin_loader=pin_loader, qualified=qualified)

    def _authorize(self, authority, epoch):
        if self._cleanup_failure is not None:
            raise SourceAuditError(self._cleanup_failure)
        if not isinstance(authority, AgentAuthority) or self._closed or epoch != self._epoch:
            raise SourceAuditError("browser_authority_unavailable")
        authority.validate_context(workspace=self.workspace)
        if "verify_template_behavior" not in authority.allowed_tools or authority.steps_executed < 1:
            raise SourceAuditError("browser_authority_unavailable")

    def _session(self):
        if self._factory is not None:
            return self._factory()
        pin = self._pin_loader()
        if pin is None or not self._qualified(pin):
            raise SourceAuditError("browser_profile_unavailable")
        return BrowserSession(BrowserDockerTransport(input_limit=262144), pin, self._journal_root)

    async def verify(self, authority, profile):
        self._authorize(authority, self._epoch)
        if not isinstance(profile, str) or profile not in PROFILES:
            raise SourceAuditError("browser_profile_unsupported")
        return await super().verify(authority, PROFILES[profile])

    async def _verify(self, authority, target, epoch):
        profile = "showcase_v1" if target == "web" else "snake_v1"
        session = None
        try:
            self._authorize(authority, epoch)
            session = self._session()
            self._authorize(authority, epoch)

            def authorize():
                self._authorize(authority, epoch)

            snapshot = self._snapshot(authority, authorize=authorize)
            spec = authority._registry.specification(authority)
            binding = {"task_id": authority.task_id, "project_id": authority.project_id,
                       "attempt_id": authority.source_request_id, "source_request_id": spec.source_request_id,
                       "scope_id": authority.scope_id, "goal_sha256": authority.goal_sha256,
                       "spec_sha256": hashlib.sha256(canonical(spec.to_dict())).hexdigest(),
                       "cancel_generation": authority.cancel_generation, "task_generation": authority.task_generation}
            audit = make_request(str(uuid.uuid4()), binding, target, snapshot)
            # Diagnostic missing-handler/hang variants are never admitted here.
            request = make_browser_request(audit, profile, "normal", session.catalog)

            def validate():
                self._authorize(authority, epoch)
                if self._snapshot(authority, authorize=authorize) != snapshot:
                    raise SourceAuditError("browser_source_changed")

            result = await session.audit(request, validate_context=validate)
            result = validate_browser_result(canonical(result), request)
            await session.close()
            session = None
            validate()
            report = canonical({"schema_version": 1, "scope": "trusted_template_browser_only", "result": result})
            if len(report) > 65536:
                raise SourceAuditError("browser_report_too_large")
            report_path = f"reports/browser-audit-{authority.source_request_id}-{request.run_id}.json"
            with self.workspace.publication_scope(lambda: authority.publication_guard(workspace=self.workspace)):
                validate()
                self.workspace.write_file(authority.project_id, report_path, report)
            self._authorize(authority, epoch)
            return {**result, "report_path": report_path, "report_sha256": hashlib.sha256(report).hexdigest(),
                    "browser_audit": {"protocol": "browser-template-v1", "run_id": request.run_id,
                                      "snapshot_sha256": snapshot.sha256, "cleanup_verified": True}}
        except (SourceContractError, BrowserPinError, QualificationError, WorkerTransportError) as error:
            raise SourceAuditError(error.code) from None
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as error:
            if isinstance(error, SourceAuditError):
                raise
            raise SourceAuditError("browser_audit_failed") from None
        finally:
            if session is not None:
                await session.close()
