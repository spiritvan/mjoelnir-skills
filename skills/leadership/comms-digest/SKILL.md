---
name: comms-digest
description: "Summarize morning team, inter-team, group, and CEO emails/chats into decisions, priority shifts, cross-team dependencies, and a prioritized personal daily task list."
---

# Comms Digest

Turn high-volume morning emails, Microsoft Teams / Slack threads, meeting notes, and CEO/executive announcements into an actionable leadership brief **and a prioritized personal task list** so you can start your day without dropping anything important.

## Data Source Detection

1. **Vault Context**: Load `~/.mjoelnir/profile.yaml`, `~/.mjoelnir/teams.yaml`, the most recent file in `~/.mjoelnir/tasks/` (to carry over unfinished `- [ ]` tasks), and `~/.mjoelnir/comms/context-30d.md` (if present, to build incrementally on the last 30 days of decisions, shifts, and open threads).
2. **Connected MCP / CLI**: If Outlook/Graph, Gmail, Teams, or Slack MCP tools are available and the user asks to pull recent messages/channels, fetch the requested timeframe/channels.
3. **Zero-MCP Fallback**: If no comms MCP is connected, process whatever text, exported `.eml`/`.txt`/`.md`/`.json` files, or pasted threads the user provides. Never invent missing messages.

## Synthesis Framework

Classify and distill the input across four layers (skip empty layers):

1. **Executive / CEO Direction**: Strategic shifts, new deadlines, budget/headcount signals, or company-wide themes. Flag anything that conflicts with current team commitments.
2. **Inter-Team & Cross-Group**: Interface changes, API/hardware schedule slips, shared lab/HIL contention, or asks from other teams.
3. **OEM & Customer Signals**: Feedback, escalations, spec changes, or upcoming meetings from OEMs/customers (suggest `/oem-brief` if an important customer sync is coming up).
4. **Within-Team Pulse**: Technical blockers, architectural debates, morale/friction signals, and wins worth recognizing.
5. **Decisions & Action Items**:
   - **Decisions Made** (who, what, impact)
   - **Open Questions / Escalations** (what needs your call or follow-up)
   - **Your Action Items** (owner = you or delegated to a specific pod/lead, with suggested deadline)

## Morning Task Creation (`~/.mjoelnir/tasks/YYYY-MM-DD.md`)

After digesting the morning comms, **create/update today's local task file** at `~/.mjoelnir/tasks/YYYY-MM-DD.md` (strictly local, never inside a project git repo):

1. **Carry Over Unfinished Tasks**: Scan the latest prior file in `~/.mjoelnir/tasks/` for unchecked `- [ ]` items and include them under `## Carryover` so nothing slips between days.
2. **Prioritize Today's Tasks**:
   - **Must Do Today (P0)**: Critical decisions, CEO/executive asks, and unblocking your ~15 devs or HIL/lab rigs.
   - **Follow-Ups & Delegations (P1)**: Items to hand off to a pod/tech lead, check in 1:1 (`/people-compass`), or route via `/issue-router`.
   - **Quick Wins & Replies (<10 min)**: Short messages or approvals you can clear immediately.
3. **Optional External Sync**: If a personal task/Jira/Todo MCP is connected, ask before pushing items externally; keep `~/.mjoelnir/tasks/YYYY-MM-DD.md` as the fast local source of truth.

## Rolling 30-Day Context & Traceability (`~/.mjoelnir/comms/`)

Persist both the daily digest and a rolling 30-day compressed memory strictly in `~/.mjoelnir/comms/` (never inside a project git repo):

1. **Dated Digest (`~/.mjoelnir/comms/YYYY-MM-DD.md`)**: Save today's distilled decisions, cross-team updates, OEM signals, and source links for audit/traceability.
2. **Rolling 30-Day Context (`~/.mjoelnir/comms/context-30d.md`)**: Update in place (~120–250 lines max, header `updated_at: YYYY-MM-DD`), pruning resolved items older than 30 days while retaining:
   - **Active Decisions & Priority Shifts**: Date, decision owner, and impact on sprint/quarter goals.
   - **Open Cross-Team & OEM Commitments / Asks**: Source thread, stakeholder/OEM, deadline, and current status.
   - **Ticket-Breakdown Candidates**: Untracked requests, scope changes, or bugs surfaced in comms that need Jira tickets or `/delivery-estimator` sizing.
   - **Recurring Themes & Escalations**: Unresolved blockers carried across multiple days.
   Downstream skills (`delivery-estimator`, `oem-brief`, `jira-pulse`, `issue-router`) read `context-30d.md` directly so you never re-explain recent comms context.

## Output Format

Keep the digest scannable in under 2 minutes:
- **TL;DR (3 bullets max)**: The most consequential shifts.
- **Priority / Scope Impact**: Any conflict with current sprint/quarter goals.
- **Today's Task List** (saved to `~/.mjoelnir/tasks/YYYY-MM-DD.md`): Checkbox list grouped by P0 / P1 / Quick Wins / Carryover, with source context and suggested owner/delegate.
- **30-Day Context Update** (saved to `~/.mjoelnir/comms/YYYY-MM-DD.md` and `~/.mjoelnir/comms/context-30d.md`): Summary of new decisions, ticket candidates, or resolved items pruned.
- **Suggested Replies / Announcements** (only if a response or team broadcast is clearly needed).
