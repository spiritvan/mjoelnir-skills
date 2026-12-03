---
name: idea-vault
description: "Quick-capture ideas into reusable local assets (~/.mjoelnir/assets/) with deduplication so you never repeat yourself, reuse proven points with OEMs/teams, and graduate mature ideas into skills."
disable-model-invocation: true
---

# Idea Vault

Capture raw ideas, sharp explanations, and recurring talking points in seconds, turn them into **reusable local assets** (`~/.mjoelnir/assets/`), avoid repeating yourself, and eventually graduate mature assets into full `mjoelnir-skills` skills.

## Vault Layout

Store all assets strictly locally in `~/.mjoelnir/assets/` (never inside a shared project git repo):

```text
~/.mjoelnir/assets/
├── INDEX.md            # One-line summaries + tags for fast dedup & recall
├── oem/                # Reusable OEM talking points, architecture pitches, boundary explanations
├── team/               # Coaching patterns, onboarding tips, engineering standards for your ~15 devs
├── cross-team/         # Inter-team interface agreements, escalation templates, alignment notes
└── skill-candidates/   # Ideas mature enough to become a new skill in mjoelnir-skills
```

## Core Workflows

### 1. Quick Capture with Deduplication (`/idea-vault <note or idea>`)
Before creating any new asset:
1. **Search First**: Scan `~/.mjoelnir/assets/INDEX.md` and relevant subdirectories for existing notes on the same topic, keyword, or pattern.
2. **If a Match Exists**:
   - Show the existing asset path and summary.
   - Ask whether to **merge/enrich** the existing asset (appending new nuance or examples) or **skip**—never create a duplicate entry for the same idea.
3. **If New**:
   - Distill the raw thought into a clean, reusable asset file (`<slug>.md`) with: **Core Idea (2–3 sentences)**, **When to Use (OEM / Teammate / Cross-Team)**, **Ready-to-Use Phrasing / Example**, and **Tags**.
   - Update `~/.mjoelnir/assets/INDEX.md`.

### 2. Recall & Apply (`/idea-vault recall <topic or audience>`)
When preparing to talk to an **OEM**, **teammate**, or **other team**, search `~/.mjoelnir/assets/` and return the most relevant saved assets adapted to that audience so you stay consistent and never reinvent explanations you already nailed.

### 3. Graduate Idea to a Skill (`/idea-vault promote <asset-slug>`)
When an asset or recurring workflow proves valuable enough to share in `mjoelnir-skills`:
1. Check that it does not duplicate existing skills in `mjoelnir-skills`, `mattpocock-skills`, or `pstack-claude`.
2. Draft a complete `SKILL.md` + `agents/openai.yaml` in `skills/<category>/<skill-name>/` following `CLAUDE.md` authoring rules, stripping any company-specific or personal details into `~/.mjoelnir/` references.
3. Run `npm run check` (or `node scripts/check-skills.mjs`) to validate before committing.
