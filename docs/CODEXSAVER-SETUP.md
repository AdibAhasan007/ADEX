# Local CodexSaver setup · 27 October 2026

Installed on explicit user request. This is a developer tool for Codex, not an
ADIX runtime capability or a subscription-limit reset.

- Version: 0.3.6, upstream commit `fe44dc105070c1f40eef29d9be76438edeab9987`.
- Source: `E:/ADEX/AI Agent/.tools/CodexSaver`.
- Interpreter: `.tools/CodexSaver/.venv/Scripts/python.exe` (separate from ADIX/Voice).
- Codex entry: `C:/Users/prant/.codex/config.toml`, server `codexsaver`.
- Original Codex backup: `C:/Users/prant/.codex/config.toml.codexsaver-backup-20261027-9201b291`.
- Worker configuration: `C:/Users/prant/.codexsaver/config.json`.
- Worker: existing local `qwen3.5:4b`, endpoint `http://127.0.0.1:11434/v1/chat/completions`.
- Only `delegate_work_packet` is exposed. MCP environment pins model/provider/URL
  and clears the generic API key. No paid credentials or model downloads were used.

The installation does not start or own the existing external Ollama service.
Ollama must be running for delegated inference. Restart Codex to load the new
server in its tool catalog; the current chat's catalog is not proof of reload.

## Use

Delegate only bounded low-risk work, giving an explicit workspace. Research example:

```json
{
  "goal": "Explain the small function in example.py concisely. Finish with an explanation, empty patch and empty changed_files.",
  "workspace": "C:/path/to/minimal/workspace",
  "files": ["example.py"],
  "delegation_level": "research",
  "forbidden_paths": ["*"],
  "allowed_commands": [],
  "max_iterations": 2
}
```

Research mode alone does not block patches: keep `forbidden_paths=["*"]` for
read-only tasks. For draft/implementation tasks, use a minimal scratch workspace,
explicit allowed files, reviewed exact check commands and a small iteration/diff
budget. Upstream copies the full workspace to a temporary folder for patch/check
work and does not exclude `.venv`, `.tools`, Voice models or private runtime data.
Do not point write-capable work packets at the full ADIX checkout. Its temporary
folder/check allowlist is not an operating-system security sandbox.

Codex reviews returned patches and runs appropriate checks before applying them.
Keep credentials, profiles, recordings and personal documents out of worker input.
The current tool's `route="deepseek"` string is a stale label; verified provider
metadata/endpoint determines which model was actually called.

V1 `delegate_task` is disabled because its verifier runs worker-suggested shell
commands without an allowlist/deadline. V3 `orchestrate_task`/`run_specialist` and
Agent Card tooling are disabled because they can route independently through
Pi/DeepSeek. No Pi/npm worker or automatic guidance/hooks were installed.

## Verification and recovery

`pip check` passed in the isolated environment. The public-fixture MCP smoke
performed initialize, tool discovery, a provider preview and real Ollama inference;
it explained addition and correctly returned 5, with no patch/files/check commands.
The first run completed in 26.03 seconds. The registered-config rerun is recorded
in `.tools/codexsaver-smoke-result.json`.

```powershell
.tools/CodexSaver/.venv/Scripts/python.exe .tools/verify_codexsaver.py --registered
codex.cmd mcp get codexsaver --json
```

Codex CLI's sandboxed `mcp get` failed because it could not resolve the user home;
the same read-only command passed in user context. Actual subscription savings
and general patch quality have not been measured. ADIX application suites were
not rerun because no application code or application dependencies changed.

To disable, set `mcp_servers.codexsaver.enabled=false` in the user config, then
restart Codex. To remove, remove only the CodexSaver tables, preserving later
unrelated settings. The dated backup is for comparison/recovery; do not blindly
replace a newer config with it. `.tools/` is Git-ignored and not in ADIX's explicit
distribution staging directories.
