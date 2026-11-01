"""Bounded source-as-data session; no project script is ever executed."""

import asyncio
import re

from .qualification import QualificationError, QualificationRunner, _identity
from .source_contracts import SourceContractError, parse_request, validate_result
from .transport import WorkerTransportError


class SourceAuditSession(QualificationRunner):
    _parse_request = staticmethod(parse_request)
    _validate_result = staticmethod(validate_result)

    async def close(self):
        await self.transport.close()

    async def audit(self, request, *, validate_context):
        if self._busy or self._uncertain:
            raise SourceContractError("source_cleanup_required")
        request = self._parse_request(request.to_bytes())
        self._busy = True
        record = {
            "schema_version": 1,
            "run_id": request.run_id,
            "name": "adex-build-" + request.run_id,
            "image_id": self.pin.image_id,
            "protocol": self.pin.protocol,
            "stage": "prepared",
        }
        attempted = known = cancelled = False
        outcome = None
        failure = None
        try:
            validate_context()
            await self.prepare()
            validate_context()
            self._save(record)
            arguments = self.policy.create_args(request.run_id)
            arguments = (
                *arguments[:-1],
                "--label",
                "org.adix.qualification=" + self.pin.protocol,
                "--label",
                "org.adix.run=" + request.run_id,
                arguments[-1],
            )
            record["stage"] = "creating"
            self._save(record)
            attempted = True
            created = await self.transport.command(arguments)
            if created.returncode != 0:
                raise SourceContractError("source_worker_create_failed")
            cid = created.stdout.decode("ascii").strip()
            if not re.fullmatch(r"[a-f0-9]{64}", cid):
                raise SourceContractError("source_worker_create_failed")
            record["container_id"], record["stage"], known = cid, "created", True
            self._save(record)
            data = await self._inspect(cid)
            self._validate_container(data, self.image, self.pin, request.run_id)
            if data.get("State", {}).get("Running") is not False:
                raise SourceContractError("source_worker_state_invalid")
            validate_context()
            record["stage"] = "starting"
            self._save(record)
            result = await self.transport.command(
                ("start", "--attach", "--interactive", cid),
                input_data=request.to_bytes(),
                timeout=15,
            )
            validate_context()
            after = await self._inspect(cid)
            _identity(after, self.pin, request.run_id)
            state = after.get("State", {})
            if (
                result.returncode != 0
                or state.get("Running") is not False
                or state.get("ExitCode") != 0
                or state.get("OOMKilled")
            ):
                raise SourceContractError("source_worker_failed")
            outcome = self._validate_result(result.stdout, request)
            validate_context()
        except asyncio.CancelledError:
            cancelled = True
        except (
            SourceContractError,
            WorkerTransportError,
            QualificationError,
            PermissionError,
        ) as error:
            failure = error
        except (OSError, ValueError, TypeError, KeyError, AttributeError):
            failure = SourceContractError("source_worker_failed")
        finally:
            cleanup = asyncio.create_task(self._cleanup(record, attempted, known))
            while not cleanup.done():
                try:
                    await asyncio.shield(cleanup)
                except asyncio.CancelledError:
                    cancelled = True
            clean = cleanup.result()
            self._uncertain = not clean
            record["stage"] = "cleaned" if clean else "cleanup_pending"
            self._save(record)
            self._busy = False
            if not clean:
                failure = SourceContractError("source_cleanup_required")
        if failure:
            raise failure
        if cancelled:
            raise asyncio.CancelledError()
        validate_context()
        return outcome
