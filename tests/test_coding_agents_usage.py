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

        self.assertEqual("agy_opencode", example["mode"])
        self.assertEqual(720, example["agy_base_jpy"])
        self.assertIsNone(example["monthly_budget_jpy"])
        self.assertEqual(0.025, example["fx_fee_rate"])
        self.assertIsNone(example["timezone"])
        self.assertEqual([], example["budget_overrides"])

    def test_budget_override_preserves_the_larger_monthly_limit(self):
        today = usage.dt.datetime.now(usage.ZoneInfo("UTC")).date().isoformat()

        budget = usage._budget_for_today(
            {
                "monthly_budget_jpy": 15000,
                "timezone": "UTC",
                "budget_overrides": [
                    {"start_date": today, "end_date": today, "budget_jpy": 12000}
                ],
            }
        )

        self.assertEqual(15000, budget)

    def test_jpy_format_and_fee_rate_conversion(self):
        self.assertEqual("¥720", usage._format_jpy(720))
        self.assertEqual("¥1,235", usage._format_jpy(1234.6))
        self.assertAlmostEqual(1537.5, usage.usd_to_jpy(10.0, 150.0, 0.025))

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

    def test_tool_lookup_finds_aqua_proxy_when_tmux_path_is_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            aqua_bin = Path(directory) / "bin"
            aqua_bin.mkdir()
            agy = aqua_bin / "agy"
            agy.write_text("#!/bin/sh\n", encoding="utf-8")
            agy.chmod(0o700)
            with (
                patch.dict(
                    os.environ,
                    {"AQUA_ROOT_DIR": directory, "MISE_DATA_DIR": directory},
                ),
                patch.object(usage.shutil, "which", return_value=None),
            ):
                self.assertEqual(str(agy), usage._command_path("agy"))

    def test_refresh_failure_keeps_old_amounts_and_marks_cache_stale(self):
        with tempfile.TemporaryDirectory() as directory:
            cache_path = Path(directory) / "usage.json"
            fx_path = Path(directory) / "fx.json"
            fx_path.write_text(
                json.dumps({"date": "2026-12-05", "rate": 150.0}),
                encoding="utf-8",
            )
            cache_path.write_text(
                json.dumps(
                    {
                        "mode": "codex_claude",
                        "month": "2026-12",
                        "cost_usd": 49.0,
                        "fx_rate": 150.0,
                        "pace_percent": 42,
                    }
                ),
                encoding="utf-8",
            )
            with (
                patch.object(usage, "get_usd_jpy_rate", return_value=150.0),
                patch.object(usage, "_run_json", side_effect=RuntimeError("offline")),
            ):
                usage._refresh(
                    {
                        "mode": "codex_claude",
                        "monthly_budget_jpy": 15000,
                        "timezone": "Asia/Tokyo",
                    },
                    cache_path,
                    fx_path,
                )

            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            self.assertEqual(49.0, cache["cost_usd"])
            self.assertEqual(150.0, cache["fx_rate"])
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
            fx_path = Path(directory) / "fx.json"
            with (
                patch.object(usage, "get_usd_jpy_rate", return_value=150.0),
                patch.object(
                    usage, "_run_json", side_effect=[claude, codex, work]
                ) as run_json,
            ):
                usage._refresh(
                    {
                        "mode": "codex_claude",
                        "monthly_budget_jpy": 15000,
                        "timezone": "Asia/Tokyo",
                    },
                    cache_path,
                    fx_path,
                )

            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            commands = [call.args[0] for call in run_json.call_args_list]
            self.assertEqual("codex_claude", cache["mode"])
            self.assertEqual(50.0, cache["cost_usd"])
            self.assertEqual(150.0, cache["fx_rate"])
            self.assertEqual(50, cache["pace_percent"])
            self.assertFalse(cache["stale"])
            self.assertIn("--mode", commands[0])
            self.assertIn("--timezone", commands[0])
            self.assertIn("Asia/Tokyo", commands[0])
            self.assertNotIn("--mode", commands[1])
            self.assertIn("--timezone", commands[1])
            self.assertIn("Asia/Tokyo", commands[1])

    def test_refresh_agy_opencode_fetches_opencode_monthly_and_fx_rate(self):
        month = usage._current_month({"timezone": "Asia/Tokyo"})
        opencode = {"monthly": [{"month": month, "totalCost": 10.0}]}

        with tempfile.TemporaryDirectory() as directory:
            cache_path = Path(directory) / "usage.json"
            fx_path = Path(directory) / "fx.json"
            with (
                patch.object(usage, "get_usd_jpy_rate", return_value=150.0),
                patch.object(usage, "_run_json", return_value=opencode) as run_json,
            ):
                usage._refresh({"timezone": "Asia/Tokyo"}, cache_path, fx_path)

            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            command = run_json.call_args.args[0]
            self.assertEqual("agy_opencode", cache["mode"])
            self.assertEqual(10.0, cache["opencode_usd"])
            self.assertEqual(150.0, cache["fx_rate"])
            self.assertFalse(cache["stale"])
            self.assertEqual("opencode", command[1])
            self.assertEqual("monthly", command[2])
            self.assertIn("--json", command)

    def test_status_formats_codex_claude_in_jpy_with_pace(self):
        # 20.0 * 150.0 * 1.025 = 3075円, 上限 15000円 -> 21%
        status = usage.format_status(
            {
                "mode": "codex_claude",
                "month": "2026-12",
                "cost_usd": 20.0,
                "fx_rate": 150.0,
                "pace_percent": 18,
            },
            {
                "mode": "codex_claude",
                "monthly_budget_jpy": 15000,
                "timezone": "UTC",
                "budget_overrides": [],
            },
        )

        self.assertEqual("󰚩 ≈¥3,075 / 上限 ¥15,000 (21%, ペース +3pt)", status)

    def test_status_omits_pace_when_missing(self):
        status = usage.format_status(
            {
                "cost_usd": 10.0,
                "fx_rate": 150.0,
                "pace_percent": None,
            },
            {"mode": "codex_claude", "monthly_budget_jpy": 15000, "timezone": "UTC"},
        )

        self.assertEqual("󰚩 ≈¥1,538 / 上限 ¥15,000 (10%)", status)

    def test_status_is_empty_until_cost_and_fx_are_available(self):
        self.assertEqual(
            "",
            usage.format_status(
                {"cost_usd": None, "fx_rate": 150.0, "pace_percent": None},
                {"mode": "codex_claude", "monthly_budget_jpy": 15000, "timezone": "UTC"},
            ),
        )
        self.assertEqual(
            "",
            usage.format_status(
                {"cost_usd": 10.0, "fx_rate": None, "pace_percent": None},
                {"mode": "codex_claude", "monthly_budget_jpy": 15000, "timezone": "UTC"},
            ),
        )

    def test_status_formats_agy_opencode_with_base_720_jpy(self):
        # 720 + 10.0 * 150.0 * 1.025 = 720 + 1537.5 = 2257.5 -> ¥2,258
        status = usage.format_status(
            {"opencode_usd": 10.0, "fx_rate": 150.0},
            None,
        )
        self.assertEqual("󰚩 ≈¥2,258", status)

        zero_status = usage.format_status(
            {"opencode_usd": 0.0, "fx_rate": 150.0},
            None,
        )
        self.assertEqual("󰚩 ≈¥720", zero_status)


class FxRateCacheTests(unittest.TestCase):
    def test_uses_cached_rate_for_same_day_without_fetching(self):
        with tempfile.TemporaryDirectory() as directory:
            fx_path = Path(directory) / "fx-usd-jpy.json"
            fx_path.write_text(
                json.dumps({"date": "2026-12-05", "rate": 152.5}),
                encoding="utf-8",
            )
            with patch.object(usage, "_fetch_usd_jpy_rate") as fetch:
                rate = usage.get_usd_jpy_rate(fx_path, "2026-12-05")

            self.assertEqual(152.5, rate)
            fetch.assert_not_called()

    def test_fetches_and_caches_rate_on_new_day(self):
        with tempfile.TemporaryDirectory() as directory:
            fx_path = Path(directory) / "fx-usd-jpy.json"
            fx_path.write_text(
                json.dumps({"date": "2026-12-04", "rate": 150.0}),
                encoding="utf-8",
            )
            with patch.object(usage, "_fetch_usd_jpy_rate", return_value=153.25):
                rate = usage.get_usd_jpy_rate(fx_path, "2026-12-05")

            self.assertEqual(153.25, rate)
            saved = json.loads(fx_path.read_text(encoding="utf-8"))
            self.assertEqual("2026-12-05", saved["date"])
            self.assertEqual(153.25, saved["rate"])

    def test_keeps_previous_cache_when_fetch_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            fx_path = Path(directory) / "fx-usd-jpy.json"
            fx_path.write_text(
                json.dumps({"date": "2026-12-04", "rate": 150.0}),
                encoding="utf-8",
            )
            with patch.object(
                usage, "_fetch_usd_jpy_rate", side_effect=OSError("network error")
            ):
                rate = usage.get_usd_jpy_rate(fx_path, "2026-12-05")

            self.assertEqual(150.0, rate)
            saved = json.loads(fx_path.read_text(encoding="utf-8"))
            self.assertEqual("2026-12-04", saved["date"])
            self.assertEqual(150.0, saved["rate"])

    def test_returns_none_when_fetch_fails_without_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            fx_path = Path(directory) / "fx-usd-jpy.json"
            with patch.object(
                usage, "_fetch_usd_jpy_rate", side_effect=OSError("network error")
            ):
                self.assertIsNone(usage.get_usd_jpy_rate(fx_path, "2026-12-05"))


class MonthlyPaceLabelTests(unittest.TestCase):
    def test_zero_difference_is_shown_as_plus_minus_zero(self):
        status = usage.format_status(
            {"cost_usd": 10.0, "fx_rate": 150.0, "pace_percent": 10},
            {"mode": "codex_claude", "monthly_budget_jpy": 15375, "timezone": "UTC"},
        )

        self.assertEqual("󰚩 ≈¥1,538 / 上限 ¥15,375 (10%, ペース +-0pt)", status)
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


class ExtractAgyUsageQuotaTests(unittest.TestCase):
    def _payload(self, buckets):
        return {
            "status": "SUCCESS",
            "command": {"data": {"groups": [{"buckets": buckets}]}},
        }

    def test_prefers_bucket_shown_by_statusline(self):
        record = usage.extract_agy_usage_quota(
            self._payload(
                [
                    {"id": "gemini-5h", "remaining_fraction": 0.9},
                    {
                        "id": "3p-5h",
                        "remaining_fraction": 0.4,
                        "reset_time": "2026-12-05T10:31:00Z",
                        "reset_in_seconds": 600,
                    },
                    {"id": "3p-weekly", "remaining_fraction": 0.1},
                ]
            ),
            preferred_bucket="3p-5h",
            now=NOW,
        )

        self.assertEqual("3p-5h", record["bucket"])
        self.assertEqual(0.4, record["remaining_fraction"])
        self.assertEqual(600, record["reset_in_seconds"])
        self.assertEqual(NOW, record["recorded_at"])

    def test_defaults_to_gemini_bucket_without_previous_record(self):
        record = usage.extract_agy_usage_quota(
            self._payload(
                [
                    {"id": "3p-5h", "remaining_fraction": 0.4},
                    {"id": "gemini-5h", "remaining_fraction": 0.9},
                ]
            )
        )

        self.assertEqual("gemini-5h", record["bucket"])

    def test_rejects_failed_or_malformed_usage(self):
        for payload in (
            None,
            {},
            {"status": "ERROR"},
            {"status": "SUCCESS"},
            {"status": "SUCCESS", "command": {"data": {}}},
            self._payload([{"id": "gemini-5h", "disabled": True}]),
            self._payload([{"id": "gemini-5h", "remaining_fraction": True}]),
            self._payload([{"id": "gemini-weekly", "remaining_fraction": 0.5}]),
        ):
            with self.subTest(payload=payload):
                self.assertIsNone(usage.extract_agy_usage_quota(payload))


class RefreshAgyUsageTests(unittest.TestCase):
    def test_success_replaces_bucket_and_reset_information(self):
        payload = {
            "status": "SUCCESS",
            "command": {
                "data": {
                    "groups": [
                        {
                            "buckets": [
                                {
                                    "id": "gemini-5h",
                                    "remaining_fraction": 0.06,
                                    "reset_time": "2026-12-06T09:27:40Z",
                                    "reset_in_seconds": 1200,
                                }
                            ]
                        }
                    ]
                }
            },
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agy.json"
            path.write_text(
                json.dumps(_agy_cache(remaining_fraction=0.79)), encoding="utf-8"
            )
            with patch.object(usage, "_run_json", return_value=payload):
                self.assertTrue(usage.refresh_agy_usage(path, now=NOW))

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual("gemini-5h", saved["bucket"])
            self.assertEqual(0.06, saved["remaining_fraction"])
            self.assertEqual(1200, saved["reset_in_seconds"])
            self.assertEqual(NOW, saved["last_attempt_at"])

    def test_failure_keeps_previous_usage_and_records_attempt(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agy.json"
            path.write_text(
                json.dumps(_agy_cache(remaining_fraction=0.79)), encoding="utf-8"
            )
            with patch.object(
                usage, "_run_json", side_effect=RuntimeError("agy exited 1")
            ):
                self.assertFalse(usage.refresh_agy_usage(path, now=NOW))

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(0.79, saved["remaining_fraction"])
            self.assertEqual(NOW, saved["last_attempt_at"])

    def test_does_not_overwrite_a_newer_statusline_record(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agy.json"
            path.write_text(
                json.dumps(_agy_cache(remaining_fraction=0.79, recorded_at=NOW + 1)),
                encoding="utf-8",
            )
            payload = {
                "status": "SUCCESS",
                "command": {
                    "data": {
                        "groups": [
                            {
                                "buckets": [
                                    {"id": "gemini-5h", "remaining_fraction": 0.5}
                                ]
                            }
                        ]
                    }
                },
            }
            with patch.object(usage, "_run_json", return_value=payload):
                self.assertFalse(usage.refresh_agy_usage(path, now=NOW))

            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(0.79, saved["remaining_fraction"])


class AgyCacheStaleTests(unittest.TestCase):
    def test_missing_or_old_record_is_stale(self):
        self.assertTrue(usage._agy_cache_stale(None, NOW))
        self.assertTrue(
            usage._agy_cache_stale(
                _agy_cache(recorded_at=NOW - usage.AGY_REFRESH_SECONDS), NOW
            )
        )

    def test_fresh_record_is_not_stale(self):
        self.assertFalse(
            usage._agy_cache_stale(
                _agy_cache(recorded_at=NOW - usage.AGY_REFRESH_SECONDS + 1), NOW
            )
        )

    def test_failed_attempt_delays_retry(self):
        self.assertFalse(
            usage._agy_cache_stale(
                _agy_cache(recorded_at=NOW - 600, last_attempt_at=NOW - 10), NOW
            )
        )

    def test_recent_record_is_not_stale_after_reset(self):
        # リセット直後でも取得間隔より新しい記録は再取得せず、連続したusage呼び出しを避ける。
        self.assertFalse(
            usage._agy_cache_stale(
                _agy_cache(reset_time=_iso(NOW - 1), recorded_at=NOW - 1), NOW
            )
        )


class RequestAgyRefreshTests(unittest.TestCase):
    def test_background_refresh_uses_agy_argument(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "agy-usage.json"
            with patch.object(usage.subprocess, "Popen") as popen:
                usage._request_agy_refresh(path)

            self.assertEqual("--refresh-agy", popen.call_args.args[0][-1])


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
    def _run_main(
        self,
        argv,
        config=None,
        agy_cache=None,
        monthly_cache=None,
        stdin="",
    ):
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
            if monthly_cache is not None:
                (cache_dir / "coding-agents-usage.json").write_text(
                    json.dumps(monthly_cache),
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
                patch.object(usage, "_request_agy_refresh") as request_agy_refresh,
                patch.object(usage, "_refresh") as refresh,
                patch("sys.stdout", output),
            ):
                code = usage.main()
            return (
                code,
                output.getvalue(),
                request_refresh,
                refresh,
                (cache_dir / "agy-usage.json").is_file(),
                request_agy_refresh,
            )

    def _fresh_agy_cache(self):
        now = usage.time.time()
        return _agy_cache(
            remaining_fraction=0.79,
            reset_time=_iso(now + 18000 - 1680),
            recorded_at=now,
        )

    def _fresh_opencode_cache(self):
        return {
            "mode": "agy_opencode",
            "month": usage._current_month(None),
            "opencode_usd": 10.0,
            "fx_rate": 150.0,
            "last_attempt_at": usage.time.time(),
        }

    def _fresh_codex_claude_cache(self):
        return {
            "mode": "codex_claude",
            "month": usage._current_month({"timezone": "UTC"}),
            "cost_usd": 20.0,
            "fx_rate": 150.0,
            "pace_percent": 18,
            "last_attempt_at": usage.time.time(),
        }

    def test_default_shows_agy_and_opencode_jpy_without_config(self):
        code, out, request_refresh, _, _, request_agy_refresh = self._run_main(
            [],
            agy_cache=self._fresh_agy_cache(),
            monthly_cache=self._fresh_opencode_cache(),
        )

        self.assertEqual(0, code)
        self.assertRegex(out, r"^󰚩 21% \(ペース [+-]\d+pt\) \| ≈¥2,258\n$")
        request_refresh.assert_not_called()
        request_agy_refresh.assert_not_called()

    def test_default_triggers_refresh_when_cache_is_missing(self):
        code, out, request_refresh, _, _, _ = self._run_main(
            [], agy_cache=self._fresh_agy_cache()
        )

        self.assertEqual(0, code)
        self.assertRegex(out, r"^󰚩 21% \(ペース [+-]\d+pt\)\n$")
        request_refresh.assert_called_once()

    def test_stale_agy_cache_triggers_agy_refresh(self):
        cache = self._fresh_agy_cache()
        cache["recorded_at"] = usage.time.time() - usage.AGY_REFRESH_SECONDS - 1

        _, _, _, _, _, request_agy_refresh = self._run_main([], agy_cache=cache)

        request_agy_refresh.assert_called_once()

    def test_codex_claude_requires_valid_jpy_budget_and_timezone(self):
        for config in (
            {"mode": "codex_claude", "timezone": "UTC"},
            {"mode": "codex_claude", "monthly_budget_jpy": 15000},
        ):
            with self.subTest(config=config):
                _, out, request_refresh, _, _, _ = self._run_main(
                    [],
                    config=config,
                    agy_cache=self._fresh_agy_cache(),
                    monthly_cache=self._fresh_codex_claude_cache(),
                )
                self.assertNotIn("¥", out)
                request_refresh.assert_not_called()

    def test_codex_claude_mode_shows_jpy_budget_and_pace(self):
        config = {
            "mode": "codex_claude",
            "monthly_budget_jpy": 15000,
            "timezone": "UTC",
        }
        _, out, _, _, _, _ = self._run_main(
            [],
            config=config,
            monthly_cache=self._fresh_codex_claude_cache(),
        )

        self.assertEqual("󰚩 ≈¥3,075 / 上限 ¥15,000 (21%, ペース +3pt)\n", out)

    def test_record_flag_prints_nothing_and_exits_zero_even_for_bad_input(self):
        payload = json.dumps({"quota": {"gemini-5h": {"remaining_fraction": 0.5}}})
        code, out, _, _, agy_saved, _ = self._run_main(
            ["--record-agy-statusline"], stdin=payload
        )

        self.assertEqual((0, ""), (code, out))
        self.assertTrue(agy_saved)

        code, out, _, _, _, _ = self._run_main(
            ["--record-agy-statusline"], stdin="oops"
        )
        self.assertEqual((0, ""), (code, out))

    def test_refresh_runs_for_default_and_valid_codex_claude(self):
        _, _, _, refresh, _, _ = self._run_main(["--refresh"])
        refresh.assert_called_once()

        _, _, _, refresh, _, _ = self._run_main(
            ["--refresh"], config={"mode": "codex_claude", "timezone": "UTC"}
        )
        refresh.assert_not_called()

        _, _, _, refresh, _, _ = self._run_main(
            ["--refresh"],
            config={
                "mode": "codex_claude",
                "monthly_budget_jpy": 15000,
                "timezone": "UTC",
            },
        )
        refresh.assert_called_once()

    def test_refresh_agy_runs_usage_refresh(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = io.StringIO()
            with (
                patch.dict(
                    os.environ,
                    {
                        "XDG_CONFIG_HOME": str(root / "config"),
                        "XDG_CACHE_HOME": str(root / "cache"),
                    },
                ),
                patch.object(usage.sys, "argv", ["usage", "--refresh-agy"]),
                patch.object(usage, "refresh_agy_usage") as refresh_agy,
                patch("sys.stdout", output),
            ):
                code = usage.main()

        self.assertEqual((0, ""), (code, output.getvalue()))
        refresh_agy.assert_called_once()


class LiveCcusageIntegrationTests(unittest.TestCase):
    def test_live_ccusage_opencode_monthly_is_parseable(self):
        config = {"timezone": "Asia/Tokyo"}
        month = usage._current_month(config)

        cost = usage._ccusage_monthly("opencode", month, config)

        self.assertIsInstance(cost, float)
        self.assertGreaterEqual(cost, 0.0)

    def test_live_refresh_agy_opencode_updates_cache_without_mocking_ccusage(self):
        config = {"timezone": "Asia/Tokyo"}
        today = usage._current_date(config)
        with tempfile.TemporaryDirectory() as directory:
            cache_path = Path(directory) / "coding-agents-usage.json"
            fx_path = Path(directory) / "fx-usd-jpy.json"
            fx_path.write_text(
                json.dumps({"date": today, "rate": 150.0}),
                encoding="utf-8",
            )

            usage._refresh(config, cache_path, fx_path)

            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            self.assertEqual("agy_opencode", cache["mode"])
            self.assertFalse(cache["stale"])
            self.assertFalse(cache["error"])
            self.assertGreaterEqual(cache["opencode_usd"], 0.0)
            self.assertEqual(150.0, cache["fx_rate"])
