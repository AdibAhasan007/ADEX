from pathlib import Path

target_file = Path("frontend/src/views/VirtualOffice.tsx")
content = target_file.read_bytes()

p1_target = b'  const activeCount = DEPARTMENTS.filter((d) => d.status === "active").length;\r\n  const totalSubAgents = DEPARTMENTS.reduce((sum, d) => sum + d.subAgents.length, 0);'
p1_repl = b'''  // Map active tasks to respective department and agent telemetry
  const activeDevTask = useMemo(() => {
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
  }, [tasks]);

  const activeQATask = useMemo(() => {
    return tasks.find(
      (t) =>
        t.status === "running" &&
        (t.title.toLowerCase().includes("test") ||
          t.title.toLowerCase().includes("verify") ||
          t.title.toLowerCase().includes("contract") ||
          t.title.toLowerCase().includes("audit"))
    );
  }, [tasks]);

  const dynamicDepartments = useMemo(() => {
    return DEPARTMENTS.map((dept) => {
      if (dept.id === 2 && activeDevTask) {
        return {
          ...dept,
          status: "active" as const,
          currentTask: `Building: ${activeDevTask.title} (${activeDevTask.stage})`,
          subAgents: dept.subAgents.map((sa) =>
            sa.name === "Code-Frontend"
              ? { ...sa, status: "working" as const }
              : sa
          ),
        };
      }
      if (dept.id === 5 && activeQATask) {
        return {
          ...dept,
          status: "active" as const,
          currentTask: `Executing Tests: ${activeQATask.title}`,
          subAgents: dept.subAgents.map((sa) => ({ ...sa, status: "working" as const })),
        };
      }
      if (dept.id === 13 && activeB2BLead) {
        return {
          ...dept,
          status: "active" as const,
          currentTask: `Engaging: ${activeB2BLead.company_name} \xe2\x80\x94 ${activeB2BLead.job_title} (${activeB2BLead.quote})`,
        };
      }
      return dept;
    });
  }, [activeDevTask, activeQATask, activeB2BLead]);

  const activeCount = dynamicDepartments.filter((d) => d.status === "active").length;
  const totalSubAgents = dynamicDepartments.reduce((sum, d) => sum + d.subAgents.length, 0);'''

p1_repl_crlf = p1_repl.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")

if p1_target in content:
    content = content.replace(p1_target, p1_repl_crlf, 1)
    print("Part 1 replaced successfully!")
else:
    print("Part 1 NOT found!")

p2_target = b'''  // Filter and dynamically sync visual agents with live B2B leads
  const displayedAgents = useMemo(() => {
    return VISUAL_AGENTS.map((agent) => {
      if (!activeB2BLead) return agent;
      if (agent.id === "scout") {
        return {
          ...agent,
          subText: `${activeB2BLead.company_name} RFP Active`,
        };
      }
      if (agent.id === "sub-bid-scanner") {
        return {
          ...agent,
          subText: `${activeB2BLead.quote} Verified`,
        };
      }
      if (agent.id === "publisher") {
        return {
          ...agent,
          subText: `Pitch: ${activeB2BLead.company_name}`,
        };
      }
      return agent;
    }).filter((agent) => {
      if (swarmFilter === "leads") return !agent.isSubAgent;
      if (swarmFilter === "subs") return agent.isSubAgent;
      return true;
    });
  }, [swarmFilter, activeB2BLead]);'''

p2_target_crlf = p2_target.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")

p2_repl = b'''  // Filter and dynamically sync visual agents with live B2B leads and backend tasks
  const displayedAgents = useMemo(() => {
    return VISUAL_AGENTS.map((agent) => {
      if (agent.id === "scout" && activeB2BLead) {
        return {
          ...agent,
          subText: `${activeB2BLead.company_name} RFP Active`,
        };
      }
      if (agent.id === "sub-bid-scanner" && activeB2BLead) {
        return {
          ...agent,
          subText: `${activeB2BLead.quote} Verified`,
        };
      }
      if (agent.id === "publisher" && activeB2BLead) {
        return {
          ...agent,
          subText: `Pitch: ${activeB2BLead.company_name}`,
        };
      }
      if (agent.id === "dev-lead" && activeDevTask) {
        return {
          ...agent,
          subText: `Build: ${activeDevTask.title.slice(0, 20)}`,
        };
      }
      if (agent.id === "sub-code-frontend" && activeDevTask) {
        return {
          ...agent,
          subText: `Stage: ${activeDevTask.stage.slice(0, 18)}`,
        };
      }
      if (agent.id === "editor" && activeQATask) {
        return {
          ...agent,
          subText: `Verifying: ${activeQATask.title.slice(0, 18)}`,
        };
      }
      if (agent.id === "sub-origin-guard" && state?.snapshot?.identity) {
        return {
          ...agent,
          subText: `Identity: ${state.snapshot.identity.state || "Ready"}`,
        };
      }
      return agent;
    }).filter((agent) => {
      if (swarmFilter === "leads") return !agent.isSubAgent;
      if (swarmFilter === "subs") return agent.isSubAgent;
      return true;
    });
  }, [swarmFilter, activeB2BLead, activeDevTask, activeQATask, state?.snapshot?.identity]);'''

p2_repl_crlf = p2_repl.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")

if p2_target_crlf in content:
    content = content.replace(p2_target_crlf, p2_repl_crlf, 1)
    print("Part 2 replaced successfully!")
else:
    print("Part 2 NOT found!")

p3_target = b'''  const filteredDepts = useMemo(() => {
    return DEPARTMENTS.filter((dept) => {
      const matchesCat = activeCategory === "All" || dept.category === activeCategory;
      const matchesSearch =
        dept.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        dept.leadTitle.toLowerCase().includes(searchQuery.toLowerCase()) ||
        dept.positions.some((p) => p.toLowerCase().includes(searchQuery.toLowerCase()));
      return matchesCat && matchesSearch;
    });
  }, [activeCategory, searchQuery]);'''

p3_target_crlf = p3_target.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")

p3_repl = b'''  const filteredDepts = useMemo(() => {
    return dynamicDepartments.filter((dept) => {
      const matchesCat = activeCategory === "All" || dept.category === activeCategory;
      const matchesSearch =
        dept.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        dept.leadTitle.toLowerCase().includes(searchQuery.toLowerCase()) ||
        dept.positions.some((p) => p.toLowerCase().includes(searchQuery.toLowerCase()));
      return matchesCat && matchesSearch;
    });
  }, [dynamicDepartments, activeCategory, searchQuery]);'''

p3_repl_crlf = p3_repl.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")

if p3_target_crlf in content:
    content = content.replace(p3_target_crlf, p3_repl_crlf, 1)
    print("Part 3 replaced successfully!")
else:
    print("Part 3 NOT found!")

target_file.write_bytes(content)
print("Finished byte-level patching.")
