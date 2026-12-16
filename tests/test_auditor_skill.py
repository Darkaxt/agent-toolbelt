import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = REPO_ROOT / "families" / "auditor" / "codex" / "skills" / "auditor"


class AuditorSkillTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = " ".join((SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8").split())

    def test_instruction_only_layout(self):
        self.assertTrue((SKILL_ROOT / "agents" / "openai.yaml").is_file())
        self.assertFalse((SKILL_ROOT / "scripts").exists())
        self.assertIn("name: auditor", self.text)

    def test_owner_rules(self):
        for phrase in (
            "`gpt-6.3-astra`",
            "model `fable`",
            "`reasoning_effort: high`",
            "VERDICT: AUTHORIZE | BLOCK",
            "under 25% left",
            "earlier of the two weekly `resetsAt` times",
            "At most two follow-up rounds",
            "Running out of rounds is never authorization",
            "do not substitute a regular-tier model",
        ):
            self.assertIn(phrase, self.text)
        self.assertNotIn("/10", self.text)


if __name__ == "__main__":
    unittest.main()
