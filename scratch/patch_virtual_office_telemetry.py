from pathlib import Path

path = Path("frontend/src/views/VirtualOffice.tsx")
content = path.read_text(encoding="utf-8")

old_dev_task = """  const activeDevTask = useMemo(() => {
    return (
      tasks.find(
        (t) =>
          t.status === "running" &&
          (t.title.toLowerCase().includes("web") ||
            t.title.toLowerCase().includes("app") ||
            t.title.toLowerCase().includes("build") ||
            t.title.toLowerCase().includes("code") ||
            t.title.toLowerCase().includes("prototype"))
      ) || tasks.find((t) => t.status === "queued" && t.title.toLowerCase().includes("build"))
    );
  }, [tasks]);"""

new_dev_task = """  const activeDevTask = useMemo(() => {
    return (
      tasks.find(
        (t) =>
          t.status === "running" &&
          (t.execution_mode === "agentic" ||
            t.title.toLowerCase().includes("web") ||
            t.title.toLowerCase().includes("app") ||
            t.title.toLowerCase().includes("android") ||
            t.title.toLowerCase().includes("fullstack") ||
            t.title.toLowerCase().includes("build") ||
            t.title.toLowerCase().includes("code") ||
            t.title.toLowerCase().includes("prototype"))
      ) || tasks.find((t) => t.status === "queued" && (t.execution_mode === "agentic" || t.title.toLowerCase().includes("build")))
    );
  }, [tasks]);"""

old_agent = """      if (agent.id === "sub-code-frontend" && activeDevTask) {
        return {
          ...agent,
          subText: `Stage: ${activeDevTask.stage.slice(0, 18)}`,
        };
      }"""

new_agent = """      if (agent.id === "sub-code-frontend" && activeDevTask) {
        const lastStep = activeDevTask.steps && activeDevTask.steps.length > 0 ? activeDevTask.steps[activeDevTask.steps.length - 1] : null;
        const stepLabel = lastStep?.tool_call?.tool_name
          ? `Step ${activeDevTask.steps?.length}: ${lastStep.tool_call.tool_name}`
          : `Stage: ${activeDevTask.stage}`;
        return {
          ...agent,
          subText: stepLabel.slice(0, 22),
        };
      }"""

norm_content = content.replace("\r\n", "\n")
norm_old_dev = old_dev_task.replace("\r\n", "\n")
norm_new_dev = new_dev_task.replace("\r\n", "\n")
norm_old_agent = old_agent.replace("\r\n", "\n")
norm_new_agent = new_agent.replace("\r\n", "\n")

if norm_old_dev in norm_content:
    norm_content = norm_content.replace(norm_old_dev, norm_new_dev, 1)

if norm_old_agent in norm_content:
    norm_content = norm_content.replace(norm_old_agent, norm_new_agent, 1)

crlf_content = norm_content.replace("\n", "\r\n")
path.write_text(crlf_content, encoding="utf-8")
print("VirtualOffice.tsx patched successfully!")

