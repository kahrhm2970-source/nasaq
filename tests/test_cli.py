"""CLI tests use temporary, empty test runs; no generated matching results."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class CliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(__file__).resolve().parents[1]
        self.result_path = Path(self.temp.name) / "result.json"
        self.references_path = Path(self.temp.name) / "references.json"
        self.result = {
            "contract_version": "1.1",
            "project_id": "PRJ-CLI-TEST",
            "run_id": "RUN-CLI-TEST",
            "run_status": "no_suitable_match",
            "matching_mode": "project_level",
            "is_synthetic_demo": True,
            "requirements": [],
            "recommendations": [],
            "agent_events": [],
        }
        self.result_path.write_text(json.dumps(self.result), encoding="utf-8")
        self.references_path.write_text(json.dumps({
            "service_codes": [], "providers": {}, "portfolios": {},
        }), encoding="utf-8")

    def invoke(self):
        return subprocess.run(
            [sys.executable, "-m", "nasaq_contract", "--result", str(self.result_path),
             "--references", str(self.references_path)],
            cwd=self.root, capture_output=True, text=True, timeout=10,
        )

    def test_valid_input_returns_zero_and_limited_validation_scope(self):
        run = self.invoke()
        self.assertEqual(run.returncode, 0, run.stderr)
        body = json.loads(run.stdout)
        self.assertTrue(body["ok"])
        self.assertEqual(body["validation_scope"], "supplementary_pdf_semantics_only")
        self.assertEqual(body["issues"], [])

    def test_contract_violation_returns_one_and_issues(self):
        self.result["run_status"] = "running"
        self.result_path.write_text(json.dumps(self.result), encoding="utf-8")
        run = self.invoke()
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertFalse(json.loads(run.stdout)["ok"])
        self.assertTrue(json.loads(run.stdout)["issues"])

    def test_invalid_json_returns_two(self):
        self.result_path.write_text("{broken", encoding="utf-8")
        run = self.invoke()
        self.assertEqual(run.returncode, 2)
        self.assertIn("input_error", json.loads(run.stderr))

    def test_missing_file_returns_two(self):
        self.result_path.unlink()
        run = self.invoke()
        self.assertEqual(run.returncode, 2)
        self.assertIn("input_error", json.loads(run.stderr))

    def test_missing_reference_keys_returns_two_not_skipped_checks(self):
        self.references_path.write_text("{}", encoding="utf-8")
        run = self.invoke()
        self.assertEqual(run.returncode, 2)
        self.assertIn("input_error", json.loads(run.stderr))

    def test_malformed_reference_shape_returns_validation_issues(self):
        self.references_path.write_text(json.dumps({
            "service_codes": "not-an-array", "providers": [], "portfolios": [],
        }), encoding="utf-8")
        run = self.invoke()
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertGreaterEqual(len(json.loads(run.stdout)["issues"]), 3)


if __name__ == "__main__":
    unittest.main()
