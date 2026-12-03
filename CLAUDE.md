# mjoelnir-skills

Agent skills for engineering team leaders and lab operational leaders (~15-developer scale).

## Repo Structure

- `skills/leadership/` — onboarding, leadership handbook, comms digests, people & 1:1 coaching
- `skills/operations/` — Jira progress & KPIs, HIL/lab operations, cross-team issue routing, delivery estimation
- `skills/engineering/` — PlantUML codebase exploration, local MCP server scaffolding
- `.claude-plugin/` — Claude Code plugin & marketplace manifests
- `.agents/plugins/` — Codex plugin marketplace manifest
- `.antigravity-plugin/` — Antigravity plugin manifest
- `scripts/check-skills.mjs` — frontmatter, `agents/openai.yaml`, and manifest consistency validator

## Authoring Rules

1. Every skill lives in `skills/<category>/<skill-name>/` with a `SKILL.md` and `agents/openai.yaml`.
2. `SKILL.md` frontmatter requires `name` (matching directory name) and `description` (quoted if it contains `: `).
3. State-mutating or sensitive skills (`mjoelnir-setup`, `people-compass`, `mcp-forge`) must set `disable-model-invocation: true` in `SKILL.md` and `allow_implicit_invocation: false` in `agents/openai.yaml`.
4. Never commit company-internal secrets, real employee evaluations, or live Jira/API tokens. Company-specific context belongs in the local gitignored vault (`~/.mjoelnir/`).
5. Avoid duplicating skills already provided by `mattpocock-skills` or `pstack-claude`.
6. Run `npm run check` (`node scripts/check-skills.mjs`) before committing.
