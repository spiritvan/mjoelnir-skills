---
name: delivery-estimator
description: "Estimate effort and realistic calendar delivery dates for tickets, tasks, feature requests, and bug fixes using workspace context, project status, lab/HIL queues, and developer competencies/availability to protect OEM commitments."
---

# Delivery Estimator

Produce grounded effort ranges and realistic calendar delivery dates (**P50 internal target** vs. **P80–P85 OEM commitment**) for tickets, tasks, feature requests, and bug fixes so engineering leaders keep commitments with OEMs and avoid over-promising.

## Data Sources & Zero-MCP Fallback

1. **Workspace Context**: Read `./exploration/context.md` first when present (check `git_commit` / `generated_at` against recent `git log` for freshness) to get system architecture, module coupling, blast radius, test/HIL hotspots, and owners—then drill only into the specific source files or `exploration/*.puml` diagrams for the affected modules. If `exploration/context.md` is absent on an unfamiliar repo, inspect touched modules directly and suggest running `/uml-architect` to generate it for future estimates.
2. **Vault & Project Status**: Load `~/.mjoelnir/profile.yaml`, `~/.mjoelnir/tooling.yaml`, `~/.mjoelnir/teams.yaml`, `~/.mjoelnir/lab.yaml`, and `~/.mjoelnir/oems/` when present. Read rolling context files first when available: `~/.mjoelnir/comms/context-30d.md` (recent asks/priority shifts), `~/.mjoelnir/reports/jira/context.md` (observed throughput, carryover %, WIP), `~/.mjoelnir/reports/lab/context.md` (HIL/rig queue lag), and `~/.mjoelnir/reports/estimates/context.md` (active commitments & past calibration). Query connected Jira/Git MCP or CLI for live sprint WIP and P0/P1 fires; otherwise parse pasted ticket/board context.
3. **Competencies & Availability**: Read domain ownership from `~/.mjoelnir/teams.yaml` and optional familiarity/strengths from `~/.mjoelnir/people/<handle>.md`, plus user-provided PTO, on-call, or allocation %.
4. **Privacy & Honesty Guardrails**: Never leak private 1:1 or personal notes from `~/.mjoelnir/people/` into OEM-facing wording or git-tracked files. Mark missing inputs (unknown root cause, unconfirmed availability, missing OEM specs) as explicit `[Assumption]` items rather than guessing silently.

## Estimation Workflow

1. **Clarify Scope & Classify Work**:
   - Classify each item (`Bug Fix`, `Feature / Request`, `Tech Task / Refactor`, or `Integration / HIL`) and inspect the relevant workspace files.
   - If a bug lacks a confirmed root cause or reproducible test case, flag **Timebox Spike First** (e.g., 0.5–2 days) before offering a firm OEM date.
   - **Done when**: Affected components, dependencies, and unknown root causes are explicitly listed.
2. **Decompose into Phases (3-Point O / M / P)**:
   - Estimate **Optimistic (O)**, **Most Likely (M)**, and **Pessimistic (P)** effort in person-days (or hours for <1 day items) across: Discovery/Repro, Design/Spec Alignment, Implementation & Tests, Code Review & Rework, and QA/HIL/Release Verification.
   - Compute expected effort `E = (O + 4M + P) / 6` and spread `SD = (P - O) / 6`.
   - **Done when**: Every phase has O / M / P bounds and explicit unknowns.
3. **Apply Reality Multipliers**:
   - **Competency / Familiarity**: Domain owner (`1.0x`), experienced in repo / new to module (`1.25–1.5x`), ramp-up / unfamiliar stack (`1.5–2.0x`).
   - **Uncertainty / Bug-Fix Risk**: Intermittent, concurrency, or hardware/HIL-dependent defects carry wider `P` bounds or require a discovery spike.
   - **Done when**: Adjusted effort reflects the actual candidate assignee(s) and technical risk.
4. **Convert Effort to Calendar Date (Anti-Over-Promise)**:
   - Factor in **effective focus capacity** (default 60–70% of nominal workdays after meetings, reviews, and interrupts, or observed Jira throughput/carryover from `/jira-pulse`).
   - Add **queue & dependency lag**: current WIP ahead of the assignee, PTO/holidays, PR review wait, cross-team blockers (`/issue-router`), and HIL/lab rig contention (`/lab-ops`).
   - Output two dates: **Internal Target (P50)** (`E` + normal queue) and **Recommended OEM Commitment (P80–P85)** (`E + 1.0–1.5 * SD` + realistic queue/dependency buffer). Never commit P50 externally.
   - **Done when**: Both P50 and P80–P85 calendar dates are backed by explicit capacity and queue math.

## Output Format

1. **Commitment Verdict**: `Safe to Commit` / `Commit with Conditions` / `Timebox Spike First` / `Do Not Commit (De-scope or Defer)`, plus **Effort Range (O / M / P)**, **Internal Target (P50)**, and **Recommended OEM Commitment (P80–P85)**.
2. **Breakdown Table**: `Workstream / Phase | Owner Fit | O / M / P | Confidence | Key Unknowns`.
3. **Project & Capacity Reality Check**: Active WIP/project status impact, developer competency & availability assumptions, and lab/HIL or external dependencies driving calendar lag.
4. **Tradeoff Options (if requested date is tighter than P80)**: Concrete levers—scope cut (MVP vs. full), reprioritizing/pausing an existing item (naming what slips), reassignment/pairing, or proposing a timeboxed investigation spike first.
5. **OEM-Safe Commitment Wording**: 2–3 factual sentences ready for email/Teams/OEM sync stating scope, target date, and OEM dependencies (free of internal people notes).

## Traceability & Calibration Log (`~/.mjoelnir/reports/estimates/`)

Save estimates strictly in `~/.mjoelnir/reports/estimates/` (never inside a project git repo, and omit private 1:1 notes from `~/.mjoelnir/people/`):

1. **Dated Estimate (`~/.mjoelnir/reports/estimates/YYYY-MM-DD-<slug>.md`)**: Save the breakdown, assumptions, P50/P80 dates, and OEM-safe wording for commitment traceability.
2. **Rolling Commitment & Calibration Context (`~/.mjoelnir/reports/estimates/context.md`)**: Update a concise index (~100–200 lines, header `updated_at: YYYY-MM-DD`) tracking active OEM commitments (`Item | OEM | P50 | P80 | Assumptions | Status`) and a **Calibration Log** (`Estimated vs. Actual` once items complete) so future estimates self-correct bias and avoid double-booking committed capacity.
