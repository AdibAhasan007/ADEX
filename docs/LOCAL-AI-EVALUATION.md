# ADIX local AI evaluation · 16 October 2026

## Installed and measured

Official portable Ollama **0.40.5** and **Qwen3.5 4B / Q4_K_M** are installed outside OneDrive. Windows/RTX 4060 Laptop GPU (8188 MiB), 15.6 GiB RAM, Python 3.12.10. This is a small bootstrap model evaluation, not an autonomous-agent or speech-recognition benchmark.

- Runtime archive: official GitHub release; SHA-256 `5134ce7e3bc8e94d0494721c799ec293b429450d0c52461b0ee3647dd3bb4bb7` verified before extraction/execution.
- Model digest: `d8b0f5e9760cd1682034f292d7ef72ec46f432149be0df7574bf2d6e92e38c04`; 3,324,173,934 bytes installed model data.
- Managed runtime cloud disabled; loopback only, proxies ignored, redirects rejected, local model metadata required.
- One model / one generation, 4096 context, at most 256 output tokens; no tools passed or generated code executed.
- `api/ps` reported 3,140,495,604 bytes loaded and the same `size_vram`: model fully placed on GPU for this run. Total GPU usage including desktop/other contexts was observed at 4726 MiB during the cold run.

## Samples and latency

Cold run started at 18:35:03 Bangladesh time; final warm run at 18:38:23. First-run latency includes model/backend initialization. Warm measurements are repeated fixed requests while the weights remain resident; short samples do not establish latency for long projects.

| Sample | Cold sequence total | Warm total | Warm generation tokens/s | Truncated |
|---|---:|---:|---:|---|
| বাংলা | 59.437s | 2.078s | 68.41 | No |
| English | 0.859s | 0.812s | 68.31 | No |
| हिन्दी | 1.188s | 1.266s | 69.04 | No |
| Python | 0.454s | 0.500s | 70.85 | No |

Tokens/s comes from Ollama's `eval_count/eval_duration`; total request time includes additional overhead. Each row measures one sample, not an average or percentile. The model uses a two-minute keep-alive in this milestone, so later requests may need loading again.

## Human inspection of the outputs

- **Bengali:** Intended language and understandable response. Instruction following is imperfect: it adds an introductory line despite the two-short-sentences constraint, and describes a limited information-only role. It needs better task-context prompts and broader testing before voice-agent use.
- **English:** Two sensible file-preservation rules; no claim of completed edits.
- **Hindi:** Intended language and understandable answer; some phrasing is awkward. A single response is insufficient to judge everyday fluency or reliability.
- **Python:** Produced `def add(a, b): return a + b`, with valid syntax. One warm response used a fenced code block. This is a trivial syntax demonstration; generated code was not executed and real project/game-building ability is untested.
- Script-presence and AST syntax checks are displayed as limited signals, **not semantic accuracy or security guarantees**. UI retains “Human quality review required”.

## Stop, persistence and resource handling

A live diagnostic was cancelled during the Bengali generation stage. The control reported “Stopped local model check”; cancelled state was observed within 0.125 seconds including a 0.1-second confirmation delay. Evidence: [local-ai-cancellation.json](local-ai-cancellation.json). No new task, tool action or microphone capture occurred.

Fixed diagnostic samples/results persist in `%LOCALAPPDATA%\ADIX\local-ai-checks.json`. Unit tests verify restart recovery does not repeat inference. Report-write failures remain visible in memory and cannot skip runtime cleanup.

Review identified and fixed Windows model-runner orphaning: normal shutdown now stops the owned serve process and its captured owned descendants. A real controlled parent/child regression test proves cleanup; external Ollama processes are not terminated. Runtime cleanup also runs if AI shutdown/report persistence fails. Unexpected forced application termination/crash recovery remains a later desktop-lifecycle concern.

## Boundaries and remaining work

The regular command endpoint still rejects every client request. No typed task box, voice capture, trusted enrollment, speaker-verification bypass, STT/TTS, autonomous tool execution, cloud API or paid service was added. Fixed diagnostics are physical setup actions, not user-task authorization. Model readiness is shown separately from voice and tool readiness.

New code includes a backend-only generator for a future trusted voice pipeline. Additional caller fields are not exposed through HTTP; future integrations must preserve this boundary. A malicious local process replacing the loopback service/weights is outside the Windows-account trust boundary; this is not adversarial local authentication.

Native `.exe`/Rust, Windows authentication, wake phrase, owner/non-owner speech trials, long coding/context evaluation, speech latency and memory scheduling remain pending. Cold-start delay must be addressed through a measured warm-up/power policy before always-on voice use.

## Evidence

- Final IAB checks at 1586 × 992 and 390 × 844 found no document horizontal overflow. Stop remained within both viewports (bottom 917 / 783 px respectively), and no browser console warnings/errors were recorded. Screenshots were inspected against the approved Settings reference; results and setup states intentionally replace illustrative data. Evidence is saved outside source in the task's `adix-code-qa` visualization folder (`local-ai-desktop.jpg`, `local-ai-mobile.jpg`, `local-ai-preview.jpg`). Temporary viewport overrides were reset.
- [Cold sample outputs, timings and resources](local-ai-evaluation-cold.json)
- [Warm sample outputs, timings and resources](local-ai-evaluation.json)
- [Live cancellation](local-ai-cancellation.json)
- Repeat with `scripts/evaluate-local-ai.py` while ADIX is running.
- Backend 33 tests and frontend 16 tests pass; production build and npm audit checked. One previously documented upstream AnyIO/Starlette test deprecation remains.

Primary references: [Ollama Windows](https://docs.ollama.com/windows), [local-only configuration](https://docs.ollama.com/faq#how-do-i-disable-ollamas-cloud-features), [chat API](https://docs.ollama.com/api/chat), [Qwen3.5 4B](https://ollama.com/library/qwen3.5:4b).
