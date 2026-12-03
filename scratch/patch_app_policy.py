from pathlib import Path

path = Path("backend/adix/app.py")
content = path.read_text(encoding="utf-8")

old_snippet = """            # Determine execution mode:
            # Respect explicit execution_mode on body, or route complex multi-step goals to agentic
            mode_choice = getattr(body, "execution_mode", None)
            if not mode_choice:
                agentic_keywords = ("build", "create", "plan", "organize", "research", "agentic", "develop", "generate", "code")
                lowered = task_title.lower()
                mode_choice = "agentic" if any(k in lowered for k in agentic_keywords) else "legacy" """

new_snippet = """            # Determine execution mode:
            # Server policy determines execution mode based on verified goal intent (never untrusted client parameter)
            agentic_keywords = ("build", "create", "plan", "organize", "research", "develop", "generate", "code")
            lowered = task_title.lower()
            mode_choice = "agentic" if any(k in lowered for k in agentic_keywords) else "legacy" """

norm_content = content.replace("\r\n", "\n")
norm_old = old_snippet.strip().replace("\r\n", "\n")
norm_new = new_snippet.strip().replace("\r\n", "\n")

if norm_old in norm_content:
    norm_content = norm_content.replace(norm_old, norm_new, 1)
    path.write_text(norm_content.replace("\n", "\r\n"), encoding="utf-8")
    print("Updated server policy in app.py successfully!")
else:
    print("Old snippet not found; searching around mode_choice...")
    for line in norm_content.splitlines():
        if "mode_choice" in line:
            print("FOUND:", line)

