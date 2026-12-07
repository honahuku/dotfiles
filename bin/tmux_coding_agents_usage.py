#!/usr/bin/env python3
"""Show cached local coding-agent cost estimates for tmux."""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import select
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from decimal import Decimal
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REFRESH_SECONDS = 15 * 60
LOCK_STALE_SECONDS = 10 * 60
# agyの5時間クォータ枠。開始時刻が取得できないため、リセット時刻から逆算する。
AGY_WINDOW_SECONDS = 5 * 60 * 60
# statusLineを実行しないagyセッションではキャッシュが古いままになるため、usageから補う。
AGY_REFRESH_SECONDS = 2 * 60
# 3p系バケットを選ぶ判定に使うモデル名の断片。
AGY_THIRD_PARTY_MODEL_HINTS = ("claude", "gpt", "openai", "anthropic")
DEFAULT_MODE = "agy_opencode"
VALID_MODES = ("agy_opencode", "codex_claude")
DEFAULT_AGY_BASE_JPY = 720.0
DEFAULT_FX_FEE_RATE = 0.025
FX_API_URL = "https://open.er-api.com/v6/latest/USD"
FX_TIMEOUT_SECONDS = 10.0


def _is_finite_number(value: Any) -> bool:
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def _parse_iso_timestamp(value: Any) -> float | None:
    """タイムゾーン付きISO 8601文字列をUNIX秒へ変換する。"""
    if not isinstance(value, str) or not value.strip():
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = dt.datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return None
    return parsed.timestamp()


def monthly_cost(report: Any, month: str) -> float | None:
    """Return a month's estimated cost from ccusage monthly JSON."""
    empty_month_has_zero_total = False
    if isinstance(report, dict):
        totals = report.get("totals")
        if isinstance(totals, dict) and totals.get("unpricedModels"):
            return None
        total = totals.get("totalCost") if isinstance(totals, dict) else None
        empty_month_has_zero_total = (
            isinstance(total, (int, float))
            and not isinstance(total, bool)
            and math.isfinite(total)
            and total == 0
        )
        report = report.get("monthly", report.get("data"))
    if not isinstance(report, list):
        return None
    for row in report:
        if not isinstance(row, dict):
            continue
        if row.get("month", row.get("period")) == month:
            if _contains_missing_pricing(row):
                return None
            value = row.get("totalCost", row.get("costUSD"))
            if (
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and math.isfinite(value)
                and value >= 0
            ):
                return float(value)
            return None
    return 0.0 if empty_month_has_zero_total else None


def _contains_missing_pricing(value: Any) -> bool:
    if isinstance(value, dict):
        return value.get("missingPricing") is True or any(
            _contains_missing_pricing(item) for item in value.values()
        )
    if isinstance(value, list):
        return any(_contains_missing_pricing(item) for item in value)
    return False


def _format_jpy(value: float) -> str:
    return f"¥{math.floor(value + 0.5):,}"


def _resolve_mode(config: dict[str, Any] | None) -> str | None:
    if config is None:
        return DEFAULT_MODE
    if not isinstance(config, dict):
        return None
    mode = config.get("mode")
    if mode is None:
        return DEFAULT_MODE
    if mode in VALID_MODES:
        return mode
    return None


def _resolve_timezone(config: dict[str, Any] | None) -> dt.tzinfo:
    if isinstance(config, dict):
        timezone = config.get("timezone")
        if isinstance(timezone, str) and timezone.strip():
            try:
                return ZoneInfo(timezone)
            except (ZoneInfoNotFoundError, ValueError):
                pass
    return dt.datetime.now().astimezone().tzinfo or dt.timezone.utc


def _timezone_name(config: dict[str, Any] | None) -> str | None:
    if not isinstance(config, dict):
        return None
    timezone = config.get("timezone")
    if not isinstance(timezone, str) or not timezone.strip():
        return None
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        return None
    return timezone


def _fx_fee_rate(config: dict[str, Any] | None) -> float:
    if isinstance(config, dict):
        fee_rate = config.get("fx_fee_rate")
        if _is_finite_number(fee_rate) and fee_rate >= 0:
            return float(fee_rate)
    return DEFAULT_FX_FEE_RATE


def _agy_base_jpy(config: dict[str, Any] | None) -> float:
    if isinstance(config, dict):
        base = config.get("agy_base_jpy")
        if _is_finite_number(base) and base >= 0:
            return float(base)
    return DEFAULT_AGY_BASE_JPY


def usd_to_jpy(
    usd: float, rate: float, fx_fee_rate: float = DEFAULT_FX_FEE_RATE
) -> float:
    amount = (
        Decimal(str(usd))
        * Decimal(str(rate))
        * (Decimal("1") + Decimal(str(fx_fee_rate)))
    )
    return float(amount)


def _budget_for_today(config: dict[str, Any]) -> float | None:
    budget = config.get("monthly_budget_usd")
    if not _is_finite_number(budget):
        return None
    today = _current_date(config)
    resolved_budget = float(budget)
    for override in config.get("budget_overrides", []):
        if not isinstance(override, dict):
            continue
        if override.get("start_date", "") <= today <= override.get("end_date", ""):
            value = override.get("budget_usd")
            if _is_finite_number(value):
                resolved_budget = max(resolved_budget, float(value))
    return resolved_budget


def _format_agy_opencode_body(
    cache: dict[str, Any], config: dict[str, Any] | None
) -> str:
    """agyベース月額とOpenCode利用額の円換算合計を返す。"""
    opencode_usd = cache.get("opencode_usd")
    fx_rate = cache.get("fx_rate")
    if (
        not _is_finite_number(opencode_usd)
        or opencode_usd < 0
        or not _is_finite_number(fx_rate)
        or fx_rate <= 0
    ):
        return ""
    total_jpy = _agy_base_jpy(config) + usd_to_jpy(
        float(opencode_usd), float(fx_rate), _fx_fee_rate(config)
    )
    return f"≈{_format_jpy(total_jpy)}"


def _format_codex_claude_body(cache: dict[str, Any], config: dict[str, Any]) -> str:
    """月額予算の要約をドル建て・アイコンなしで返す。"""
    total_usd = cache.get("cost_usd")
    if not _is_finite_number(total_usd) or total_usd < 0 or cache.get("stale"):
        return "利用額不明"
    budget = _budget_for_today(config)
    if not _is_finite_number(budget) or budget <= 0:
        return "利用額不明"
    ratio = math.floor(total_usd / budget * 100 + 0.5)
    summary = f"${total_usd:,.2f} / ${budget:,.2f} ({ratio}%)"
    pace = cache.get("pace_percent")
    if _is_finite_number(pace):
        diff = ratio - math.floor(float(pace) + 0.5)
        amount = total_usd - budget * float(pace) / 100
        direction = "under" if amount < 0 else "over" if amount > 0 else "on pace"
        summary += f" | {direction} ${abs(amount):,.2f} ({abs(diff)}pt)"
    return summary


def _read_codex_usage(config: dict[str, Any]) -> float:
    aqua_config = config.get("codex_aqua_config")
    if not isinstance(aqua_config, str) or not aqua_config:
        raise RuntimeError("Codex configuration unavailable")
    command = ["aqua", "-c", os.path.expanduser(aqua_config), "exec", "--", "codex", "app-server"]
    requests = [
        {"id": 1, "method": "initialize", "params": {"clientInfo": {"name": "usage", "version": "1"}}},
        {"method": "initialized"},
        {"id": 2, "method": "account/rateLimits/read"},
    ]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0) as process:
        try:
            assert process.stdin is not None and process.stdout is not None
            for request in requests:
                process.stdin.write((json.dumps(request) + "\n").encode())
            process.stdin.flush()
            deadline = time.monotonic() + 15
            pending = b""
            while time.monotonic() < deadline:
                ready, _, _ = select.select([process.stdout], [], [], max(0, deadline - time.monotonic()))
                if not ready:
                    break
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    response = json.loads(line)
                    if response.get("id") == 2:
                        credits = response["result"]["rateLimits"]["individualLimit"]["used"]
                        value = Decimal(str(credits))
                        if not value.is_finite() or value < 0:
                            raise RuntimeError("Invalid Codex usage")
                        return float((value * Decimal("0.04")).quantize(Decimal("0.01"), rounding="ROUND_CEILING"))
        finally:
            process.terminate()
    raise RuntimeError("Codex usage unavailable")


def _format_monthly_body(
    cache: dict[str, Any], config: dict[str, Any] | None
) -> str:
    """設定モードに応じた月額要約をアイコンなしで返す。"""
    mode = _resolve_mode(config)
    if mode == "codex_claude" and isinstance(config, dict):
        return _format_codex_claude_body(cache, config)
    if mode == "agy_opencode":
        return _format_agy_opencode_body(cache, config)
    return ""


def format_status(cache: dict[str, Any], config: dict[str, Any] | None) -> str:
    """Render the monthly usage summary with the status icon."""
    body = _format_monthly_body(cache, config)
    return f"󰚩 {body}" if body else ""


def _normalize_agy_bucket(
    key: str, entry: dict[str, Any], now: float | None = None
) -> dict[str, Any]:
    """5時間クォータのバケットを表示用の共通形式へ変換する。"""
    reset_time = entry.get("reset_time")
    reset_in_seconds = entry.get("reset_in_seconds")
    start_time = entry.get("start_time", entry.get("window_start"))
    reset_at = _parse_iso_timestamp(reset_time)
    start_at = _parse_iso_timestamp(start_time)
    return {
        "bucket": key,
        "remaining_fraction": min(1.0, max(0.0, float(entry["remaining_fraction"]))),
        "reset_time": reset_time if reset_at is not None else None,
        "reset_in_seconds": (
            int(reset_in_seconds)
            if _is_finite_number(reset_in_seconds) and reset_in_seconds >= 0
            else None
        ),
        "start_time": start_time if start_at is not None else None,
        "recorded_at": time.time() if now is None else float(now),
    }


def extract_agy_5h_quota(
    payload: Any, now: float | None = None
) -> dict[str, Any] | None:
    """agyのstatusLine入力から5時間クォータのバケットを1つ選んで正規化する。"""
    if not isinstance(payload, dict) or not isinstance(payload.get("quota"), dict):
        return None
    candidates = {
        key: entry
        for key, entry in payload["quota"].items()
        if isinstance(key, str)
        and key.endswith("-5h")
        and isinstance(entry, dict)
        and entry.get("disabled") is not True
        and _is_finite_number(entry.get("remaining_fraction"))
    }
    if not candidates:
        return None
    model = payload.get("model")
    model_text = ""
    if isinstance(model, dict):
        model_text = " ".join(
            str(model.get(name, "")).lower() for name in ("id", "display_name")
        )
    if "3p-5h" in candidates and any(
        hint in model_text for hint in AGY_THIRD_PARTY_MODEL_HINTS
    ):
        key = "3p-5h"
    elif "gemini-5h" in candidates:
        key = "gemini-5h"
    else:
        key = next(iter(candidates))
    return _normalize_agy_bucket(key, candidates[key], now=now)


def extract_agy_usage_quota(
    payload: Any, preferred_bucket: str | None = None, now: float | None = None
) -> dict[str, Any] | None:
    """agy usage --jsonから5時間クォータを、直前まで表示していたバケット優先で選ぶ。"""
    if not isinstance(payload, dict) or payload.get("status") != "SUCCESS":
        return None
    command = payload.get("command")
    data = command.get("data") if isinstance(command, dict) else None
    groups = data.get("groups") if isinstance(data, dict) else None
    if not isinstance(groups, list):
        return None
    candidates: dict[str, dict[str, Any]] = {}
    for group in groups:
        buckets = group.get("buckets") if isinstance(group, dict) else None
        if not isinstance(buckets, list):
            continue
        for bucket in buckets:
            if not isinstance(bucket, dict):
                continue
            key = bucket.get("id")
            if (
                isinstance(key, str)
                and key.endswith("-5h")
                and bucket.get("disabled") is not True
                and _is_finite_number(bucket.get("remaining_fraction"))
            ):
                candidates[key] = bucket
    if not candidates:
        return None
    if isinstance(preferred_bucket, str) and preferred_bucket in candidates:
        key = preferred_bucket
    elif "gemini-5h" in candidates:
        key = "gemini-5h"
    else:
        key = next(iter(candidates))
    return _normalize_agy_bucket(key, candidates[key], now=now)


def record_agy_statusline(
    raw_stdin: str, cache_path: Path, now: float | None = None
) -> bool:
    """statusLineの入力を保存する。不正な入力では既存キャッシュを保持する。"""
    try:
        payload = json.loads(raw_stdin)
    except (json.JSONDecodeError, TypeError):
        return False
    record = extract_agy_5h_quota(payload, now=now)
    if record is None:
        return False
    try:
        _atomic_json(cache_path, record)
    except OSError:
        return False
    return True


def format_agy_status(
    cache: dict[str, Any] | None, now: float | None = None
) -> str:
    """agyの5時間枠の使用率とペース差をアイコンなしで返す。"""
    if not isinstance(cache, dict) or not _is_finite_number(
        cache.get("remaining_fraction")
    ):
        return ""
    remaining_fraction = min(1.0, max(0.0, float(cache["remaining_fraction"])))
    used_percent = math.floor((1.0 - remaining_fraction) * 100 + 0.5)
    current = time.time() if now is None else float(now)
    reset_at = _parse_iso_timestamp(cache.get("reset_time"))
    recorded_at = cache.get("recorded_at")
    reset_in = cache.get("reset_in_seconds")
    if (
        reset_at is None
        and _is_finite_number(recorded_at)
        and _is_finite_number(reset_in)
        and reset_in >= 0
    ):
        reset_at = float(recorded_at) + float(reset_in)
    if reset_at is not None and reset_at <= current:
        # リセット後に古い使用率を出し続けないため非表示にする。
        return ""
    summary = f"{used_percent}% (5h)"
    if reset_at is None:
        return summary
    start_at = _parse_iso_timestamp(cache.get("start_time"))
    window = (
        reset_at - start_at
        if start_at is not None and start_at < reset_at
        else float(AGY_WINDOW_SECONDS)
    )
    remaining = reset_at - current
    if 0 < remaining <= window:
        elapsed_percent = math.floor((window - remaining) / window * 100 + 0.5)
        diff = used_percent - elapsed_percent
        direction = "under" if diff < 0 else "over" if diff > 0 else "on pace"
        summary += f" | {direction} {abs(diff)}pt"
    return summary


def _agy_cache_stale(cache: dict[str, Any] | None, now: float | None = None) -> bool:
    """statusLineの記録または前回の取得が古く、再取得が必要かを判定する。"""
    current = time.time() if now is None else float(now)
    if not isinstance(cache, dict):
        return True
    recorded_at = cache.get("recorded_at")
    last_attempt_at = cache.get("last_attempt_at")
    timestamps = [
        float(value)
        for value in (recorded_at, last_attempt_at)
        if _is_finite_number(value)
    ]
    if not timestamps:
        return True
    return current - max(timestamps) >= AGY_REFRESH_SECONDS


def _record_agy_attempt(cache_path: Path, now: float | None = None) -> None:
    """取得失敗でも既存の使用率を残したまま、次の再試行時刻を記録する。"""
    current = time.time() if now is None else float(now)
    cache = _load_json(cache_path) or {}
    cache["last_attempt_at"] = current
    try:
        _atomic_json(cache_path, cache)
    except OSError:
        pass


def refresh_agy_usage(cache_path: Path, now: float | None = None) -> bool:
    """agy usage --jsonで5時間クォータを更新する。失敗時は既存の記録を残す。"""
    current = time.time() if now is None else float(now)
    try:
        payload = _run_json([_command_path("agy"), "usage", "--json"])
    except (
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
        TypeError,
        ValueError,
    ):
        _record_agy_attempt(cache_path, now=current)
        return False
    previous = _load_json(cache_path)
    previous_recorded_at = (
        previous.get("recorded_at") if isinstance(previous, dict) else None
    )
    if (
        _is_finite_number(previous_recorded_at)
        and float(previous_recorded_at) > current
    ):
        # 取得中にstatusLineが新しい記録を書いた場合はそちらを優先する。
        return False
    preferred_bucket = previous.get("bucket") if isinstance(previous, dict) else None
    record = extract_agy_usage_quota(
        payload, preferred_bucket=preferred_bucket, now=current
    )
    if record is None:
        _record_agy_attempt(cache_path, now=current)
        return False
    record["last_attempt_at"] = current
    try:
        _atomic_json(cache_path, record)
    except OSError:
        return False
    return True


def combine_status_parts(parts: list[str]) -> str:
    non_empty = [part for part in parts if part]
    if not non_empty:
        return ""
    return f"󰚩 {' | '.join(non_empty)}"


def _config_path() -> Path:
    root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / "dotfiles" / "coding-agents-usage.json"


def _cache_path() -> Path:
    root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return root / "dotfiles" / "coding-agents-usage.json"


def _agy_cache_path() -> Path:
    root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return root / "dotfiles" / "agy-usage.json"


def _fx_cache_path() -> Path:
    root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return root / "dotfiles" / "fx-usd-jpy.json"


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _atomic_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(f".{os.getpid()}.{time.time_ns()}.tmp")
    descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
        stream.write(json.dumps(value))
    temporary.replace(path)


def _run_json(command: list[str]) -> Any:
    result = subprocess.run(
        command, check=False, capture_output=True, text=True, timeout=120
    )
    if result.returncode:
        raise RuntimeError(f"{command[0]} exited {result.returncode}")
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"{command[0]} returned invalid JSON") from exc


def _current_month(config: dict[str, Any] | None) -> str:
    return dt.datetime.now(_resolve_timezone(config)).strftime("%Y-%m")


def _current_date(config: dict[str, Any] | None) -> str:
    return dt.datetime.now(_resolve_timezone(config)).date().isoformat()


def _fetch_usd_jpy_rate(
    url: str = FX_API_URL, timeout: float = FX_TIMEOUT_SECONDS
) -> float:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    rates = payload.get("rates") if isinstance(payload, dict) else None
    rate = rates.get("JPY") if isinstance(rates, dict) else None
    if not _is_finite_number(rate) or rate <= 0:
        raise ValueError("USD/JPY rate unavailable")
    return float(rate)


def get_usd_jpy_rate(fx_cache_path: Path, today: str) -> float | None:
    """日次のUSD/JPYレートをキャッシュから返し、未取得・日付変更時のみ取得する。"""
    cached = _load_json(fx_cache_path)
    cached_rate = cached.get("rate") if isinstance(cached, dict) else None
    has_cached_rate = _is_finite_number(cached_rate) and cached_rate > 0
    if isinstance(cached, dict) and cached.get("date") == today and has_cached_rate:
        return float(cached_rate)
    try:
        rate = _fetch_usd_jpy_rate()
    except (
        OSError,
        urllib.error.URLError,
        json.JSONDecodeError,
        KeyError,
        TypeError,
        ValueError,
        TimeoutError,
    ):
        return float(cached_rate) if has_cached_rate else None
    _atomic_json(
        fx_cache_path,
        {"date": today, "rate": rate, "fetched_at": time.time()},
    )
    return rate


def _command_path(name: str) -> str:
    found = shutil.which(name)
    if found:
        return found
    data_dir = Path(
        os.environ.get(
            "MISE_DATA_DIR",
            Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
            / "mise",
        )
    )
    shim = data_dir / "shims" / name
    if shim.is_file() and os.access(shim, os.X_OK):
        return str(shim)
    aqua_root = Path(
        os.environ.get(
            "AQUA_ROOT_DIR",
            Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
            / "aquaproj-aqua",
        )
    )
    aqua_proxy = aqua_root / "bin" / name
    if aqua_proxy.is_file() and os.access(aqua_proxy, os.X_OK):
        return str(aqua_proxy)
    if name == "tasks":
        local_task = Path.home() / ".local/bin/tasks"
        if local_task.is_file() and os.access(local_task, os.X_OK):
            return str(local_task)
    return name


def _ccusage_monthly(
    subcommand: str,
    month: str,
    config: dict[str, Any] | None,
    extra_args: list[str] | None = None,
) -> float:
    command = [_command_path("ccusage"), subcommand, "monthly", "--last", "1"]
    if extra_args:
        command.extend(extra_args)
    timezone = _timezone_name(config)
    if timezone is not None:
        command.extend(["--timezone", timezone])
    command.append("--json")
    cost = monthly_cost(_run_json(command), month)
    if cost is None:
        raise RuntimeError(f"{subcommand} monthly usage unavailable")
    return cost


def _refresh(
    config: dict[str, Any] | None,
    cache_path: Path,
    fx_cache_path: Path | None = None,
) -> None:
    mode = _resolve_mode(config)
    if mode is None:
        return
    month = _current_month(config)
    today = _current_date(config)
    fx_path = _fx_cache_path() if fx_cache_path is None else fx_cache_path
    old = _load_json(cache_path) or {}
    if old.get("month") != month or old.get("mode") != mode:
        old = {}
    now = time.time()

    def keep_previous() -> None:
        preserved = dict(old)
        preserved.update(
            {
                "mode": mode,
                "month": month,
                "stale": True,
                "error": True,
                "last_attempt_at": now,
            }
        )
        _atomic_json(cache_path, preserved)

    fx_rate = get_usd_jpy_rate(fx_path, today) if mode == "agy_opencode" else None
    if not _is_finite_number(fx_rate) or fx_rate <= 0:
        old_rate = old.get("fx_rate")
        fx_rate = (
            float(old_rate)
            if _is_finite_number(old_rate) and old_rate > 0
            else None
        )

    if mode == "agy_opencode":
        try:
            if fx_rate is None:
                raise RuntimeError("USD/JPY rate unavailable")
            opencode_usd = _ccusage_monthly("opencode", month, config)
        except (
            OSError,
            RuntimeError,
            subprocess.TimeoutExpired,
            KeyError,
            TypeError,
            ValueError,
        ):
            keep_previous()
            return
        _atomic_json(
            cache_path,
            {
                "mode": mode,
                "month": month,
                "opencode_usd": opencode_usd,
                "fx_rate": fx_rate,
                "updated_at": now,
                "last_attempt_at": now,
                "stale": False,
                "error": False,
            },
        )
        return

    previous_pace = old.get("pace_percent") if old.get("month") == month else None
    try:
        claude = _ccusage_monthly("claude", month, config, ["--mode", "calculate"])
        codex = _read_codex_usage(config or {})
    except (
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
        KeyError,
        TypeError,
        ValueError,
    ):
        keep_previous()
        return

    cache: dict[str, Any] = {
        "mode": mode,
        "month": month,
        "cost_usd": claude + codex,
        "codex_usd": codex,
        "fx_rate": fx_rate,
        "pace_percent": previous_pace,
        "updated_at": now,
        "last_attempt_at": now,
        "stale": False,
        "error": False,
    }
    try:
        work = _run_json([_command_path("tasks"), "work", "summary"])
        target_hours = work.get("target_hours") if isinstance(work, dict) else None
        cumulative_hours = (
            work.get("cumulative_hours") if isinstance(work, dict) else None
        )
        if (
            _is_finite_number(target_hours)
            and _is_finite_number(cumulative_hours)
            and target_hours > 0
        ):
            cache["pace_percent"] = math.floor(
                cumulative_hours / target_hours * 100 + 0.5
            )
    except (OSError, RuntimeError, subprocess.TimeoutExpired, TypeError, ValueError):
        cache["error"] = True
    _atomic_json(cache_path, cache)


def _request_refresh(cache_path: Path, argument: str = "--refresh") -> None:
    lock = cache_path.with_suffix(".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        try:
            if time.time() - lock.stat().st_mtime <= LOCK_STALE_SECONDS:
                return
            lock.unlink()
        except FileNotFoundError:
            pass
        try:
            descriptor = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return
    os.close(descriptor)
    try:
        subprocess.Popen(
            [sys.executable, str(Path(__file__).resolve()), argument],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        lock.unlink(missing_ok=True)
        raise


def _request_agy_refresh(cache_path: Path) -> None:
    _request_refresh(cache_path, "--refresh-agy")


def _has_valid_codex_claude_config(config: dict[str, Any] | None) -> bool:
    if not isinstance(config, dict):
        return False
    budget = config.get("monthly_budget_usd")
    if not _is_finite_number(budget) or budget <= 0:
        return False
    return _timezone_name(config) is not None


def _is_monthly_active(config: dict[str, Any] | None) -> bool:
    mode = _resolve_mode(config)
    if mode == "agy_opencode":
        return True
    if mode == "codex_claude":
        return _has_valid_codex_claude_config(config)
    return False


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--record-agy-statusline":
        # agyは連続失敗でstatusLineを無効化するため、何があっても0で終える。
        try:
            record_agy_statusline(sys.stdin.read(), _agy_cache_path())
        except Exception:
            pass
        return 0

    config = _load_json(_config_path())
    mode = _resolve_mode(config)
    monthly_active = _is_monthly_active(config)
    cache_path = _cache_path()
    if len(sys.argv) > 1 and sys.argv[1] == "--refresh":
        if monthly_active:
            try:
                _refresh(config, cache_path)
            finally:
                cache_path.with_suffix(".lock").unlink(missing_ok=True)
        return 0

    agy_cache_path = _agy_cache_path()
    if len(sys.argv) > 1 and sys.argv[1] == "--refresh-agy":
        try:
            refresh_agy_usage(agy_cache_path)
        finally:
            agy_cache_path.with_suffix(".lock").unlink(missing_ok=True)
        return 0

    agy_cache = _load_json(agy_cache_path)
    parts = [format_agy_status(agy_cache)]
    if _agy_cache_stale(agy_cache):
        try:
            _request_agy_refresh(agy_cache_path)
        except OSError:
            pass
    if monthly_active and mode is not None:
        month = _current_month(config)
        cache = _load_json(cache_path)
        if cache is None or cache.get("month") != month or cache.get("mode") != mode:
            cache = {"mode": mode, "month": month}
        age = time.time() - float(
            cache.get("last_attempt_at", cache.get("updated_at", 0))
        )
        retry_interval = 60 if cache.get("stale") else REFRESH_SECONDS
        if age >= retry_interval or (mode == "codex_claude" and "cost_usd" not in cache):
            try:
                _request_refresh(cache_path)
            except OSError:
                pass
        monthly = _format_monthly_body(cache, config)
        if mode == "agy_opencode":
            parts.insert(0, monthly)
        else:
            parts.append(monthly)
    print(combine_status_parts(parts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
