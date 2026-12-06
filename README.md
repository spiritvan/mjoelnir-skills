# mjoelnir-skills

A sharp agent-skills plugin for **engineering team leaders** and **lab operational leaders** scaling ~15 developers (software & HIL/test-lab environments).

Built to complement [mattpocock-skills](https://github.com/mattpocock/skills) and [pstack-claude](https://github.com/michael-denyer/pstack-claude) with **zero skill overlap**: while those repos cover coding, TDD, code review, debugging, and PR workflows, `mjoelnir-skills` focuses on **leadership, lab operations, comms synthesis, Jira/KPIs, people coaching, issue routing, UML codebase onboarding, and local MCP creation**.

---

## Quick Install

### Any Agent CLI (`npx skills`)

Works with Cursor, OpenCode, Windsurf, Cline, Devin, Amp, Gemini CLI, Codex, Claude Code, and more:

```bash
npx skills@latest add spiritvan/mjoelnir-skills
```

### Claude Code

```bash
claude plugin marketplace add spiritvan/mjoelnir-skills
claude plugin install mjoelnir-skills@mjoelnir
```

### OpenAI Codex

```bash
codex plugin marketplace add spiritvan/mjoelnir-skills
codex plugin add mjoelnir-skills@mjoelnir
```

### GitHub Copilot CLI / VS Code

```bash
copilot plugin marketplace add spiritvan/mjoelnir-skills
copilot plugin install mjoelnir-skills@mjoelnir
```

### Gemini CLI

```bash
gemini skills install https://github.com/spiritvan/mjoelnir-skills.git --path skills/leadership
gemini skills install https://github.com/spiritvan/mjoelnir-skills.git --path skills/operations
gemini skills install https://github.com/spiritvan/mjoelnir-skills.git --path skills/engineering
```

### Antigravity (`agy`)

```bash
# From a local clone
agy plugin install /path/to/mjoelnir-skills

# Or via skills CLI
npx skills@latest add spiritvan/mjoelnir-skills -a antigravity
```

---

## Included Skills (14)

### Leadership (`skills/leadership/`)

| Skill | Purpose | Invocation |
| :--- | :--- | :--- |
| **`mjoelnir-setup`** | One-shot setup for your local gitignored leadership vault (`~/.mjoelnir/`) **plus** companion plugins `mattpocock-skills` and `pstack-claude` (install, repo config, and model routing). | Explicit (`/mjoelnir-setup`) |
| **`leader-handbook`** | Actionable engineering & lab leadership playbook: leading 15 devs, delegation, 1:1 cadence, tech-debt vs. delivery, KPI hygiene, and architectural governance. | Explicit or model-suggested |
| **`comms-digest`** | Summarize morning team, inter-team, group, and CEO emails/chats into decisions, priority shifts, risks, and a prioritized daily task list (`~/.mjoelnir/tasks/`). | Explicit or model-suggested |
| **`oem-brief`** | Track OEM/customer accounts (`~/.mjoelnir/oems/`) and generate tailored pre-meeting conversation templates from ingested comms, Jira, and lab readiness. | Explicit or model-suggested |
| **`idea-vault`** | Quick-capture ideas into deduplicated local assets (`~/.mjoelnir/assets/`) to reuse with OEMs/teammates/other teams and graduate mature patterns into new repo skills. | Explicit (`/idea-vault`) |
| **`people-compass`** | Local-only talent & 1:1 tracker: personal context, strengths/growth goals, commits/PRs, bugs, fault reports, and evidence-based evaluation prep. | Explicit (`/people-compass`) |

### Operations (`skills/operations/`)

| Skill | Purpose | Invocation |
| :--- | :--- | :--- |
| **`jira-pulse`** | Sprint/release progress reports, flow KPIs (cycle time, WIP, throughput, carryover, bug escape rate), bottleneck detection, and executive summaries. | Explicit or model-suggested |
| **`lab-ops`** | Lab operational readiness: HIL/test-bench rig health, test-queue bottlenecks, hardware-vs-software fault classification, and shift handoffs. | Explicit or model-suggested |
| **`issue-router`** | Pinpoint root ownership across teams, components, and lab rigs, and draft constructive cross-team routing & technical advice. | Explicit or model-suggested |
| **`delivery-estimator`** | Estimate effort and realistic calendar delivery dates (P50 vs. P80–P85) from workspace context, project status, lab/HIL queues, and team competencies/availability to protect OEM commitments. | Explicit or model-suggested |

### Engineering & Tooling (`skills/engineering/`)

| Skill | Purpose | Invocation |
| :--- | :--- | :--- |
| **`uml-architect`** | Explore an unfamiliar codebase and generate top-down PlantUML architecture, module, and functional detail design diagrams plus a compressed `exploration/context.md` for downstream skills (e.g., `delivery-estimator`). | Explicit or model-suggested |
| **`mcp-forge`** | Scaffold, configure, test, and extend local MCP servers (Python FastMCP or TypeScript) to connect AI agents to Jira, Confluence, Git, Teams/Outlook, or internal lab/fault APIs. | Explicit (`/mcp-forge`) |
| **`web-book-to-pdf`** | Fetch a web-based book or documentation site from a starting URL, recursively explore its full content tree in exact reading order, and export the verbatim content into a local PDF book. | Explicit or model-suggested |
| **`qnx-sdp-8`** | Knowledge base from *QNX Software Development Platform 8.0* (8 guides): microkernel architecture, IPC, resource managers, BSP/boot optimization, Screen graphics, security policies, utilities/libraries, and QNX 8.0 migration. | Explicit or model-suggested |

---

## Design Principles

1. **Zero-MCP Fallback**: Every data-driven skill (`comms-digest`, `jira-pulse`, `lab-ops`, `people-compass`, `issue-router`) auto-detects connected MCP servers/CLIs first, and gracefully falls back to pasted text, exported CSV/JSON, or local files when an MCP is not yet wired up.
2. **Privacy by Default**: Company context, rosters, 1:1 notes, and evaluations live strictly in `~/.mjoelnir/` (never inside git-tracked project repos).
3. **Zero Overlap**: Designed to sit cleanly alongside `mattpocock-skills` and `pstack-claude`.
4. **Persistent Traceability & Rolling Context**: `uml-architect` compresses repo knowledge into `./exploration/context.md`, while operational and leadership skills save dated traceability reports and bounded rolling `context.md` / `context-30d.md` summaries in `~/.mjoelnir/` so repeat runs and downstream skills reuse prior analysis instead of starting cold.

## Validation

```bash
npm run check
```

## License

MIT
