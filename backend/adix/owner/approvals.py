"""Cryptographic one-time approval gatekeeper for zero-trust external actions.

Ensures sensitive external actions (e.g. SMTP email sending, external deployments,
financial reservations) require explicit, one-use cryptographically signed tokens
from CEO Adib with exact payload digest binding, expiration, and replay defense.
"""

from __future__ import annotations

import hashlib
import json
import secrets
import time
from dataclasses import dataclass, field
from threading import RLock
from typing import Any
import uuid


@dataclass
class ApprovalTicket:
    id: str
    action_type: str
    description: str
    payload: dict[str, Any]
    payload_digest: str
    token: str
    created_at: float = field(default_factory=time.time)
    expires_at: float = field(default_factory=lambda: time.time() + 300.0)
    status: str = "pending"  # "pending", "approved", "executed", "rejected", "expired"

    def is_expired(self, now: float | None = None) -> bool:
        current = now if now is not None else time.time()
        return current > self.expires_at


class ApprovalManager:
    """Thread-safe cryptographic approval manager."""

    def __init__(self, default_ttl_seconds: float = 300.0) -> None:
        self.default_ttl = default_ttl_seconds
        self._lock = RLock()
        self._approvals: dict[str, ApprovalTicket] = {}

    @staticmethod
    def compute_digest(payload: dict[str, Any]) -> str:
        """Computes a canonical SHA-256 digest of arbitrary json-serializable payloads."""
        canonical_json = json.dumps(payload, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    def create_request(
        self,
        action_type: str,
        payload: dict[str, Any],
        description: str,
        ttl_seconds: float | None = None,
    ) -> ApprovalTicket:
        with self._lock:
            ticket_id = str(uuid.uuid4())
            token = secrets.token_hex(24)
            ttl = ttl_seconds if ttl_seconds is not None else self.default_ttl
            digest = self.compute_digest(payload)
            now = time.time()

            ticket = ApprovalTicket(
                id=ticket_id,
                action_type=action_type,
                description=description,
                payload=payload,
                payload_digest=digest,
                token=token,
                created_at=now,
                expires_at=now + ttl,
                status="pending",
            )
            self._approvals[ticket_id] = ticket
            self._prune_expired()
            return ticket

    def list_pending(self) -> list[dict[str, Any]]:
        with self._lock:
            self._prune_expired()
            now = time.time()
            return [
                {
                    "id": t.id,
                    "action_type": t.action_type,
                    "description": t.description,
                    "payload_digest": t.payload_digest,
                    "created_at": t.created_at,
                    "expires_at": t.expires_at,
                    "ttl_remaining_s": max(0.0, t.expires_at - now),
                    "status": t.status,
                }
                for t in self._approvals.values()
                if t.status == "pending" and not t.is_expired(now)
            ]

    def approve(self, approval_id: str, token: str) -> dict[str, Any]:
        """Approves a ticket using the exact cryptographic token."""
        with self._lock:
            ticket = self._approvals.get(approval_id)
            if not ticket:
                raise PermissionError(f"Approval request '{approval_id}' not found.")
            if ticket.is_expired():
                ticket.status = "expired"
                raise PermissionError(f"Approval request '{approval_id}' has expired.")
            if ticket.status != "pending":
                raise PermissionError(f"Approval request '{approval_id}' is already {ticket.status}.")
            if not secrets.compare_digest(ticket.token, token):
                raise PermissionError("Invalid cryptographic approval token.")

            ticket.status = "approved"
            return {
                "id": ticket.id,
                "status": "approved",
                "action_type": ticket.action_type,
                "payload_digest": ticket.payload_digest,
            }

    def reject(self, approval_id: str) -> dict[str, Any]:
        with self._lock:
            ticket = self._approvals.get(approval_id)
            if not ticket:
                raise PermissionError(f"Approval request '{approval_id}' not found.")
            ticket.status = "rejected"
            return {"id": ticket.id, "status": "rejected"}

    def consume_approved(self, approval_id: str, action_type: str, expected_payload: dict[str, Any]) -> dict[str, Any]:
        """Single-use consumption of an approved ticket, strictly verifying the exact payload."""
        with self._lock:
            ticket = self._approvals.get(approval_id)
            if not ticket:
                raise PermissionError("Valid cryptographic approval ticket is required.")
            if ticket.is_expired():
                ticket.status = "expired"
                raise PermissionError("Approval ticket has expired.")
            if ticket.status != "approved":
                raise PermissionError(f"Approval ticket is not approved (current status: '{ticket.status}').")
            if ticket.action_type != action_type:
                raise PermissionError(f"Approval ticket action mismatch: expected '{action_type}', got '{ticket.action_type}'.")

            # Verify exact payload digest matches what CEO approved
            digest = self.compute_digest(expected_payload)
            if not secrets.compare_digest(ticket.payload_digest, digest):
                raise PermissionError("Action payload has been altered since CEO approval was granted.")

            # Transition to executed to prevent replay
            ticket.status = "executed"
            return ticket.payload

    def _prune_expired(self):
        now = time.time()
        for t in list(self._approvals.values()):
            if t.is_expired(now) and t.status == "pending":
                t.status = "expired"


__all__ = ["ApprovalManager", "ApprovalTicket"]
