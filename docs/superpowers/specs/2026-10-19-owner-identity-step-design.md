# ADIX owner setup — Windows identity check

## Intent and scope

The user asked to continue the remaining system work. The next recorded milestone is
Windows-authenticated owner enrollment and per-utterance speaker verification. This first
coherent unit makes the existing Owner profile identity step actionable without pretending
the later microphone, biometric profile and voice command pipeline are finished.

Preserve Bengali/English, selected voices, free/local operation and all current voice gates.
The user's existing delegation covers routine implementation choices; implement and verify
this unit in the existing workspace rather than requesting repeated design approval.

## Behavior

Settings → Owner profile provides Verify Windows identity. A fixed empty-body POST starts
one isolated native Windows helper and returns202 immediately. Native credential collection
uses Windows secure desktop; it must authenticate credentials with LogonUserW and compare
the returned TokenUser SID to the helper's current process account SID. Credential dialog
success alone is insufficient. Unsupported credential/provider formats fail closed.

The initial adapter is current-account password reauthentication on the unlocked local
console session. It does not promise universal Hello PIN, Microsoft/AAD or passwordless
support. No account/security policy is changed. Credentials are never submitted to the web
API, serialized, logged or persisted; mutable native buffers and handles are cleaned up.

The result is an informational setup check, not a reusable authentication grant. It expires
after120seconds, clears when an inactive/locked session is observed, and is lost on restart.
Future enrollment must obtain fresh purpose-bound server evidence and continuous session
invalidation; it cannot consume this diagnostic as authorization.

Microphone remains off, owner_enrolled remains false, enroll returns501, requests403 and
unmute409 after every result. No voice sample, embedding, CV or credential is collected by
the coding agent. Actual native dialog/password testing is a manual owner acceptance step;
automated tests replace only the native boundary and never open a credential prompt.

## Interfaces and lifecycle

- Snapshot.owner_identity and GET `/api/owner/identity/status` return `{available,state,
  message,checked_at?,expires_at?}`. States: not_checked,checking,verified,expired,cancelled,
  failed,unavailable. Reads never launch prompts.
- POST `/api/owner/identity/check` accepts only `{}`, requires existing local token/origin
  checks, returns202. Duplicate, unavailable session or30second attempt cooldown returns409.
- Worker uses base Python `-S`, backend-only PYTHONPATH and fixed module; no credential,
  account, caption, HWND, SID or proof is accepted from the browser. Worker JSON is exactly
  one approved state. Nonzero exit, malformed/oversized/extra fields fail closed.
- Controller single-flight,120second whole-worker timeout, owned-process cleanup including
  shielded late spawn, bounded pipe drains and repeated Stop protection. Attempt identity
  prevents a cancelled result from restoring a prior success. No automatic retry.
- Stop, Stop all, mute and shutdown stop an active helper and invalidate displayed success.
  Frontend global busy lasts only for the start HTTP request; Stop stays usable while waiting.
- Extract existing generic owned-process stopping into one shared helper while preserving
  speech's public stop_process method and current cancellation semantics.

## Acceptance

Test API anti-forgery, no prompt on GET, single-flight/cooldown, success and all failures
keeping voice gates locked; worker protocol, expiry/session invalidation, delayed spawn,
timeout and repeated Stop cleanup. Native orchestration tests must require actual account
validation and SID comparison and verify cleanup. Frontend tests must exercise start, pending,
success/failure/cancel, offline handling and usable Stop. Run full suites, build and Ruff.
Probe native availability/session only on this machine; do not open the real prompt.

Browser QA remains blocked by the previously recorded browser security URL policy; do not
circumvent it. Mark final visual/native credential acceptance untested, even if mocked tests
pass. Update shared handoff during work and final status with evidence and exact next step.

## Primary references

- [Microsoft CredUI](https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-creduipromptforwindowscredentialsw)
- [Microsoft unpacking](https://learn.microsoft.com/en-us/windows/win32/api/wincred/nf-wincred-credunpackauthenticationbufferw)
- [Microsoft LogonUserW](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-logonuserw)
- [Microsoft TokenUser](https://learn.microsoft.com/en-us/windows/win32/api/securitybaseapi/nf-securitybaseapi-gettokeninformation)
- [Microsoft console session](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-wtsgetactiveconsolesessionid)
