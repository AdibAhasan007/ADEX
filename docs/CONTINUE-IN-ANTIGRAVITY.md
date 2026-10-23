# ADIX — Codex ↔ Google Antigravity

Updated: 19 October 2026 · Asia/Dhaka

একই local project দুই assistant দিয়ে চালিয়ে নেওয়া যাবে। Code, documentation ও checkpoint files-এ context থাকবে; chat history স্বয়ংক্রিয়ভাবে transfer হবে না। এই project-এ automatic account switching বা usage-limit bypass তৈরি করা হয়নি।

## Switch করার ধাপ

1. পুরোনো agent-এর editing ও active কাজ থামান; নতুন agent চালানোর সময় আগেরটি যেন একই files পরিবর্তন না করে। সম্ভব হলে আগে checkpoint লিখিয়ে নিন। ADIX-এর service বন্ধ করা আর coding agent থামানো আলাদা বিষয়।
2. Antigravity-তে **একই folder** খুলুন: `C:\Users\prant\OneDrive\Desktop\AI Agent`। নতুন copy/project তৈরি করবেন না। Codex-এ ফেরার সময়ও এই folder-ই খুলবেন।
3. নতুন agent-কে আগে [AGENTS.md](../AGENTS.md), [GEMINI.md](../GEMINI.md), [PROJECT-HANDOFF.md](PROJECT-HANDOFF.md), [implementation status](IMPLEMENTATION-STATUS.md), [Documatiation.md](../Documatiation.md) এবং [README.md](../README.md) পড়তে দিন। নিচের prompt paste করুন।
4. নতুন agent current files, অসমাপ্ত edits, চলমান process ও recorded verification মিলিয়ে পরের incomplete কাজ শুরু করবে। Limit-এর কারণে হঠাৎ বন্ধ হলে শেষ checkpoint-এর পরেও পরিবর্তন থাকতে পারে; পুরোনো steps অন্ধভাবে replay করবে না।

Antigravity-এর official rules documentation অনুযায়ী workspace root-এর `AGENTS.md` ও `GEMINI.md` instructions সমর্থিত। এখানে shared rules ও handoff pointers রাখা হয়েছে; কোনো global settings পরিবর্তন দরকার নেই। [Google Antigravity rules](https://www.antigravity.google/docs/rules/)

## Copy-paste resume prompt

```text
Continue ADIX in the existing workspace:
C:\Users\prant\OneDrive\Desktop\AI Agent

Read AGENTS.md, GEMINI.md, docs/PROJECT-HANDOFF.md,
docs/IMPLEMENTATION-STATUS.md, Documatiation.md and README.md first.

Inspect current source, incomplete edits and relevant running processes.
Compare them with the checkpoint; verify old test/completion claims before
relying on them. Preserve existing work and resume the next unfinished unit.
Do not scaffold the project again or blindly replay completed steps.

Follow the recorded free/local-only, Bengali/English and owner-voice policies.
Keep credentials and private runtime data out of handoff files and chat.

After each completed, verified unit and before stopping, update
docs/PROJECT-HANDOFF.md with the date, changed files, commands/check results,
unfinished work, relevant process state and the exact next action.
Report blockers honestly and continue authorized work without asking me
to manage routine implementation steps.
```

## Checkpoint ও local data

প্রতিটি verified unit শেষে এবং ইচ্ছাকৃতভাবে কাজ থামানোর আগে handoff update করতে বলুন। হঠাৎ hard limit হলে নতুন assistant checkpoint ও actual files মিলিয়ে recover করবে; লেখা হয়নি এমন chat context files থেকে পাওয়া যাবে না।

একই Windows account ও PC-তে assistant বদলালে `%LOCALAPPDATA%\ADIX`-এর database, reports ও model cache নিজে থেকে মুছে যায় না। Project-এর `.venv`, `Voice/.venv` ও verified assets-ও ধরে রাখতে হবে; restore দরকার কি না আগে পরীক্ষা করুন।

Runtime data, recordings, embeddings, credentials বা model cache handoff-এর জন্য project/OneDrive/Git/chat-এ copy বা upload করবেন না। Handoff-এ শুধু প্রয়োজনীয় paths ও non-secret status লিখুন। এই guide কোনো installer, account migration বা automatic provider switch চালায় না।
