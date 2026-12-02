import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

MODULE_PATH = Path(__file__).parents[1] / "bin" / "tmux_coding_agents_usage.py"
SPEC = importlib.util.spec_from_file_location("tmux_coding_agents_usage", MODULE_PATH)
assert SPEC and SPEC.loader
usage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(usage)


class CodingAgentsUsageTests(unittest.TestCase):
    def test_monthly_cost_uses_only_requested_month(self):
        result = usage.monthly_cost(
            [
                {"month": "2026-11", "totalCost": 12.5},
                {"month": "2026-12", "totalCost": 7.25},
            ],
            "2026-12",
        )

        self.assertEqual(result, 7.25)

    def test_monthly_cost_reads_focused_codex_cost_field(self):
        self.assertEqual(
            7.25,
            usage.monthly_cost([{"month": "2026-12", "costUSD": 7.25}], "2026-12"),
        )

    def test_monthly_cost_uses_explicit_zero_total_for_an_empty_month(self):
        report = {"monthly": [], "totals": {"totalCost": 0}}

        self.assertEqual(0.0, usage.monthly_cost(report, "2026-12"))

    def test_monthly_cost_rejects_missing_month_or_cost(self):
        self.assertIsNone(usage.monthly_cost([], "2026-12"))
        self.assertIsNone(usage.monthly_cost([{"month": "2026-12"}], "2026-12"))

    def test_monthly_cost_rejects_unpriced_models_instead_of_showing_zero(self):
        report = {
            "monthly": [{"month": "2026-12", "totalCost": 0}],
            "totals": {"unpricedModels": ["unknown-model"]},
        }
        self.assertIsNone(usage.monthly_cost(report, "2026-12"))
        codex_report = [
            {
                "period": "2026-12",
                "totalCost": 0,
                "models": {"unknown-model": {"missingPricing": True}},
            }
        ]
        self.assertIsNone(usage.monthly_cost(codex_report, "2026-12"))

    def test_public_example_omits_machine_values_without_amounts(self):
        example_path = (
            Path(__file__).parents[1] / "config" / "coding-agents-usage.json.example"
        )
        example = json.loads(example_path.read_text(encoding="utf-8"))

        self.assertIsNone(example["monthly_budget_usd"])
        self.assertIsNone(example["timezone"])
        self.assertEqual([], example["budget_overrides"])

    def test_budget_override_preserves_the_larger_monthly_limit(self):
        today = usage.dt.datetime.now(usage.ZoneInfo("UTC")).date().isoformat()

        budget = usage._budget_for_today(
            {
                "monthly_budget_usd": 100,
                "timezone": "UTC",
                "budget_overrides": [
                    {"start_date": today, "end_date": today, "budget_usd": 80}
                ],
            }
        )

        self.assertEqual(100, budget)

    def test_money_format_matches_the_previous_nvim_display(self):
        self.assertEqual("$1200.00", usage._format_money(1200))

    def test_tool_lookup_finds_mise_shim_when_tmux_path_is_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            shim_dir = Path(directory) / "shims"
            shim_dir.mkdir()
            ccusage = shim_dir / "ccusage"
            ccusage.write_text("#!/bin/sh\n", encoding="utf-8")
            ccusage.chmod(0o700)
            with (
                patch.dict(os.environ, {"MISE_DATA_DIR": directory}),
                patch.object(usage.shutil, "which", return_value=None),
            ):
                self.assertEqual(str(ccusage), usage._command_path("ccusage"))

    def test_refresh_failure_keeps_old_amounts_and_marks_cache_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            cache_path = Path(directory) / "usage.json"
            cache_path.write_text(
                json.dumps(
                    {
                        "month": "2026-12",
                        "cost_usd": 49.0,
                        "pace_percent": 42,
                    }
                ),
                encoding="utf-8",
            )
            with patch.object(usage, "_run_json", side_effect=RuntimeError("offline")):
                usage._refresh(
                    {"monthly_budget_usd": 100, "timezone": "Asia/Tokyo"}, cache_path
                )

            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            self.assertEqual(49.0, cache["cost_usd"])
            self.assertEqual(42, cache["pace_percent"])
            self.assertTrue(cache["stale"])
            self.assertTrue(cache["error"])

    def test_refresh_uses_work_summary_hours_to_calculate_pace_difference(self):
        month = usage._current_month({"timezone": "Asia/Tokyo"})
        claude = {"monthly": [{"month": month, "totalCost": 20.0}]}
        codex = {"monthly": [{"month": month, "totalCost": 30.0}]}
        work = {"target_hours": 100, "cumulative_hours": 50}

        with tempfile.TemporaryDirectory() as directory:
            cache_path = Path(directory) / "usage.json"
            with patch.object(
                usage, "_run_json", side_effect=[claude, codex, work]
            ) as run_json:
                usage._refresh(
                    {
                        "monthly_budget_usd": 100,
                        "timezone": "Asia/Tokyo",
                    },
                    cache_path,
                )

            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            commands = [call.args[0] for call in run_json.call_args_list]
            self.assertEqual(50.0, cache["cost_usd"])
            self.assertEqual(50, cache["pace_percent"])
            self.assertFalse(cache["stale"])
            self.assertIn("--mode", commands[0])
            self.assertIn("--timezone", commands[0])
            self.assertIn("Asia/Tokyo", commands[0])
            self.assertNotIn("--mode", commands[1])
            self.assertIn("--timezone", commands[1])
            self.assertIn("Asia/Tokyo", commands[1])

    def test_status_matches_the_previous_nvim_summary_format(self):
        status = usage.format_status(
            {
                "month": "2026-12",
                "cost_usd": 20.5,
                "pace_percent": 18,
            },
            {"monthly_budget_usd": 100, "timezone": "UTC", "budget_overrides": []},
        )

        self.assertEqual("󰚩 ≈$20.50 / 上限 $100.00 (21%, ペース +3pt)", status)

    def test_status_uses_pace_as_points_and_omits_it_when_missing(self):
        status = usage.format_status(
            {
                "cost_usd": 12.0,
                "pace_percent": None,
            },
            {"monthly_budget_usd": 100, "timezone": "UTC"},
        )

        self.assertEqual("󰚩 ≈$12.00 / 上限 $100.00 (12%)", status)

    def test_status_combines_legacy_agent_values_without_showing_breakdown(self):
        status = usage.format_status(
            {
                "claude_usd": 12.5,
                "codex_usd": 8.0,
                "pace_diff_usd": 2.0,
            },
            {"monthly_budget_usd": 100, "timezone": "UTC"},
        )

        self.assertEqual("󰚩 ≈$20.50 / 上限 $100.00 (21%)", status)

    def test_status_is_empty_until_a_total_is_available(self):
        self.assertEqual(
            "",
            usage.format_status(
                {"cost_usd": None, "pace_percent": None},
                {"monthly_budget_usd": 100, "timezone": "UTC"},
            ),
        )
