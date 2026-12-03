import { existsSync, readFileSync, readdirSync } from "node:fs";
import { basename, join, relative } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("..", import.meta.url));
const failures = [];

function* walkSkillDirs(dir) {
  for (const entry of readdirSync(dir, { withFileTypes: true })) {
    if (!entry.isDirectory()) continue;
    const fullPath = join(dir, entry.name);
    if (existsSync(join(fullPath, "SKILL.md"))) {
      yield fullPath;
    } else if (entry.name !== "agents") {
      yield* walkSkillDirs(fullPath);
    }
  }
}

function parseSimpleFrontmatter(raw) {
  const match = raw.match(/^---\r?\n([\s\S]*?)\r?\n---/);
  if (!match) return null;
  const data = {};
  for (const line of match[1].split(/\r?\n/)) {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) continue;
    const sep = trimmed.indexOf(":");
    if (sep === -1) return { error: `invalid frontmatter line: ${trimmed}` };
    const key = trimmed.slice(0, sep).trim();
    let val = trimmed.slice(sep + 1).trim();
    if (
      (val.startsWith('"') && val.endsWith('"')) ||
      (val.startsWith("'") && val.endsWith("'"))
    ) {
      val = val.slice(1, -1);
    }
    data[key] = val;
  }
  return { data };
}

const jsonFiles = [
  ".claude-plugin/plugin.json",
  ".claude-plugin/marketplace.json",
  ".agents/plugins/marketplace.json",
  ".antigravity-plugin/plugin.json",
  "package.json",
];

const manifestPathsToCheck = [
  ".claude-plugin/plugin.json",
  ".antigravity-plugin/plugin.json",
];

const parsedManifests = {};
for (const relPath of jsonFiles) {
  const fullPath = join(root, relPath);
  if (!existsSync(fullPath)) {
    failures.push(`${relPath}: missing manifest file`);
    continue;
  }
  try {
    parsedManifests[relPath] = JSON.parse(readFileSync(fullPath, "utf8"));
  } catch (err) {
    failures.push(`${relPath}: invalid JSON (${err.message})`);
  }
}

const discoveredSkills = new Set();

for (const skillDir of walkSkillDirs(join(root, "skills"))) {
  const relDir = "./" + relative(root, skillDir).replaceAll("\\", "/");
  discoveredSkills.add(relDir);
  const expectedName = basename(skillDir);

  const skillFile = join(skillDir, "SKILL.md");
  const parsed = parseSimpleFrontmatter(readFileSync(skillFile, "utf8"));
  if (!parsed) {
    failures.push(`${relDir}/SKILL.md: missing YAML frontmatter block`);
    continue;
  }
  if (parsed.error) {
    failures.push(`${relDir}/SKILL.md: ${parsed.error}`);
    continue;
  }

  const { name, description } = parsed.data;
  if (!name || name !== expectedName) {
    failures.push(
      `${relDir}/SKILL.md: \`name\` (${name ?? "missing"}) must match directory name (${expectedName})`,
    );
  }
  if (!description || description.trim() === "") {
    failures.push(`${relDir}/SKILL.md: missing \`description\``);
  }

  const openaiFile = join(skillDir, "agents", "openai.yaml");
  if (!existsSync(openaiFile)) {
    failures.push(`${relDir}: missing agents/openai.yaml`);
    continue;
  }

  const openaiText = readFileSync(openaiFile, "utf8");
  for (const field of ["display_name:", "short_description:", "allow_implicit_invocation:"]) {
    if (!openaiText.includes(field)) {
      failures.push(`${relDir}/agents/openai.yaml: missing \`${field.slice(0, -1)}\``);
    }
  }

  const disabledInSkill = parsed.data["disable-model-invocation"] === "true";
  const allowImplicitFalse = /allow_implicit_invocation:\s*false/.test(openaiText);
  if (disabledInSkill !== allowImplicitFalse) {
    failures.push(
      `${relDir}: mismatch between SKILL.md disable-model-invocation (${disabledInSkill}) and agents/openai.yaml allow_implicit_invocation (${!allowImplicitFalse})`,
    );
  }
}

for (const relPath of manifestPathsToCheck) {
  const pluginManifest = parsedManifests[relPath];
  if (pluginManifest && Array.isArray(pluginManifest.skills)) {
    const listed = new Set(pluginManifest.skills);
    for (const s of listed) {
      if (!discoveredSkills.has(s)) {
        failures.push(`${relPath}: listed skill does not exist: ${s}`);
      }
    }
    for (const s of discoveredSkills) {
      if (!listed.has(s)) {
        failures.push(`${relPath}: missing skill from manifest: ${s}`);
      }
    }
  }
}

if (failures.length > 0) {
  console.error(failures.join("\n"));
  console.error(`\n${failures.length} skill validation error(s).`);
  process.exit(1);
}

console.log(`Validated ${discoveredSkills.size} skills and ${jsonFiles.length} manifests.`);
