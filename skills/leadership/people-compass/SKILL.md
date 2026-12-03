---
name: people-compass
description: "Local-only talent, 1:1, and growth tracker for your ~15 developers: personal context, strengths, commits/PRs, bugs, fault reports, and evidence-based evaluation prep."
disable-model-invocation: true
---

# People Compass

Maintain a private, local-only leadership notebook for each engineer on your team to support **1:1s, coaching, recognition, workload balance, and fair evidence-based evaluations**.

## Strict Privacy & Ethics Rules

1. **Local Vault Only**: All people files MUST live in `~/.mjoelnir/people/<handle>.md` (never inside a project repository). Refuse to write personal notes or evaluations into a git-tracked workspace.
2. **No Metric Weapons**: Never rank engineers by raw commit count, lines of code, or ticket count alone. Combine delivery/quality signals (PRs reviewed, complex bugs resolved, fault-report ownership, mentoring, design docs) with qualitative context.
3. **Fact vs. Observation**: Separate observable facts (e.g., "Led HIL triage for ECU-X fault #412", "Reviewed 18 PRs this month") from coaching hypotheses.

## Data Sources

1. **Vault**: Read `~/.mjoelnir/teams.yaml` and `~/.mjoelnir/people/<handle>.md`.
2. **Live Signals (when available)**:
   - Git log / GitHub / GitLab / Gerrit MCP or `git log --author=...` for recent commits, PRs, and review activity.
   - Jira / fault-report MCP or pasted exports for resolved bugs, fault reports, and ownership.
3. **Fallback**: Accept pasted 1:1 notes, peer feedback, or exported CSV/logs.

## Modes of Use

Infer which mode the leader needs:

- **1:1 Prep (`/people-compass prep <name>`)**: Summarize recent work, open blockers, personal/career context from their note, wins to recognize, and 2–3 tailored coaching questions.
- **Log Note (`/people-compass log <name>`)**: Append a dated entry (win, 1:1 takeaway, personal context like family/interests/career goal, or growth area) to `~/.mjoelnir/people/<handle>.md`.
- **Work & Quality Snapshot (`/people-compass snapshot <name>`)**: Correlate recent commits/PRs, bug fixes, and fault reports to spot overload, hidden heroics, or recurring quality gaps.
- **Evaluation / Calibration Prep (`/people-compass review <name>`)**: Synthesize a balanced, evidence-backed summary across **Impact & Delivery**, **Technical Craft & Quality**, **Collaboration & Mentoring**, and **Growth Trajectory**.

## Per-Person File Template (`~/.mjoelnir/people/<handle>.md`)

```markdown
# <Full Name> (@<handle>)
- **Role / Pod**:
- **Start Date / Tenure**:
- **Career Goals & Motivations**:
- **Personal Context** *(non-sensitive reminders for rapport, e.g. hobbies, timezone, preferences)*:
- **Strengths**:
- **Growth Areas**:

## Log
- YYYY-MM-DD: ...
```
