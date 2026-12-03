---
name: issue-router
description: "Pinpoint root ownership of technical or lab issues across teams and components, and draft constructive cross-team routing, escalation, and technical advice."
---

# Issue Router

When an issue, bug, or fault report crosses team boundaries—or lands on your team by mistake—quickly pinpoint **where the problem actually lives**, **which team owns it**, and **what concrete advice or evidence to send them**.

## Data Source Detection

1. **Vault Context**: Load `~/.mjoelnir/teams.yaml` (sub-teams, peer teams, component ownership), `~/.mjoelnir/lab.yaml`, and when present: `~/.mjoelnir/reports/routing/context.md` (prior ownership precedents), `~/.mjoelnir/reports/lab/context.md`, and `~/.mjoelnir/comms/context-30d.md`.
2. **Codebase & History**: If a repo is open locally, read `./exploration/context.md` first when present for component boundaries, dependency edges, and ownership, then inspect `CODEOWNERS`, recent `git log` / `git blame` on the failing component, and interface/API schemas.
3. **MCP / Pasted Evidence**: Use Jira/Git/log MCPs if available, or analyze pasted stack traces, fault reports, and log snippets.

## Triage & Routing Steps

1. **Isolate the Failing Boundary**:
   - Identify the exact symptom, component/service/ECU, interface contract (API, CAN signal, protobuf/gRPC, DB schema, config), and environment (local, CI, HIL, vehicle/prod).
2. **Determine Ownership**:
   - Map the failing boundary to a specific team/pod and explain **why** (e.g., "The timeout occurs inside `auth-gateway` before reaching `vehicle-telemetry`, and `Platform-Core` owns `auth-gateway` per `CODEOWNERS`").
   - If ownership is genuinely ambiguous or shared, name the two candidate teams and propose a 15-minute joint debug with a clear tie-breaker.
3. **Formulate Constructive Technical Advice**:
   - Give the receiving team a head start: point to the exact file/module/commit/log line, likely root cause, and a minimal workaround if your team is blocked.
   - Keep tone strictly blameless and collaborative—never finger-point.

## Output Format

1. **Root-Cause & Ownership Verdict**: `Suspected Component | Owner Team | Confidence (High/Med/Low) | Evidence`.
2. **Technical Advice for the Receiving Team**: 2–4 concrete pointers (files, logs, config, hypothesis to test first).
3. **Ready-to-Send Handoff Message**: A short, polite, high-signal message (for Jira comment, Teams, or Slack) containing the symptom, reproduction/evidence, impact on your team, and proposed next step.

## Traceability & Ownership Precedent Log (`~/.mjoelnir/reports/routing/context.md`)

Persist confirmed routing decisions strictly in `~/.mjoelnir/reports/routing/context.md` (never inside a project git repo, header `updated_at: YYYY-MM-DD`):
- Append a compact row (`Date | Issue/Fault | Component/Boundary | Owner Team | Confidence | Outcome/Correction`) for each routed issue.
- Prune resolved one-off rows older than 60 days while keeping confirmed component-to-team ownership precedents so recurring cross-team misroutes are resolved immediately on future runs.
