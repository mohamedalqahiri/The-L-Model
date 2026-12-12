# SPDX-FileCopyrightText: 2026 Mohamed Al-Qahiri and contributors
# SPDX-License-Identifier: Apache-2.0

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pqbits_git_spike as spike


class GitSpikeTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.repo = self.root / "fixture"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.name", "PQ-Bits Test")
        self.git("config", "user.email", "test@example.invalid")

        (self.repo / "calc.py").write_text(
            "def answer():\n    return 1\n", encoding="utf-8"
        )
        (self.repo / "test_calc.py").write_text(
            "import unittest\n"
            "from calc import answer\n\n"
            "class TestAnswer(unittest.TestCase):\n"
            "    def test_answer(self):\n"
            "        self.assertEqual(answer(), 2)\n\n"
            "if __name__ == '__main__':\n"
            "    unittest.main()\n",
            encoding="utf-8",
        )
        (self.repo / "requirements.txt").write_text(
            "# No third-party dependencies.\n", encoding="utf-8"
        )
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.base = self.git("rev-parse", "HEAD").stdout.strip()

        (self.repo / "calc.py").write_text(
            "def answer():\n    return 2\n", encoding="utf-8"
        )
        self.git("add", "calc.py")
        self.git("commit", "-qm", "candidate")
        self.target = self.git("rev-parse", "HEAD").stdout.strip()

        (self.repo / "calc.py").write_text(
            "def answer():\n    return 1\n", encoding="utf-8"
        )
        self.git("add", "calc.py")
        self.git("commit", "-qm", "held-out removal")
        self.heldout = self.git("rev-parse", "HEAD").stdout.strip()

        self.claims = self.root / "claims.json"
        self.claims.write_text(json.dumps({
            "declared_sources": [{"repository": "local", "ref": self.base}],
            "candidate_contribution": {
                "description": "Change the synthetic answer.",
                "paths": ["calc.py"],
            },
        }), encoding="utf-8")

    def tearDown(self):
        self.temporary.cleanup()

    def git(self, *args):
        return subprocess.run(
            ["git", *args], cwd=self.repo, check=True, capture_output=True, text=True
        )

    def test_evidence_pipeline_and_heldout_effect(self):
        head_before = self.git("rev-parse", "HEAD").stdout
        status_before = self.git("status", "--porcelain").stdout
        record = spike.analyze(
            self.repo,
            self.base,
            self.target,
            self.heldout,
            self.claims,
            f"{sys.executable} -m unittest",
            True,
            30,
        )

        self.assertEqual(record["stages"]["declared_source"], "recorded")
        self.assertEqual(record["stages"]["admitted_provenance"], "supported_local_refs")
        self.assertEqual(record["stages"]["observed_uptake"], "observed_change_set")
        self.assertEqual(record["stages"]["heldout_effect"], "supported_within_test_scope")
        self.assertEqual(
            record["stages"]["retained_or_retired"],
            "retained_effect_supported_within_test_scope",
        )
        self.assertEqual(
            record["transformation_dimensions"]["degradation_loss_or_synergy_gain"]["status"],
            "gain_observed_in_test_scope",
        )
        self.assertEqual(record["evidence"]["tests"]["base"]["status"], "failed")
        self.assertEqual(record["evidence"]["tests"]["target"]["status"], "passed")
        self.assertEqual(record["evidence"]["tests"]["heldout"]["status"], "failed")
        self.assertEqual(
            record["evidence"]["candidate_path_observation"]["declared_paths_observed_changed"],
            ["calc.py"],
        )
        self.assertEqual(len(record["integrity"]["digest"]), 64)
        self.assertEqual(self.git("rev-parse", "HEAD").stdout, head_before)
        self.assertEqual(self.git("status", "--porcelain").stdout, status_before)

    def test_execution_requires_explicit_opt_in(self):
        with self.assertRaisesRegex(spike.SpikeError, "without --allow-test-execution"):
            spike.analyze(
                self.repo,
                self.base,
                self.target,
                None,
                self.claims,
                f"{sys.executable} -m unittest",
                False,
                30,
            )

    def test_cli_writes_evidence_and_report(self):
        output = self.root / "result"
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "pqbits_git_spike.py"),
                "analyze",
                "--repo", str(self.repo),
                "--base", self.base,
                "--target", self.target,
                "--heldout", self.heldout,
                "--claims", str(self.claims),
                "--test-command", f"{sys.executable} -m unittest",
                "--allow-test-execution",
                "--out", str(output),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        summary = json.loads(result.stdout)
        evidence = json.loads((output / "evidence.json").read_text(encoding="utf-8"))
        report = (output / "report.md").read_text(encoding="utf-8")
        self.assertEqual(summary["digest"], evidence["integrity"]["digest"])
        self.assertIn("supported_within_test_scope", report)


if __name__ == "__main__":
    unittest.main()
