"""Regression checks for the manual recovery path."""
import unittest
from unittest.mock import patch

import pandas as pd

import collector


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.history = pd.DataFrame({
            "Time": pd.date_range("2026-12-01 10:00", periods=2, freq="h"),
            "Fact_MW": [2.0, 0.0],
        })
        self.reports = [
            {"Time": pd.Timestamp(t), "Fact_MW": value}
            for t, value in [
                ("2026-12-01 10:00", 3), ("2026-12-01 11:00", 4),
                ("2026-12-01 12:00", 5), ("2026-12-01 13:00", 99),
                ("2026-12-02 08:00", 1),
            ]
        ]

    def run_mode(self, mode, mismatch=False):
        with patch.object(collector, "read_facts_from_email", return_value=self.reports), \
                patch.object(collector, "save_df_to_sheet") as write, \
                patch.object(collector, "load_df_from_sheet") as read, \
                patch.object(collector, "_supabase_config", return_value=None):
            read.side_effect = lambda _: self.history if mismatch else write.call_args.args[2]
            collector.recover_reports(self.history, None, None, 12.5, pd.Timestamp("2026-12-02 10:00"), mode)
            return write

    def test_audit_does_not_write(self):
        self.run_mode("audit").assert_not_called()

    def test_preserves_positive_fills_gaps_and_skips_today_and_outliers(self):
        saved = self.run_mode("restore").call_args.args[2]
        self.assertEqual(saved["Fact_MW"].tolist(), [2, 4, 5])

    def test_readback_mismatch_fails(self):
        with self.assertRaisesRegex(RuntimeError, "readback mismatch"):
            self.run_mode("restore", mismatch=True)
