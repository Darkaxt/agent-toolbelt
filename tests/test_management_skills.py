"""Management skills stay in context, so their core is short, labelled and complete by reference."""
import re
import unittest
from pathlib import Path

FAMILIES = Path(__file__).resolve().parents[1] / "families"
MANAGEMENT = {
    "auditor": "manager",
    "auditor-role": "auditor",
    "manager": "manager",
    "reframe-threads": "manager, service, reviewer",
    "spec-gated-implementation": "manager, service",
    "worker": "manager, service, reviewer",
}
# Reframe hands a core back whole after a compaction only within a hook's 10,000 characters.
MAX_CORE = 9_000


class ManagementSkills(unittest.TestCase):
    def test_labels_size_and_references(self):
        for name, roles in MANAGEMENT.items():
            with self.subTest(skill=name):
                root = next(FAMILIES.glob(f"*/codex/skills/{name}"))
                text = (root / "SKILL.md").read_text(encoding="utf-8")
                header = text.split("\n---\n", 1)[0]
                self.assertIn("\n  kind: management\n", header + "\n")
                self.assertIn(f'\n  roles: "{roles}"', header)
                self.assertLessEqual(len(text), MAX_CORE)
                linked = set(re.findall(r"\]\((references/[^)]+)\)", text))
                present = {p.relative_to(root).as_posix() for p in root.glob("references/*.md")}
                self.assertEqual(linked, present)

    def test_only_management_skills_carry_the_label(self):
        labelled = {p.parent.name for p in FAMILIES.rglob("SKILL.md")
                    if "\n  kind: management\n" in p.read_text(encoding="utf-8").split("\n---\n", 1)[0] + "\n"}
        self.assertEqual(labelled, set(MANAGEMENT))


if __name__ == "__main__":
    unittest.main()
