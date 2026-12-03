"""Temporary fail-closed boundary while production utterance authorization is incomplete.

Enrollment, a diagnostic speaker match and a CSRF token are not action grants. Do not
replace this lock with an enrollment check: unlocking requires trusted model readiness,
server-owned transcription and single-use evidence bound to the dispatched action.
"""

import re

_BRIEF_ID = r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}"
_BRIEF_DOCUMENT = re.compile(rf"/api/agency/briefs/{_BRIEF_ID}")
_BRIEF_READ = re.compile(rf"/api/agency/briefs/{_BRIEF_ID}(?:/revisions(?:/[1-9][0-9]{{0,3}})?|/proposal)?")
_BRIEF_REVIEW = re.compile(rf"/api/agency/briefs/{_BRIEF_ID}/review")

COMMAND_LOCK_REASON = (
    "Command intake is locked: trusted per-utterance owner verification and "
    "backend transcript/action binding are not ready. Enrollment alone does not authorize commands."
)

# These paths expose the existing local dashboard/status views, not tool execution.
READ_ONLY_PATHS = frozenset({
    "/api/session", "/api/snapshot", "/api/diagnostics", "/api/system/metrics",
    "/api/owner/identity/status", "/api/owner/profile/status", "/api/audio/capture/status",
    "/api/ai/status", "/api/speech/status", "/api/tasks", "/api/builders/status",
    "/api/builders/projects", "/api/memory/core", "/api/skills/custom", "/api/skills/history",
    "/api/ai/hybrid", "/api/ai/settings", "/api/ai/providers", "/api/ai/usage",
    "/api/media/status", "/api/audio/devices", "/api/owner/trials/latest",
    "/api/desktop/status", "/api/desktop/active-window", "/api/desktop/screen",
    "/api/desktop/hotkeys", "/api/desktop/overlay", "/api/speech/transcript-review",
    "/api/system/dependencies", "/api/system/startup", "/api/email/config",
    "/api/persona/status", "/api/speech/auditions",
    "/api/builders/android/devices",
    "/api/fs/quick-folders", "/api/fs/browse", "/api/owner/profile/custom",
    "/api/career/roles", "/api/career/active-lead",
    "/api/enterprise/workers", "/api/enterprise/work", "/api/enterprise/handoffs",
})

SETUP_REQUESTS = frozenset({
    ("PATCH", "/api/settings"), ("POST", "/api/control"),
    ("POST", "/api/persona/switch"), ("POST", "/api/persona/cancel"),
    ("POST", "/api/speech/auditions/cancel"),
    ("POST", "/api/owner/identity/check"), ("POST", "/api/owner/enroll"),
    ("POST", "/api/owner/enroll/cancel"),
    ("POST", "/api/owner/validation/challenge"), ("POST", "/api/owner/validation/submit"),
    ("POST", "/api/owner/validation/cancel"), ("DELETE", "/api/owner/validation"),
    ("DELETE", "/api/owner/profile"), ("POST", "/api/owner/verify-test"),
    ("POST", "/api/speech/checks"), ("POST", "/api/ai/checks"),
    ("POST", "/api/audio/diagnostics"), ("POST", "/api/audio/calibrate"),
    ("POST", "/api/owner/trials/run"),
    ("POST", "/api/conversation/playback"),
    # Draft creation has no external effect and can be prepared locally.
    ("POST", "/api/email/draft"), ("POST", "/api/documents/draft-email"),
    # AI mode is a local preference; provider credentials and destructive
    # operations retain their stricter setup boundaries.
    ("POST", "/api/ai/settings"),
    ("DELETE", "/api/conversation"),
    ("POST", "/api/fs/open"),
    ("POST", "/api/owner/profile/custom"),
    ("POST", "/api/owner/cv/parse"),
    ("POST", "/api/career/match"),
    ("POST", "/api/career/live-crawl"),
    ("POST", "/api/career/job-lead/analyze"),
    ("POST", "/api/career/proposal/generate"),
    ("POST", "/api/career/dispatch"),
    ("POST", "/api/enterprise/work"),
    ("POST", "/api/enterprise/cycle"),
})

TRUSTED_SETUP_REQUESTS = frozenset({
    ("GET", "/api/builders/worker/status"), ("HEAD", "/api/builders/worker/status"),
    ("POST", "/api/builders/worker/check"),
    ("POST", "/api/projects/build"),
    ("POST", "/api/speech/auditions/start"), ("POST", "/api/speech/auditions/review"),
    ("POST", "/api/ai/hybrid"),
    ("POST", "/api/ai/providers"), ("POST", "/api/ai/providers/test"),
    ("POST", "/api/ai/usage/reset"), ("POST", "/api/email/config"),
    ("POST", "/api/system/startup"), ("POST", "/api/desktop/autostart"),
    ("POST", "/api/vision/analyze"), ("POST", "/api/desktop/screen/capture"),
    # Creating a phone pairing grants remote access and therefore requires
    # the same temporary Windows identity boundary as other trusted setup.
    ("POST", "/api/remote/pairing"),
    # Sending mail is an external side effect: require the trusted setup
    # boundary in addition to the request's explicit confirmation flag.
    ("POST", "/api/email/send"), ("POST", "/api/documents/email/dispatch"),
})

def setup_access(method: str, path: str) -> str:
    """Classify an API request; unknown routes fail closed, including future tools."""
    # Briefs are private document records. Document review never grants tool or
    # speaker authority; only these exact CRUD/export routes are setup-accessible.
    if method in {"GET", "HEAD"} and (path == "/api/agency/briefs" or _BRIEF_READ.fullmatch(path)):
        return "windows_identity"
    if (method == "POST" and (path == "/api/agency/briefs" or _BRIEF_REVIEW.fullmatch(path))
            or method == "PUT" and _BRIEF_DOCUMENT.fullmatch(path)):
        return "windows_identity"
    if method in {"GET", "HEAD"}:
        if path == "/api/owner/validation/status":
            return "windows_identity"
        if path in READ_ONLY_PATHS or path.startswith("/api/speech/auditions/audio/") or path.startswith("/api/speech/audio/") or path.startswith("/api/conversation/audio/") or path.startswith("/api/builders/preview/") or path.startswith("/api/builders/download/"):
            return "available"
        if path.startswith("/api/enterprise/work/"):
            return "available"
        # Local task records remain visible; artifact reads/preview execution stay locked.
        if path.startswith("/api/tasks/") and len(path.strip("/").split("/")) == 3:
            return "available"
        if path.startswith("/api/ai/providers/") and path.endswith("/models"):
            return "windows_identity"
    if (method, path) in SETUP_REQUESTS:
        return "available"
    if (method, path) in TRUSTED_SETUP_REQUESTS:
        return "windows_identity"
    if method == "POST" and (path.startswith("/api/builders/android/build/") or path.startswith("/api/builders/ios/build/")):
        return "windows_identity"
    if method == "DELETE" and path.startswith("/api/ai/providers/"):
        return "windows_identity"
    if method == "POST" and path.startswith("/api/tasks/") and path.endswith("/cancel"):
        return "available"
    if method == "POST" and path.startswith("/api/enterprise/work/") and path.endswith("/cancel"):
        return "available"
    return "locked"
