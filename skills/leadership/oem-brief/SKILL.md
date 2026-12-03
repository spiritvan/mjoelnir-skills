---
name: oem-brief
description: "Track OEM/customer accounts and generate tailored pre-meeting conversation templates using ingested comms, Jira progress, and reference-lab readiness."
---

# OEM Brief

Prepare for high-stakes **OEM and customer meetings** in an Application Reference Lab, and maintain a clean local record of each OEM's stakeholders, programs, commitments, and technical pain points.

## Data Source Detection

1. **Vault Context**: Load `~/.mjoelnir/oems/<oem-slug>.md` (or `~/.mjoelnir/oems.yaml`), `~/.mjoelnir/profile.yaml`, and `~/.mjoelnir/lab.yaml`.
2. **Recent Ingested Context**: Check `~/.mjoelnir/comms/context-30d.md`, `~/.mjoelnir/tasks/YYYY-MM-DD.md`, `~/.mjoelnir/reports/jira/context.md`, `~/.mjoelnir/reports/lab/context.md`, and `~/.mjoelnir/reports/estimates/context.md` when present—plus any pasted email/Teams threads or live MCP data.
3. **Never Guess**: Only cite commitments, dates, or test results present in the vault, ingested comms, or connected MCPs. Mark unknowns as `[Verify before meeting]`.

## Modes of Use

### 1. Pre-Meeting Conversation Template (`/oem-brief prep <oem> [topic]`)
Generate a structured, ready-to-use conversation guide tailored to the attendees and ingested context:

1. **Meeting Goal & Desired Outcome**: What decision, alignment, or sign-off you need by the end of the call.
2. **Customer Pulse (from recent comms)**: What this OEM asked, praised, or escalated recently; tone/urgency signals.
3. **Agenda & Timebox**: Crisp 3–5 item agenda.
4. **Talking Points & Verified Status**:
   - Reference-lab / delivery progress (cite Jira/lab facts).
   - Demo or hardware readiness caveats (if any).
5. **Anticipated Tough Questions & Prepared Answers**: Likely pushback (timelines, fault reports, resource contention, spec gaps) with calm, factual responses.
6. **Our Asks / Dependencies on the OEM**: Hardware samples, DBC/ARXML/spec sign-offs, test vectors, or access needed from them to unblock your 15-dev team.
7. **Post-Meeting Follow-Up Skeleton**: Ready-to-fill `Decisions | Action Items (Ours vs. OEM) | Next Sync`.
8. **Traceability Snapshot**: Offer to save the prep brief to `~/.mjoelnir/oems/<oem-slug>-YYYY-MM-DD.md` and append key commitments/asks to `~/.mjoelnir/oems/<oem-slug>.md` (local vault only).

### 2. Update OEM Account Note (`/oem-brief log <oem>`)
Create or update `~/.mjoelnir/oems/<oem-slug>.md` (strictly local, never inside a project git repo) with:
- **Key Stakeholders**: Name, role, decision power, communication style.
- **Active Programs & Reference Deliverables**: Target ECU/platform, milestone dates, SLA/demo commitments.
- **Open Escalations / Faults**: Linked Jira/fault IDs and current status.
- **Meeting Log**: Dated takeaways and commitments made by both sides.
