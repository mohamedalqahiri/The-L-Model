# SPDX-FileCopyrightText: 2026 Mohamed Al-Qahiri and contributors
# SPDX-License-Identifier: Apache-2.0

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import pqlabel as pq
from make_examples import examples


class LabelTests(unittest.TestCase):
    def setUp(self):
        self.records = examples()
        self.first = self.records["training-cycle-1"]

    def test_examples_validate_and_science_is_not_certified(self):
        result = pq.check_collection(list(self.records.values()))
        self.assertEqual(result["format_and_consistency"], "passed")
        self.assertEqual(result["physical_validation"], "not_performed")
        self.assertEqual(result["warnings"], [])

    def test_accounted_unrecovered_is_not_residual(self):
        rows = pq.check(self.first)
        self.assertAlmostEqual(rows[0]["accounted_unrecovered"], 1)
        self.assertAlmostEqual(rows[0]["unexplained_residual"], 0)

    def test_unexplained_residual_is_retained(self):
        x = copy.deepcopy(self.first)
        x["processing"]["accounting"]["outputs"][0]["components"]["water"] = 880
        rows = pq.check(pq.seal(x))
        water = next(r for r in rows if r["component"] == "water")
        self.assertEqual(water["unexplained_residual"], 2)
        self.assertEqual(water["accounted_unrecovered"], 18)
        self.assertEqual(water["status"], "unexplained_residual")

    def test_unknown_mass_does_not_become_zero(self):
        x = copy.deepcopy(self.first)
        x["processing"]["accounting"]["outputs"][1]["components"]["water"] = None
        row = next(r for r in pq.check(pq.seal(x)) if r["component"] == "water")
        self.assertIsNone(row["unexplained_residual"])
        self.assertEqual(row["status"], "unknown")

    def test_tampering_requires_new_digest(self):
        x = copy.deepcopy(self.first)
        x["identity"]["title"] = "changed"
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            pq.check(x)

    def test_hash_does_not_prove_truth(self):
        x = copy.deepcopy(self.first)
        x["identity"]["title"] = "Unverified statement with a new hash"
        pq.check(pq.seal(x))  # Deliberately demonstrates the limit of an unsigned hash.

    def test_training_cannot_claim_measurement(self):
        x = copy.deepcopy(self.first)
        x["processing"]["conditions"][0]["status"] = "measured"
        with self.assertRaisesRegex(ValueError, "Synthetic data"):
            pq.check(pq.seal(x))

    def test_literature_card_is_not_an_experiment(self):
        x = copy.deepcopy(self.records["plastics-literature-card"])
        x["processing"]["metrics"][-1]["status"] = "measured"
        with self.assertRaisesRegex(ValueError, "experimental record"):
            pq.check(pq.seal(x))

    def test_unknown_claim_needs_reason(self):
        x = copy.deepcopy(self.first)
        x["processing"]["metrics"][0]["unknown_reason"] = None
        with self.assertRaises(ValueError):
            pq.check(pq.seal(x))

    def test_known_claim_needs_evidence(self):
        x = copy.deepcopy(self.first)
        x["processing"]["conditions"][0]["evidence_refs"] = []
        with self.assertRaises(ValueError):
            pq.check(pq.seal(x))

    def test_unknown_evidence_reference_is_rejected(self):
        x = copy.deepcopy(self.first)
        x["processing"]["conditions"][0]["evidence_refs"] = ["missing"]
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            pq.check(pq.seal(x))

    def test_percentage_cannot_omit_denominator(self):
        x = copy.deepcopy(self.first)
        x["provenance"]["attribution_estimates"][0]["denominator"] = ""
        with self.assertRaisesRegex(ValueError, "denominator"):
            pq.check(pq.seal(x))

    def test_no_automatic_normalization_of_overlapping_dimensions(self):
        x = copy.deepcopy(self.first)
        for estimate in x["provenance"]["attribution_estimates"]:
            estimate.update(fraction=0.8, evidence_refs=["fixture"], uncertainty="Illustrative only")
        result = pq.seal(x)
        pq.check(result)
        self.assertEqual([v["fraction"] for v in result["provenance"]["attribution_estimates"]], [0.8]*4)

    def test_negative_mass_rejected(self):
        x = copy.deepcopy(self.first)
        x["processing"]["accounting"]["inputs"][0]["components"]["water"] = -1
        with self.assertRaisesRegex(ValueError, "mass"):
            pq.check(pq.seal(x))

    def test_supported_relation_needs_evidence(self):
        x = copy.deepcopy(self.first)
        x["provenance"]["design_sources"][0].update(status="supported", evidence_refs=[])
        with self.assertRaisesRegex(ValueError, "Supported design relation"):
            pq.check(pq.seal(x))

    def test_reviewed_status_needs_a_recorded_review(self):
        x = copy.deepcopy(self.first)
        x["review"]["status"] = "reviewed"
        with self.assertRaisesRegex(ValueError, "review entry"):
            pq.check(pq.seal(x))

    def test_one_subject_cannot_have_two_different_first_versions(self):
        x = copy.deepcopy(self.first)
        x["identity"]["record_id"] += "-conflict"
        with self.assertRaisesRegex(ValueError, "Conflicting records"):
            pq.check_collection([self.first, pq.seal(x)])

    def test_reacting_component_basis_rejected(self):
        x = copy.deepcopy(self.first)
        x["processing"]["accounting"]["basis"] = "reacting_polymers"
        with self.assertRaisesRegex(ValueError, "reacting"):
            pq.check(pq.seal(x))

    def test_mismatched_parent_quantity_rejected(self):
        x = copy.deepcopy(self.records["training-cycle-2"])
        x["processing"]["accounting"]["inputs"][0]["components"]["water"] += 1
        with self.assertRaisesRegex(ValueError, "transfer mass mismatch"):
            pq.check_collection([self.first, pq.seal(x)])

    def test_missing_parent_is_explicitly_unverified(self):
        result = pq.check_collection([self.records["training-cycle-2"]])
        self.assertIn("not verified", result["warnings"][0])

    def test_corrected_record_keeps_original_and_lineage(self):
        x = self.records["training-cycle-2"]
        old = copy.deepcopy(x)
        new = pq.revise(x, "Correction", "Demo reviewer", "2026-11-26")
        self.assertEqual(x, old)
        self.assertEqual(new["identity"]["revision"], 2)
        self.assertEqual(new["identity"]["predecessor_digest"], pq.digest(x))
        pq.check_collection([self.first, x, new])

    def test_duplicate_record_id_rejected(self):
        with self.assertRaisesRegex(ValueError, "Duplicate record IDs"):
            pq.check_collection([self.first, self.first])

    def test_json_duplicate_keys_and_nan_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"bad.json"
            for contents in ('{"x":1,"x":2}', '{"x":NaN}'):
                p.write_text(contents)
                with self.assertRaises(ValueError):
                    pq.load(p)

    def test_nonfinite_mass_cannot_be_sealed(self):
        x = copy.deepcopy(self.first)
        x["processing"]["accounting"]["inputs"][0]["components"]["water"] = float("inf")
        with self.assertRaises(ValueError):
            pq.seal(x)

    def test_cycle_in_record_graph_rejected(self):
        a, b = copy.deepcopy(self.first), copy.deepcopy(self.records["training-cycle-2"])
        for record, other in ((a, b), (b, a)):
            record["processing"]["accounting"]["inputs"] = [dict(stream_id="feed", source_record=other["identity"]["record_id"], source_stream="product", components={"water": 1})]
            record["processing"]["accounting"]["outputs"] = [dict(stream_id="product", disposition="usable_product", components={"water": 1})]
        with self.assertRaisesRegex(ValueError, "Cycle"):
            pq.check_collection([pq.seal(a), pq.seal(b)])

    def test_cli_renders_and_validates_a_revision(self):
        with tempfile.TemporaryDirectory() as d:
            source, output, label = (Path(d)/n for n in ("a.json", "b.json", "label.md"))
            pq.write(self.first, source)
            prefix = [sys.executable, str(ROOT/"pqlabel.py")]
            subprocess.run(prefix+["revise", str(source), "--out", str(output), "--note", "Demo", "--reviewer", "Demo", "--date", "2026-11-26"], check=True, capture_output=True)
            result = subprocess.run(prefix+["validate", str(source), str(output)], check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(result.stdout)["format_and_consistency"], "passed")
            subprocess.run(prefix+["render", str(output), "--out", str(label)], check=True, capture_output=True)
            self.assertIn("نسخة السجل: 2", label.read_text())
            with self.assertRaises(ValueError):
                pq.write(self.first, source)


if __name__ == "__main__":
    unittest.main()
