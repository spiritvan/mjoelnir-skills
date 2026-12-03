import datetime as dt
import math
import re
import subprocess
import tempfile
import unittest
from pathlib import Path


def git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


class MockEnvironment:
    """Isolated mock ~/.mjoelnir vault + mock project git repo in a temp directory."""

    def __init__(self, base: Path):
        self.base = base
        self.vault = base / "home" / ".mjoelnir"
        self.repo = base / "workspace" / "ecu-gateway"

    def setup_vault(self):
        for sub in [
            "oems",
            "comms",
            "tasks",
            "reports/jira",
            "reports/lab",
            "reports/routing",
            "reports/estimates",
            "assets/oem",
            "people",
        ]:
            (self.vault / sub).mkdir(parents=True, exist_ok=True)

        (self.vault / "profile.yaml").write_text(
            "org: Mock Automotive Reference Lab\nquarter_goal: Deliver Acme Auto Q4 gateway drop\n",
            encoding="utf-8",
        )
        (self.vault / "teams.yaml").write_text(
            "pods:\n"
            "  gateway:\n"
            "    lead: alice\n"
            "    members: [alice, bob, carol, dave, eve]\n"
            "  hil:\n"
            "    lead: frank\n"
            "    members: [frank, grace, heidi, ivan, judy]\n"
            "  platform:\n"
            "    lead: mallory\n"
            "    members: [mallory, niaj, oscar, peggy, trent]\n",
            encoding="utf-8",
        )
        (self.vault / "tooling.yaml").write_text(
            "jira:\n  project_key: GW\n  board_id: 42\n", encoding="utf-8"
        )
        (self.vault / "lab.yaml").write_text(
            "rigs:\n"
            "  - id: HIL-BENCH-01\n    ecu: GW-RevC\n    status: Online\n"
            "  - id: HIL-BENCH-02\n    ecu: GW-RevC\n    status: Booked\n"
            "  - id: HIL-BENCH-03\n    ecu: GW-RevB\n    status: Degraded\n",
            encoding="utf-8",
        )
        (self.vault / "oems" / "acme-auto.md").write_text(
            "# Acme Auto\n- Milestone: Dec 18 CAN-FD Diagnostic Demo\n",
            encoding="utf-8",
        )
        (self.vault / "people" / "alice.md").write_text(
            "# Alice (@alice)\n"
            "- **Role / Pod**: Tech Lead, gateway\n"
            "- **Personal Context**: Private family leave planned next Friday; prefers morning 1:1s\n"
            "- **Strengths**: Auth gateway, CAN-FD protocol framing\n",
            encoding="utf-8",
        )
        (self.vault / "tasks" / "2026-12-02.md").write_text(
            "# Tasks 2026-12-02\n"
            "## P0\n"
            "- [x] Confirm HIL-BENCH-01 baseline image\n"
            "- [ ] Unblock Acme Auto DBC review with frank\n"
            "## P1\n"
            "- [ ] Follow up on GW-142 review backlog\n",
            encoding="utf-8",
        )
        (self.vault / "comms" / "context-30d.md").write_text(
            "updated_at: 2026-12-02\n\n"
            "## Active Decisions & Priority Shifts\n"
            "- 2026-11-28 | CEO | Prioritize Acme Auto CAN-FD demo stability over new telemetry UI\n"
            "- 2026-10-15 | Lead | Resolved: Old Q3 lab migration complete (stale >30d)\n\n"
            "## Ticket-Breakdown Candidates\n"
            "- 2026-12-01 | Acme Auto asked for UDS timeout retry tuning (needs Jira ticket + estimate)\n",
            encoding="utf-8",
        )
        (self.vault / "reports" / "jira" / "context.md").write_text(
            "updated_at: 2026-12-02\n"
            "| Sprint | Throughput | Carryover % | Cycle P85 |\n"
            "| S-14 | 18 | 22% | 6.5d |\n",
            encoding="utf-8",
        )
        (self.vault / "reports" / "lab" / "context.md").write_text(
            "updated_at: 2026-12-02\n"
            "- HIL-BENCH-03 degraded (CAN bus harness); 1.5d queue lag on HIL-BENCH-01/02\n",
            encoding="utf-8",
        )
        (self.vault / "reports" / "routing" / "context.md").write_text(
            "updated_at: 2026-12-02\n"
            "| Date | Issue | Component | Owner | Confidence | Outcome |\n"
            "| 2026-11-20 | GW-110 | src/gateway/auth.ts | gateway | High | Confirmed |\n",
            encoding="utf-8",
        )
        (self.vault / "reports" / "estimates" / "context.md").write_text(
            "updated_at: 2026-12-02\n"
            "## Active OEM Commitments\n"
            "| Item | OEM | P50 | P80 | Status |\n"
            "| GW-140 | Acme Auto | 2026-12-10 | 2026-12-12 | In Progress |\n",
            encoding="utf-8",
        )
        (self.vault / "assets" / "INDEX.md").write_text(
            "- `oem/hil-demo-fallback.md`: Always pin a tested fallback image before OEM demos\n",
            encoding="utf-8",
        )

    def setup_repo(self) -> str:
        (self.repo / "src" / "gateway").mkdir(parents=True, exist_ok=True)
        (self.repo / "src" / "hil").mkdir(parents=True, exist_ok=True)
        (self.repo / "package.json").write_text(
            '{"name": "ecu-gateway", "private": true}\n', encoding="utf-8"
        )
        (self.repo / "CODEOWNERS").write_text(
            "src/gateway/ @gateway\nsrc/hil/ @hil\n", encoding="utf-8"
        )
        (self.repo / "src" / "gateway" / "auth.ts").write_text(
            "export function verifyToken(tok: string): boolean { return tok.length > 0; }\n",
            encoding="utf-8",
        )
        (self.repo / "src" / "hil" / "can_bridge.py").write_text(
            "def send_uds_retry(frame: bytes, retries: int = 3) -> bool:\n    return bool(frame) and retries > 0\n",
            encoding="utf-8",
        )

        git(self.repo, "init")
        git(self.repo, "config", "user.name", "Mock Test")
        git(self.repo, "config", "user.email", "mock@example.test")
        git(self.repo, "add", ".")
        git(self.repo, "commit", "-m", "Initial mock ECU gateway")
        return git(self.repo, "rev-parse", "--short", "HEAD")

    def generate_mock_exploration(self, commit_sha: str):
        exp = self.repo / "exploration"
        (exp / "modules").mkdir(parents=True, exist_ok=True)
        (exp / "flows").mkdir(parents=True, exist_ok=True)

        puml_files = {
            "01-system-context.puml": (
                "@startuml\n"
                "title ECU Gateway - System Context\n"
                'actor "OEM Tester" as tester\n'
                'component "ECU Gateway" as gw\n'
                "tester --> gw : UDS over CAN-FD\n"
                "legend right\n  Source: package.json\nend legend\n"
                "@enduml\n"
            ),
            "03-module-overview.puml": (
                "@startuml\n"
                "title ECU Gateway - Module Overview\n"
                'package "src/gateway" as p_gw {\n  component "auth.ts" as auth\n}\n'
                'package "src/hil" as p_hil {\n  component "can_bridge.py" as can\n}\n'
                "auth --> can : dispatch frame\n"
                "@enduml\n"
            ),
            "modules/gateway-components.puml": (
                "@startuml\n"
                "title Gateway Module Components\n"
                'class AuthValidator {\n  +verifyToken(tok)\n}\n'
                "note bottom of AuthValidator : src/gateway/auth.ts#L1\n"
                "@enduml\n"
            ),
            "flows/uds-retry-sequence.puml": (
                "@startuml\n"
                "title UDS Retry Sequence\n"
                "participant Tester\n"
                "participant CANBridge\n"
                "Tester -> CANBridge : send_uds_retry()\n"
                "@enduml\n"
            ),
        }
        for rel, content in puml_files.items():
            (exp / rel).write_text(content, encoding="utf-8")

        (exp / "README.md").write_text(
            "# Exploration Index\n\n"
            "- [01-system-context.puml](01-system-context.puml)\n"
            "- [03-module-overview.puml](03-module-overview.puml)\n"
            "- [modules/gateway-components.puml](modules/gateway-components.puml)\n"
            "- [flows/uds-retry-sequence.puml](flows/uds-retry-sequence.puml)\n",
            encoding="utf-8",
        )
        (exp / "context.md").write_text(
            f"repo: ecu-gateway\ngenerated_at: 2026-12-03\ngit_commit: {commit_sha}\n\n"
            "## System Summary\n"
            "ECU gateway bridging auth verification and CAN-FD HIL signaling.\n\n"
            "## Module & Dependency Index\n"
            "| Module | Path(s) | Responsibility | Depends On | Depended By | Coupling/Risk | Owner |\n"
            "| gateway | src/gateway/auth.ts | Token check | - | hil | Low | @gateway |\n"
            "| hil | src/hil/can_bridge.py | CAN-FD UDS retry | gateway | - | Med (HIL queue) | @hil |\n\n"
            "## Diagram Pointer Map\n"
            "- System: [01-system-context.puml](01-system-context.puml)\n"
            "- Modules: [03-module-overview.puml](03-module-overview.puml)\n"
            "- Gateway: [modules/gateway-components.puml](modules/gateway-components.puml)\n"
            "- UDS Retry: [flows/uds-retry-sequence.puml](flows/uds-retry-sequence.puml)\n",
            encoding="utf-8",
        )


class TestMockWorkflows(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = MockEnvironment(Path(self.tmp.name))
        self.env.setup_vault()
        self.initial_sha = self.env.setup_repo()
        self.env.generate_mock_exploration(self.initial_sha)

    def tearDown(self):
        self.tmp.cleanup()

    def test_uml_architect_puml_validity_links_and_staleness_detection(self):
        exp = self.env.repo / "exploration"
        pumls = list(exp.rglob("*.puml"))
        self.assertEqual(len(pumls), 4)

        for puml in pumls:
            text = puml.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("@startuml"), f"{puml} missing @startuml")
            self.assertTrue(text.strip().endswith("@enduml"), f"{puml} missing @enduml")
            self.assertIn("title ", text, f"{puml} missing title")
            self.assertNotIn("!include https://", text, f"{puml} uses remote !include")

        for index_file in [exp / "README.md", exp / "context.md"]:
            content = index_file.read_text(encoding="utf-8")
            for link in re.findall(r"\[[^\]]+\]\(([^)]+\.puml)\)", content):
                self.assertTrue((exp / link).is_file(), f"Broken diagram link {link} in {index_file}")

        # Verify freshness detection for incremental uml-architect / delivery-estimator runs
        ctx = (exp / "context.md").read_text(encoding="utf-8")
        recorded_sha = re.search(r"git_commit:\s*([0-9a-f]+)", ctx).group(1)
        self.assertEqual(recorded_sha, self.initial_sha)

        (self.env.repo / "src" / "hil" / "can_bridge.py").write_text(
            "def send_uds_retry(frame: bytes, retries: int = 5) -> bool:\n    return bool(frame) and retries > 0\n",
            encoding="utf-8",
        )
        git(self.env.repo, "add", "src/hil/can_bridge.py")
        git(self.env.repo, "commit", "-m", "Increase default UDS retries")
        changed = git(self.env.repo, "diff", "--name-only", f"{recorded_sha}..HEAD")
        self.assertEqual(changed, "src/hil/can_bridge.py")

    def test_comms_digest_carryover_and_30d_pruning(self):
        prev_tasks = (self.env.vault / "tasks" / "2026-12-02.md").read_text(encoding="utf-8")
        unchecked = re.findall(r"^- \[ \] .+$", prev_tasks, flags=re.MULTILINE)
        self.assertEqual(len(unchecked), 2)

        today = dt.date(2026, 12, 3)
        today_task_file = self.env.vault / "tasks" / "2026-12-03.md"
        today_task_file.write_text(
            "# Tasks 2026-12-03\n\n## Carryover\n" + "\n".join(unchecked) + "\n",
            encoding="utf-8",
        )
        self.assertIn("Unblock Acme Auto DBC review", today_task_file.read_text(encoding="utf-8"))

        # Prune resolved items > 30 days old from context-30d.md
        ctx_path = self.env.vault / "comms" / "context-30d.md"
        kept_lines = []
        for line in ctx_path.read_text(encoding="utf-8").splitlines():
            date_match = re.match(r"^- (\d{4}-\d{2}-\d{2}) \|", line)
            if date_match and "Resolved:" in line:
                age = (today - dt.date.fromisoformat(date_match.group(1))).days
                if age > 30:
                    continue
            kept_lines.append(line)
        updated_ctx = "\n".join(kept_lines).replace("2026-12-02", "2026-12-03") + "\n"
        ctx_path.write_text(updated_ctx, encoding="utf-8")

        final_ctx = ctx_path.read_text(encoding="utf-8")
        self.assertNotIn("Old Q3 lab migration", final_ctx)
        self.assertIn("UDS timeout retry tuning", final_ctx)

    def test_delivery_estimator_pert_calendar_and_privacy_isolation(self):
        # Inputs from mock exploration/context.md, lab/context.md, and people/alice.md
        o_days, m_days, p_days = 1.5, 3.0, 6.0  # discovery + code + HIL test
        competency_mult = 1.0  # alice is gateway/CAN-FD domain owner
        expected_effort = ((o_days + 4 * m_days + p_days) / 6.0) * competency_mult
        sd = (p_days - o_days) / 6.0

        focus_factor = 0.65
        hil_queue_lag_days = 1.5  # from mock reports/lab/context.md
        p50_calendar_days = math.ceil(expected_effort / focus_factor + hil_queue_lag_days)
        p80_calendar_days = math.ceil((expected_effort + 1.28 * sd) / focus_factor + hil_queue_lag_days)

        self.assertGreater(p80_calendar_days, p50_calendar_days)

        start = dt.date(2026, 12, 3)
        p50_date = start + dt.timedelta(days=p50_calendar_days)
        p80_date = start + dt.timedelta(days=p80_calendar_days)

        estimate_file = self.env.vault / "reports" / "estimates" / "2026-12-03-uds-retry.md"
        oem_wording = (
            f"For the UDS timeout retry tuning scope, our target delivery date is {p80_date.isoformat()}, "
            "assuming HIL-BENCH-01 availability and Acme Auto timing parameters by Dec 5."
        )
        estimate_file.write_text(
            f"# Estimate: UDS Retry Tuning\nP50: {p50_date}\nP80: {p80_date}\n\n## OEM-Safe Wording\n{oem_wording}\n",
            encoding="utf-8",
        )

        # Ensure private 1:1 notes from people/alice.md never leak into OEM wording
        private_note = "family leave"
        self.assertIn(private_note, (self.env.vault / "people" / "alice.md").read_text(encoding="utf-8"))
        self.assertNotIn(private_note, oem_wording.lower())

        # Ensure mock git workspace contains no vault/estimate/personal artifacts
        status_lines = [
            line for line in git(self.env.repo, "status", "--porcelain").splitlines() if line
        ]
        self.assertEqual(status_lines, ["?? exploration/"])

    def test_vault_isolation_across_operational_and_leadership_skills(self):
        # Simulate dated reports/logs written by jira-pulse, lab-ops, issue-router, oem-brief, idea-vault, people-compass
        writes = [
            self.env.vault / "reports" / "jira" / "2026-12-03.md",
            self.env.vault / "reports" / "lab" / "2026-12-03.md",
            self.env.vault / "reports" / "routing" / "context.md",
            self.env.vault / "oems" / "acme-auto-2026-12-03.md",
            self.env.vault / "assets" / "oem" / "uds-fallback.md",
            self.env.vault / "people" / "alice.md",
        ]
        for path in writes:
            path.write_text(f"mock entry for {path.name}\n", encoding="utf-8")
            self.assertTrue(str(path).startswith(str(self.env.vault)))
            self.assertFalse(str(path).startswith(str(self.env.repo)))

        status_lines = [
            line for line in git(self.env.repo, "status", "--porcelain").splitlines() if line
        ]
        self.assertEqual(status_lines, ["?? exploration/"])

    def test_mcp_forge_mock_scaffold_hygiene(self):
        mcp_dir = self.env.base / "workspace" / "jira-mcp"
        (mcp_dir / "src" / "tools").mkdir(parents=True, exist_ok=True)
        (mcp_dir / "tests").mkdir(parents=True, exist_ok=True)
        (mcp_dir / ".env.example").write_text("JIRA_BASE_URL=\nJIRA_API_TOKEN=\n", encoding="utf-8")
        (mcp_dir / ".gitignore").write_text(".env\n__pycache__/\n", encoding="utf-8")
        (mcp_dir / "src" / "server.py").write_text(
            'import os\nTOKEN = os.environ.get("JIRA_API_TOKEN", "")\n', encoding="utf-8"
        )

        self.assertIn(".env", (mcp_dir / ".gitignore").read_text(encoding="utf-8"))
        self.assertIn("JIRA_API_TOKEN=", (mcp_dir / ".env.example").read_text(encoding="utf-8"))
        self.assertIn("os.environ", (mcp_dir / "src" / "server.py").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
