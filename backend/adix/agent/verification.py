"""Observed artifact checks and separately sealed trusted-browser evidence.

Named criteria prove only their declared artifact structure or exact trusted
template interactions. They do not prove arbitrary project behavior, the user's
natural-language goal or aesthetics.
"""

import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
import uuid

from .contracts import AgentStep, ArtifactDigest, VerificationRecord
from .permissions import validate_safe_relpath
from .task_spec import parse_task_spec

MAX_FILE_BYTES = 1_000_000
MAX_ARTIFACTS = 128
MAX_TOTAL_BYTES = 8_000_000


def _project_root(workspace, project_id):
    if not isinstance(project_id, str) or not re.fullmatch(r"[a-zA-Z0-9_-]+", project_id):
        raise ValueError("Invalid project for observed verification.")
    base = workspace.base_dir.resolve()
    root = (base / project_id).resolve()
    if root.parent != base:
        raise ValueError("Observed artifact escapes its project.")
    return root


def read_artifacts(workspace, project_id: str, paths) -> dict[str, tuple[bytes, str]]:
    """Read bounded files without creating a workspace or following escaped links."""
    if not isinstance(paths, (tuple, list, set, frozenset)) or not 1 <= len(paths) <= MAX_ARTIFACTS:
        raise ValueError("Observed artifact set is unavailable or exceeds its bound.")
    root, result, total = _project_root(workspace, project_id), {}, 0
    for value in paths:
        rel = validate_safe_relpath(value)
        path = (root / rel).resolve()
        if not path.is_relative_to(root) or not path.is_file() or path.stat().st_size > MAX_FILE_BYTES:
            raise ValueError("Observed artifact is missing, escaped or exceeds its bound.")
        with path.open("rb") as stream:
            data = stream.read(MAX_FILE_BYTES + 1)
        total += len(data)
        if len(data) > MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise ValueError("Observed artifact bytes exceed the verification bound.")
        result[rel] = (data, hashlib.sha256(data).hexdigest())
    return result


def artifact_digests(workspace, project_id: str, paths) -> dict[str, str]:
    return {path: digest for path, (_data, digest) in read_artifacts(workspace, project_id, paths).items()}


class _Structure(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.closed, self.assets = set(), set(), []
        self.doctype = False
        self.title = ""
        self._in_title = False
        self.inline_script = False
        self.inline_style = False
        self._in_script, self._in_style = False, False

    def handle_decl(self, decl):
        if decl.lower().strip() == "doctype html":
            self.doctype = True

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        values = dict(attrs)
        if tag == "title":
            self._in_title = True
        if tag == "script":
            self._in_script = True
            if values.get("src"):
                self.assets.append(("script", values["src"]))
        if tag == "style":
            self._in_style = True
        if tag == "link" and "stylesheet" in (values.get("rel") or "").lower().split():
            self.assets.append(("style", values.get("href") or ""))

    def handle_endtag(self, tag):
        self.closed.add(tag)
        if tag == "title":
            self._in_title = False
        if tag == "script":
            self._in_script = False
        if tag == "style":
            self._in_style = False

    def handle_data(self, data):
        if self._in_title:
            self.title += data
        if self._in_script and data.strip():
            self.inline_script = True
        if self._in_style and data.strip():
            self.inline_style = True


def inspect_project_structure(workspace, project_id: str, target: str, *, read_source=None) -> dict:
    """Check HTML and its declared local stylesheet/script assets; never run JS."""
    if target not in {"web", "game"}:
        raise ValueError("Structural verification target is unsupported.")

    def read(paths):
        if read_source is not None:
            return read_source(paths)
        return read_artifacts(workspace, project_id, paths)

    result = {"target": target, "verified": False, "verification_level": "structural",
              "has_index_html": False, "has_html": False, "has_javascript": False,
              "has_stylesheet": False, "has_canvas": False, "has_game_logic": False,
              "artifact_digests": {},
              "verdict": "Structural check failed or is unavailable; browser/game runtime was not exercised."}
    try:
        source = read(["index.html"])
        parser = _Structure()
        parser.feed(source["index.html"][0].decode("utf-8", errors="strict"))
        parser.close()
        result["has_index_html"] = result["has_html"] = True
        valid_document = (parser.doctype and {"html", "head", "title", "body"} <= parser.tags
                          and {"html", "head", "title", "body"} <= parser.closed and bool(parser.title.strip()))
        paths = {"index.html"}
        scripts, styles = [], []
        for kind, reference in parser.assets:
            url = urlsplit(reference)
            if url.scheme or url.netloc or not url.path:
                raise ValueError("External or unbounded HTML assets are not verified.")
            rel = validate_safe_relpath(unquote(url.path))
            if kind == "script" and not rel.lower().endswith(".js") or kind == "style" and not rel.lower().endswith(".css"):
                raise ValueError("Declared HTML asset type is not verified.")
            paths.add(rel)
            (scripts if kind == "script" else styles).append(rel)
        observed = read(paths)
        assets_nonempty = all(observed[path][0].strip() for path in scripts + styles)
        result["has_javascript"] = bool(scripts or parser.inline_script)
        result["has_stylesheet"] = bool(styles or parser.inline_style)
        result["has_canvas"] = "canvas" in parser.tags
        # This reports script presence, never JavaScript logic/runtime correctness.
        result["has_game_logic"] = result["has_canvas"] and result["has_javascript"]
        result["artifact_digests"] = {path: digest for path, (_data, digest) in observed.items()}
        result["verified"] = bool(valid_document and assets_nonempty
                                  and (target == "web" or result["has_canvas"] and result["has_javascript"]))
        if result["verified"]:
            result["verdict"] = "HTML and declared local asset structure observed; browser/game runtime was not exercised."
    except (OSError, ValueError, UnicodeError, RecursionError):
        pass
    return result


class CompletionVerifier:
    name = "adix-bounded-structure"
    version = "1"

    def verify(self, task_spec, tool_history, artifacts, *, task_id: str, attempt_id: str,
               project_id: str, workspace) -> list[VerificationRecord]:
        """Planner artifact/evidence strings never substitute for owned observations."""
        from .tools import gateway_attestation

        checked = parse_task_spec(task_spec)
        observed = []
        for index, step in enumerate(tool_history):
            if not isinstance(step, AgentStep) or not step.tool_call or not step.tool_result:
                continue
            attestation = gateway_attestation(step.tool_result, step.tool_call)
            if (attestation and attestation.task_id == task_id and attestation.project_id == project_id
                    and attestation.attempt_id == attempt_id):
                observed.append((index, step, attestation))
        records = []
        for criterion in checked.acceptance_criteria:
            passed, digests, summary = False, {}, "Verifier unavailable for this acceptance criterion."
            verifier_name, verifier_version = self.name, self.version
            try:
                if criterion.id in {"web_structure", "game_structure"}:
                    passed, digests, summary = self._project(criterion.id.split("_")[0], observed, workspace, project_id)
                elif criterion.id in {"browser_showcase_v1", "browser_snake_v1"}:
                    verifier_name, verifier_version = "adix-trusted-template-browser", "1"
                    passed, digests, summary = self._browser(criterion.id.removeprefix("browser_"), observed, workspace, project_id)
                elif criterion.id == "artifact_write":
                    passed, digests, summary = self._write(observed, workspace, project_id)
                elif criterion.id == "organization_manifest":
                    passed, digests, summary = self._organization(observed, workspace, project_id, task_id)
                elif criterion.id == "document_summary":
                    passed, digests, summary = self._summary(observed, workspace, project_id)
            except (OSError, ValueError, TypeError, KeyError, UnicodeError, RecursionError):
                passed, summary = False, "Observed artifacts are missing, changed or outside the bounded verifier contract."
            records.append(VerificationRecord(
                task_id, attempt_id, criterion.id,
                tuple(ArtifactDigest(path, digest) for path, digest in sorted(digests.items())),
                verifier_name, verifier_version, passed, summary[:500],
            ))
        return records

    @staticmethod
    def _current(attestation, workspace, project_id):
        expected = dict(attestation.artifact_digests)
        if not expected:
            raise ValueError("No observed artifact evidence.")
        current = artifact_digests(workspace, project_id, list(expected))
        if current != expected:
            raise ValueError("Artifacts changed after the owned tool result.")
        return current

    def _project(self, target, observed, workspace, project_id):
        checks = [item for item in observed if item[2].tool_name == "verify_project" and item[1].tool_result.output.get("target") == target]
        if not checks:
            return False, {}, "A fresh owned structural verification is required."
        index, step, attestation = checks[-1]
        current = self._current(attestation, workspace, project_id)
        structure = inspect_project_structure(workspace, project_id, target)
        effects = [item for item in observed if item[0] < index and item[2].tool_name in {"create_project", "write_file"}
                   and set(dict(item[2].artifact_digests)) & current.keys()]
        valid = (step.tool_result.output.get("verified") is True
                 and step.tool_result.output.get("verification_level") == "structural"
                 and structure["verified"] and structure["artifact_digests"] == current and bool(effects))
        return bool(valid), current, (
            "Current owned scaffold/write and HTML/local asset structure observed; runtime behavior is untested."
            if valid else "A current owned artifact effect and passing structural check are both required."
        )

    def _browser(self, profile, observed, workspace, project_id):
        from ..build_worker.browser_contracts import CHECK_FIELDS, catalog_snapshot, load_catalog
        from ..build_worker.browser_pin import _read_fixed

        checks = [item for item in observed if item[2].tool_name == "verify_template_behavior"
                  and isinstance(item[1].tool_call.arguments, dict)
                  and item[1].tool_call.arguments.get("profile") == profile]
        failed = "A current owned browser check, exact trusted source and prior writes for all three files are required."
        if not checks:
            return False, {}, failed
        index, step, attestation = checks[-1]
        output = step.tool_result.output
        if not isinstance(output, dict):
            return False, {}, failed
        measured, audit = output.get("checks"), output.get("browser_audit")
        valid = (
            output.get("verified") is True and output.get("profile") == profile
            and output.get("verification_level") == "browser_template_v1"
            and output.get("runtime_exercised") is True
            and isinstance(measured, dict) and measured.keys() == CHECK_FIELDS
            and all(item is True for item in measured.values())
            and isinstance(audit, dict) and audit.get("protocol") == "browser-template-v1"
            and audit.get("cleanup_verified") is True
        )
        if not valid:
            return False, {}, failed
        run_id = audit.get("run_id")
        if not isinstance(run_id, str) or len(run_id) != 36 or str(uuid.UUID(run_id)) != run_id:
            return False, {}, failed
        catalog = load_catalog(_read_fixed(Path(__file__).parents[1] / "build_worker", "browser_image/templates.json", 262144))
        snapshot = catalog_snapshot(catalog, profile)
        expected = {item.path: item.sha256 for item in snapshot.files}
        current = self._current(attestation, workspace, project_id)
        if current != expected or audit.get("snapshot_sha256") != snapshot.sha256:
            return False, current, failed
        written = {}
        for earlier, _step, effect in observed:
            if earlier < index and effect.tool_name in {"create_project", "write_file"}:
                written.update(dict(effect.artifact_digests))
        valid = all(written.get(path) == digest for path, digest in current.items())
        return bool(valid), current, (
            "Exact trusted template interactions and layouts observed in the isolated browser with sandbox and cleanup evidence; broader application behavior is untested."
            if valid else failed
        )

    def _write(self, observed, workspace, project_id):
        writes = [item for item in observed if item[2].tool_name == "write_file"]
        expected = {}
        for _index, _step, attestation in writes:
            expected.update(dict(attestation.artifact_digests))
        if not expected:
            return False, {}, "A current owned write is required."
        current = artifact_digests(workspace, project_id, list(expected))
        passed = current == expected
        return passed, current, "Owned artifact bytes match the current write results; requested semantics are untested." if passed else "Written artifacts changed after the observed write."

    def _organization(self, observed, workspace, project_id, task_id):
        effects = [item for item in observed if item[2].tool_name == "organize_workspace"]
        if not effects:
            return False, {}, "A current owned organization result is required."
        _index, step, attestation = effects[-1]
        current = self._current(attestation, workspace, project_id)
        path = step.tool_result.output["manifest_path"]
        manifest = json.loads(read_artifacts(workspace, project_id, [path])[path][0])
        files = manifest["files"]
        if (manifest["task_id"] != task_id or manifest["project_id"] != project_id
                or not isinstance(files, list) or len(files) > MAX_ARTIFACTS
                or manifest["total_files_organized"] != len(files)):
            raise ValueError("Invalid observed organization manifest.")
        targets = set()
        for item in files:
            original, organized = item["original"], item["organized"]
            if organized in targets or current.get(original) != current.get(organized) or original not in current:
                raise ValueError("Organized bytes do not preserve the observed source.")
            targets.add(organized)
        return True, current, f"Observed manifest and {len(files)} preserved source/copy pairs match current bytes."

    def _summary(self, observed, workspace, project_id):
        effects = [item for item in observed if item[2].tool_name == "summarize_document"]
        if not effects:
            return False, {}, "A current owned document summary is required."
        _index, step, attestation = effects[-1]
        current = self._current(attestation, workspace, project_id)
        output = step.tool_result.output
        files = read_artifacts(workspace, project_id, [output["source_document"], output["summary_path"]])
        report = files[output["summary_path"]][0].decode("utf-8", errors="strict")
        valid = bool(files[output["source_document"]][0].strip()) and all(
            heading in report for heading in ("# Executive Summary:", "## Executive Overview", "## Key Takeaways", "## Action Items")
        )
        return valid, current, "Observed source and structured report bytes match; semantic summary accuracy is untested." if valid else "Document/report structure is incomplete."
