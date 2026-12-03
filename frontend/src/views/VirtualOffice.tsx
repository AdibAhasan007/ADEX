import { useState, useMemo, useCallback, useEffect } from "react";
import {
  Building2,
  ShieldCheck,
  Search,
  Bot,
  Users,
  X,
  Send,
  Lock,
  Layers,
  Sparkles,
  Coffee,
  Briefcase,
} from "lucide-react";
import type { AdixState } from "../useAdix";
import type { DepartmentWorkerStatus, DepartmentWorkerWork, View, Task } from "../types";
import { api } from "../api";

export interface DepartmentInfo {
  id: number;
  name: string;
  category: "Executive" | "Engineering" | "Creative" | "Sales" | "Marketing" | "Operations";
  leadTitle: string;
  positions: string[];
  mandate: string;
  status: "active" | "thinking" | "ready" | "awaiting_approval";
  currentTask: string;
  subAgents: Array<{ name: string; role: string; status: "working" | "idle" }>;
  cloudModel: string;
  computerSpec: string;
  accounts: string[];
  assignedRoom: string;
  requiresFinancialGatekeeper?: boolean;
}

export const DEPARTMENTS: DepartmentInfo[] = [
  {
    id: 1,
    name: "Executive Management",
    category: "Executive",
    leadTitle: "ADEX Chief Operating Officer (COO)",
    positions: ["CEO Adib (Human)", "ADEX COO (AI)", "CTO Orchestrator", "CFO Gatekeeper"],
    mandate: "High-level company strategy, autonomous orchestration, cross-department resource allocation.",
    status: "active",
    currentTask: "Orchestrating 25-department swarm & monitoring zero-trust financial boundaries.",
    subAgents: [
      { name: "Strategy-1", role: "Daily Schedule Optimizer", status: "working" },
      { name: "Briefing-1", role: "Morning Audio Dossier Synthesizer", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Executive Desk · Dual 32\" ProArt 4K Curved · 0% GPU Thin Client",
    accounts: ["Master System Admin", "DPAPI Vault Root", "GitHub Enterprise Admin"],
    assignedRoom: "Approval (CEO Office)",
  },
  {
    id: 2,
    name: "Software Development",
    category: "Engineering",
    leadTitle: "Head of Engineering",
    positions: ["Tech Lead", "Frontend Developer", "Backend Developer", "Full-Stack Developer", "Mobile App Developer"],
    mandate: "End-to-end software delivery: React/TypeScript frontend, FastAPI backend, iOS & Android.",
    status: "active",
    currentTask: "Verifying containerized Playwright browser qualification fixtures.",
    subAgents: [
      { name: "Code-Frontend", role: "React TS Component Generator", status: "working" },
      { name: "Code-Backend", role: "FastAPI Endpoint Specialist", status: "working" },
      { name: "Code-Mobile", role: "Flutter / Kotlin Specialist", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Workspace Pod 01 · Dual 27\" UltraSharp · Docker Desktop Sandbox",
    accounts: ["GitHub Enterprise", "Docker Hub", "FastAPI Local Daemon"],
    assignedRoom: "Workspace (Dev Bay)",
  },
  {
    id: 3,
    name: "AI & Machine Learning",
    category: "Engineering",
    leadTitle: "Head of AI & LLM Systems",
    positions: ["AI Engineer", "ML Engineer", "LLM Engineer", "Data Scientist", "NLP Engineer"],
    mandate: "Custom RAG pipelines, model routing, speech synthesis, and multimodal vision intelligence.",
    status: "thinking",
    currentTask: "Benchmarking Google Gemini Flash-Lite multimodal reasoning latency.",
    subAgents: [
      { name: "RAG-Indexer", role: "Codebase Semantic Chunking", status: "working" },
      { name: "Prompt-Tuner", role: "Few-shot Prompt Optimizer", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Workspace Pod 04 · Dual 32\" 4K · Google Cloud Vertex AI SDK",
    accounts: ["Google Gemini API", "ChromaDB Local", "HuggingFace Hub"],
    assignedRoom: "Workspace (Dev Bay)",
  },
  {
    id: 4,
    name: "UI/UX & Product Design",
    category: "Creative",
    leadTitle: "UI/UX Creative Director",
    positions: ["UI Designer", "UX Designer", "Product Designer", "Design Systems Lead"],
    mandate: "Modern responsive web layouts, high-fidelity prototypes, Obsidian/Cyan and Rose themes.",
    status: "ready",
    currentTask: "Maintaining unified persona tokens and high-contrast accessibility standards.",
    subAgents: [
      { name: "Palette-Worker", role: "CSS Color Token Generator", status: "idle" },
      { name: "Wireframe-Bot", role: "SVG & Canvas Layout Prototyper", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Workspace Pod 05 · 34\" Ultrawide Color-Calibrated Display",
    accounts: ["Figma Enterprise", "Adobe Creative Cloud", "Lucide Icons"],
    assignedRoom: "Workspace (Dev Bay)",
  },
  {
    id: 5,
    name: "QA & Software Testing",
    category: "Engineering",
    leadTitle: "QA Automation Lead",
    positions: ["QA Lead", "QA Automation Engineer", "Manual Tester", "Security Regression Tester"],
    mandate: "Continuous integration test execution: 371 browser checks, Ruff linting, Vitest suites.",
    status: "active",
    currentTask: "Running 100% green test matrix across backend, frontend, and Docker boundaries.",
    subAgents: [
      { name: "Pytest-Runner", role: "Backend Isolated Test Worker", status: "working" },
      { name: "Vitest-Runner", role: "Frontend Unit & DOM Assertions", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Workspace Pod 03 · Dual Headless Test Matrix · In-Memory JSDOM",
    accounts: ["Vitest Runner", "Pytest Suite", "Ruff Linter", "Playwright"],
    assignedRoom: "Workspace (Dev Bay)",
  },
  {
    id: 6,
    name: "DevOps & Cloud",
    category: "Engineering",
    leadTitle: "DevOps & Site Reliability Lead",
    positions: ["DevOps Engineer", "Cloud Infrastructure Engineer", "SRE", "Container Security Specialist"],
    mandate: "CI/CD automation, Docker Desktop sandbox containment, Seccomp-BPF profiles, and deployment.",
    status: "ready",
    currentTask: "Monitoring zero-host-exposure Docker containers and disposable build directories.",
    subAgents: [
      { name: "Docker-Auditor", role: "Seccomp Profile Enforcer", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Server Console · Dual 27\" Monitoring Wall · WSL2 Container Engine",
    accounts: ["Docker Desktop", "GitHub Actions", "Cloudflare Zero-Trust"],
    assignedRoom: "Server Room",
  },
  {
    id: 7,
    name: "IT & Infrastructure",
    category: "Operations",
    leadTitle: "IT Systems Administrator",
    positions: ["System Administrator", "Network Security Engineer", "Workstation Support"],
    mandate: "Host system resource monitoring, Windows process isolation, and GPU temperature controls.",
    status: "ready",
    currentTask: "Preserving 0% GPU load and < 2% CPU thin-client footprint on Windows 11.",
    subAgents: [
      { name: "HW-Monitor", role: "RTX 4060 GPU Offload Verifier", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "SysAdmin Console · Windows 11 Hardware Telemetry",
    accounts: ["Windows Management Instrumentation (WMI)", "Process Guard"],
    assignedRoom: "Server Room",
  },
  {
    id: 8,
    name: "Hosting & Server Operations",
    category: "Operations",
    leadTitle: "Hosting Operations Lead",
    positions: ["Hosting Manager", "Linux Admin", "DNS & SSL Specialist", "Backup Admin"],
    mandate: "Web hosting setup, VPS management, Cloudflare DNS, SSL termination, and automated backups.",
    status: "ready",
    currentTask: "Standby for client VPS deployment and domain configurations.",
    subAgents: [
      { name: "SSL-CertBot", role: "Automated Let's Encrypt Provisioner", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Hosting Pod · SSH Keyed Bastion Gateway",
    accounts: ["Cloudflare DNS", "DigitalOcean API", "Hetzner Cloud"],
    assignedRoom: "Server Room",
  },
  {
    id: 9,
    name: "Cybersecurity",
    category: "Engineering",
    leadTitle: "Chief Information Security Officer (CISO)",
    positions: ["Security Engineer", "Penetration Tester", "OWASP Auditor", "DPAPI Vault Manager"],
    mandate: "Adix Security Guard: zero-trust credential encryption, DPAPI token storage, port hardening.",
    status: "active",
    currentTask: "Guarding Windows DPAPI credential store (ai_credentials.bin) and origin validation.",
    subAgents: [
      { name: "Vault-Guard", role: "DPAPI Cryptographic Protector", status: "working" },
      { name: "Origin-Guard", role: "Localhost CSRF / Host Header Guard", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Security Hardened Rig · Windows DPAPI Cryptographic Subsystem",
    accounts: ["Adix Security Guard", "Windows DPAPI", "OWASP ZAP"],
    assignedRoom: "Server Room",
  },
  {
    id: 10,
    name: "Project Management / PMO",
    category: "Executive",
    leadTitle: "Head of PMO",
    positions: ["Project Manager", "Scrum Master", "Business Analyst", "Sprint Coordinator"],
    mandate: "Client brief analysis, PRD decomposition, sprint tracking, and milestone deliverable packaging.",
    status: "active",
    currentTask: "Tracking Phase 1 MVP Transformation milestones and deliverables.",
    subAgents: [
      { name: "Sprint-Tracker", role: "Milestone Velocity Estimator", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Meeting Room Console · Gantt & Kanban Wall Displays",
    accounts: ["Linear Workspace", "Jira Software", "Notion Enterprise"],
    assignedRoom: "Meeting Room",
  },
  {
    id: 11,
    name: "Product & SaaS",
    category: "Executive",
    leadTitle: "Head of Product",
    positions: ["Product Manager", "Product Owner", "SaaS Growth Specialist", "Feature Analyst"],
    mandate: "Managing internal proprietary SaaS products and proprietary software monetization.",
    status: "ready",
    currentTask: "Cataloging ADEX enterprise software modules for prospective SaaS spin-offs.",
    subAgents: [],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Meeting Room Terminal · Feature Analytics Dashboard",
    accounts: ["ProductBoard", "Mixpanel Analytics"],
    assignedRoom: "Meeting Room",
  },
  {
    id: 12,
    name: "Business Development & Sales",
    category: "Sales",
    leadTitle: "Head of Business Development",
    positions: ["BD Manager", "Corporate Sales Executive", "International Deal Closer"],
    mandate: "Enterprise B2B outreach, high-ticket proposal pitching, and discovery call prep.",
    status: "ready",
    currentTask: "Preparing CEO Adib's technical showcase credentials for international clients.",
    subAgents: [
      { name: "Pitch-Writer", role: "High-Ticket SaaS Proposal Specialist", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Workspace Pod 06 · CRM & Deal Pipeline Terminal",
    accounts: ["HubSpot CRM", "Apollo.io", "LinkedIn Sales Navigator"],
    assignedRoom: "Workspace (Dev Bay)",
  },
  {
    id: 13,
    name: "Freelancing & Marketplace Acquisition",
    category: "Sales",
    leadTitle: "Marketplace Acquisition Lead",
    positions: ["International BD Specialist", "Upwork Proposal Specialist", "Freelancer Bidder"],
    mandate: "Scanning Upwork and Freelancer for high-budget Python, AI, React, and FastAPI projects.",
    status: "active",
    currentTask: "Analyzing marketplace project feeds matching Adib's verified CV skills.",
    subAgents: [
      { name: "Bid-Scanner", role: "Feed Filter & RSS Parser", status: "working" },
      { name: "Dossier-Matcher", role: "Project-CV Compatibility Scorer", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Command Console 01 · Realtime Upwork RSS & Stealth Browser",
    accounts: ["Upwork Client API", "Freelancer API", "Invisible-Dots Anti-Bot"],
    assignedRoom: "Command Center - 1",
  },
  {
    id: 14,
    name: "Lead Generation",
    category: "Sales",
    leadTitle: "Lead Generation Director",
    positions: ["Lead Gen Specialist", "LinkedIn Researcher", "Data Miner", "Email Outreach Specialist"],
    mandate: "B2B client prospect identification, contact enrichment, and verification.",
    status: "active",
    currentTask: "Compiling verified contact records for boutique software agencies needing AI automation.",
    subAgents: [
      { name: "Lead-Scraper", role: "Stealth Directory Researcher", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Command Console 02 · Verified Email Enrichment Engine",
    accounts: ["Hunter.io API", "LinkedIn ProFinder", "ZeroBounce"],
    assignedRoom: "Command Center - 1",
  },
  {
    id: 15,
    name: "SDR / Client Acquisition",
    category: "Sales",
    leadTitle: "Sales Development Lead",
    positions: ["Senior SDR", "Appointment Setter", "Client Onboarding Representative"],
    mandate: "First-touch outreach, discovery meeting scheduling, and client questionnaire qualification.",
    status: "ready",
    currentTask: "Standby for inbound client inquiry triage and discovery briefing.",
    subAgents: [],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Command Center Station · Calendly & Outreach Sequencer",
    accounts: ["Calendly Pro", "Instantly.ai"],
    assignedRoom: "Command Center - 1",
  },
  {
    id: 16,
    name: "Digital Marketing",
    category: "Marketing",
    leadTitle: "Head of Digital Marketing",
    positions: ["Marketing Manager", "Campaign Strategist", "Funnel Architect"],
    mandate: "Brand presence, multi-channel marketing campaigns, and agency portfolio showcases.",
    status: "ready",
    currentTask: "Drafting organic marketing roadmap for ADEX agency case studies.",
    subAgents: [],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Command Center Terminal · Social Campaign Scheduler",
    accounts: ["Buffer Enterprise", "Google Analytics 4"],
    assignedRoom: "Command Center - 1",
  },
  {
    id: 17,
    name: "Performance Marketing / Boosting",
    category: "Marketing",
    leadTitle: "Performance Marketing Specialist",
    positions: ["Media Buyer", "Meta Ads Specialist", "Google Ads Specialist", "Ad Optimization Analyst"],
    mandate: "Paid advertising and ad boosting under strict Zero-Trust Financial Gatekeeper enforcement.",
    status: "awaiting_approval",
    currentTask: "Campaign drafted. Card charge strictly locked pending CEO Adib's biometric authorization.",
    subAgents: [
      { name: "Ad-Creative-1", role: "Ad Copy & Headline Variant Tester", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Ad Buyer Station · Zero-Trust Locked Payment Gateway",
    accounts: ["Meta Ads Manager (Locked)", "Google Ads (Locked)"],
    assignedRoom: "Command Center - 1",
    requiresFinancialGatekeeper: true,
  },
  {
    id: 18,
    name: "SEO",
    category: "Marketing",
    leadTitle: "Technical SEO Manager",
    positions: ["Technical SEO Specialist", "Keyword Strategist", "Backlink Architect"],
    mandate: "Organic search ranking, Core Web Vitals optimization, schema markup, and content indexing.",
    status: "ready",
    currentTask: "Optimizing showcase web templates for perfect 100/100 Lighthouse performance scores.",
    subAgents: [],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Command Center Station · Lighthouse Audit Runner",
    accounts: ["Google Search Console", "Ahrefs API"],
    assignedRoom: "Command Center - 1",
  },
  {
    id: 19,
    name: "Social Media & Content",
    category: "Marketing",
    leadTitle: "Social Media & Content Strategist",
    positions: ["Content Strategist", "Technical Copywriter", "LinkedIn Ghostwriter", "Blog Writer"],
    mandate: "Authoring high-value tech breakdown articles, LinkedIn thought leadership, and case studies.",
    status: "thinking",
    currentTask: "Drafting article: 'How 1 Engineer Runs a 25-Department Software Agency with ADEX'.",
    subAgents: [
      { name: "Ghostwriter-1", role: "LinkedIn Technical Post Drafter", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Briefing Room Terminal · Markdown Publishing Suite",
    accounts: ["Hashnode API", "Medium Partner", "Dev.to"],
    assignedRoom: "Briefing Room 4",
  },
  {
    id: 20,
    name: "Creative & Media",
    category: "Creative",
    leadTitle: "Creative Media Studio Lead",
    positions: ["Graphic Designer", "Video Editor", "Motion Designer", "Voice Studio Specialist"],
    mandate: "Branding assets, social banners, video dubbing, and AI speech localization via VoiceStudio.",
    status: "active",
    currentTask: "Synthesizing bilingual demo audio using Google Gemini TTS Puck & Aoede models.",
    subAgents: [
      { name: "Audio-Dubber", role: "Bilingual English/Bengali TTS Synthesizer", status: "working" },
      { name: "Asset-Renderer", role: "Vector & SVG Graphics Generator", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Command Console 03 · Audio Monitor & Puck/Aoede TTS Pipeline",
    accounts: ["debpalash/VoiceStudio", "Gemini Live Audio API", "FFmpeg Studio"],
    assignedRoom: "Command Center - 1",
  },
  {
    id: 21,
    name: "Customer Success & Support",
    category: "Operations",
    leadTitle: "Customer Success Manager",
    positions: ["Support Executive", "Technical Support Engineer", "Client Retention Specialist"],
    mandate: "24/7 client ticket resolution, SLA maintenance, and post-delivery feature guidance.",
    status: "ready",
    currentTask: "Monitoring client feedback queue and automated ticketing response trees.",
    subAgents: [],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Lounge Support Rig · Ticket Resolution Gateway",
    accounts: ["Zendesk API", "Discord Webhooks"],
    assignedRoom: "Lounge",
  },
  {
    id: 22,
    name: "HR & Recruitment",
    category: "Operations",
    leadTitle: "Talent & Agent Swarm Coordinator",
    positions: ["HR Lead", "Agent Skill Trainer", "Sub-Agent Provisioner"],
    mandate: "Dynamically spawning, configuring, and retiring specialized junior sub-agents per project.",
    status: "active",
    currentTask: "Allocating 14 active sub-agents across Engineering and Sales workflows.",
    subAgents: [
      { name: "Agent-Spawner", role: "Sub-Agent Memory & Context Allocator", status: "working" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Briefing Room Console · Agent Swarm Provisioner",
    accounts: ["Swarm Orchestrator", "Skill Repository"],
    assignedRoom: "Briefing Room 4",
  },
  {
    id: 23,
    name: "Administration",
    category: "Operations",
    leadTitle: "Administrative Operations Lead",
    positions: ["Office Executive", "Compliance Officer", "Logistics Coordinator"],
    mandate: "Workspace governance, local audit log rotation, and automated system health reporting.",
    status: "ready",
    currentTask: "Performing daily log retention checks and cleaning transient test artifacts.",
    subAgents: [],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Server Console · Windows Event & Log Auditor",
    accounts: ["Local Audit Ledger", "Log Rotator"],
    assignedRoom: "Server Room",
  },
  {
    id: 24,
    name: "Finance & Accounts",
    category: "Executive",
    leadTitle: "Chief Financial Officer (CFO) & Gatekeeper",
    positions: ["Finance Manager", "Invoicing Specialist", "Ledger Auditor", "Cash Flow Analyst"],
    mandate: "Strict Zero-Trust Financial Gatekeeper: invoice drafting, escrow tracking, 0 unauthorized disbursements.",
    status: "awaiting_approval",
    currentTask: "Zero-Trust Active: All financial transactions require CEO Adib's 1-click confirmation.",
    subAgents: [
      { name: "Invoice-Drafter", role: "Stripe / Upwork Milestone Invoice Builder", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Server Room Safe Vault · Biometric Zero-Trust Hardware Vault",
    accounts: ["Stripe Connect (Zero-Trust)", "Upwork Escrow", "Wise Corporate"],
    assignedRoom: "Server Room",
    requiresFinancialGatekeeper: true,
  },
  {
    id: 25,
    name: "Legal & Compliance",
    category: "Operations",
    leadTitle: "Chief Legal Officer (CLO)",
    positions: ["Legal Advisor", "Contract Specialist", "IP Protection Consultant"],
    mandate: "Client master service agreements (MSA), NDAs, copyright attribution, and contract drafting.",
    status: "ready",
    currentTask: "Standardizing boilerplate confidentiality and IP assignment agreements for international clients.",
    subAgents: [
      { name: "Contract-Drafter", role: "Mutual NDA & Scope Agreement Specialist", status: "idle" },
    ],
    cloudModel: "Gemini 2.5 Flash (Cloud)",
    computerSpec: "Meeting Room Console · Contract Boilerplate Vault",
    accounts: ["DocuSign API", "LegalTemplates IP Bank"],
    assignedRoom: "Meeting Room",
  },
];
export interface OfficeAgent {
  id: string;
  name: string;
  badgeRole: string;
  subText: string;
  deptId: number;
  roomName: string;
  isSubAgent?: boolean;
  deskX: number;
  deskY: number;
  breakX: number;
  breakY: number;
  corridorX: number;
  corridorY: number;
  meetingX: number;
  meetingY: number;
  hairColor: string;
  suitColor: string;
  accentColor: string;
  isCEO?: boolean;
}

export const VISUAL_AGENTS: OfficeAgent[] = [
  {
    id: "ceo-adib",
    name: "Adib Ahasan Chowdhury",
    badgeRole: "You (CEO Adib)",
    subText: "Owner - 3 waiting",
    deptId: 1,
    roomName: "APPROVAL (CEO Suite)",
    isCEO: true,
    deskX: 300,
    deskY: 240,
    breakX: 220,
    breakY: 1180,
    corridorX: 120,
    corridorY: 490,
    meetingX: 1800,
    meetingY: 180,
    hairColor: "#1e293b",
    suitColor: "#0284c7",
    accentColor: "#38bdf8",
  },
  {
    id: "sub-briefing",
    name: "Briefing-1",
    badgeRole: "Briefing-1",
    subText: "Audio Dossier Synthesizer",
    deptId: 1,
    roomName: "APPROVAL (CEO Suite)",
    isSubAgent: true,
    deskX: 440,
    deskY: 280,
    breakX: 280,
    breakY: 1180,
    corridorX: 198,
    corridorY: 490,
    meetingX: 1860,
    meetingY: 180,
    hairColor: "#475569",
    suitColor: "#0f172a",
    accentColor: "#6fe7d2",
  },
  {
    id: "adex-coo",
    name: "ADEX",
    badgeRole: "ADEX COO",
    subText: "Swarm 100% Synced ✔",
    deptId: 1,
    roomName: "BRIEFING ROOM 4",
    deskX: 720,
    deskY: 220,
    breakX: 340,
    breakY: 1180,
    corridorX: 276,
    corridorY: 490,
    meetingX: 1740,
    meetingY: 180,
    hairColor: "#38bdf8",
    suitColor: "#0f2338",
    accentColor: "#6fe7d2",
  },
  {
    id: "sub-strategy",
    name: "Strategy-1",
    badgeRole: "Strategy-1",
    subText: "Resource Allocator",
    deptId: 1,
    roomName: "BRIEFING ROOM 4",
    isSubAgent: true,
    deskX: 900,
    deskY: 220,
    breakX: 400,
    breakY: 1180,
    corridorX: 354,
    corridorY: 490,
    meetingX: 1920,
    meetingY: 180,
    hairColor: "#64748b",
    suitColor: "#1e293b",
    accentColor: "#38bdf8",
  },
  {
    id: "pmo-lead",
    name: "Marcus (PMO Lead)",
    badgeRole: "PMO Lead",
    subText: "Cross-Dept Sync",
    deptId: 10,
    roomName: "BRIEFING ROOM 4",
    deskX: 720,
    deskY: 340,
    breakX: 460,
    breakY: 1180,
    corridorX: 432,
    corridorY: 490,
    meetingX: 1680,
    meetingY: 180,
    hairColor: "#b45309",
    suitColor: "#1e293b",
    accentColor: "#f59e0b",
  },
  {
    id: "sub-sprint-tracker",
    name: "Sprint-Tracker",
    badgeRole: "Sprint-Tracker",
    subText: "Milestone Watcher",
    deptId: 10,
    roomName: "BRIEFING ROOM 4",
    isSubAgent: true,
    deskX: 900,
    deskY: 340,
    breakX: 520,
    breakY: 1180,
    corridorX: 510,
    corridorY: 490,
    meetingX: 1980,
    meetingY: 180,
    hairColor: "#475569",
    suitColor: "#0f172a",
    accentColor: "#fbbf24",
  },
  {
    id: "legal-lead",
    name: "CLO Legal Counsel",
    badgeRole: "CLO Legal",
    subText: "Zero-Liability ✔",
    deptId: 25,
    roomName: "LEGAL & COMPLIANCE",
    deskX: 1200,
    deskY: 220,
    breakX: 580,
    breakY: 1180,
    corridorX: 588,
    corridorY: 490,
    meetingX: 1620,
    meetingY: 180,
    hairColor: "#334155",
    suitColor: "#1e293b",
    accentColor: "#94a3b8",
  },
  {
    id: "sub-contract-drafter",
    name: "Contract-Drafter",
    badgeRole: "Contract-Drafter",
    subText: "MSA / NDA Auto-Draft",
    deptId: 25,
    roomName: "LEGAL & COMPLIANCE",
    isSubAgent: true,
    deskX: 1380,
    deskY: 220,
    breakX: 120,
    breakY: 1260,
    corridorX: 666,
    corridorY: 490,
    meetingX: 2040,
    meetingY: 180,
    hairColor: "#475569",
    suitColor: "#0f172a",
    accentColor: "#cbd5e1",
  },
  {
    id: "admin-lead",
    name: "Admin Operations Lead",
    badgeRole: "Admin Lead",
    subText: "License Registry",
    deptId: 23,
    roomName: "LEGAL & COMPLIANCE",
    deskX: 1200,
    deskY: 340,
    breakX: 180,
    breakY: 1260,
    corridorX: 744,
    corridorY: 490,
    meetingX: 1620,
    meetingY: 240,
    hairColor: "#0f766e",
    suitColor: "#134e4a",
    accentColor: "#2dd4bf",
  },
  {
    id: "hr-lead",
    name: "Talent Lead",
    badgeRole: "HR & Swarm Lead",
    subText: "Swarm Recruiter",
    deptId: 22,
    roomName: "LEGAL & COMPLIANCE",
    deskX: 1380,
    deskY: 340,
    breakX: 240,
    breakY: 1260,
    corridorX: 822,
    corridorY: 490,
    meetingX: 2040,
    meetingY: 240,
    hairColor: "#9333ea",
    suitColor: "#581c87",
    accentColor: "#c084fc",
  },
  {
    id: "sub-agent-spawner",
    name: "Agent-Spawner",
    badgeRole: "Agent-Spawner",
    subText: "Worker Provisioner",
    deptId: 22,
    roomName: "LEGAL & COMPLIANCE",
    isSubAgent: true,
    deskX: 1290,
    deskY: 390,
    breakX: 300,
    breakY: 1260,
    corridorX: 900,
    corridorY: 490,
    meetingX: 1560,
    meetingY: 180,
    hairColor: "#6b21a8",
    suitColor: "#3b0764",
    accentColor: "#e9d5ff",
  },
  {
    id: "product-lead",
    name: "SaaS Product Lead",
    badgeRole: "Product Lead",
    subText: "Roadmap Q4 2026",
    deptId: 11,
    roomName: "GRAND BOARDROOM",
    deskX: 1740,
    deskY: 240,
    breakX: 360,
    breakY: 1260,
    corridorX: 978,
    corridorY: 490,
    meetingX: 1740,
    meetingY: 240,
    hairColor: "#1e3a8a",
    suitColor: "#1e293b",
    accentColor: "#60a5fa",
  },
  {
    id: "bd-lead",
    name: "Corporate BD Director",
    badgeRole: "BD Director",
    subText: "Enterprise Sales",
    deptId: 12,
    roomName: "GRAND BOARDROOM",
    deskX: 1940,
    deskY: 240,
    breakX: 420,
    breakY: 1260,
    corridorX: 1056,
    corridorY: 490,
    meetingX: 1860,
    meetingY: 240,
    hairColor: "#14532d",
    suitColor: "#1e293b",
    accentColor: "#4ade80",
  },
  {
    id: "sub-pitch-writer",
    name: "Pitch-Writer",
    badgeRole: "Pitch-Writer",
    subText: "Proposal Generator",
    deptId: 12,
    roomName: "GRAND BOARDROOM",
    isSubAgent: true,
    deskX: 2140,
    deskY: 240,
    breakX: 480,
    breakY: 1260,
    corridorX: 1134,
    corridorY: 490,
    meetingX: 1920,
    meetingY: 240,
    hairColor: "#166534",
    suitColor: "#0f172a",
    accentColor: "#86efac",
  },
  {
    id: "support-lead",
    name: "Customer Success Lead",
    badgeRole: "Support Lead",
    subText: "SLA 99.9% 24/7",
    deptId: 21,
    roomName: "GRAND BOARDROOM",
    deskX: 1840,
    deskY: 350,
    breakX: 540,
    breakY: 1260,
    corridorX: 1212,
    corridorY: 490,
    meetingX: 1800,
    meetingY: 240,
    hairColor: "#0369a1",
    suitColor: "#075985",
    accentColor: "#38bdf8",
  },
  {
    id: "seo-lead",
    name: "Technical SEO Manager",
    badgeRole: "SEO Lead",
    subText: "Organic Growth #1",
    deptId: 18,
    roomName: "GRAND BOARDROOM",
    deskX: 2040,
    deskY: 350,
    breakX: 600,
    breakY: 1260,
    corridorX: 1290,
    corridorY: 490,
    meetingX: 1680,
    meetingY: 240,
    hairColor: "#15803d",
    suitColor: "#166534",
    accentColor: "#22c55e",
  },
  {
    id: "dev-lead",
    name: "Alex (Tech Lead)",
    badgeRole: "Dev Lead",
    subText: "FastAPI 200 OK ✔",
    deptId: 2,
    roomName: "DEV BAY A",
    deskX: 180,
    deskY: 680,
    breakX: 120,
    breakY: 1340,
    corridorX: 1368,
    corridorY: 490,
    meetingX: 1620,
    meetingY: 300,
    hairColor: "#0284c7",
    suitColor: "#0c4a6e",
    accentColor: "#38bdf8",
  },
  {
    id: "sub-code-frontend",
    name: "Code-Frontend",
    badgeRole: "Code-Frontend",
    subText: "React 19 / TSX",
    deptId: 2,
    roomName: "DEV BAY A",
    isSubAgent: true,
    deskX: 380,
    deskY: 680,
    breakX: 180,
    breakY: 1340,
    corridorX: 1446,
    corridorY: 490,
    meetingX: 1680,
    meetingY: 300,
    hairColor: "#0369a1",
    suitColor: "#082f49",
    accentColor: "#67e8f9",
  },
  {
    id: "sub-code-mobile",
    name: "Code-Mobile",
    badgeRole: "Code-Mobile",
    subText: "Tauri / Android",
    deptId: 2,
    roomName: "DEV BAY A",
    isSubAgent: true,
    deskX: 180,
    deskY: 830,
    breakX: 240,
    breakY: 1340,
    corridorX: 1524,
    corridorY: 490,
    meetingX: 1740,
    meetingY: 300,
    hairColor: "#0e7490",
    suitColor: "#164e63",
    accentColor: "#22d3ee",
  },
  {
    id: "sub-code-backend",
    name: "Code-Backend",
    badgeRole: "Code-Backend",
    subText: "Python / AsyncIO",
    deptId: 2,
    roomName: "DEV BAY A",
    isSubAgent: true,
    deskX: 380,
    deskY: 830,
    breakX: 300,
    breakY: 1340,
    corridorX: 1602,
    corridorY: 490,
    meetingX: 1800,
    meetingY: 300,
    hairColor: "#1d4ed8",
    suitColor: "#1e3a8a",
    accentColor: "#93c5fd",
  },
  {
    id: "editor",
    name: "Vera (QA Lead)",
    badgeRole: "Editor",
    subText: "371 Checks 100% Green ✔",
    deptId: 5,
    roomName: "QA & TESTING BAY B",
    deskX: 680,
    deskY: 680,
    breakX: 360,
    breakY: 1340,
    corridorX: 1680,
    corridorY: 490,
    meetingX: 1860,
    meetingY: 300,
    hairColor: "#16a34a",
    suitColor: "#14532d",
    accentColor: "#4ade80",
  },
  {
    id: "sub-pytest-runner",
    name: "Pytest-Runner",
    badgeRole: "Pytest-Runner",
    subText: "Backend Test Suite",
    deptId: 5,
    roomName: "QA & TESTING BAY B",
    isSubAgent: true,
    deskX: 880,
    deskY: 680,
    breakX: 420,
    breakY: 1340,
    corridorX: 1758,
    corridorY: 490,
    meetingX: 1920,
    meetingY: 300,
    hairColor: "#15803d",
    suitColor: "#052e16",
    accentColor: "#86efac",
  },
  {
    id: "sub-vitest-runner",
    name: "Vitest-Runner",
    badgeRole: "Vitest-Runner",
    subText: "Frontend Test Runner",
    deptId: 5,
    roomName: "QA & TESTING BAY B",
    isSubAgent: true,
    deskX: 680,
    deskY: 830,
    breakX: 480,
    breakY: 1340,
    corridorX: 1836,
    corridorY: 490,
    meetingX: 1980,
    meetingY: 300,
    hairColor: "#ca8a04",
    suitColor: "#713f12",
    accentColor: "#fde047",
  },
  {
    id: "sub-docker-auditor",
    name: "Docker-Auditor",
    badgeRole: "Docker-Auditor",
    subText: "Container Security",
    deptId: 6,
    roomName: "QA & TESTING BAY B",
    isSubAgent: true,
    deskX: 880,
    deskY: 830,
    breakX: 540,
    breakY: 1340,
    corridorX: 1914,
    corridorY: 490,
    meetingX: 2040,
    meetingY: 300,
    hairColor: "#0284c7",
    suitColor: "#075985",
    accentColor: "#38bdf8",
  },
  {
    id: "ai-lead",
    name: "Dr. Turing (AI Lead)",
    badgeRole: "Dr. Turing",
    subText: "Cloud Gemini Live",
    deptId: 3,
    roomName: "AI RESEARCH LAB",
    deskX: 1180,
    deskY: 680,
    breakX: 600,
    breakY: 1340,
    corridorX: 1992,
    corridorY: 490,
    meetingX: 2100,
    meetingY: 180,
    hairColor: "#7c3aed",
    suitColor: "#4c1d95",
    accentColor: "#c084fc",
  },
  {
    id: "sub-rag-indexer",
    name: "RAG-Indexer",
    badgeRole: "RAG-Indexer",
    subText: "Enterprise Vector DB",
    deptId: 3,
    roomName: "AI RESEARCH LAB",
    isSubAgent: true,
    deskX: 1360,
    deskY: 680,
    breakX: 720,
    breakY: 1180,
    corridorX: 2070,
    corridorY: 490,
    meetingX: 2100,
    meetingY: 240,
    hairColor: "#6d28d9",
    suitColor: "#2e1065",
    accentColor: "#d8b4fe",
  },
  {
    id: "sub-prompt-tuner",
    name: "Prompt-Tuner",
    badgeRole: "Prompt-Tuner",
    subText: "Zero-Shot Optimizer",
    deptId: 3,
    roomName: "AI RESEARCH LAB",
    isSubAgent: true,
    deskX: 1270,
    deskY: 830,
    breakX: 780,
    breakY: 1180,
    corridorX: 2148,
    corridorY: 490,
    meetingX: 2100,
    meetingY: 300,
    hairColor: "#8b5cf6",
    suitColor: "#3b0764",
    accentColor: "#e9d5ff",
  },
  {
    id: "designer",
    name: "Elena (Design Lead)",
    badgeRole: "Designer",
    subText: "Figma Token System",
    deptId: 4,
    roomName: "CREATIVE STUDIO",
    deskX: 1630,
    deskY: 680,
    breakX: 840,
    breakY: 1180,
    corridorX: 120,
    corridorY: 990,
    meetingX: 1560,
    meetingY: 240,
    hairColor: "#ec4899",
    suitColor: "#831843",
    accentColor: "#f472b6",
  },
  {
    id: "sub-wireframe",
    name: "Wireframe-Bot",
    badgeRole: "Wireframe-Bot",
    subText: "UI Layout Architect",
    deptId: 4,
    roomName: "CREATIVE STUDIO",
    isSubAgent: true,
    deskX: 1830,
    deskY: 680,
    breakX: 900,
    breakY: 1180,
    corridorX: 198,
    corridorY: 990,
    meetingX: 1560,
    meetingY: 300,
    hairColor: "#db2777",
    suitColor: "#500724",
    accentColor: "#fbcfe8",
  },
  {
    id: "sub-palette",
    name: "Palette-Worker",
    badgeRole: "Palette-Worker",
    subText: "Accessibility Theme",
    deptId: 4,
    roomName: "CREATIVE STUDIO",
    isSubAgent: true,
    deskX: 1630,
    deskY: 830,
    breakX: 960,
    breakY: 1180,
    corridorX: 276,
    corridorY: 990,
    meetingX: 1560,
    meetingY: 360,
    hairColor: "#f43f5e",
    suitColor: "#881337",
    accentColor: "#fda4af",
  },
  {
    id: "clipper",
    name: "Jordan (Media Lead)",
    badgeRole: "Clipper",
    subText: "Sent to Designer ✔",
    deptId: 20,
    roomName: "CREATIVE STUDIO",
    deskX: 1830,
    deskY: 830,
    breakX: 1020,
    breakY: 1180,
    corridorX: 354,
    corridorY: 990,
    meetingX: 1620,
    meetingY: 360,
    hairColor: "#ea580c",
    suitColor: "#7c2d12",
    accentColor: "#fb923c",
  },
  {
    id: "content-lead",
    name: "Maya (Content Lead)",
    badgeRole: "Content Strategist",
    subText: "Viral Hook Engine",
    deptId: 19,
    roomName: "CONTENT & EDITORIAL",
    deskX: 2090,
    deskY: 680,
    breakX: 720,
    breakY: 1260,
    corridorX: 432,
    corridorY: 990,
    meetingX: 1680,
    meetingY: 360,
    hairColor: "#d97706",
    suitColor: "#78350f",
    accentColor: "#fcd34d",
  },
  {
    id: "sub-ghostwriter",
    name: "Ghostwriter-1",
    badgeRole: "Ghostwriter-1",
    subText: "Executive Blog / PR",
    deptId: 19,
    roomName: "CONTENT & EDITORIAL",
    isSubAgent: true,
    deskX: 2240,
    deskY: 680,
    breakX: 780,
    breakY: 1260,
    corridorX: 510,
    corridorY: 990,
    meetingX: 1740,
    meetingY: 360,
    hairColor: "#b45309",
    suitColor: "#451a03",
    accentColor: "#fde68a",
  },
  {
    id: "sub-audio-dubber",
    name: "Audio-Dubber",
    badgeRole: "Audio-Dubber",
    subText: "VoiceStudio Audio",
    deptId: 20,
    roomName: "CONTENT & EDITORIAL",
    isSubAgent: true,
    deskX: 2090,
    deskY: 830,
    breakX: 840,
    breakY: 1260,
    corridorX: 588,
    corridorY: 990,
    meetingX: 1800,
    meetingY: 360,
    hairColor: "#c2410c",
    suitColor: "#7c2d12",
    accentColor: "#fdba74",
  },
  {
    id: "sub-asset-renderer",
    name: "Asset-Renderer",
    badgeRole: "Asset-Renderer",
    subText: "4K Asset Pipeline",
    deptId: 20,
    roomName: "CONTENT & EDITORIAL",
    isSubAgent: true,
    deskX: 2240,
    deskY: 830,
    breakX: 900,
    breakY: 1260,
    corridorX: 666,
    corridorY: 990,
    meetingX: 1860,
    meetingY: 360,
    hairColor: "#e11d48",
    suitColor: "#4c0519",
    accentColor: "#f43f5e",
  },
  {
    id: "scout",
    name: "Hunter (Market Lead)",
    badgeRole: "Scout",
    subText: "Sent to Clipper ✔",
    deptId: 13,
    roomName: "COMMAND CENTER - 1",
    deskX: 1260,
    deskY: 1180,
    breakX: 960,
    breakY: 1260,
    corridorX: 744,
    corridorY: 990,
    meetingX: 1920,
    meetingY: 360,
    hairColor: "#0284c7",
    suitColor: "#0369a1",
    accentColor: "#38bdf8",
  },
  {
    id: "sub-bid-scanner",
    name: "Bid-Scanner",
    badgeRole: "Bid-Scanner",
    subText: "Upwork Live Radar",
    deptId: 13,
    roomName: "COMMAND CENTER - 1",
    isSubAgent: true,
    deskX: 1440,
    deskY: 1180,
    breakX: 1020,
    breakY: 1260,
    corridorX: 822,
    corridorY: 990,
    meetingX: 1980,
    meetingY: 360,
    hairColor: "#0369a1",
    suitColor: "#0c4a6e",
    accentColor: "#7dd3fc",
  },
  {
    id: "sub-dossier-matcher",
    name: "Dossier-Matcher",
    badgeRole: "Dossier-Matcher",
    subText: "Owner Skills Match",
    deptId: 13,
    roomName: "COMMAND CENTER - 1",
    isSubAgent: true,
    deskX: 1260,
    deskY: 1340,
    breakX: 720,
    breakY: 1340,
    corridorX: 900,
    corridorY: 990,
    meetingX: 2040,
    meetingY: 360,
    hairColor: "#0ea5e9",
    suitColor: "#075985",
    accentColor: "#bae6fd",
  },
  {
    id: "analyst",
    name: "Tara (Lead Gen Lead)",
    badgeRole: "Analyst",
    subText: "High-Value B2B Verified ✔",
    deptId: 14,
    roomName: "COMMAND CENTER - 1",
    deskX: 1440,
    deskY: 1340,
    breakX: 780,
    breakY: 1340,
    corridorX: 978,
    corridorY: 990,
    meetingX: 2100,
    meetingY: 360,
    hairColor: "#10b981",
    suitColor: "#065f46",
    accentColor: "#34d399",
  },
  {
    id: "sub-lead-scraper",
    name: "Lead-Scraper",
    badgeRole: "Lead-Scraper",
    subText: "Apollo / Crunchbase",
    deptId: 14,
    roomName: "COMMAND CENTER - 1",
    isSubAgent: true,
    deskX: 1350,
    deskY: 1390,
    breakX: 840,
    breakY: 1340,
    corridorX: 1056,
    corridorY: 990,
    meetingX: 2160,
    meetingY: 180,
    hairColor: "#059669",
    suitColor: "#064e3b",
    accentColor: "#6ee7b7",
  },
  {
    id: "publisher",
    name: "Zack (Deal Closer)",
    badgeRole: "Publisher",
    subText: "Contract Closed ✔",
    deptId: 12,
    roomName: "SALES & PERFORMANCE",
    deskX: 1720,
    deskY: 1180,
    breakX: 900,
    breakY: 1340,
    corridorX: 1134,
    corridorY: 990,
    meetingX: 2160,
    meetingY: 240,
    hairColor: "#e11d48",
    suitColor: "#4c0519",
    accentColor: "#fb7185",
  },
  {
    id: "marketing-lead",
    name: "Digital Marketing Lead",
    badgeRole: "Marketing Lead",
    subText: "Omnichannel Funnel",
    deptId: 16,
    roomName: "SALES & PERFORMANCE",
    deskX: 1860,
    deskY: 1180,
    breakX: 960,
    breakY: 1340,
    corridorX: 1212,
    corridorY: 990,
    meetingX: 2160,
    meetingY: 300,
    hairColor: "#d97706",
    suitColor: "#78350f",
    accentColor: "#fbbf24",
  },
  {
    id: "media-buyer-rex",
    name: "Rex (Ads Media Buyer)",
    badgeRole: "Rex (Media Buyer)",
    subText: "ROAS 4.8x Active",
    deptId: 17,
    roomName: "SALES & PERFORMANCE",
    deskX: 1720,
    deskY: 1340,
    breakX: 1020,
    breakY: 1340,
    corridorX: 1290,
    corridorY: 990,
    meetingX: 2160,
    meetingY: 360,
    hairColor: "#b45309",
    suitColor: "#451a03",
    accentColor: "#f59e0b",
  },
  {
    id: "sub-ad-creative",
    name: "Ad-Creative-1",
    badgeRole: "Ad-Creative-1",
    subText: "High-CTR Ad Copy",
    deptId: 17,
    roomName: "SALES & PERFORMANCE",
    isSubAgent: true,
    deskX: 1860,
    deskY: 1340,
    breakX: 120,
    breakY: 1400,
    corridorX: 1368,
    corridorY: 990,
    meetingX: 2220,
    meetingY: 180,
    hairColor: "#92400e",
    suitColor: "#291e0a",
    accentColor: "#fde68a",
  },
  {
    id: "gatekeeper",
    name: "Sterling (CFO Gatekeeper)",
    badgeRole: "Gatekeeper",
    subText: "Zero-Trust Active 🔒",
    deptId: 24,
    roomName: "ZERO-TRUST VAULT & NOC",
    deskX: 2090,
    deskY: 1160,
    breakX: 180,
    breakY: 1400,
    corridorX: 1446,
    corridorY: 990,
    meetingX: 2220,
    meetingY: 240,
    hairColor: "#059669",
    suitColor: "#064e3b",
    accentColor: "#34d399",
  },
  {
    id: "sub-invoice-drafter",
    name: "Invoice-Drafter",
    badgeRole: "Invoice-Drafter",
    subText: "Auto-Stripe Sync",
    deptId: 24,
    roomName: "ZERO-TRUST VAULT & NOC",
    isSubAgent: true,
    deskX: 2250,
    deskY: 1160,
    breakX: 240,
    breakY: 1400,
    corridorX: 1524,
    corridorY: 990,
    meetingX: 2220,
    meetingY: 300,
    hairColor: "#10b981",
    suitColor: "#022c22",
    accentColor: "#6ee7b7",
  },
  {
    id: "ciso-lead",
    name: "CISO Security Officer",
    badgeRole: "CISO Security",
    subText: "SOC2 / Port Harden",
    deptId: 9,
    roomName: "ZERO-TRUST VAULT & NOC",
    deskX: 2090,
    deskY: 1260,
    breakX: 300,
    breakY: 1400,
    corridorX: 1602,
    corridorY: 990,
    meetingX: 2220,
    meetingY: 360,
    hairColor: "#dc2626",
    suitColor: "#450a0a",
    accentColor: "#f87171",
  },
  {
    id: "sub-vault-guard",
    name: "Vault-Guard",
    badgeRole: "Vault-Guard",
    subText: "Zero Key Leakage",
    deptId: 9,
    roomName: "ZERO-TRUST VAULT & NOC",
    isSubAgent: true,
    deskX: 2250,
    deskY: 1260,
    breakX: 360,
    breakY: 1400,
    corridorX: 1680,
    corridorY: 990,
    meetingX: 2280,
    meetingY: 180,
    hairColor: "#b91c1c",
    suitColor: "#2b0707",
    accentColor: "#fca5a5",
  },
  {
    id: "sub-origin-guard",
    name: "Origin-Guard",
    badgeRole: "Origin-Guard",
    subText: "Owner Verification",
    deptId: 9,
    roomName: "ZERO-TRUST VAULT & NOC",
    isSubAgent: true,
    deskX: 2050,
    deskY: 1340,
    breakX: 420,
    breakY: 1400,
    corridorX: 1758,
    corridorY: 990,
    meetingX: 2280,
    meetingY: 240,
    hairColor: "#991b1b",
    suitColor: "#1c0404",
    accentColor: "#fecaca",
  },
  {
    id: "devops-lead",
    name: "Kube (DevOps Lead)",
    badgeRole: "DevOps SRE",
    subText: "Kubernetes Cluster",
    deptId: 6,
    roomName: "ZERO-TRUST VAULT & NOC",
    deskX: 2150,
    deskY: 1340,
    breakX: 480,
    breakY: 1400,
    corridorX: 1836,
    corridorY: 990,
    meetingX: 2280,
    meetingY: 300,
    hairColor: "#0284c7",
    suitColor: "#0c4a6e",
    accentColor: "#38bdf8",
  },
  {
    id: "sysadmin-lead",
    name: "IT Systems Admin",
    badgeRole: "SysAdmin",
    subText: "Windows Server NOC",
    deptId: 7,
    roomName: "ZERO-TRUST VAULT & NOC",
    deskX: 2070,
    deskY: 1410,
    breakX: 600,
    breakY: 1400,
    corridorX: 1914,
    corridorY: 990,
    meetingX: 1500,
    meetingY: 180,
    hairColor: "#475569",
    suitColor: "#1e293b",
    accentColor: "#94a3b8",
  },
  {
    id: "sub-hw-monitor",
    name: "HW-Monitor",
    badgeRole: "HW-Monitor",
    subText: "CPU < 2% Green",
    deptId: 7,
    roomName: "ZERO-TRUST VAULT & NOC",
    isSubAgent: true,
    deskX: 2150,
    deskY: 1410,
    breakX: 720,
    breakY: 1400,
    corridorX: 1992,
    corridorY: 990,
    meetingX: 1500,
    meetingY: 240,
    hairColor: "#334155",
    suitColor: "#0f172a",
    accentColor: "#cbd5e1",
  },
  {
    id: "hosting-lead",
    name: "Hosting Operations Lead",
    badgeRole: "Hosting Lead",
    subText: "Edge CDN 99.99%",
    deptId: 8,
    roomName: "ZERO-TRUST VAULT & NOC",
    deskX: 2230,
    deskY: 1410,
    breakX: 780,
    breakY: 1400,
    corridorX: 2070,
    corridorY: 990,
    meetingX: 1500,
    meetingY: 300,
    hairColor: "#0d9488",
    suitColor: "#134e4a",
    accentColor: "#2dd4bf",
  },
  {
    id: "sub-ssl-certbot",
    name: "SSL-CertBot",
    badgeRole: "SSL-CertBot",
    subText: "TLS 1.3 Strict",
    deptId: 8,
    roomName: "ZERO-TRUST VAULT & NOC",
    isSubAgent: true,
    deskX: 2300,
    deskY: 1370,
    breakX: 840,
    breakY: 1400,
    corridorX: 2148,
    corridorY: 990,
    meetingX: 1500,
    meetingY: 360,
    hairColor: "#0f766e",
    suitColor: "#042f2e",
    accentColor: "#5eead4",
  },
];


export function VirtualOffice({ state, navigate }: { state: AdixState; navigate: (view: View) => void }) {
  const [selectedDept, setSelectedDept] = useState<DepartmentInfo | null>(null);
  const [activeCategory, setActiveCategory] = useState<string>("All");
  const [searchQuery, setSearchQuery] = useState("");
  const [viewMode, setViewMode] = useState<"office3d" | "matrix">("office3d");
  const [officeMode, setOfficeMode] = useState<"auto" | "work" | "break" | "corridor" | "meeting">("auto");
  const [badgeMode, setBadgeMode] = useState<"full" | "compact" | "immersive">("full");
  const [swarmFilter, setSwarmFilter] = useState<"all" | "leads" | "subs">("all");
  const [hoveredAgentId, setHoveredAgentId] = useState<string | null>(null);
  const [focusedAgentId, setFocusedAgentId] = useState<string | null>(null);
  const [departmentWorkers, setDepartmentWorkers] = useState<DepartmentWorkerStatus[]>([]);
  const [enterpriseWork, setEnterpriseWork] = useState<DepartmentWorkerWork[]>([]);
  const [cycleStarting, setCycleStarting] = useState(false);
  const [cycleMessage, setCycleMessage] = useState<string | null>(null);

  // Smooth Zoom & Pan State
  const [zoomFactor, setZoomFactor] = useState<number>(1.0); // 1.0 = Overview (fit all on screen)
  const [panCenter, setPanCenter] = useState<{ x: number; y: number }>({ x: 1200, y: 750 });
  const [isDragging, setIsDragging] = useState<boolean>(false);
  const [dragStart, setDragStart] = useState<{ x: number; y: number }>({ x: 0, y: 0 });

  // Real-Time Backend Tasks for Swarm Telemetry
  const [tasks, setTasks] = useState<Task[]>(() => state?.snapshot?.tasks || []);

  useEffect(() => {
    let mounted = true;
    const loadTasks = async () => {
      try {
        const liveTasks = await api.getTasks();
        if (mounted && Array.isArray(liveTasks)) {
          setTasks(liveTasks);
        }
      } catch {
        if (mounted && state?.snapshot?.tasks) {
          setTasks(state.snapshot.tasks);
        }
      }
    };
    void loadTasks();
    const timer = setInterval(loadTasks, 4000);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, [state?.snapshot?.tasks]);

  useEffect(() => {
    let mounted = true;
    const loadEnterpriseWorkers = async () => {
      try {
        const [workerResponse, workResponse] = await Promise.all([
          api.getEnterpriseWorkers(),
          api.getEnterpriseWork(100),
        ]);
        if (mounted) {
          setDepartmentWorkers(workerResponse.workers || []);
          setEnterpriseWork(workResponse.work || []);
        }
      } catch {
        // Keep the last known worker telemetry while the local API recovers.
      }
    };
    void loadEnterpriseWorkers();
    const timer = setInterval(loadEnterpriseWorkers, 2500);
    return () => {
      mounted = false;
      clearInterval(timer);
    };
  }, []);

  // Real-Time B2B Active Lead from Career Studio & Backend Store
  const [activeB2BLead, setActiveB2BLead] = useState<{
    job_title: string;
    company_name: string;
    quote: string;
    timeline: string;
    status: string;
    proposal_markdown?: string;
    task_id?: string;
    proposal?: any;
  } | null>(() => {
    try {
      const saved = localStorage.getItem("adex_active_b2b_lead");
      return saved ? JSON.parse(saved) : null;
    } catch {
      return null;
    }
  });

  useEffect(() => {
    let mounted = true;
    const loadBackendLead = async () => {
      try {
        const res = await api.getActiveCareerLead();
        if (mounted && res?.lead) {
          const lead = res.lead;
          setActiveB2BLead({
            job_title: lead.job_title,
            company_name: lead.company_name,
            quote: lead.quote,
            timeline: lead.timeline,
            status: lead.status,
            task_id: lead.task_id,
            proposal_markdown: lead.proposal?.proposal_markdown,
            proposal: lead.proposal,
          });
        }
      } catch {
        // preserve local state
      }
    };
    void loadBackendLead();

    const syncLead = () => {
      try {
        const saved = localStorage.getItem("adex_active_b2b_lead");
        setActiveB2BLead(saved ? JSON.parse(saved) : null);
      } catch {
        setActiveB2BLead(null);
      }
    };
    window.addEventListener("storage", syncLead);
    return () => {
      mounted = false;
      window.removeEventListener("storage", syncLead);
    };
  }, []);

  // Map active tasks to respective department and agent telemetry
  const activeDevTask = useMemo(() => {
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
      const worker = departmentWorkers.find((candidate) => candidate.department_id === dept.id);
      const currentWork = worker?.current_work_id
        ? enterpriseWork.find((item) => item.work_id === worker.current_work_id)
        : null;
      const workerStatus =
        worker?.status === "working"
          ? "active"
          : worker?.status === "blocked"
            ? "awaiting_approval"
            : worker?.status === "failed"
              ? "thinking"
              : undefined;
      const liveDepartment = worker
        ? {
            ...dept,
            status: workerStatus || dept.status,
            currentTask: currentWork?.title || worker.last_event || dept.currentTask,
          }
        : dept;
      if (dept.id === 2 && activeDevTask) {
        return {
          ...liveDepartment,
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
          ...liveDepartment,
          status: "active" as const,
          currentTask: `Executing Tests: ${activeQATask.title}`,
          subAgents: dept.subAgents.map((sa) => ({ ...sa, status: "working" as const })),
        };
      }
      if (dept.id === 13 && activeB2BLead) {
        return {
          ...liveDepartment,
          status: "active" as const,
          currentTask: `Engaging: ${activeB2BLead.company_name} — ${activeB2BLead.job_title} (${activeB2BLead.quote})`,
        };
      }
      return liveDepartment;
    });
  }, [activeDevTask, activeQATask, activeB2BLead, departmentWorkers, enterpriseWork]);

  const workingWorkerCount = departmentWorkers.filter((worker) => worker.status === "working").length;
  const currentBlockedWorkerCount = departmentWorkers.filter((worker) => worker.status === "blocked").length;
  const approvalGatedWorkCount = departmentWorkers.reduce((sum, worker) => sum + worker.blocked_count, 0);
  const completedWorkerCount = departmentWorkers.reduce((sum, worker) => sum + worker.completed_count, 0);

  const startEnterpriseCycle = useCallback(async () => {
    setCycleStarting(true);
    setCycleMessage(null);
    try {
      const response = await api.startEnterpriseCycle(
        "Review current enterprise priorities and prepare the next safe, evidence-backed actions.",
      );
      setCycleMessage(`Cycle ${response.cycle.cycle_id.slice(0, 8)} started for all ${response.cycle.department_count} departments.`);
    } catch (error) {
      setCycleMessage(error instanceof Error ? error.message : "The enterprise cycle could not be started.");
    } finally {
      setCycleStarting(false);
    }
  }, []);

  // Filter and dynamically sync visual agents with live B2B leads and backend tasks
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
        const lastStep = activeDevTask.steps && activeDevTask.steps.length > 0 ? activeDevTask.steps[activeDevTask.steps.length - 1] : null;
        const stepLabel = lastStep?.tool_call?.tool_name
          ? `Step ${activeDevTask.steps?.length}: ${lastStep.tool_call.tool_name}`
          : `Stage: ${activeDevTask.stage}`;
        return {
          ...agent,
          subText: stepLabel.slice(0, 22),
        };
      }
      if (agent.id === "editor" && activeQATask) {
        return {
          ...agent,
          subText: `Verifying: ${activeQATask.title.slice(0, 18)}`,
        };
      }
      if (agent.id === "sub-origin-guard" && state?.snapshot?.owner_identity) {
        return {
          ...agent,
          subText: `Identity: ${state.snapshot.owner_identity.state || "Ready"}`,
        };
      }
      return agent;
    }).filter((agent) => {
      if (swarmFilter === "leads") return !agent.isSubAgent;
      if (swarmFilter === "subs") return agent.isSubAgent;
      return true;
    });
  }, [swarmFilter, activeB2BLead, activeDevTask, activeQATask, state?.snapshot?.owner_identity]);

  const filteredDepts = useMemo(() => {
    return dynamicDepartments.filter((dept) => {
      const matchesCat = activeCategory === "All" || dept.category === activeCategory;
      const matchesSearch =
        dept.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
        dept.leadTitle.toLowerCase().includes(searchQuery.toLowerCase()) ||
        dept.positions.some((p) => p.toLowerCase().includes(searchQuery.toLowerCase()));
      return matchesCat && matchesSearch;
    });
  }, [dynamicDepartments, activeCategory, searchQuery]);

  // Compute live agent coordinates according to current office mode
  const getAgentPos = useCallback(
    (agent: OfficeAgent) => {
      if (officeMode === "work") {
        return { x: agent.deskX, y: agent.deskY, state: "working" };
      } else if (officeMode === "break") {
        return { x: agent.breakX, y: agent.breakY, state: "break" };
      } else if (officeMode === "corridor") {
        return { x: agent.corridorX, y: agent.corridorY, state: "walking" };
      } else if (officeMode === "meeting") {
        return { x: agent.meetingX, y: agent.meetingY, state: "meeting" };
      } else {
        // Auto (Autonomous Roaming):
        // Active/working departments stay at desks; idle/standby departments head to the Cafeteria & Lounge for coffee or stroll in the corridor
        const dept = dynamicDepartments.find((d) => d.id === agent.deptId);
        const isBusy =
          dept?.status === "active" ||
          dept?.status === "thinking" ||
          agent.isCEO ||
          agent.id === "adex-coo" ||
          agent.id === "dev-lead" ||
          agent.id === "editor" ||
          agent.id === "ai-lead" ||
          agent.id === "scout" ||
          agent.id === "gatekeeper";

        if (isBusy) {
          return { x: agent.deskX, y: agent.deskY, state: "working" };
        } else {
          // Idle agents enjoy coffee in Grand Cafeteria & Zen Lounge
          return { x: agent.breakX, y: agent.breakY, state: "break" };
        }
      }
    },
    [officeMode]
  );

  // Compute dynamic viewBox for smooth zoom & pan
  const svgViewBox = useMemo(() => {
    const w = 2400 / zoomFactor;
    const h = 1500 / zoomFactor;
    const x = Math.max(0, Math.min(2400 - w, panCenter.x - w / 2));
    const y = Math.max(0, Math.min(1500 - h, panCenter.y - h / 2));
    return `${Math.round(x)} ${Math.round(y)} ${Math.round(w)} ${Math.round(h)}`;
  }, [zoomFactor, panCenter]);

  // Zoom to a specific room or coordinate
  const zoomToRoom = useCallback((x: number, y: number, zoom = 2.4) => {
    setPanCenter({ x, y });
    setZoomFactor(zoom);
  }, []);

  // Reset to full 100% overview
  const resetOverview = useCallback(() => {
    setPanCenter({ x: 1200, y: 750 });
    setZoomFactor(1.0);
  }, []);

  // Open drawer and smoothly zoom camera right onto that agent's desk/room
  const openDepartmentDrawer = useCallback(
    (deptId: number, agentId?: string) => {
      if (agentId) {
        setFocusedAgentId(agentId);
        const agent = VISUAL_AGENTS.find((a) => a.id === agentId);
        if (agent) {
          const pos = getAgentPos(agent);
          setPanCenter({ x: pos.x, y: pos.y });
          setZoomFactor(2.5);
        }
      }
      const dept = dynamicDepartments.find((d) => d.id === deptId);
      if (dept) setSelectedDept(dept);
    },
    [getAgentPos]
  );

  // Drag to pan when zoomed in
  const handleMouseDown = (e: React.MouseEvent) => {
    if (zoomFactor > 1.0) {
      setIsDragging(true);
      setDragStart({ x: e.clientX, y: e.clientY });
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging || zoomFactor <= 1.0) return;
    const dx = (e.clientX - dragStart.x) * (2400 / (zoomFactor * 1100));
    const dy = (e.clientY - dragStart.y) * (1500 / (zoomFactor * 700));
    setPanCenter((prev) => ({
      x: Math.max(0, Math.min(2400, prev.x - dx)),
      y: Math.max(0, Math.min(1500, prev.y - dy)),
    }));
    setDragStart({ x: e.clientX, y: e.clientY });
  };

  const handleMouseUp = () => {
    setIsDragging(false);
  };

  // Mouse wheel zoom
  const handleWheel = (e: React.WheelEvent) => {
    // Smooth zoom with wheel
    const delta = e.deltaY < 0 ? 0.25 : -0.25;
    setZoomFactor((prev) => {
      const next = Math.round((prev + delta) * 100) / 100;
      return Math.max(1.0, Math.min(3.5, next));
    });
  };

  return (
    <div
      className="virtual-office-view"
      style={{
        padding: "16px 22px",
        maxWidth: "1800px",
        margin: "0 auto",
        color: "#e9f5fa",
        fontFamily: "system-ui, -apple-system, sans-serif",
      }}
    >
      {/* ENTERPRISE WAR ROOM HEADER */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: "14px",
          marginBottom: "16px",
          paddingBottom: "14px",
          borderBottom: "1px solid rgba(111, 231, 210, 0.2)",
        }}
      >
        <div>
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <Building2 size={24} color="#6fe7d2" />
            <h1
              style={{
                fontSize: "20px",
                fontWeight: 800,
                color: "#f8fafc",
                letterSpacing: "0.5px",
                margin: 0,
              }}
            >
              ADEX Autonomous Enterprise War Room
            </h1>
            <span
              style={{
                fontSize: "11px",
                padding: "2px 8px",
                borderRadius: "10px",
                background: "rgba(111, 231, 210, 0.15)",
                color: "#6fe7d2",
                border: "1px solid rgba(111, 231, 210, 0.4)",
                fontWeight: 600,
              }}
            >
              25 AI Departments · 14-Room Campus
            </span>
            <span
              style={{
                fontSize: "11px",
                padding: "2px 8px",
                borderRadius: "10px",
                background: "rgba(239, 68, 68, 0.15)",
                color: "#fca5a5",
                border: "1px solid rgba(239, 68, 68, 0.35)",
                fontWeight: 700,
                letterSpacing: "0.5px",
              }}
            >
              100% Zero-Trust Active
            </span>
            <span
              style={{
                fontSize: "11px",
                padding: "2px 8px",
                borderRadius: "10px",
                background: "rgba(34, 197, 94, 0.12)",
                color: "#86efac",
                border: "1px solid rgba(34, 197, 94, 0.35)",
                fontWeight: 700,
              }}
            >
              {departmentWorkers.length === 25 ? "25/25 WORKERS ONLINE" : "WORKER REGISTRY STARTING"}
            </span>
          </div>
          <p style={{ margin: "4px 0 0 0", fontSize: "12px", color: "#94a3b8" }}>
            Real-Life Autonomous Corporate Headquarters · <strong>{departmentWorkers.length || 0}/25 bounded workers</strong> ({workingWorkerCount} working · {currentBlockedWorkerCount} currently blocked · {approvalGatedWorkCount} approval-gated total · {completedWorkerCount} completed) · Sole CEO{" "}
            <strong>Adib Ahasan Chowdhury</strong>
          </p>
        </div>

        {/* VIEW TOGGLES */}
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <button
            type="button"
            onClick={() => void startEnterpriseCycle()}
            disabled={cycleStarting}
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              padding: "7px 12px",
              borderRadius: "6px",
              border: "1px solid rgba(111, 231, 210, 0.6)",
              background: cycleStarting ? "rgba(111, 231, 210, 0.12)" : "rgba(111, 231, 210, 0.2)",
              color: "#b8fff0",
              fontWeight: 700,
              fontSize: "12px",
              cursor: cycleStarting ? "wait" : "pointer",
            }}
          >
            <Bot size={14} />
            <span>{cycleStarting ? "Starting cycle..." : "Run bounded enterprise cycle"}</span>
          </button>
          <button
            type="button"
            onClick={() => setViewMode("office3d")}
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              padding: "7px 14px",
              borderRadius: "6px",
              border: viewMode === "office3d" ? "1px solid #6fe7d2" : "1px solid rgba(255,255,255,0.1)",
              background: viewMode === "office3d" ? "#6fe7d2" : "rgba(255,255,255,0.05)",
              color: viewMode === "office3d" ? "#04101b" : "#94a3b8",
              fontWeight: 700,
              fontSize: "12px",
              cursor: "pointer",
            }}
          >
            <Sparkles size={14} />
            <span>3D Campus Studio</span>
          </button>
          <button
            type="button"
            onClick={() => setViewMode("matrix")}
            style={{
              display: "flex",
              alignItems: "center",
              gap: "6px",
              padding: "7px 14px",
              borderRadius: "6px",
              border: viewMode === "matrix" ? "1px solid #6fe7d2" : "1px solid rgba(255,255,255,0.1)",
              background: viewMode === "matrix" ? "#6fe7d2" : "rgba(255,255,255,0.05)",
              color: viewMode === "matrix" ? "#04101b" : "#94a3b8",
              fontWeight: 700,
              fontSize: "12px",
              cursor: "pointer",
            }}
          >
            <Layers size={14} />
            <span>25-Dept Matrix</span>
          </button>
        </div>
      </div>
      {cycleMessage && (
        <div
          role="status"
          style={{
            marginBottom: "12px",
            padding: "9px 12px",
            borderRadius: "8px",
            color: "#cbd5e1",
            background: "rgba(15, 23, 42, 0.75)",
            border: "1px solid rgba(111, 231, 210, 0.25)",
            fontSize: "12px",
          }}
        >
          {cycleMessage}
        </div>
      )}

      {/* VIEW 1: 3D MULTI-ROOM CAMPUS STUDIO */}
      {viewMode === "office3d" && (
        <div
          style={{
            background: "#030712",
            borderRadius: "12px",
            border: "1px solid rgba(33, 67, 82, 0.7)",
            overflow: "hidden",
            boxShadow: "0 18px 45px rgba(0,0,0,0.75)",
          }}
        >
          {/* TOP CONTROLS BAR: INTERACTIVE ZOOM CONTROLS, ROOM SHORTCUTS & BEHAVIOR */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              flexWrap: "wrap",
              gap: "10px",
              padding: "10px 16px",
              background: "rgba(5, 12, 22, 0.98)",
              borderBottom: "1px solid rgba(33, 67, 82, 0.5)",
            }}
          >
            {/* INTERACTIVE ZOOM & INSPECT CONTROLS */}
            <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
              <span style={{ fontSize: "11px", color: "#38bdf8", fontWeight: 700, marginRight: "2px" }}>
                🔍 ZOOM & INSPECT:
              </span>
              <button
                type="button"
                onClick={() => setZoomFactor((z) => Math.max(1.0, Math.round((z - 0.3) * 10) / 10))}
                title="Zoom Out"
                style={{
                  background: "rgba(255,255,255,0.08)",
                  color: "#f8fafc",
                  border: "1px solid rgba(255,255,255,0.15)",
                  padding: "4px 9px",
                  borderRadius: "5px",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                ➖ Zoom Out
              </button>
              <button
                type="button"
                onClick={resetOverview}
                title="Reset to Full Overview"
                style={{
                  background: zoomFactor === 1.0 ? "rgba(111,231,210,0.2)" : "rgba(255,255,255,0.05)",
                  color: zoomFactor === 1.0 ? "#6fe7d2" : "#94a3b8",
                  border: zoomFactor === 1.0 ? "1px solid #6fe7d2" : "1px solid rgba(255,255,255,0.1)",
                  padding: "4px 10px",
                  borderRadius: "5px",
                  fontSize: "11px",
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                100% Overview
              </button>
              <button
                type="button"
                onClick={() => setZoomFactor((z) => Math.min(3.5, Math.round((z + 0.3) * 10) / 10))}
                title="Zoom In"
                style={{
                  background: "rgba(255,255,255,0.08)",
                  color: "#f8fafc",
                  border: "1px solid rgba(255,255,255,0.15)",
                  padding: "4px 9px",
                  borderRadius: "5px",
                  fontSize: "12px",
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                ➕ Zoom In
              </button>
              <span
                style={{
                  fontSize: "11px",
                  fontWeight: 700,
                  color: zoomFactor > 1 ? "#38bdf8" : "#64748b",
                  background: "rgba(0,0,0,0.4)",
                  padding: "3px 8px",
                  borderRadius: "4px",
                  border: "1px solid rgba(255,255,255,0.06)",
                }}
              >
                {Math.round(zoomFactor * 100)}%
              </span>
            </div>

            {/* ROOM CLOSE-UP FOCUS SHORTCUTS */}
            <div style={{ display: "flex", alignItems: "center", gap: "5px", flexWrap: "wrap" }}>
              <span style={{ fontSize: "10px", color: "#64748b", fontWeight: 700 }}>ZOOM TO:</span>
              {[
                { label: "👑 CEO Suite", x: 300, y: 240 },
                { label: "📢 Briefing", x: 810, y: 240 },
                { label: "🤝 Boardroom", x: 1940, y: 240 },
                { label: "💻 Dev Bay", x: 260, y: 740 },
                { label: "🧪 QA Bay", x: 760, y: 740 },
                { label: "🧠 AI Lab", x: 1260, y: 740 },
                { label: "🎨 Creative", x: 1730, y: 740 },
                { label: "☕ Cafeteria", x: 350, y: 1240 },
                { label: "🛋️ Zen Lounge", x: 890, y: 1240 },
                { label: "📡 Command", x: 1360, y: 1240 },
                { label: "🔒 Vault & NOC", x: 2170, y: 1240 },
              ].map((r) => (
                <button
                  key={r.label}
                  type="button"
                  onClick={() => zoomToRoom(r.x, r.y)}
                  style={{
                    background: "rgba(255,255,255,0.04)",
                    color: "#cbd5e1",
                    border: "1px solid rgba(255,255,255,0.07)",
                    padding: "3px 7px",
                    borderRadius: "4px",
                    fontSize: "10.5px",
                    fontWeight: 600,
                    cursor: "pointer",
                    transition: "all 0.15s ease",
                  }}
                >
                  {r.label}
                </button>
              ))}
            </div>

            {/* REAL-LIFE AUTONOMOUS BEHAVIOR MODES */}
            <div style={{ display: "flex", alignItems: "center", gap: "6px", flexWrap: "wrap" }}>
              <span style={{ fontSize: "11px", color: "#38bdf8", fontWeight: 700, marginRight: "2px" }}>
                BEHAVIOR:
              </span>
              <button
                type="button"
                onClick={() => setOfficeMode("auto")}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "4px",
                  background: officeMode === "auto" ? "#6fe7d2" : "rgba(255,255,255,0.05)",
                  color: officeMode === "auto" ? "#04101b" : "#f8fafc",
                  border: officeMode === "auto" ? "1px solid #6fe7d2" : "1px solid rgba(255,255,255,0.08)",
                  padding: "4px 10px",
                  borderRadius: "5px",
                  fontSize: "11px",
                  fontWeight: 700,
                  cursor: "pointer",
                }}
              >
                <Sparkles size={12} />
                <span>Live Autonomous Office</span>
              </button>
              <button
                type="button"
                onClick={() => setOfficeMode("work")}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "4px",
                  background: officeMode === "work" ? "#38bdf8" : "rgba(255,255,255,0.05)",
                  color: officeMode === "work" ? "#04101b" : "#94a3b8",
                  border: officeMode === "work" ? "1px solid #38bdf8" : "1px solid rgba(255,255,255,0.08)",
                  padding: "4px 9px",
                  borderRadius: "5px",
                  fontSize: "11px",
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                <Briefcase size={12} />
                <span>All-Hands Work</span>
              </button>
              <button
                type="button"
                onClick={() => setOfficeMode("break")}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "4px",
                  background: officeMode === "break" ? "#f59e0b" : "rgba(255,255,255,0.05)",
                  color: officeMode === "break" ? "#04101b" : "#94a3b8",
                  border: officeMode === "break" ? "1px solid #f59e0b" : "1px solid rgba(255,255,255,0.08)",
                  padding: "4px 9px",
                  borderRadius: "5px",
                  fontSize: "11px",
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                <Coffee size={12} />
                <span>Coffee Break</span>
              </button>
              <button
                type="button"
                onClick={() => setOfficeMode("meeting")}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: "4px",
                  background: officeMode === "meeting" ? "#c084fc" : "rgba(255,255,255,0.05)",
                  color: officeMode === "meeting" ? "#04101b" : "#94a3b8",
                  border: officeMode === "meeting" ? "1px solid #c084fc" : "1px solid rgba(255,255,255,0.08)",
                  padding: "4px 9px",
                  borderRadius: "5px",
                  fontSize: "11px",
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                <Users size={12} />
                <span>Townhall</span>
              </button>
            </div>

            {/* BADGE CLUTTER ELIMINATOR & SWARM FILTERS */}
            <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
              <div style={{ display: "flex", alignItems: "center", gap: "4px", background: "rgba(0,0,0,0.3)", padding: "2px 4px", borderRadius: "5px" }}>
                <span style={{ fontSize: "10px", color: "#64748b", fontWeight: 700 }}>TAGS:</span>
                {(["full", "compact", "immersive"] as const).map((mode) => (
                  <button
                    key={mode}
                    type="button"
                    onClick={() => setBadgeMode(mode)}
                    style={{
                      background: badgeMode === mode ? "rgba(56,189,248,0.25)" : "transparent",
                      color: badgeMode === mode ? "#38bdf8" : "#94a3b8",
                      border: "none",
                      padding: "2px 6px",
                      borderRadius: "3px",
                      fontSize: "10px",
                      fontWeight: 600,
                      cursor: "pointer",
                      textTransform: "capitalize",
                    }}
                  >
                    {mode === "full" ? "Detailed" : mode === "compact" ? "Compact" : "Minimal RPG"}
                  </button>
                ))}
              </div>

              {/* Swarm Filter Pills */}
              <div style={{ display: "flex", gap: "4px" }}>
                <button
                  type="button"
                  onClick={() => setSwarmFilter("all")}
                  style={{
                    background: swarmFilter === "all" ? "rgba(111,231,210,0.2)" : "rgba(255,255,255,0.05)",
                    color: swarmFilter === "all" ? "#6fe7d2" : "#94a3b8",
                    border: swarmFilter === "all" ? "1px solid #6fe7d2" : "1px solid transparent",
                    padding: "3px 8px",
                    borderRadius: "4px",
                    fontSize: "11px",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  All {VISUAL_AGENTS.length}
                </button>
                <button
                  type="button"
                  onClick={() => setSwarmFilter("leads")}
                  style={{
                    background: swarmFilter === "leads" ? "rgba(56,189,248,0.2)" : "rgba(255,255,255,0.05)",
                    color: swarmFilter === "leads" ? "#38bdf8" : "#94a3b8",
                    border: swarmFilter === "leads" ? "1px solid #38bdf8" : "1px solid transparent",
                    padding: "3px 8px",
                    borderRadius: "4px",
                    fontSize: "11px",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  {VISUAL_AGENTS.filter((a) => !a.isSubAgent).length} Leads
                </button>
                <button
                  type="button"
                  onClick={() => setSwarmFilter("subs")}
                  style={{
                    background: swarmFilter === "subs" ? "rgba(192,132,252,0.2)" : "rgba(255,255,255,0.05)",
                    color: swarmFilter === "subs" ? "#c084fc" : "#94a3b8",
                    border: swarmFilter === "subs" ? "1px solid #c084fc" : "1px solid transparent",
                    padding: "3px 8px",
                    borderRadius: "4px",
                    fontSize: "11px",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  {VISUAL_AGENTS.filter((a) => a.isSubAgent).length} Subs
                </button>
              </div>
            </div>
          </div>

          {/* SWARM ROSTER CHIP TICKER BAR */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "8px",
              padding: "7px 16px",
              background: "rgba(2, 6, 14, 0.98)",
              borderBottom: "1px solid rgba(33, 67, 82, 0.4)",
              overflowX: "auto",
              whiteSpace: "nowrap",
            }}
          >
            <span style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, display: "flex", alignItems: "center", gap: "4px" }}>
              <Bot size={13} />
              <span>SWARM ({VISUAL_AGENTS.length}):</span>
            </span>
            {VISUAL_AGENTS.map((agent) => (
              <div
                key={`chip-${agent.id}`}
                onClick={() => openDepartmentDrawer(agent.deptId, agent.id)}
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: "6px",
                  padding: "3px 9px",
                  background: focusedAgentId === agent.id ? "rgba(111,231,210,0.2)" : "rgba(255,255,255,0.04)",
                  border: focusedAgentId === agent.id ? "1px solid #6fe7d2" : "1px solid rgba(255,255,255,0.08)",
                  borderRadius: "14px",
                  fontSize: "11px",
                  color: agent.isCEO ? "#38bdf8" : agent.isSubAgent ? "#c084fc" : "#f8fafc",
                  cursor: "pointer",
                  transition: "all 0.15s ease",
                }}
              >
                <span
                  style={{
                    width: "7px",
                    height: "7px",
                    borderRadius: "50%",
                    background: agent.accentColor,
                    display: "inline-block",
                  }}
                />
                <span style={{ fontWeight: 600 }}>{agent.name.split(" ")[0]}</span>
                <span style={{ fontSize: "9px", color: "#64748b" }}>({agent.roomName.split(" ")[0]})</span>
              </div>
            ))}
          </div>

          {/* 14-ROOM ARCHITECTURAL FLOORPLAN CANVAS WITH INTERACTIVE ZOOM & PAN */}
          <div
            style={{
              position: "relative",
              width: "100%",
              background: "#020710",
              userSelect: "none",
              overflow: "hidden",
              cursor: zoomFactor > 1.0 ? (isDragging ? "grabbing" : "grab") : "default",
            }}
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            onMouseLeave={handleMouseUp}
            onWheel={handleWheel}
          >
            <svg
              viewBox={svgViewBox}
              style={{
                width: "100%",
                height: "auto",
                display: "block",
                transition: isDragging ? "none" : "viewBox 0.5s cubic-bezier(0.25, 1, 0.5, 1)",
              }}
              xmlns="http://www.w3.org/2000/svg"
            >
              <defs>
                {/* Visual Filters */}
                <filter id="neonRed" x="-20%" y="-20%" width="140%" height="140%">
                  <feDropShadow dx="0" dy="0" stdDeviation="6" floodColor="#ef4444" floodOpacity="0.85" />
                </filter>
                <filter id="cyanGlow" x="-20%" y="-20%" width="140%" height="140%">
                  <feDropShadow dx="0" dy="0" stdDeviation="6" floodColor="#38bdf8" floodOpacity="0.75" />
                </filter>
                <filter id="badgeShadow" x="-20%" y="-20%" width="140%" height="140%">
                  <feDropShadow dx="0" dy="3" stdDeviation="4" floodColor="#000000" floodOpacity="0.85" />
                </filter>
                <filter id="furnitureShadow" x="-10%" y="-10%" width="120%" height="120%">
                  <feDropShadow dx="0" dy="4" stdDeviation="4" floodColor="#000000" floodOpacity="0.6" />
                </filter>

                {/* Lighting Patterns & Gradients */}
                <radialGradient id="downlightWarm" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="rgba(253, 224, 71, 0.22)" />
                  <stop offset="60%" stopColor="rgba(253, 224, 71, 0.05)" />
                  <stop offset="100%" stopColor="rgba(253, 224, 71, 0)" />
                </radialGradient>
                <radialGradient id="downlightCyan" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="rgba(56, 189, 248, 0.28)" />
                  <stop offset="70%" stopColor="rgba(56, 189, 248, 0.06)" />
                  <stop offset="100%" stopColor="rgba(56, 189, 248, 0)" />
                </radialGradient>
                <radialGradient id="downlightPurple" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="rgba(192, 132, 252, 0.25)" />
                  <stop offset="70%" stopColor="rgba(192, 132, 252, 0.05)" />
                  <stop offset="100%" stopColor="rgba(192, 132, 252, 0)" />
                </radialGradient>

                {/* Flooring Patterns */}
                <pattern id="slateTile" width="30" height="30" patternUnits="userSpaceOnUse">
                  <rect width="30" height="30" fill="#060c16" stroke="#0e1b2e" strokeWidth="0.8" />
                </pattern>
                <pattern id="corridorTile" width="40" height="40" patternUnits="userSpaceOnUse">
                  <rect width="40" height="40" fill="#08101e" stroke="#13233b" strokeWidth="1" />
                  <circle cx="20" cy="20" r="1.5" fill="#1e3a5f" />
                </pattern>
                <pattern id="techGrid" width="20" height="20" patternUnits="userSpaceOnUse">
                  <rect width="20" height="20" fill="#050a14" stroke="#0b172a" strokeWidth="0.6" />
                </pattern>
                <pattern id="parquetWood" width="36" height="36" patternUnits="userSpaceOnUse">
                  <rect width="36" height="36" fill="#140f09" stroke="#22180e" strokeWidth="0.8" />
                  <line x1="0" y1="18" x2="36" y2="18" stroke="#1c130b" strokeWidth="0.6" />
                </pattern>
                <pattern id="marbleCheck" width="28" height="28" patternUnits="userSpaceOnUse">
                  <rect width="14" height="14" fill="#0b121e" />
                  <rect x="14" width="14" height="14" fill="#111c2e" />
                  <rect y="14" width="14" height="14" fill="#111c2e" />
                  <rect x="14" y="14" width="14" height="14" fill="#0b121e" />
                </pattern>
              </defs>

              {/* OVERALL FOUNDATION BASE */}
              <rect width="2400" height="1500" fill="#02060d" />

              {/* ============================================================== */}
              {/* CORRIDORS & PROMENADES (THE "RASTA" / WALKING HIGHWAYS)        */}
              {/* ============================================================== */}
              {/* Upper Promenade (Y: 440 to 540) */}
              <rect x="50" y="440" width="2300" height="100" fill="url(#corridorTile)" />
              <line x1="50" y1="490" x2="2350" y2="490" stroke="#1e3a5f" strokeWidth="1.5" strokeDasharray="16,16" />
              {/* Floor Waypoint Signage in Upper Corridor */}
              <text x="300" y="485" fill="#38bdf8" fontSize="11" fontWeight="700" letterSpacing="1">
                ◀ 👑 CEO SUITE & STRATEGY
              </text>
              <text x="800" y="485" fill="#6fe7d2" fontSize="11" fontWeight="700" letterSpacing="1">
                ◀ 💻 DEV & QA BAYS | 🧠 AI LAB ▶
              </text>
              <text x="1800" y="485" fill="#93c5fd" fontSize="11" fontWeight="700" letterSpacing="1">
                GRAND BOARDROOM & MEDIA STUDIO ▶
              </text>

              {/* Lower Promenade (Y: 940 to 1040) */}
              <rect x="50" y="940" width="2300" height="100" fill="url(#corridorTile)" />
              <line x1="50" y1="990" x2="2350" y2="990" stroke="#1e3a5f" strokeWidth="1.5" strokeDasharray="16,16" />
              {/* Floor Waypoint Signage in Lower Corridor */}
              <text x="350" y="985" fill="#f59e0b" fontSize="11" fontWeight="700" letterSpacing="1">
                ◀ ☕ GRAND CAFETERIA & ZEN LOUNGE
              </text>
              <text x="1360" y="985" fill="#38bdf8" fontSize="11" fontWeight="700" letterSpacing="1">
                📡 COMMAND CENTER & PIPELINE
              </text>
              <text x="2170" y="985" fill="#34d399" fontSize="11" fontWeight="700" letterSpacing="1">
                🔒 ZERO-TRUST VAULT & NOC ▶
              </text>

              {/* Corridor Water Dispenser Stations & Snake Plants */}
              {[400, 950, 1500, 2050].map((cx) => (
                <g key={`corridor-amenity-top-${cx}`} transform={`translate(${cx}, 460)`}>
                  <rect x="0" y="0" width="18" height="24" rx="2" fill="#1e293b" stroke="#334155" strokeWidth="1" />
                  <circle cx="9" cy="6" r="5" fill="#38bdf8" opacity="0.8" />
                  <circle cx="9" cy="18" r="2" fill="#ef4444" />
                </g>
              ))}
              {[500, 1100, 1600].map((cx) => (
                <g key={`corridor-plant-top-${cx}`} transform={`translate(${cx}, 465)`}>
                  <circle cx="10" cy="10" r="10" fill="#042f2e" stroke="#10b981" strokeWidth="1.2" />
                  <circle cx="10" cy="10" r="6" fill="#10b981" />
                </g>
              ))}
              {[450, 1000, 1550, 2100].map((cx) => (
                <g key={`corridor-amenity-bot-${cx}`} transform={`translate(${cx}, 960)`}>
                  <rect x="0" y="0" width="18" height="24" rx="2" fill="#1e293b" stroke="#334155" strokeWidth="1" />
                  <circle cx="9" cy="6" r="5" fill="#38bdf8" opacity="0.8" />
                  <circle cx="9" cy="18" r="2" fill="#ef4444" />
                </g>
              ))}

              {/* ============================================================== */}
              {/* TOP ROW ROOMS (Y: 60 to 440)                                   */}
              {/* ============================================================== */}

              {/* ROOM 1: APPROVAL (CEO Executive Suite) */}
              <g id="room-ceo-suite">
                <rect x="60" y="60" width="480" height="380" rx="8" fill="url(#parquetWood)" stroke="#38bdf8" strokeWidth="2.5" />
                <circle cx="300" cy="240" r="180" fill="url(#downlightWarm)" />
                <rect x="75" y="75" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#38bdf8" strokeWidth="1" />
                <text x="85" y="91" fill="#38bdf8" fontSize="12" fontWeight="800">
                  APPROVAL (CEO Suite)
                </text>
                <rect x="220" y="210" width="160" height="65" rx="5" fill="#1c1109" stroke="#452a16" strokeWidth="2" filter="url(#furnitureShadow)" />
                <rect x="245" y="220" width="110" height="45" rx="3" fill="#0c2317" stroke="#10b981" strokeWidth="1" />
                <ellipse cx="250" cy="230" rx="9" ry="5" fill="#10b981" stroke="#facc15" strokeWidth="1.2" />
                <circle cx="250" cy="230" r="20" fill="url(#downlightWarm)" />
                <rect x="265" y="170" width="70" height="34" rx="6" fill="#18181b" stroke="#3f3f46" strokeWidth="1.5" />
                <rect x="460" y="140" width="70" height="140" rx="4" fill="#0f172a" stroke="#451a03" strokeWidth="2" />
                <rect x="480" y="180" width="40" height="60" rx="3" fill="#7c2d12" />
                <circle cx="500" cy="210" r="15" fill="#f97316" filter="url(#neonRed)" opacity="0.8" />
                <rect x="280" y="435" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 2: BRIEFING ROOM 4 & STRATEGY WAR ROOM */}
              <g id="room-briefing">
                <rect x="580" y="60" width="460" height="380" rx="8" fill="url(#slateTile)" stroke="#a855f7" strokeWidth="2.5" />
                <circle cx="810" cy="250" r="170" fill="url(#downlightPurple)" />
                <g transform="translate(930, 75)">
                  <rect x="0" y="0" width="90" height="26" rx="4" fill="#450a0a" stroke="#ef4444" strokeWidth="2" filter="url(#neonRed)" />
                  <circle cx="16" cy="13" r="5" fill="#ef4444">
                    <animate attributeName="opacity" values="1;0.3;1" dur="1.2s" repeatCount="indefinite" />
                  </circle>
                  <text x="32" y="17" fill="#fef2f2" fontSize="11" fontWeight="900" letterSpacing="1">
                    ON AIR
                  </text>
                </g>
                <rect x="595" y="75" width="200" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#c084fc" strokeWidth="1" />
                <text x="605" y="91" fill="#c084fc" fontSize="12" fontWeight="800">
                  BRIEFING ROOM 4
                </text>
                <rect x="660" y="115" width="220" height="12" rx="3" fill="#e2e8f0" stroke="#94a3b8" strokeWidth="1" />
                <rect x="660" y="240" width="220" height="70" rx="6" fill="#0f172a" stroke="#334155" strokeWidth="2" filter="url(#furnitureShadow)" />
                <line x1="680" y1="275" x2="860" y2="275" stroke="#a855f7" strokeWidth="1.5" strokeDasharray="8,6" />
                <rect x="785" y="435" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 3: LEGAL & COMPLIANCE CHAMBER */}
              <g id="room-legal">
                <rect x="1080" y="60" width="420" height="380" rx="8" fill="url(#slateTile)" stroke="#64748b" strokeWidth="2" />
                <rect x="1095" y="75" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#94a3b8" strokeWidth="1" />
                <text x="1105" y="91" fill="#cbd5e1" fontSize="12" fontWeight="800">
                  LEGAL & COMPLIANCE
                </text>
                <rect x="1110" y="120" width="18" height="160" rx="3" fill="#1e293b" stroke="#334155" strokeWidth="1.5" />
                <rect x="1460" y="120" width="18" height="160" rx="3" fill="#1e293b" stroke="#334155" strokeWidth="1.5" />
                <rect x="1160" y="240" width="100" height="45" rx="4" fill="#090e17" stroke="#334155" strokeWidth="1.5" />
                <rect x="1320" y="240" width="100" height="45" rx="4" fill="#090e17" stroke="#334155" strokeWidth="1.5" />
                <rect x="1160" y="350" width="100" height="45" rx="4" fill="#090e17" stroke="#334155" strokeWidth="1.5" />
                <rect x="1320" y="350" width="100" height="45" rx="4" fill="#090e17" stroke="#334155" strokeWidth="1.5" />
                <rect x="1265" y="435" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 4: GRAND EXECUTIVE BOARDROOM */}
              <g id="room-boardroom">
                <rect x="1540" y="60" width="800" height="380" rx="8" fill="#070e1c" stroke="#38bdf8" strokeWidth="2.5" />
                <circle cx="1940" cy="250" r="220" fill="url(#downlightCyan)" opacity="0.7" />
                <rect x="1560" y="75" width="240" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#38bdf8" strokeWidth="1" />
                <text x="1570" y="91" fill="#38bdf8" fontSize="12" fontWeight="800">
                  GRAND EXECUTIVE BOARDROOM
                </text>
                <rect x="1800" y="70" width="280" height="14" rx="3" fill="#0f172a" stroke="#38bdf8" strokeWidth="1.5" />
                <rect x="1660" y="220" width="560" height="90" rx="45" fill="#1c1109" stroke="#452a16" strokeWidth="2.5" filter="url(#furnitureShadow)" />
                <rect x="1740" y="255" width="400" height="20" rx="10" fill="#020617" stroke="#38bdf8" strokeWidth="1.5" />
                <line x1="1760" y1="265" x2="2120" y2="265" stroke="#38bdf8" strokeWidth="2" strokeDasharray="10,6" />
                {[1700, 1780, 1860, 1940, 2020, 2100, 2180].map((cx) => (
                  <circle key={`chair-top-${cx}`} cx={cx} cy="180" r="14" fill="#0f172a" stroke="#38bdf8" strokeWidth="1.2" />
                ))}
                {[1700, 1780, 1860, 1940, 2020, 2100, 2180].map((cx) => (
                  <circle key={`chair-bot-${cx}`} cx={cx} cy="350" r="14" fill="#0f172a" stroke="#38bdf8" strokeWidth="1.2" />
                ))}
                <rect x="1915" y="435" width="50" height="10" fill="#08101e" />
              </g>

              {/* ============================================================== */}
              {/* MIDDLE ROW ROOMS (Y: 540 to 940)                               */}
              {/* ============================================================== */}

              {/* ROOM 5: DEV BAY A (FRONTEND & MOBILE) */}
              <g id="room-dev-bay">
                <rect x="60" y="540" width="460" height="400" rx="8" fill="url(#techGrid)" stroke="#0284c7" strokeWidth="2" />
                <rect x="75" y="555" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#0284c7" strokeWidth="1" />
                <text x="85" y="571" fill="#38bdf8" fontSize="12" fontWeight="800">
                  DEV BAY A (FRONTEND / MOBILE)
                </text>
                {[
                  { x: 130, y: 660 },
                  { x: 330, y: 660 },
                  { x: 130, y: 810 },
                  { x: 330, y: 810 },
                ].map((d, i) => (
                  <g key={`dev-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="115" height="50" rx="4" fill="#131c2e" stroke="#0284c7" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="15" y="-12" width="40" height="8" rx="2" fill="#0369a1" stroke="#38bdf8" strokeWidth="0.8" />
                    <rect x="60" y="-12" width="40" height="8" rx="2" fill="#0369a1" stroke="#38bdf8" strokeWidth="0.8" />
                    <rect x="35" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#38bdf8" strokeWidth="0.8" />
                    <circle cx="95" cy="25" r="4" fill="#f8fafc" />
                  </g>
                ))}
                <rect x="260" y="535" width="50" height="10" fill="#08101e" />
                <rect x="260" y="935" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 6: QA & TESTING BAY B */}
              <g id="room-qa-bay">
                <rect x="560" y="540" width="450" height="400" rx="8" fill="url(#techGrid)" stroke="#10b981" strokeWidth="2" />
                <rect x="575" y="555" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#10b981" strokeWidth="1" />
                <text x="585" y="571" fill="#34d399" fontSize="12" fontWeight="800">
                  SYSTEMS QA & TESTING BAY B
                </text>
                {[
                  { x: 630, y: 660 },
                  { x: 830, y: 660 },
                  { x: 630, y: 810 },
                  { x: 830, y: 810 },
                ].map((d, i) => (
                  <g key={`qa-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="115" height="50" rx="4" fill="#0c1e17" stroke="#10b981" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="15" y="-12" width="40" height="8" rx="2" fill="#064e3b" stroke="#10b981" strokeWidth="0.8" />
                    <rect x="60" y="-12" width="40" height="8" rx="2" fill="#064e3b" stroke="#10b981" strokeWidth="0.8" />
                    <rect x="35" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#10b981" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="760" y="535" width="50" height="10" fill="#08101e" />
                <rect x="760" y="935" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 7: AI & NEURAL COMPUTING LAB */}
              <g id="room-ai-lab">
                <rect x="1050" y="540" width="430" height="400" rx="8" fill="#050816" stroke="#8b5cf6" strokeWidth="2" />
                <circle cx="1260" cy="740" r="160" fill="url(#downlightPurple)" opacity="0.6" />
                <rect x="1065" y="555" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#8b5cf6" strokeWidth="1" />
                <text x="1075" y="571" fill="#c084fc" fontSize="12" fontWeight="800">
                  AI & NEURAL COMPUTING LAB
                </text>
                <rect x="1380" y="600" width="80" height="100" rx="4" fill="#170d2b" stroke="#8b5cf6" strokeWidth="2" />
                <circle cx="1420" cy="650" r="18" fill="#8b5cf6" opacity="0.7">
                  <animate attributeName="r" values="14;22;14" dur="2s" repeatCount="indefinite" />
                  <animate attributeName="opacity" values="0.8;0.3;0.8" dur="2s" repeatCount="indefinite" />
                </circle>
                {[
                  { x: 1120, y: 660 },
                  { x: 1300, y: 660 },
                  { x: 1210, y: 810 },
                ].map((d, i) => (
                  <g key={`ai-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="115" height="50" rx="4" fill="#130b24" stroke="#8b5cf6" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="25" y="-12" width="65" height="8" rx="2" fill="#3b0764" stroke="#c084fc" strokeWidth="0.8" />
                    <rect x="35" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#c084fc" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="1240" y="535" width="50" height="10" fill="#08101e" />
                <rect x="1240" y="935" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 8: CREATIVE DESIGN & MEDIA STUDIO */}
              <g id="room-creative-studio">
                <rect x="1520" y="540" width="430" height="400" rx="8" fill="url(#parquetWood)" stroke="#ec4899" strokeWidth="2" />
                <rect x="1535" y="555" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#ec4899" strokeWidth="1" />
                <text x="1545" y="571" fill="#f472b6" fontSize="12" fontWeight="800">
                  CREATIVE DESIGN & MEDIA
                </text>
                <circle cx="1900" cy="620" r="20" fill="none" stroke="#f8fafc" strokeWidth="4" />
                <line x1="1900" y1="640" x2="1900" y2="670" stroke="#64748b" strokeWidth="2" />
                {[
                  { x: 1580, y: 660 },
                  { x: 1770, y: 660 },
                  { x: 1580, y: 810 },
                  { x: 1770, y: 810 },
                ].map((d, i) => (
                  <g key={`creative-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="110" height="50" rx="4" fill="#240f1a" stroke="#ec4899" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="25" y="-12" width="60" height="8" rx="2" fill="#831843" stroke="#f472b6" strokeWidth="0.8" />
                    <rect x="35" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#f472b6" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="1710" y="535" width="50" height="10" fill="#08101e" />
                <rect x="1710" y="935" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 9: CONTENT & EDITORIAL HUB */}
              <g id="room-content-hub">
                <rect x="1990" y="540" width="350" height="400" rx="8" fill="url(#slateTile)" stroke="#f59e0b" strokeWidth="2" />
                <rect x="2005" y="555" width="200" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#f59e0b" strokeWidth="1" />
                <text x="2015" y="571" fill="#fbbf24" fontSize="12" fontWeight="800">
                  CONTENT & EDITORIAL HUB
                </text>
                <circle cx="2300" cy="620" r="7" fill="#ef4444" />
                <line x1="2300" y1="627" x2="2300" y2="645" stroke="#64748b" strokeWidth="2" />
                {[
                  { x: 2040, y: 660 },
                  { x: 2190, y: 660 },
                  { x: 2040, y: 810 },
                  { x: 2190, y: 810 },
                ].map((d, i) => (
                  <g key={`content-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="105" height="50" rx="4" fill="#241808" stroke="#f59e0b" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="20" y="-12" width="60" height="8" rx="2" fill="#78350f" stroke="#fbbf24" strokeWidth="0.8" />
                    <rect x="30" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#fbbf24" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="2140" y="535" width="50" height="10" fill="#08101e" />
                <rect x="2140" y="935" width="50" height="10" fill="#08101e" />
              </g>

              {/* ============================================================== */}
              {/* BOTTOM ROW ROOMS (Y: 1040 to 1440)                             */}
              {/* ============================================================== */}

              {/* ROOM 10: GRAND CAFETERIA & ESPRESSO BAR (THE REAL-LIFE COFFEE HUB!) */}
              <g id="room-grand-cafeteria">
                <rect x="60" y="1040" width="580" height="400" rx="8" fill="url(#marbleCheck)" stroke="#f59e0b" strokeWidth="2.5" />
                <rect x="75" y="1055" width="260" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#f59e0b" strokeWidth="1" />
                <text x="85" y="1071" fill="#f59e0b" fontSize="12" fontWeight="800">
                  GRAND CAFETERIA & ESPRESSO BAR
                </text>
                <g transform="translate(100, 1100)">
                  <rect x="0" y="0" width="300" height="40" rx="4" fill="#1f2937" stroke="#9ca3af" strokeWidth="2" filter="url(#furnitureShadow)" />
                  <rect x="30" y="-16" width="45" height="16" rx="2" fill="#4b5563" stroke="#f3f4f6" strokeWidth="1.5" />
                  <rect x="100" y="-16" width="45" height="16" rx="2" fill="#4b5563" stroke="#f3f4f6" strokeWidth="1.5" />
                  <path d="M 52 -18 Q 48 -28 54 -36" fill="none" stroke="#f8fafc" strokeWidth="1.5" opacity="0.7">
                    <animate attributeName="d" values="M 52 -18 Q 48 -28 54 -36; M 52 -18 Q 56 -28 50 -36; M 52 -18 Q 48 -28 54 -36" dur="2s" repeatCount="indefinite" />
                  </path>
                  <path d="M 122 -18 Q 118 -28 124 -36" fill="none" stroke="#f8fafc" strokeWidth="1.5" opacity="0.7">
                    <animate attributeName="d" values="M 122 -18 Q 126 -28 120 -36; M 122 -18 Q 118 -28 124 -36; M 122 -18 Q 126 -28 120 -36" dur="2.4s" repeatCount="indefinite" />
                  </path>
                  <rect x="180" y="-12" width="70" height="12" rx="2" fill="rgba(253, 224, 71, 0.2)" stroke="#facc15" strokeWidth="1" />
                </g>
                <rect x="440" y="1080" width="70" height="50" rx="4" fill="#334155" stroke="#94a3b8" strokeWidth="2" />
                <line x1="475" y1="1080" x2="475" y2="1130" stroke="#64748b" strokeWidth="1.5" />
                <rect x="100" y="1220" width="240" height="55" rx="5" fill="#1c1109" stroke="#452a16" strokeWidth="2" filter="url(#furnitureShadow)" />
                <rect x="100" y="1320" width="240" height="55" rx="5" fill="#1c1109" stroke="#452a16" strokeWidth="2" filter="url(#furnitureShadow)" />
                {[120, 160, 200, 240, 280, 320].map((bx) => (
                  <circle key={`stool-top-${bx}`} cx={bx} cy="1195" r="9" fill="#78350f" stroke="#d97706" strokeWidth="1.2" />
                ))}
                {[120, 160, 200, 240, 280, 320].map((bx) => (
                  <circle key={`stool-bot-${bx}`} cx={bx} cy="1395" r="9" fill="#78350f" stroke="#d97706" strokeWidth="1.2" />
                ))}
                <rect x="325" y="1035" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 11: ZEN RELAXATION & COFFEE LOUNGE */}
              <g id="room-zen-lounge">
                <rect x="680" y="1040" width="420" height="400" rx="8" fill="url(#parquetWood)" stroke="#10b981" strokeWidth="2" />
                <circle cx="890" cy="1240" r="150" fill="url(#downlightWarm)" opacity="0.6" />
                <rect x="695" y="1055" width="230" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#10b981" strokeWidth="1" />
                <text x="705" y="1071" fill="#34d399" fontSize="12" fontWeight="800">
                  ZEN RELAXATION & LOUNGE
                </text>
                <rect x="730" y="1140" width="310" height="230" rx="8" fill="#1a0a14" stroke="#9f1239" strokeWidth="2.5" />
                <rect x="745" y="1155" width="280" height="200" rx="4" fill="#2e081d" stroke="#be123c" strokeWidth="1.5" strokeDasharray="6,4" />
                <rect x="780" y="1170" width="210" height="45" rx="6" fill="#18181b" stroke="#3f3f46" strokeWidth="2" filter="url(#furnitureShadow)" />
                <rect x="780" y="1310" width="210" height="45" rx="6" fill="#18181b" stroke="#3f3f46" strokeWidth="2" filter="url(#furnitureShadow)" />
                <rect x="820" y="1240" width="130" height="40" rx="4" fill="#27180e" stroke="#452a16" strokeWidth="2" />
                <circle cx="850" cy="1260" r="4" fill="#f8fafc" />
                <circle cx="910" cy="1260" r="4" fill="#f8fafc" />
                <circle cx="715" cy="1150" r="10" fill="#fde047" stroke="#ca8a04" strokeWidth="1.5" />
                <circle cx="1065" cy="1150" r="10" fill="#fde047" stroke="#ca8a04" strokeWidth="1.5" />
                <rect x="865" y="1035" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 12: CLIENT ACQUISITION & UPWORK COMMAND CENTER */}
              <g id="room-command-center">
                <rect x="1140" y="1040" width="440" height="400" rx="8" fill="#030914" stroke="#38bdf8" strokeWidth="2.5" />
                <circle cx="1360" cy="1240" r="170" fill="url(#downlightCyan)" opacity="0.6" />
                <rect x="1155" y="1055" width="240" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#38bdf8" strokeWidth="1" />
                <text x="1165" y="1071" fill="#38bdf8" fontSize="12" fontWeight="800">
                  COMMAND CENTER - 1 (SCOUT)
                </text>
                <g transform="translate(1200, 1090)">
                  <path d="M 0 35 Q 160 0 320 35 L 320 0 Q 160 -30 0 0 Z" fill="#041224" stroke="#38bdf8" strokeWidth="2" filter="url(#cyanGlow)" />
                  <g transform="translate(160, 15)">
                    <circle cx="0" cy="0" r="24" fill="none" stroke="#0284c7" strokeWidth="1" />
                    <line x1="0" y1="0" x2="22" y2="-10" stroke="#6fe7d2" strokeWidth="2">
                      <animateTransform attributeName="transform" type="rotate" from="0" to="360" dur="4s" repeatCount="indefinite" />
                    </line>
                  </g>
                  <circle cx="60" cy="15" r="14" fill="#0c4a6e" stroke="#38bdf8" strokeWidth="1.2" />
                  <path d="M 60 15 L 60 1 A 14 14 0 0 1 73 18 Z" fill="#38bdf8" />
                  <text x="50" y="38" fill="#7dd3fc" fontSize="8" fontWeight="700">
                    78% B2B
                  </text>
                  <circle cx="260" cy="15" r="4" fill="#ef4444" filter="url(#neonRed)" />
                  <text x="245" y="38" fill="#f87171" fontSize="8" fontWeight="700">
                    USA / EU
                  </text>
                </g>
                {[
                  { x: 1200, y: 1180 },
                  { x: 1380, y: 1180 },
                  { x: 1200, y: 1320 },
                  { x: 1380, y: 1320 },
                ].map((c, i) => (
                  <g key={`console-${i}`} transform={`translate(${c.x}, ${c.y})`}>
                    <rect x="0" y="0" width="115" height="50" rx="4" fill="#081b33" stroke="#38bdf8" strokeWidth="1.5" filter="url(#furnitureShadow)" />
                    <rect x="15" y="-12" width="40" height="8" rx="2" fill="#0369a1" stroke="#38bdf8" strokeWidth="0.8" />
                    <rect x="60" y="-12" width="40" height="8" rx="2" fill="#0369a1" stroke="#38bdf8" strokeWidth="0.8" />
                    <rect x="35" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#38bdf8" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="1335" y="1035" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 13: SALES, BD & PERFORMANCE MARKETING */}
              <g id="room-sales-hub">
                <rect x="1620" y="1040" width="340" height="400" rx="8" fill="url(#slateTile)" stroke="#f43f5e" strokeWidth="2" />
                <rect x="1635" y="1055" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#f43f5e" strokeWidth="1" />
                <text x="1645" y="1071" fill="#fb7185" fontSize="12" fontWeight="800">
                  SALES, BD & PERFORMANCE
                </text>
                {[
                  { x: 1670, y: 1180 },
                  { x: 1810, y: 1180 },
                  { x: 1670, y: 1320 },
                  { x: 1810, y: 1320 },
                ].map((d, i) => (
                  <g key={`sales-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="105" height="50" rx="4" fill="#240c14" stroke="#f43f5e" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="20" y="-12" width="60" height="8" rx="2" fill="#881337" stroke="#fb7185" strokeWidth="0.8" />
                    <rect x="30" y="15" width="45" height="18" rx="2" fill="#020617" stroke="#fb7185" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="1765" y="1035" width="50" height="10" fill="#08101e" />
              </g>

              {/* ROOM 14: ZERO-TRUST VAULT & CLOUD NOC */}
              <g id="room-noc-vault">
                <rect x="2000" y="1040" width="340" height="400" rx="8" fill="#02140e" stroke="#10b981" strokeWidth="2.5" />
                <circle cx="2170" cy="1240" r="160" fill="url(#downlightWarm)" opacity="0.4" />
                <rect x="2015" y="1055" width="220" height="24" rx="4" fill="rgba(2, 6, 23, 0.9)" stroke="#10b981" strokeWidth="1" />
                <text x="2025" y="1071" fill="#34d399" fontSize="12" fontWeight="800">
                  ZERO-TRUST VAULT & NOC
                </text>
                <g transform="translate(2040, 1100)">
                  <rect x="0" y="0" width="100" height="50" rx="6" fill="#042f2e" stroke="#facc15" strokeWidth="2.5" />
                  <circle cx="50" cy="25" r="14" fill="#ca8a04" stroke="#fef08a" strokeWidth="2" />
                  <circle cx="50" cy="25" r="6" fill="#1e293b" />
                  <line x1="10" y1="25" x2="35" y2="25" stroke="#ef4444" strokeWidth="1" strokeDasharray="3,3" />
                  <line x1="65" y1="25" x2="90" y2="25" stroke="#ef4444" strokeWidth="1" strokeDasharray="3,3" />
                </g>
                {[1160, 1220, 1280, 1340].map((ry) => (
                  <g key={`server-rack-${ry}`} transform={`translate(2290, ${ry})`}>
                    <rect x="0" y="0" width="35" height="40" rx="2" fill="#0f172a" stroke="#334155" strokeWidth="1.5" />
                    <circle cx="8" cy="10" r="2" fill="#10b981">
                      <animate attributeName="opacity" values="1;0.2;1" dur="1s" repeatCount="indefinite" />
                    </circle>
                    <circle cx="17" cy="10" r="2" fill="#38bdf8">
                      <animate attributeName="opacity" values="0.2;1;0.2" dur="1.3s" repeatCount="indefinite" />
                    </circle>
                    <circle cx="26" cy="10" r="2" fill="#f59e0b">
                      <animate attributeName="opacity" values="1;0.4;1" dur="1.7s" repeatCount="indefinite" />
                    </circle>
                  </g>
                ))}
                {[
                  { x: 2040, y: 1160 },
                  { x: 2190, y: 1160 },
                  { x: 2040, y: 1250 },
                  { x: 2190, y: 1250 },
                ].map((d, i) => (
                  <g key={`noc-desk-${i}`} transform={`translate(${d.x}, ${d.y})`}>
                    <rect x="0" y="0" width="95" height="42" rx="4" fill="#062419" stroke="#10b981" strokeWidth="1.2" filter="url(#furnitureShadow)" />
                    <rect x="15" y="-10" width="40" height="7" rx="2" fill="#042f2e" stroke="#34d399" strokeWidth="0.8" />
                  </g>
                ))}
                <rect x="2145" y="1035" width="50" height="10" fill="#08101e" />
              </g>

              {/* ============================================================== */}
              {/* 54 AGENT AVATARS WITH SMOOTH WALKING & BADGE CONTROLS          */}
              {/* ============================================================== */}
              <g id="agents-layer">
                {displayedAgents.map((agent) => {
                  const { x, y, state: agentState } = getAgentPos(agent);
                  const isHovered = hoveredAgentId === agent.id;
                  const isFocused = focusedAgentId === agent.id;

                  return (
                    <g
                      key={`agent-${agent.id}`}
                      style={{
                        cursor: "pointer",
                        transition: "transform 1.2s cubic-bezier(0.25, 1, 0.5, 1)",
                      }}
                      transform={`translate(${x}, ${y})`}
                      onMouseEnter={() => setHoveredAgentId(agent.id)}
                      onMouseLeave={() => setHoveredAgentId(null)}
                      onClick={(e) => {
                        e.stopPropagation();
                        openDepartmentDrawer(agent.deptId, agent.id);
                      }}
                    >
                      {/* Highlight Beacon if focused from Roster */}
                      {isFocused && (
                        <circle cx="0" cy="0" r="32" fill="none" stroke="#6fe7d2" strokeWidth="2.5" opacity="0.85">
                          <animate attributeName="r" values="20;38;20" dur="1.8s" repeatCount="indefinite" />
                          <animate attributeName="opacity" values="0.9;0.2;0.9" dur="1.8s" repeatCount="indefinite" />
                        </circle>
                      )}

                      {/* Character Shadow on Floor */}
                      <ellipse cx="0" cy="12" rx="15" ry="7" fill="rgba(0, 0, 0, 0.65)" />

                      {/* Character Avatar (Anime RPG Chibi Style) */}
                      {/* Body & Suit */}
                      <rect
                        x="-10"
                        y="-10"
                        width="20"
                        height="20"
                        rx="4"
                        fill={agent.suitColor}
                        stroke="#0f172a"
                        strokeWidth="1.2"
                      />
                      {/* Head */}
                      <circle cx="0" cy="-21" r="11" fill="#fde047" stroke="#0f172a" strokeWidth="1" />
                      {/* Hair */}
                      <path
                        d="M -11 -23 Q 0 -36 11 -23 Q 11 -16 9 -17 Q 0 -23 -9 -17 Z"
                        fill={agent.hairColor}
                      />
                      {/* Visor / Anime Eyes */}
                      <rect x="-7" y="-23" width="14" height="4.5" rx="1.5" fill={agent.accentColor} />

                      {/* Sub-Agent Indicator Pip */}
                      {agent.isSubAgent && (
                        <circle cx="10" cy="-27" r="3.5" fill="#c084fc" stroke="#2e1065" strokeWidth="1" />
                      )}

                      {/* Coffee Cup in Hand when at Cafeteria or Lounge */}
                      {agentState === "break" && (
                        <g transform="translate(11, -2)">
                          <rect x="0" y="0" width="8" height="9" rx="2" fill="#f8fafc" stroke="#334155" strokeWidth="0.8" />
                          <path d="M 8 2 Q 11 4 8 7" fill="none" stroke="#f8fafc" strokeWidth="0.8" />
                        </g>
                      )}

                      {/* BADGE RENDERING: Controlled by badgeMode ("full" | "compact" | "immersive") */}
                      {badgeMode === "full" && (
                        <g
                          transform={`translate(0, -44) scale(${isHovered ? 1.08 : 1})`}
                          style={{ transition: "transform 0.2s ease" }}
                        >
                          {/* Connecting Stem */}
                          <line x1="0" y1="0" x2="0" y2="10" stroke={agent.accentColor} strokeWidth="1.5" />
                          {/* Role Badge Box */}
                          <rect
                            x="-50"
                            y="-20"
                            width="100"
                            height="20"
                            rx="10"
                            fill="rgba(4, 13, 24, 0.95)"
                            stroke={agent.isCEO ? "#38bdf8" : agent.isSubAgent ? "#c084fc" : agent.accentColor}
                            strokeWidth="1.5"
                            filter="url(#badgeShadow)"
                          />
                          <text
                            x="0"
                            y="-7"
                            fill="#f8fafc"
                            fontSize="9.5"
                            fontWeight="700"
                            textAnchor="middle"
                            fontFamily="sans-serif"
                          >
                            {agent.badgeRole}
                          </text>

                          {/* Status Sub-Pill Tag */}
                          <g transform="translate(0, -28)">
                            <rect
                              x="-68"
                              y="-8"
                              width="136"
                              height="15"
                              rx="7.5"
                              fill="rgba(2, 6, 23, 0.9)"
                              stroke={
                                agent.isCEO
                                  ? "#0284c7"
                                  : agent.isSubAgent
                                  ? "rgba(192, 132, 252, 0.4)"
                                  : "rgba(111, 231, 210, 0.4)"
                              }
                              strokeWidth="1"
                            />
                            <text
                              x="0"
                              y="3"
                              fill={agent.isCEO ? "#38bdf8" : agent.isSubAgent ? "#d8b4fe" : "#6fe7d2"}
                              fontSize="8"
                              fontWeight="600"
                              textAnchor="middle"
                            >
                              {agent.subText}
                            </text>
                          </g>
                        </g>
                      )}

                      {badgeMode === "compact" && (
                        <g transform={`translate(0, -40) scale(${isHovered ? 1.08 : 1})`}>
                          <rect
                            x="-35"
                            y="-16"
                            width="70"
                            height="16"
                            rx="8"
                            fill="rgba(2, 6, 23, 0.95)"
                            stroke={agent.accentColor}
                            strokeWidth="1.2"
                            filter="url(#badgeShadow)"
                          />
                          <text x="0" y="-4" fill="#f8fafc" fontSize="8.5" fontWeight="700" textAnchor="middle">
                            {agent.badgeRole.split(" ")[0]}
                          </text>
                        </g>
                      )}

                      {/* Floating Glassmorphism Dossier Card on Hover (for Immersive mode or hover) */}
                      {isHovered && badgeMode === "immersive" && (
                        <g transform="translate(0, -55)">
                          <rect
                            x="-70"
                            y="-30"
                            width="140"
                            height="30"
                            rx="6"
                            fill="rgba(4, 13, 24, 0.98)"
                            stroke={agent.accentColor}
                            strokeWidth="1.5"
                            filter="url(#badgeShadow)"
                          />
                          <text x="0" y="-16" fill="#f8fafc" fontSize="10" fontWeight="700" textAnchor="middle">
                            {agent.name}
                          </text>
                          <text x="0" y="-4" fill={agent.accentColor} fontSize="8" fontWeight="600" textAnchor="middle">
                            {agent.badgeRole} · {agent.roomName}
                          </text>
                        </g>
                      )}
                    </g>
                  );
                })}
              </g>
            </svg>
          </div>
        </div>
      )}

      {/* VIEW 2: 25-DEPARTMENT CORPORATE MATRIX DIRECTORY */}
      {viewMode === "matrix" && (
        <div style={{ background: "#050a12", borderRadius: "10px", padding: "18px", border: "1px solid rgba(33, 67, 82, 0.5)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "10px", marginBottom: "16px" }}>
            <div style={{ display: "flex", gap: "6px", flexWrap: "wrap" }}>
              {["All", "Executive", "Engineering", "Creative", "Sales", "Marketing", "Operations"].map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setActiveCategory(cat)}
                  style={{
                    background: activeCategory === cat ? "#6fe7d2" : "rgba(255,255,255,0.05)",
                    color: activeCategory === cat ? "#04101b" : "#94a3b8",
                    border: activeCategory === cat ? "1px solid #6fe7d2" : "1px solid rgba(255,255,255,0.1)",
                    padding: "6px 12px",
                    borderRadius: "6px",
                    fontSize: "12px",
                    fontWeight: 600,
                    cursor: "pointer",
                  }}
                >
                  {cat}
                </button>
              ))}
            </div>

            <div style={{ position: "relative", minWidth: "240px" }}>
              <Search size={14} style={{ position: "absolute", left: "10px", top: "50%", transform: "translateY(-50%)", color: "#64748b" }} />
              <input
                type="text"
                placeholder="Search departments, leads, skills..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                style={{
                  width: "100%",
                  padding: "7px 10px 7px 32px",
                  background: "#08121e",
                  border: "1px solid rgba(111, 231, 210, 0.2)",
                  borderRadius: "6px",
                  color: "#f8fafc",
                  fontSize: "12px",
                  outline: "none",
                }}
              />
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))", gap: "12px" }}>
            {filteredDepts.map((dept) => (
              <div
                key={dept.id}
                onClick={() => setSelectedDept(dept)}
                style={{
                  background: "rgba(10, 20, 32, 0.8)",
                  border: "1px solid rgba(33, 67, 82, 0.6)",
                  borderRadius: "8px",
                  padding: "14px",
                  cursor: "pointer",
                  transition: "all 0.2s ease",
                }}
              >
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "8px" }}>
                  <div>
                    <span style={{ fontSize: "10px", color: "#6fe7d2", fontWeight: 700, textTransform: "uppercase" }}>
                      Dept #{dept.id} · {dept.category}
                    </span>
                    <h3 style={{ margin: "2px 0 0 0", fontSize: "14px", fontWeight: 700, color: "#f8fafc" }}>
                      {dept.name}
                    </h3>
                  </div>
                  <span
                    style={{
                      fontSize: "10px",
                      padding: "2px 6px",
                      borderRadius: "10px",
                      background: dept.status === "active" ? "rgba(111, 231, 210, 0.15)" : "rgba(255, 255, 255, 0.05)",
                      color: dept.status === "active" ? "#6fe7d2" : "#94a3b8",
                      fontWeight: 600,
                    }}
                  >
                    {dept.status.toUpperCase()}
                  </span>
                </div>

                <div style={{ fontSize: "12px", color: "#94a3b8", marginBottom: "8px" }}>
                  <strong>Lead:</strong> {dept.leadTitle}
                </div>

                <p style={{ fontSize: "11px", color: "#64748b", margin: "0 0 10px 0", lineHeight: 1.4 }}>
                  {dept.mandate}
                </p>

                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "11px", color: "#6fe7d2", borderTop: "1px solid rgba(255,255,255,0.06)", paddingTop: "8px" }}>
                  <span>{dept.subAgents.length} Sub-Agents</span>
                  <span>{dept.assignedRoom}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* DEPARTMENT DOSSIER WAR ROOM DRAWER */}
      {selectedDept && (
        <div
          style={{
            position: "fixed",
            top: 0,
            right: 0,
            width: "480px",
            height: "100vh",
            background: "#040d1a",
            borderLeft: "1px solid rgba(111, 231, 210, 0.4)",
            boxShadow: "-12px 0 35px rgba(0,0,0,0.85)",
            zIndex: 1000,
            padding: "24px",
            overflowY: "auto",
            display: "flex",
            flexDirection: "column",
            gap: "16px",
          }}
        >
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <span style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700 }}>
                  DEPT #{selectedDept.id} · {selectedDept.category}
                </span>
                {selectedDept.requiresFinancialGatekeeper && (
                  <span style={{ display: "flex", alignItems: "center", gap: "3px", fontSize: "10px", color: "#f87171", background: "rgba(239,68,68,0.15)", padding: "2px 6px", borderRadius: "8px", fontWeight: 700 }}>
                    <Lock size={10} /> ZERO-TRUST
                  </span>
                )}
              </div>
              <h2 style={{ margin: "4px 0 0 0", fontSize: "18px", color: "#f8fafc", fontWeight: 800 }}>
                {selectedDept.name}
              </h2>
            </div>
            <button
              type="button"
              onClick={() => setSelectedDept(null)}
              style={{ background: "transparent", border: "none", color: "#64748b", cursor: "pointer", padding: "4px" }}
            >
              <X size={20} />
            </button>
          </div>

          {selectedDept.requiresFinancialGatekeeper && (
            <div style={{ background: "rgba(239, 68, 68, 0.12)", border: "1px solid rgba(239, 68, 68, 0.4)", borderRadius: "8px", padding: "12px", fontSize: "11.5px", color: "#fca5a5", lineHeight: 1.5 }}>
              <div style={{ fontWeight: 700, color: "#ef4444", marginBottom: "4px", display: "flex", alignItems: "center", gap: "6px" }}>
                <ShieldCheck size={14} /> Zero-Trust Financial Gatekeeper Active
              </div>
              Every single charge requires CEO Adib's explicit 1-click confirmation. Autonomous payment execution is permanently locked.
            </div>
          )}

          <div style={{ background: "#061324", padding: "14px", borderRadius: "8px", border: "1px solid rgba(33, 67, 82, 0.5)" }}>
            <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "4px" }}>
              DEPARTMENT LEAD
            </div>
            <div style={{ fontSize: "15px", fontWeight: 700, color: "#f8fafc" }}>
              {selectedDept.leadTitle}
            </div>
            <div style={{ fontSize: "12px", color: "#94a3b8", marginTop: "4px" }}>
              Assigned Room: <strong>{selectedDept.assignedRoom}</strong>
            </div>
          </div>

          <div style={{ background: "#061324", padding: "14px", borderRadius: "8px", border: "1px solid rgba(33, 67, 82, 0.5)" }}>
            <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "4px" }}>
              MISSION & MANDATE
            </div>
            <p style={{ fontSize: "12px", color: "#94a3b8", margin: "0 0 10px 0", lineHeight: 1.5 }}>
              {selectedDept.mandate}
            </p>
            <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "4px" }}>
              LIVE AUTONOMOUS TASK
            </div>
            <p style={{ fontSize: "12px", color: "#38bdf8", margin: 0, fontWeight: 600 }}>
              {selectedDept.currentTask}
            </p>
            {activeB2BLead && (selectedDept.name.toLowerCase().includes("sales")) && (
              <div style={{ marginTop: "12px", padding: "10px", background: "rgba(111, 231, 210, 0.08)", border: "1px solid rgba(111, 231, 210, 0.3)", borderRadius: "6px" }}>
                <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "4px" }}>
                  🎯 DISPATCHED B2B ENGAGEMENT
                </div>
                <div style={{ fontSize: "12px", color: "#f8fafc", fontWeight: 600 }}>
                  {activeB2BLead.company_name} — {activeB2BLead.job_title}
                </div>
                <div style={{ fontSize: "11px", color: "#38bdf8", marginTop: "2px" }}>
                  Quote: {activeB2BLead.quote} · Timeline: {activeB2BLead.timeline}
                </div>
                <div style={{ display: "flex", gap: "8px", marginTop: "8px" }}>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedDept(null);
                      navigate("Projects");
                    }}
                    style={{
                      background: "rgba(168, 85, 247, 0.2)",
                      color: "#c084fc",
                      border: "1px solid #c084fc",
                      borderRadius: "4px",
                      padding: "4px 8px",
                      fontSize: "10px",
                      fontWeight: 700,
                      cursor: "pointer",
                    }}
                  >
                    🛠️ Auto-Build Prototype
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedDept(null);
                      navigate("Career");
                    }}
                    style={{
                      background: "rgba(56, 189, 248, 0.2)",
                      color: "#38bdf8",
                      border: "1px solid #38bdf8",
                      borderRadius: "4px",
                      padding: "4px 8px",
                      fontSize: "10px",
                      fontWeight: 700,
                      cursor: "pointer",
                    }}
                  >
                    📄 Review Proposal
                  </button>
                </div>
              </div>
            )}
          </div>

          <div style={{ background: "#061324", padding: "14px", borderRadius: "8px", border: "1px solid rgba(33, 67, 82, 0.5)" }}>
            <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "8px" }}>
              SUB-AGENT WORKERS ({selectedDept.subAgents.length})
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
              {selectedDept.subAgents.map((sub, i) => (
                <div
                  key={i}
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    padding: "6px 10px",
                    background: "rgba(2, 6, 14, 0.6)",
                    borderRadius: "6px",
                    border: "1px solid rgba(255,255,255,0.06)",
                    fontSize: "12px",
                  }}
                >
                  <div>
                    <span style={{ fontWeight: 600, color: "#f8fafc" }}>{sub.name}</span>
                    <span style={{ fontSize: "10px", color: "#64748b", marginLeft: "6px" }}>({sub.role})</span>
                  </div>
                  <span style={{ fontSize: "10px", color: sub.status === "working" ? "#6fe7d2" : "#94a3b8", fontWeight: 700 }}>
                    {sub.status.toUpperCase()}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div style={{ background: "#061324", padding: "14px", borderRadius: "8px", border: "1px solid rgba(33, 67, 82, 0.5)" }}>
            <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "6px" }}>
              INFRASTRUCTURE & COMPUTE
            </div>
            <div style={{ fontSize: "12px", color: "#94a3b8", marginBottom: "4px" }}>
              <strong>Cloud LLM:</strong> {selectedDept.cloudModel}
            </div>
            <div style={{ fontSize: "12px", color: "#94a3b8", marginBottom: "8px" }}>
              <strong>Workstation:</strong> {selectedDept.computerSpec}
            </div>
            <div style={{ fontSize: "11px", color: "#6fe7d2", fontWeight: 700, marginBottom: "6px" }}>
              INTEGRATED WORKFLOW ACCOUNTS
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: "4px" }}>
              {selectedDept.accounts.map((acc, i) => (
                <span
                  key={i}
                  style={{
                    fontSize: "10px",
                    padding: "2px 7px",
                    borderRadius: "4px",
                    background: "rgba(111,231,210,0.1)",
                    color: "#6fe7d2",
                    border: "1px solid rgba(111,231,210,0.25)",
                  }}
                >
                  {acc}
                </span>
              ))}
            </div>
          </div>

          <button
            type="button"
            onClick={() => {
              setSelectedDept(null);
              navigate("Assistant");
            }}
            style={{
              width: "100%",
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
              gap: "8px",
              background: "#6fe7d2",
              color: "#04101b",
              fontWeight: 700,
              padding: "10px",
              borderRadius: "8px",
              border: "none",
              cursor: "pointer",
              marginTop: "auto",
            }}
          >
            <Send size={14} />
            <span>Dispatch Voice / Chat Instruction to {selectedDept.name}</span>
          </button>
        </div>
      )}
    </div>
  );
}
