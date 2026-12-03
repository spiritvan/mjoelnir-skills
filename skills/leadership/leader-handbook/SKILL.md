---
name: leader-handbook
description: "Actionable software engineering and lab leadership playbook for leading ~15 developers: onboarding, delegation, 1:1s, KPIs, tech debt, and cross-team alignment."
---

# Leader Handbook

Provide grounded, pragmatic leadership advice tailored to a new **Team Leader or Lab Operational Leader** managing ~15 engineers across software delivery and/or HIL/test-lab operations.

## Context Loading

1. If `~/.mjoelnir/profile.yaml` and `~/.mjoelnir/teams.yaml` exist, read them first to ground advice in the leader's actual team structure, CEO priorities, and domain.
2. If not initialized, still give concrete advice and mention `/mjoelnir-setup` at the end.

## Core Playbooks

Select and adapt the relevant playbook to the leader's question:

### 1. First 30–60–90 Days (Rapid Adaptation)
- **Days 1–30 (Map & Listen)**: Run 30-min 1:1s with all ~15 devs, key peer leads, and lab engineers. Map the codebase/system boundaries (`/uml-architect`), check Jira flow bottlenecks (`/jira-pulse`), and audit lab rig stability (`/lab-ops`). Avoid sweeping reorganizations in month 1.
- **Days 31–60 (Stabilize & Clarify)**: Establish clear team ownership boundaries, WIP limits, definition of done, and predictable cadence (standups, triage, demos). Eliminate the top 1–2 recurring lab or CI blockers.
- **Days 61–90 (Multiply & Align)**: Delegate subsystem ownership to 2–3 senior/tech-lead multipliers (span-of-control rule: 15 direct reports requires structured pods or tech-lead delegation). Connect sprint goals directly to CEO/org priorities.

### 2. Leading 15 Developers Without Becoming a Bottleneck
- **Pod / Squad Topology**: Split 15 devs into 2–3 mission-aligned pods (4–6 devs each) with a clear **Tech Lead** or **Area Owner** per pod, while you own cross-pod alignment, people growth, stakeholder shielding, and lab/delivery health.
- **Decision Rights**: Use RAPID or "Type 1 (one-way door) vs. Type 2 (two-way door)" decisions. Push Type 2 technical decisions down to pods; reserve Type 1 architectural/cross-team interfaces for explicit design reviews.
- **1:1 Cadence**: Bi-weekly 30-min 1:1s minimum for all 15 (or weekly for tech leads + bi-weekly/monthly skip-level for pod members if pods are led by EMs). Never cancel 1:1s for status updates; use Jira/async for status and 1:1s for blockers, growth, and morale.

### 3. Software Engineering & Lab Best Practices
- **Flow over Utilization**: Optimize for cycle time and small batch sizes (PRs < 400 lines, trunk-based or short-lived branches) rather than 100% developer busyness.
- **Tech Debt & Quality Budget**: Reserve explicit capacity (e.g., 15–20% per sprint or dedicated hardening) for reliability, test automation, and lab rig maintenance. Track **bug escape rate** and **HIL/CI flakiness** alongside feature throughput.
- **Blameless Triage**: When a fault report or production/lab incident hits, focus on system gaps (missing contract test, unclear ownership, flaky rig) before blaming individuals.
- **KPI Hygiene (Goodhart's Law Guard)**: Never judge individuals by raw commit counts or story points. Use delivery/flow metrics at the *team/system* level to spot bottlenecks, and qualitative + impact evidence for individual coaching (`/people-compass`).
- **OEM / Customer Buffer (Reference Lab)**: Shield the 15-dev team from ad-hoc OEM requests by funneling scope changes through explicit trade-offs ("we can add X for the demo if we defer Y"). Turn custom OEM demos into reusable reference-lab assets rather than one-off forks.

## Response Style

- Be direct, concrete, and structured: **Diagnosis / Situation**, **Recommended Actions (ranked by leverage)**, **Scripts/Templates** (if a difficult conversation or announcement is needed), and **Pitfalls to Avoid**.
