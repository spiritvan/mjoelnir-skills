---
name: mjoelnir-setup
description: "One-shot setup for your leadership vault (~/.mjoelnir/) plus companion plugins mattpocock-skills and pstack-claude (install, repo config, and model routing)."
disable-model-invocation: true
---

# Mjoelnir Setup

Initialize or refresh your local, private leadership vault at `~/.mjoelnir/` **and** optionally set up your companion engineering plugins (`mattpocock-skills` and `pstack-claude`) in one shot.

## Privacy Guardrail

- **NEVER** store `~/.mjoelnir/` inside a shared or public git repository.
- Always verify that `~/.mjoelnir/` is outside any git working tree, or explicitly ignored in `.gitignore`.
- Never store raw API tokens or passwords in markdown files; reference environment variable names (e.g. `JIRA_API_TOKEN`) instead.

## Step 1: Companion Plugins Check (`mattpocock-skills` & `pstack-claude`)

Check which companion plugins are already installed in the current runtime (look for `setup-matt-pocock-skills` and `setup-pstack` in available skills or plugin directories).

If either is missing, offer to install them (or print the exact one-liner for the user's CLI):

- **Universal (`npx skills`)**:
  ```bash
  npx skills@latest add mattpocock/skills
  npx open-pstack
  ```
- **Claude Code**:
  ```bash
  claude plugin install mattpocock-skills@claude-plugins-official
  claude plugin marketplace add michael-denyer/pstack-claude && claude plugin install pstack@pstack-claude
  ```
- **OpenAI Codex**:
  ```bash
  codex plugin marketplace add mattpocock/skills && codex plugin add mattpocock-skills@mattpocock
  codex plugin marketplace add michael-denyer/pstack-claude && codex plugin add pstack@pstack-claude
  ```
- **GitHub Copilot CLI / VS Code**:
  ```bash
  copilot plugin marketplace add mattpocock/skills && copilot plugin install mattpocock-skills@mattpocock
  copilot plugin marketplace add michael-denyer/pstack-claude && copilot plugin install pstack@pstack-claude
  ```
- **Gemini CLI**:
  ```bash
  gemini skills install https://github.com/mattpocock/skills.git --path skills/engineering
  gemini skills install https://github.com/mattpocock/skills.git --path skills/productivity
  npx open-pstack
  ```

## Step 2: Mjoelnir Vault Layout

Create `~/.mjoelnir/` with this structure:

```text
~/.mjoelnir/
├── profile.yaml        # Company/org context, CEO direction, current quarter OKRs
├── teams.yaml          # ~15-dev roster, sub-teams/squads, tech leads, ownership areas
├── tooling.yaml        # Jira project keys, Confluence spaces, Git repos, chat channels, MCP status
├── lab.yaml            # HIL/test benches, target ECUs/hardware, booking & fault-report systems
├── oems/               # Per-OEM/customer stakeholder, prep snapshots & program notes (used by oem-brief)
├── comms/              # Dated comms digests + rolling context-30d.md (used by comms-digest & downstream skills)
├── tasks/              # Daily morning task lists (used by comms-digest)
├── reports/            # Traceability reports & rolling context.md per domain:
│   ├── jira/           # Sprint/KPI reports & context.md (used by jira-pulse & delivery-estimator)
│   ├── lab/            # HIL/lab readiness reports & context.md (used by lab-ops & delivery-estimator)
│   ├── routing/        # Ownership precedent log context.md (used by issue-router)
│   └── estimates/      # Ticket/OEM estimates & calibration context.md (used by delivery-estimator)
├── assets/             # Deduplicated ideas & reusable communication assets (used by idea-vault)
└── people/             # Per-engineer local coaching & 1:1 notes (used by people-compass)
```

## Step 3: Leadership Interview

Ask the leader only for what isn't already in `~/.mjoelnir/` (if re-running, show existing values and ask what changed):

1. **Org & Direction**: Company/unit name, your role (Team Lead / Lab Operational Lead), CEO/executive priorities for this quarter, and key inter-team dependencies.
2. **Team Roster (~15 devs)**: Names/handles, sub-teams or pods, primary domains/components, and who acts as tech lead or domain expert for each area.
3. **Engineering Tooling**: Git host & repo URLs/paths, Jira project keys & board IDs, Confluence spaces, chat/email platforms (Teams/Slack/Outlook), and which MCP servers are already connected.
4. **Lab & Operations (if applicable)**: Physical/HIL test rigs, target hardware/vehicles, CI/test-lab runners, and where fault reports are logged.
5. **OEMs & Key Customers (if applicable)**: OEM partners/customers you work with, key contacts, active reference-lab deliverables, and recurring syncs.

Write/update the YAML files in `~/.mjoelnir/`.

## Step 4: Chain Companion Setup (One-Shot)

After `~/.mjoelnir/` is saved, ask if the user wants to finish configuring the companion plugins in this session:

1. **`mattpocock-skills` (`setup-matt-pocock-skills`)**: If inside a git repository and `setup-matt-pocock-skills` is available, run its flow to configure `docs/agents/issue-tracker.md`, triage label vocabulary, and `GLOSSARY.md` / ADR layout.
2. **`pstack-claude` (`setup-pstack`)**: If `setup-pstack` is available, run its flow to configure the runtime's `pstack-models.md` role-to-model override sheet and `session hook` preference.

## Output

Print a concise summary of:
1. `~/.mjoelnir/` files created/updated.
2. Status of `mattpocock-skills` and `pstack-claude` (installed & configured, or next command to run).
3. Any missing MCP connections (suggesting `/mcp-forge` if they want to wire up Jira, Git, Teams, or an internal fault-report API next).
