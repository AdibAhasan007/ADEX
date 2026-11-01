"""Bounded supplied-scope documents, kept separate from task/owner contracts."""

import hashlib
import html
import json
import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, field_validator, model_validator
from typing import Literal

MAX_DOCUMENT_BYTES = 65_536
MAX_PROPOSAL_BYTES = 131_072


class AgencyBriefError(ValueError):
    def __init__(self, code):
        self.code = code
        super().__init__(f"Agency document unavailable ({code}).")


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest_document(document):
    return hashlib.sha256(canonical({"schema_version": 1, "document": document}).encode("utf-8")).hexdigest()


def _text(value, maximum, multiline=False):
    value = value.strip()
    if not 1 <= len(value) <= maximum or any(unicodedata.category(char) in {"Cc", "Cs"}
            and not (multiline and char in "\n\r\t") for char in value):
        raise ValueError("Invalid supplied document text.")
    return value


class BriefDocument(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    title: str = Field(min_length=1, max_length=160)
    language: Literal["auto", "en", "bn"]
    client_brief: str = Field(min_length=1, max_length=12000)
    included_scope: list[str] = Field(min_length=1, max_length=12)
    excluded_scope: list[str] = Field(max_length=12)
    acceptance_criteria: list[str] = Field(min_length=1, max_length=12)
    assumptions: list[str] = Field(max_length=12)

    @field_validator("title")
    @classmethod
    def title_text(cls, value):
        return _text(value, 160)

    @field_validator("client_brief")
    @classmethod
    def brief_text(cls, value):
        return _text(value, 12000, multiline=True)

    @field_validator("included_scope", "excluded_scope", "acceptance_criteria", "assumptions")
    @classmethod
    def scope_lines(cls, values):
        return [_text(value, 240) for value in values]

    @model_validator(mode="after")
    def byte_bound(self):
        if len(canonical(self.model_dump()).encode("utf-8")) > MAX_DOCUMENT_BYTES:
            raise ValueError("Supplied document exceeds its byte allowance.")
        return self


def checked_document(value):
    try:
        return BriefDocument.model_validate(value).model_dump()
    except (ValidationError, ValueError, TypeError, RecursionError):
        raise AgencyBriefError("brief_document_invalid") from None


class BriefCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(min_length=36, max_length=36)
    document: BriefDocument


class BriefUpdateRequest(BriefCreateRequest):
    expected_revision: int = Field(ge=1, le=1000)


class BriefReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    request_id: str = Field(min_length=36, max_length=36)
    expected_revision: int = Field(ge=1, le=1000)
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirmed: StrictBool


def proposal_markdown(version):
    def literal(text):
        return re.sub(r"([\\`*_{}\[\]()#+.!|>\-])", r"\\\1", html.escape(text, quote=False))
    document = version["document"]
    parts = ["# Scope proposal draft", "", "Assembled locally from supplied brief fields; no AI generation or work execution.",
             "", f"Document revision: {version['revision']}", f"Document digest: {version['digest']}",
             "Document review: " + ("recorded for this exact revision" if version["review"] else "not recorded"),
             "Acceptance criteria: unverified", "", "## Title", "", literal(document["title"]),
             "", "## Supplied client brief", "", literal(document["client_brief"])]
    for key, title in (("included_scope", "Included scope"), ("excluded_scope", "Excluded scope"),
                       ("acceptance_criteria", "Requested acceptance criteria"), ("assumptions", "Assumptions and open questions")):
        parts.extend(["", f"## {title}", ""])
        parts.extend(["- " + literal(line) for line in document[key]] or ["Not supplied."])
    parts.extend(["", "## Commercial and execution status", "", "Agreed fee: not recorded separately.", "Committed delivery deadline: not recorded separately.",
                  "Client approval: not recorded.", "Build, tests, sending and payment: not performed by this document workflow.", ""])
    content = "\n".join(parts)
    if len(content.encode("utf-8")) > MAX_PROPOSAL_BYTES:
        raise AgencyBriefError("brief_proposal_too_large")
    return content
