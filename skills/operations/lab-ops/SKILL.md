---
name: lab-ops
description: "Lab operational readiness for HIL/test benches and CI labs: rig health, test-queue bottlenecks, hardware-vs-software fault triage, and shift/lab handoffs."
---

# Lab Ops

Keep physical/HIL test benches, target ECUs/hardware rigs, and CI test labs running smoothly so ~15 developers aren't blocked waiting on hardware or chasing flaky environments.

## Data Source Detection

1. **Vault Context**: Load `~/.mjoelnir/lab.yaml` (rig names, hardware configurations, booking tools, fault-report systems), `~/.mjoelnir/teams.yaml`, and `~/.mjoelnir/reports/lab/context.md` (if present, to carry forward current rig baselines, active incidents, and recurring bottlenecks).
2. **Connected MCP / CLI**: Query lab monitoring, CI runner status, or internal fault-report MCPs/APIs if configured.
3. **Zero-MCP Fallback**: Accept pasted lab logs, test-run summaries, fault reports, or rig-status notes.

## Operational Workflows

Infer which workflow the leader needs:

### 1. Lab Readiness & Bottleneck Check
- Audit rig availability (`Online`, `Degraded`, `Blocked/Maintenance`, `Booked`).
- Measure test-queue wait time and identify which rig or hardware variant is the chokepoint.
- Recommend schedule optimizations (e.g., smoke tests on virtual/SIL vs. full HIL, overnight regression batching, splitting shared bench time across pods).

### 2. Hardware vs. Software Fault Triage
When a lab test run fails or a fault report arrives, separate the signal cleanly before paging a dev team:
- **Environment / Rig Issue**: Power supply, cabling, CAN/Ethernet bus drop, stale flash image, thermal/sensor calibration, lab network.
- **Test Harness / Flakiness**: Timing race in test script, setup/teardown leak, mock mismatch.
- **Product Software / Firmware Bug**: Deterministic failure reproduced across rigs or bisected to a recent commit/PR.
- Produce a crisp **Fault Triage Card** with reproduction steps, logs/artifacts needed, and recommended team routing (`/issue-router`).

### 3. Lab Shift / Maintenance Handoff
Generate a concise handoff note covering:
- Active rigs & current software/firmware baselines flashed.
- Open lab incidents or degraded hardware.
- Priority test runs queued for next shift/day.

### 4. OEM Demo & Reference-Drop Readiness
Before an OEM visit, customer demo, or reference-software release:
- Verify pinned software/firmware baseline, reproducible demo script, and a tested fallback image/recording.
- Confirm hardware availability (dedicated demo rig vs. shared dev bench) and log known caveats for `/oem-brief`.

## Output Format

Keep it operational and scannable:
- **Rig Status Table**: `Rig / Bench | Baseline | Status | Blocker / Next Action`.
- **Top Lab Bottleneck & Fix**.
- **Fault Triage / Handoff Summary** (when applicable).

## Traceability & Rolling Context (`~/.mjoelnir/reports/lab/`)

Persist lab reports strictly in `~/.mjoelnir/reports/lab/` (never inside a project git repo) so subsequent `lab-ops`, `delivery-estimator`, `issue-router`, and `oem-brief` runs inherit live rig reality:

1. **Dated Report (`~/.mjoelnir/reports/lab/YYYY-MM-DD.md`)**: Save readiness audits, fault triage cards, or shift handoffs for auditability.
2. **Rolling Context (`~/.mjoelnir/reports/lab/context.md`)**: Update a compact state summary (~100–200 lines, header `updated_at: YYYY-MM-DD`) holding live rig status/baselines, current test-queue wait/bottlenecks, recurring hardware/harness flakiness (last 14–30 days), and OEM demo readiness caveats.
