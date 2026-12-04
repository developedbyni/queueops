import tempfile
import unittest
from pathlib import Path

from queueops.cli import DEFAULT_SAMPLE_CSV, main
from queueops.db import import_csv, run_analysis
from queueops.report import format_terminal_report, write_html_report


class TestDatabaseAndCli(unittest.TestCase):
    def test_import_and_analysis_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "ops.db"
            count = import_csv(db_path, DEFAULT_SAMPLE_CSV)
            self.assertEqual(count, 40)

            result = run_analysis(db_path)
            self.assertFalse(result["empty"])
            self.assertEqual(result["ticket_count"], 40)
            self.assertEqual(result["bottleneck_stage"]["stage"], "investigation")
            self.assertGreater(len(result["control_chart"]["outliers"]), 0)
            self.assertEqual(result["pareto_defects"][0]["category"], "chargeback")

            text = format_terminal_report(result)
            self.assertIn("queueops summary", text)
            self.assertIn("chargeback", text)

            out_html = write_html_report(result, Path(tmp) / "report.html")
            html_content = out_html.read_text(encoding="utf-8")
            self.assertIn("I-MR control chart", html_content)
            self.assertIn("TK-1016", html_content)
            self.assertIn("agent workload", html_content)
            self.assertIn("payments", html_content)

    def test_cli_demo_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "cli.db"
            html_path = Path(tmp) / "cli.html"
            rc = main(["demo", "--db", str(db_path), "--out", str(html_path)])
            self.assertEqual(rc, 0)
            self.assertTrue(db_path.exists())
            self.assertTrue(html_path.exists())

            csv_path = Path(tmp) / "summary.csv"
            rc_export = main(["export", "--db", str(db_path), "--out", str(csv_path)])
            self.assertEqual(rc_export, 0)
            csv_text = csv_path.read_text(encoding="utf-8")
            self.assertIn("queue_name,sla_target_mins", csv_text)
            self.assertIn("billing", csv_text)


if __name__ == "__main__":
    unittest.main()
