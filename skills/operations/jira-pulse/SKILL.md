---
name: jira-pulse
description: "Generate Jira sprint/release progress reports, measure flow KPIs (cycle time, WIP, throughput, carryover, bug escape), and pinpoint delivery bottlenecks."
---

# Jira Pulse

Turn Jira board/sprint/release data into clear progress reports, flow KPIs, and bottleneck diagnoses for your ~15-person team and upper management.

## Data Source Detection

1. **Vault Context**: Load `~/.mjoelnir/tooling.yaml` (Jira project keys, board IDs, team labels), `~/.mjoelnir/profile.yaml` (quarter goals), `~/.mjoelnir/reports/jira/context.md` (prior sprint trends and bottlenecks, if present), and `~/.mjoelnir/comms/context-30d.md` (recent priority shifts or untracked ticket candidates).
2. **Connected MCP / CLI**: If a Jira MCP server or `jira` CLI is available, query active sprints, recently closed sprints, and open blockers/bugs using the configured project keys.
3. **Zero-MCP Fallback**: If no Jira MCP/CLI is connected, ask for or parse a pasted Jira board summary, CSV/JSON export, or JQL output. Never fabricate ticket IDs or metrics.

## Core KPIs to Measure

Compute what the available data supports (explicitly mark any metric that cannot be computed from the provided data):

1. **Throughput & Predictability**: Completed vs. committed issues/points, **Sprint Carryover %**, and scope-change rate mid-sprint.
2. **Flow Efficiency**: **Cycle Time** (In Progress -> Done, median & P85), **WIP per Engineer** (flag if > 2 active items/person), and **Blocked/Waiting Time** (e.g., stuck in Review, QA, or Lab/HIL).
3. **Quality & Stability**: Open P0/P1 bugs, **Bug Escape Rate** (bugs found post-merge or in HIL/field vs. in-sprint), and unplanned interrupt ratio.

## Bottleneck Detection

Check for these specific patterns:
- **Review Queue Pile-up**: Many tickets in `In Review` for > 48h -> review capacity or PR size problem.
- **Lab / Verification Chokepoint**: Tickets stalled in `Ready for HIL` / `QA` -> rig contention or flaky test harness (cross-check `/lab-ops`).
- **WIP Explosion**: > 20 active tickets for 15 devs -> context switching, lack of pod focus.
- **Unresolved External Dependency**: Tickets blocked by another team -> escalate via `/issue-router`.

## Output Format

1. **Executive Progress Summary (3–5 bullets)**: Goal status (On Track / At Risk / Blocked) tied to company/release milestones.
2. **KPI Snapshot Table**: `Metric | Current | Trend / Target | Signal`.
3. **Top Bottlenecks (max 3)**: Root cause + concrete intervention (e.g., WIP cap, swarming, PR size limit, lab slot reallocation).
4. **At-Risk Tickets**: Specific ticket keys, owners, days stuck, and next action.

## Traceability & Rolling Context (`~/.mjoelnir/reports/jira/`)

Save outputs strictly in the local vault (never inside a project git repo) so future runs and downstream skills (`delivery-estimator`, `oem-brief`) do not start cold:

1. **Dated Report (`~/.mjoelnir/reports/jira/YYYY-MM-DD.md`)**: Persist the full KPI snapshot, bottlenecks, and at-risk ticket list for sprint-over-sprint traceability.
2. **Rolling Context (`~/.mjoelnir/reports/jira/context.md`)**: Update a concise summary (~100–200 lines, header `updated_at: YYYY-MM-DD`) containing a rolling 3–4 sprint KPI trend table (throughput, carryover %, median/P85 cycle time, WIP/dev, bug escape rate), active bottlenecks, and open at-risk tickets.
