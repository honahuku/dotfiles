import importlib.util
import io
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

        self.assertFalse(example["enable_monthly_budget"])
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


class MonthlyPaceLabelTests(unittest.TestCase):
    def test_zero_difference_is_shown_as_plus_minus_zero(self):
        status = usage.format_status(
            {"cost_usd": 10.0, "pace_percent": 10},
            {"monthly_budget_usd": 100, "timezone": "UTC"},
        )

        self.assertEqual("󰚩 ≈$10.00 / 上限 $100.00 (10%, ペース +-0pt)", status)
        self.assertNotIn("ペース通り", status)


NOW = 1_000_000.0


def _agy_cache(**overrides):
    cache = {
        "bucket": "gemini-5h",
        "remaining_fraction": 0.79,
        "reset_time": None,
        "reset_in_seconds": None,
        "start_time": None,
        "recorded_at": NOW,
    }
    cache.update(overrides)
    return cache


def _iso(timestamp):
    return usage.dt.datetime.fromtimestamp(timestamp, usage.dt.timezone.utc).isoformat()


class ExtractAgyQuotaTests(unittest.TestCase):
    def test_prefers_gemini_bucket_and_clamps_fraction(self):
        record = usage.extract_agy_5h_quota(
            {
                "quota": {
                    "gemini-weekly": {"remaining_fraction": 0.1},
                    "3p-5h": {"remaining_fraction": 0.2},
                    "gemini-5h": {
                        "remaining_fraction": 1.5,
                        "reset_time": "2026-12-05T10:31:00Z",
                        "reset_in_seconds": 600,
                    },
                }
            },
            now=NOW,
        )

        self.assertEqual("gemini-5h", record["bucket"])
        self.assertEqual(1.0, record["remaining_fraction"])
        self.assertEqual("2026-12-05T10:31:00Z", record["reset_time"])
        self.assertEqual(600, record["reset_in_seconds"])
        self.assertEqual(NOW, record["recorded_at"])

    def test_uses_third_party_bucket_for_third_party_model(self):
        record = usage.extract_agy_5h_quota(
            {
                "model": {"id": "claude-sonnet", "display_name": "Claude"},
                "quota": {
                    "gemini-5h": {"remaining_fraction": 0.9},
                    "3p-5h": {"remaining_fraction": 0.4},
                },
            }
        )

        self.assertEqual("3p-5h", record["bucket"])

    def test_falls_back_to_any_enabled_five_hour_bucket(self):
        record = usage.extract_agy_5h_quota(
            {
                "quota": {
                    "gemini-5h": {"remaining_fraction": 0.9, "disabled": True},
                    "other-5h": {"remaining_fraction": 0.3},
                }
            }
        )

        self.assertEqual("other-5h", record["bucket"])

    def test_keeps_explicit_start_time(self):
        record = usage.extract_agy_5h_quota(
            {
                "quota": {
                    "gemini-5h": {
                        "remaining_fraction": 0.5,
                        "start_time": "2026-12-05T05:31:00Z",
                    }
                }
            }
        )

        self.assertEqual("2026-12-05T05:31:00Z", record["start_time"])

    def test_rejects_missing_or_invalid_quota(self):
        for payload in (
            None,
            {},
            {"quota": []},
            {"quota": {"gemini-weekly": {"remaining_fraction": 0.5}}},
            {"quota": {"gemini-5h": {"remaining_fraction": True}}},
            {"quota": {"gemini-5h": {"remaining_fraction": float("nan")}}},
            {"quota": {"gemini-5h": {}}},
        ):
            with self.subTest(payload=payload):
                self.assertIsNone(usage.extract_agy_5h_quota(payload))


class RecordAgyStatuslineTests(unittest.TestCase):
    def test_writes_cache_for_valid_payload(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agy.json"
            payload = {"quota": {"gemini-5h": {"remaining_fraction": 0.5}}}

            self.assertTrue(
                usage.record_agy_statusline(json.dumps(payload), path, now=NOW)
            )

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(0.5, saved["remaining_fraction"])

    def test_invalid_input_keeps_existing_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agy.json"
            path.write_text('{"remaining_fraction": 0.1}', encoding="utf-8")

            for raw in ("", "not json", "{}", '{"quota": {}}'):
                with self.subTest(raw=raw):
                    self.assertFalse(usage.record_agy_statusline(raw, path))
                    self.assertEqual(
                        {"remaining_fraction": 0.1},
                        json.loads(path.read_text(encoding="utf-8")),
                    )


class FormatAgyStatusTests(unittest.TestCase):
    def test_shows_overuse_as_positive_pace(self):
        # 経過28分は約9%、使用21%なら+12pt。
        cache = _agy_cache(
            remaining_fraction=0.79, reset_time=_iso(NOW + 18000 - 1680)
        )

        self.assertEqual("21% (ペース +12pt)", usage.format_agy_status(cache, NOW))

    def test_shows_headroom_as_negative_pace(self):
        cache = _agy_cache(
            remaining_fraction=1.0, reset_time=_iso(NOW + 18000 - 1680)
        )

        self.assertEqual("0% (ペース -9pt)", usage.format_agy_status(cache, NOW))

    def test_shows_plus_minus_zero_when_on_pace(self):
        cache = _agy_cache(
            remaining_fraction=0.91, reset_time=_iso(NOW + 18000 - 1680)
        )

        self.assertEqual("9% (ペース +-0pt)", usage.format_agy_status(cache, NOW))

    def test_hides_expired_window(self):
        for offset in (0, -60):
            with self.subTest(offset=offset):
                cache = _agy_cache(reset_time=_iso(NOW + offset))
                self.assertEqual("", usage.format_agy_status(cache, NOW))

    def test_omits_pace_when_reset_is_beyond_the_window(self):
        cache = _agy_cache(remaining_fraction=0.79, reset_time=_iso(NOW + 18001))

        self.assertEqual("21%", usage.format_agy_status(cache, NOW))

    def test_derives_reset_from_recorded_seconds(self):
        cache = _agy_cache(
            remaining_fraction=0.79,
            reset_in_seconds=18000 - 1680,
            recorded_at=NOW,
        )

        self.assertEqual("21% (ペース +12pt)", usage.format_agy_status(cache, NOW))

    def test_omits_pace_without_reset_information(self):
        self.assertEqual(
            "0%", usage.format_agy_status(_agy_cache(remaining_fraction=1.0), NOW)
        )

    def test_uses_explicit_start_time_for_window_length(self):
        # 窓が10時間なら、残り5時間で経過50%。使用50%でペース+-0pt。
        cache = _agy_cache(
            remaining_fraction=0.5,
            start_time=_iso(NOW - 18000),
            reset_time=_iso(NOW + 18000),
        )

        self.assertEqual("50% (ペース +-0pt)", usage.format_agy_status(cache, NOW))

    def test_rejects_invalid_remaining_fraction(self):
        for value in (None, True, float("nan"), "0.5"):
            with self.subTest(value=value):
                self.assertEqual(
                    "",
                    usage.format_agy_status(_agy_cache(remaining_fraction=value), NOW),
                )
        self.assertEqual("", usage.format_agy_status(None, NOW))


class MainTests(unittest.TestCase):
    def _run_main(self, argv, config=None, agy_cache=None, stdin=""):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            if config is not None:
                config_dir = root / "config" / "dotfiles"
                config_dir.mkdir(parents=True)
                (config_dir / "coding-agents-usage.json").write_text(
                    json.dumps(config), encoding="utf-8"
                )
            cache_dir = root / "cache" / "dotfiles"
            cache_dir.mkdir(parents=True)
            if agy_cache is not None:
                (cache_dir / "agy-usage.json").write_text(
                    json.dumps(agy_cache), encoding="utf-8"
                )
            monthly_month = usage._current_month({"timezone": "UTC"})
            (cache_dir / "coding-agents-usage.json").write_text(
                json.dumps(
                    {
                        "month": monthly_month,
                        "cost_usd": 20.5,
                        "pace_percent": 18,
                        "last_attempt_at": usage.time.time(),
                    }
                ),
                encoding="utf-8",
            )
            env = {
                "XDG_CONFIG_HOME": str(root / "config"),
                "XDG_CACHE_HOME": str(root / "cache"),
            }
            output = io.StringIO()
            with (
                patch.dict(os.environ, env),
                patch.object(usage.sys, "argv", ["usage", *argv]),
                patch.object(usage.sys, "stdin", io.StringIO(stdin)),
                patch.object(usage, "_request_refresh") as request_refresh,
                patch.object(usage, "_refresh") as refresh,
                patch("sys.stdout", output),
            ):
                code = usage.main()
            return code, output.getvalue(), request_refresh, refresh, (
                cache_dir / "agy-usage.json"
            ).is_file()

    def _fresh_agy_cache(self):
        now = usage.time.time()
        return _agy_cache(
            remaining_fraction=0.79,
            reset_time=_iso(now + 18000 - 1680),
            recorded_at=now,
        )

    def test_default_shows_agy_without_any_config(self):
        code, out, request_refresh, _, _ = self._run_main(
            [], agy_cache=self._fresh_agy_cache()
        )

        self.assertEqual(0, code)
        self.assertRegex(out, r"^󰚩 21% \(ペース [+-]\d+pt\)\n$")
        request_refresh.assert_not_called()

    def test_monthly_budget_is_off_unless_enabled(self):
        for config in (
            {"monthly_budget_usd": 100, "timezone": "UTC"},
            {"enable_monthly_budget": False, "monthly_budget_usd": 100, "timezone": "UTC"},
        ):
            with self.subTest(config=config):
                _, out, request_refresh, _, _ = self._run_main(
                    [], config=config, agy_cache=self._fresh_agy_cache()
                )
                self.assertNotIn("$", out)
                request_refresh.assert_not_called()

    def test_enabled_monthly_budget_is_appended_after_agy(self):
        config = {
            "enable_monthly_budget": True,
            "monthly_budget_usd": 100,
            "timezone": "UTC",
        }
        _, out, _, _, _ = self._run_main(
            [], config=config, agy_cache=self._fresh_agy_cache()
        )

        self.assertRegex(
            out,
            r"^󰚩 21% \(ペース [+-]\d+pt\) \| ≈\$20\.50 / 上限 \$100\.00 \(21%, ペース \+3pt\)\n$",
        )

    def test_enabled_monthly_budget_alone_keeps_previous_format(self):
        config = {
            "enable_monthly_budget": True,
            "monthly_budget_usd": 100,
            "timezone": "UTC",
        }
        _, out, _, _, _ = self._run_main([], config=config)

        self.assertEqual("󰚩 ≈$20.50 / 上限 $100.00 (21%, ペース +3pt)\n", out)

    def test_record_flag_prints_nothing_and_exits_zero_even_for_bad_input(self):
        payload = json.dumps({"quota": {"gemini-5h": {"remaining_fraction": 0.5}}})
        code, out, _, _, agy_saved = self._run_main(
            ["--record-agy-statusline"], stdin=payload
        )

        self.assertEqual((0, ""), (code, out))
        self.assertTrue(agy_saved)

        code, out, _, _, _ = self._run_main(["--record-agy-statusline"], stdin="oops")
        self.assertEqual((0, ""), (code, out))

    def test_refresh_runs_only_when_monthly_budget_is_enabled(self):
        base = {"monthly_budget_usd": 100, "timezone": "UTC"}
        _, _, _, refresh, _ = self._run_main(["--refresh"], config=base)
        refresh.assert_not_called()

        _, _, _, refresh, _ = self._run_main(
            ["--refresh"], config={**base, "enable_monthly_budget": True}
        )
        refresh.assert_called_once()
