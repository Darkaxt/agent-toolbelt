import re
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
FAMILY = REPO_ROOT / "families" / "craft"
SKILL = FAMILY / "codex" / "skills" / "craft"
REFERENCES = {
    "references/roles.md",
    "references/modules.md",
    "references/checks.md",
    "references/notebook.md",
    "references/refusals.md",
    "references/legal.md",
}


def _text(relative):
    return " ".join((SKILL / relative).read_text(encoding="utf-8").split())


class CraftSkillTests(unittest.TestCase):
    def test_instruction_only_layout(self):
        self.assertTrue((SKILL / "SKILL.md").is_file())
        self.assertTrue((SKILL / "agents" / "openai.yaml").is_file())
        self.assertFalse((SKILL / "scripts").exists())
        self.assertFalse((FAMILY / "pyproject.toml").exists())
        self.assertIn("name: craft", (SKILL / "SKILL.md").read_text(encoding="utf-8"))

    def test_owner_questions_go_through_the_opener(self):
        skill = _text("SKILL.md")
        self.assertIn("never asks the owner directly", skill)
        self.assertIn("`<job>` is the job folder name", skill)
        self.assertNotIn("one chat", skill)
        self.assertIn("Owner decisions go through \"<opener>\"", _text("references/roles.md"))

    def test_study_stage_lessons(self):
        skill = _text("SKILL.md")
        roles = _text("references/roles.md")
        self.assertIn("orchestrator's **actual** thread name as prefix", skill)
        self.assertIn("## Driving the reverser", skill)
        for phrase in (
            "`gpt-6.2-sol` `low` -> `gpt-6.2-sol` `medium` -> `gemini-4-neon` `low` -> `gemini-4-neon` `medium` -> redesign the approach",
            "`gpt-6.1-sol-daybreak`, at the effort of the rung that refused",
            "Never `high`",
            "labelled candidate",
        ):
            self.assertIn(phrase, skill)
        self.assertIn("role threads never write it", skill)
        self.assertIn("append-only", roles)
        self.assertIn("never delete or clean it", roles)
        self.assertNotIn("craft-<job>-rev", skill + roles)
        self.assertIn("ours.md", _text("references/notebook.md"))

    def test_reference_links_resolve(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        links = set(re.findall(r"\]\((references/[^)]+)\)", text))
        self.assertEqual(links, REFERENCES)
        for relative in links:
            target = (SKILL / relative).resolve()
            self.assertTrue(target.is_relative_to(SKILL.resolve()))
            self.assertTrue(target.is_file(), relative)

    def test_roles_and_models(self):
        text = _text("references/roles.md")
        for phrase in (
            "gpt-6.2-sol",
            "gemini-4-neon",
            "opus",
            "never edits our product",
            "does not push",
            "must not open threads or agents",
            "Read only that spec folder",
            "isolated from the product's real state",
            "writes to the host",
            "paste the terminal JSON line",
        ):
            self.assertIn(phrase, text)

    def test_refusal_routing(self):
        text = _text("references/refusals.md")
        for phrase in (
            "REFUSED:",
            "stopped without sending you a report",
            "approach-recovery-ledger",
            "daybreak_blue",
            "gpt-6.1-sol-daybreak",
            "final for that item",
            "redesign the approach",
            "gemini-4-neon",
            "not a reverser rung",
        ):
            self.assertIn(phrase, text)
        self.assertIn("never use `gpt-daybreak-blue-latest`", text.lower())

    def test_clean_room_and_legal(self):
        text = _text("references/legal.md").lower()
        for phrase in ("no legal analysis", "interface facts", "acknowledge the source once per module", "`legal_cleared` is `true`"):
            self.assertIn(phrase, text)

    def test_runtime_only_in_gates(self):
        text = _text("references/modules.md")
        self.assertIn("Windows Sandbox", text)
        self.assertIn("emulator", text)
        self.assertIn("only when the job brief allows", text)

    def test_gemini_skill_install_before_open(self):
        text = _text("SKILL.md")
        self.assertIn("~/.agents/skills/craft", text)
        self.assertIn("before opening", text)

    def test_all_check_kinds_mapped(self):
        text = _text("references/checks.md")
        for kind in (
            "website", "app", "game", "mechanics", "screenshot", "a11y_floor",
            "carry_over", "plugin_check", "self_test", "runs", "own", "website_language",
        ):
            row = re.search(rf"\| `{kind}` \| ([^|]+) \|", text)
            self.assertIsNotNone(row, kind)
            self.assertGreater(len(row.group(1).strip()), 10, kind)

    def test_craft_listed_in_docs(self):
        for relative in ("README.md", "docs/codex-install.md", "docs/claude-install.md", "docs/skills-sh.md"):
            with self.subTest(document=relative):
                text = (REPO_ROOT / relative).read_text(encoding="utf-8")
                self.assertIn("families/craft" if relative != "docs/skills-sh.md" else "`craft`", text)


if __name__ == "__main__":
    unittest.main()
