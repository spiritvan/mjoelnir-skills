import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

MANIFEST_FILES = [
    ".claude-plugin/plugin.json",
    ".claude-plugin/marketplace.json",
    ".agents/plugins/marketplace.json",
    ".antigravity-plugin/plugin.json",
    "package.json",
]

SENSITIVE_SKILLS = {
    "mjoelnir-setup",
    "people-compass",
    "mcp-forge",
    "idea-vault",
}

SECRET_PATTERNS = [
    re.compile(r"\bghp_[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"),
    re.compile(r"Bearer\s+[A-Za-z0-9._-]{20,}"),
]


def discover_skill_dirs():
    skills_root = ROOT / "skills"
    found = []
    for category_dir in sorted(skills_root.iterdir()):
        if not category_dir.is_dir():
            continue
        for skill_dir in sorted(category_dir.iterdir()):
            if skill_dir.is_dir() and (skill_dir / "SKILL.md").exists():
                found.append(skill_dir)
    return found


def parse_frontmatter(raw: str):
    match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---", raw)
    if not match:
        return None
    data = {}
    for line in re.split(r"\r?\n", match.group(1)):
        trimmed = line.strip()
        if not trimmed or trimmed.startswith("#"):
            continue
        if ":" not in trimmed:
            raise AssertionError(f"Invalid frontmatter line: {trimmed}")
        key, val = trimmed.split(":", 1)
        key, val = key.strip(), val.strip()
        if (val.startswith('"') and val.endswith('"')) or (
            val.startswith("'") and val.endswith("'")
        ):
            val = val[1:-1]
        data[key] = val
    return data


class TestManifestsAndStructure(unittest.TestCase):
    def test_all_manifests_exist_and_parse(self):
        for rel in MANIFEST_FILES:
            path = ROOT / rel
            self.assertTrue(path.is_file(), f"Missing manifest: {rel}")
            with path.open("r", encoding="utf-8") as fh:
                parsed = json.load(fh)
            self.assertIsInstance(parsed, dict, f"Manifest {rel} must be a JSON object")

    def test_plugin_manifests_match_discovered_skills(self):
        discovered = {
            "./" + d.relative_to(ROOT).as_posix() for d in discover_skill_dirs()
        }
        self.assertEqual(len(discovered), 12)

        for rel in [".claude-plugin/plugin.json", ".antigravity-plugin/plugin.json"]:
            manifest = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            listed = set(manifest.get("skills", []))
            self.assertEqual(
                listed,
                discovered,
                f"{rel} skills list out of sync with skills/ directory",
            )

    def test_each_skill_frontmatter_and_openai_yaml(self):
        for skill_dir in discover_skill_dirs():
            rel = skill_dir.relative_to(ROOT).as_posix()
            skill_md = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
            fm = parse_frontmatter(skill_md)
            self.assertIsNotNone(fm, f"{rel}/SKILL.md missing YAML frontmatter")
            self.assertEqual(fm.get("name"), skill_dir.name, f"{rel} name mismatch")
            self.assertTrue(
                fm.get("description", "").strip(), f"{rel} missing description"
            )

            openai_path = skill_dir / "agents" / "openai.yaml"
            self.assertTrue(openai_path.is_file(), f"{rel} missing agents/openai.yaml")
            openai_text = openai_path.read_text(encoding="utf-8")
            for required_key in [
                "display_name:",
                "short_description:",
                "allow_implicit_invocation:",
            ]:
                self.assertIn(
                    required_key, openai_text, f"{rel}/agents/openai.yaml missing {required_key}"
                )

            disabled = fm.get("disable-model-invocation") == "true"
            allow_false = bool(
                re.search(r"allow_implicit_invocation:\s*false", openai_text)
            )
            self.assertEqual(
                disabled,
                allow_false,
                f"{rel}: disable-model-invocation ({disabled}) != allow_implicit_invocation=false ({allow_false})",
            )

            if skill_dir.name in SENSITIVE_SKILLS:
                self.assertTrue(
                    disabled,
                    f"{rel}: sensitive/mutating skill must set disable-model-invocation: true",
                )

    def test_readme_lists_all_skills_and_exact_count(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        discovered_names = {d.name for d in discover_skill_dirs()}

        count_match = re.search(r"## Included Skills \((\d+)\)", readme)
        self.assertIsNotNone(count_match, "README.md missing '## Included Skills (N)'")
        self.assertEqual(int(count_match.group(1)), len(discovered_names))

        for name in discovered_names:
            self.assertIn(
                f"`{name}`",
                readme,
                f"README.md missing skill table entry for '{name}'",
            )

    def test_no_hardcoded_secrets_and_vault_privacy_rules(self):
        for path in list((ROOT / "skills").rglob("*.md")) + [
            ROOT / rel for rel in MANIFEST_FILES
        ]:
            content = path.read_text(encoding="utf-8")
            for pattern in SECRET_PATTERNS:
                self.assertIsNone(
                    pattern.search(content),
                    f"Potential secret literal matched {pattern.pattern} in {path}",
                )

        for skill_dir in discover_skill_dirs():
            text = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
            if "~/.mjoelnir/" in text and any(
                verb in text.lower() for verb in ["save", "create", "update", "append", "persist", "store"]
            ):
                if skill_dir.name in {
                    "mjoelnir-setup",
                    "comms-digest",
                    "oem-brief",
                    "idea-vault",
                    "people-compass",
                    "jira-pulse",
                    "lab-ops",
                    "issue-router",
                    "delivery-estimator",
                }:
                    self.assertIn(
                        "git",
                        text.lower(),
                        f"{skill_dir.name} writes to ~/.mjoelnir/ and should warn against committing into a project git repo",
                    )

    def test_agy_plugin_validate_when_installed(self):
        agy_bin = shutil.which("agy")
        if not agy_bin:
            self.skipTest("agy CLI not installed in this environment")
        result = subprocess.run(
            [agy_bin, "plugin", "validate", "."],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            result.returncode,
            0,
            f"agy plugin validate failed:\n{result.stdout}\n{result.stderr}",
        )


if __name__ == "__main__":
    unittest.main()
