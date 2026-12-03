"""Versioned immutable task metadata; this is not an authorization credential."""

from dataclasses import asdict, dataclass
import json
import re
import unicodedata
import uuid

MAX_SPEC_BYTES = 32_768


@dataclass(frozen=True)
class AcceptanceCriterion:
    id: str
    description: str


@dataclass(frozen=True)
class ProviderPolicy:
    mode: str
    provider_id: str
    model_id: str
    cloud_enabled: bool
    policy_version: int = 1
    allow_fallback: bool = False
    max_output_tokens: int = 512


@dataclass(frozen=True)
class TaskSpec:
    execution_mode: str
    workflow_kind: str
    source_request_id: str
    acceptance_criteria: tuple[AcceptanceCriterion, ...]
    provider_policy: ProviderPolicy
    scope_id: str
    schema_version: int = 1

    def to_dict(self) -> dict:
        result = asdict(self)
        result["acceptance_criteria"] = [asdict(item) for item in self.acceptance_criteria]
        return result


def _text(value, maximum: int) -> str:
    if (not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum
            or any(unicodedata.category(c) in ("Cc", "Cs") for c in value)):
        raise ValueError("Task specification contains invalid text.")
    return value.strip()


def _uuid(value) -> str:
    if not isinstance(value, str):
        raise ValueError("Task provenance requires canonical UUID references.")
    try:
        if str(uuid.UUID(value)) != value:
            raise ValueError
    except ValueError:
        raise ValueError("Task provenance requires canonical UUID references.") from None
    return value


def parse_provider_policy(value: object) -> ProviderPolicy:
    fields = {"policy_version", "mode", "provider_id", "model_id", "cloud_enabled", "allow_fallback", "max_output_tokens"}
    required = fields - {"allow_fallback", "max_output_tokens"}
    if not isinstance(value, dict) or not required <= value.keys() or value.keys() - fields:
        raise ValueError("Invalid provider policy fields.")
    if type(value["policy_version"]) is not int or value["policy_version"] != 1:
        raise ValueError("Unsupported provider policy version.")
    mode = value["mode"]
    if mode not in ("local_only", "cloud_only", "hybrid"):
        raise ValueError("Unsupported provider policy mode.")
    provider = _text(value["provider_id"], 100)
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", provider):
        raise ValueError("Invalid provider identifier.")
    enabled = value["cloud_enabled"]
    fallback = value.get("allow_fallback", False)
    tokens = value.get("max_output_tokens", 512)
    if type(enabled) is not bool or type(fallback) is not bool or type(tokens) is not int or not 1 <= tokens <= 8192:
        raise ValueError("Invalid provider policy limits.")
    if (mode == "local_only" and (provider != "ollama" or enabled)
            or mode == "cloud_only" and (provider == "ollama" or not enabled)
            or provider != "ollama" and not enabled):
        raise ValueError("Provider does not match the selected policy mode.")
    return ProviderPolicy(mode, provider, _text(value["model_id"], 200), enabled, 1, fallback, tokens)


def parse_task_spec(value: object) -> TaskSpec:
    if isinstance(value, TaskSpec):
        value = value.to_dict()
    fields = {"schema_version", "execution_mode", "workflow_kind", "source_request_id", "acceptance_criteria", "provider_policy", "scope_id"}
    if not isinstance(value, dict) or value.keys() != fields:
        raise ValueError("Invalid task specification fields.")
    if type(value["schema_version"]) is not int or value["schema_version"] != 1:
        raise ValueError("Unsupported task specification version.")
    if value["execution_mode"] not in ("legacy", "agentic"):
        raise ValueError("Unsupported task execution mode.")
    workflow = _text(value["workflow_kind"], 80)
    if not re.fullmatch(r"[a-z][a-z0-9_]*", workflow):
        raise ValueError("Invalid workflow kind.")
    criteria = value["acceptance_criteria"]
    if not isinstance(criteria, (list, tuple)) or not 1 <= len(criteria) <= 16:
        raise ValueError("A task needs bounded acceptance criteria.")
    checked = []
    for item in criteria:
        if not isinstance(item, dict) or item.keys() != {"id", "description"}:
            raise ValueError("Invalid acceptance criterion fields.")
        identifier = _text(item["id"], 80)
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", identifier) or any(c.id == identifier for c in checked):
            raise ValueError("Acceptance criterion identifiers must be valid and distinct.")
        checked.append(AcceptanceCriterion(identifier, _text(item["description"], 1000)))
    result = TaskSpec(value["execution_mode"], workflow, _uuid(value["source_request_id"]),
                      tuple(checked), parse_provider_policy(value["provider_policy"]), _uuid(value["scope_id"]))
    if len(json.dumps(result.to_dict(), ensure_ascii=False, allow_nan=False).encode("utf-8")) > MAX_SPEC_BYTES:
        raise ValueError("Task specification exceeds its storage bound.")
    return result
