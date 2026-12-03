import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILLS_ROOT = ROOT / "skills"


def load_skills():
    skills = {}
    for category in sorted(SKILLS_ROOT.iterdir()):
        if not category.is_dir():
            continue
        for skill_dir in sorted(category.iterdir()):
            skill_md = skill_dir / "SKILL.md"
            if skill_dir.is_dir() and skill_md.is_file():
                skills[skill_dir.name] = skill_md.read_text(encoding="utf-8")
    return skills


class TestSkillContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.skills = load_skills()

    def test_all_slash_skill_references_resolve_to_real_skills(self):
        known = set(self.skills.keys())
        # Match backticked `/skill-name` or `(/skill-name)` patterns used as skill cross-references.
        ref_pattern = re.compile(r"(?<![A-Za-z0-9_.-])/([a-z]+-[a-z-]+)\b")
        ignored_tokens = {
            "path-to",
            "skill-name",
            "server-name",
            "oem-slug",
            "task-slug",
            "asset-slug",
            "fault-report",
            "jira-api",
            "test-lab",
        }
        for skill_name, text in self.skills.items():
            # Strip fenced code blocks (bash/text snippets) so CLI flags or URLs aren't treated as skill refs.
            stripped = re.sub(r"```[\s\S]*?```", "", text)
            for match in ref_pattern.finditer(stripped):
                token = match.group(1)
                if token in ignored_tokens:
                    continue
                # Only validate tokens that appear in backticks or parens like `/skill-name` or `(/skill-name)`
                start, end = match.span()
                before = stripped[max(0, start - 1) : start]
                after = stripped[end : end + 1]
                if before in {"`", "("} and after in {"`", ")", " "}:
                    self.assertIn(
                        token,
                        known,
                        f"{skill_name}/SKILL.md references unknown skill '/{token}'",
                    )

    def test_uml_architect_plantuml_and_context_contract(self):
        uml = self.skills["uml-architect"]
        self.assertNotIn("mermaid", uml.lower(), "uml-architect should no longer reference Mermaid")
        for expected in [
            "exploration/",
            "context.md",
            "01-system-context.puml",
            "02-container-architecture.puml",
            "03-module-overview.puml",
            "modules/",
            "flows/",
            "@startuml",
            "@enduml",
            "git diff",
        ]:
            self.assertIn(expected, uml, f"uml-architect missing '{expected}'")

        for consumer in ["delivery-estimator", "issue-router"]:
            self.assertIn(
                "./exploration/context.md",
                self.skills[consumer],
                f"{consumer} must consume ./exploration/context.md",
            )

    def test_comms_digest_30d_context_producer_and_consumers(self):
        comms = self.skills["comms-digest"]
        for artifact in [
            "~/.mjoelnir/tasks/YYYY-MM-DD.md",
            "~/.mjoelnir/comms/YYYY-MM-DD.md",
            "~/.mjoelnir/comms/context-30d.md",
        ]:
            self.assertIn(artifact, comms, f"comms-digest missing '{artifact}'")

        for consumer in ["jira-pulse", "issue-router", "delivery-estimator", "oem-brief"]:
            self.assertIn(
                "~/.mjoelnir/comms/context-30d.md",
                self.skills[consumer],
                f"{consumer} must consume ~/.mjoelnir/comms/context-30d.md",
            )

    def test_reports_context_producers_and_consumers(self):
        self.assertIn("~/.mjoelnir/reports/jira/YYYY-MM-DD.md", self.skills["jira-pulse"])
        self.assertIn("~/.mjoelnir/reports/jira/context.md", self.skills["jira-pulse"])
        for consumer in ["delivery-estimator", "oem-brief"]:
            self.assertIn("~/.mjoelnir/reports/jira/context.md", self.skills[consumer])

        self.assertIn("~/.mjoelnir/reports/lab/YYYY-MM-DD.md", self.skills["lab-ops"])
        self.assertIn("~/.mjoelnir/reports/lab/context.md", self.skills["lab-ops"])
        for consumer in ["delivery-estimator", "issue-router", "oem-brief"]:
            self.assertIn("~/.mjoelnir/reports/lab/context.md", self.skills[consumer])

        self.assertIn("~/.mjoelnir/reports/routing/context.md", self.skills["issue-router"])

        est = self.skills["delivery-estimator"]
        self.assertIn("~/.mjoelnir/reports/estimates/YYYY-MM-DD-<slug>.md", est)
        self.assertIn("~/.mjoelnir/reports/estimates/context.md", est)
        self.assertIn("~/.mjoelnir/reports/estimates/context.md", self.skills["oem-brief"])
        self.assertIn("~/.mjoelnir/people/", est)
        self.assertIn("P80", est)
        self.assertIn("P50", est)

    def test_mjoelnir_setup_documents_full_vault_layout(self):
        setup = self.skills["mjoelnir-setup"]
        for entry in [
            "profile.yaml",
            "teams.yaml",
            "tooling.yaml",
            "lab.yaml",
            "oems/",
            "comms/",
            "tasks/",
            "reports/",
            "jira/",
            "lab/",
            "routing/",
            "estimates/",
            "assets/",
            "people/",
        ]:
            self.assertIn(entry, setup, f"mjoelnir-setup vault layout missing '{entry}'")


if __name__ == "__main__":
    unittest.main()
