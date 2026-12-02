#!/usr/bin/env python3
"""Show cached local coding-agent cost estimates for tmux."""

from __future__ import annotations

import datetime as dt
import json
import math
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

REFRESH_SECONDS = 15 * 60
LOCK_STALE_SECONDS = 10 * 60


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


def _format_money(value: float) -> str:
    return f"${value:,.2f}"


def _budget_for_today(config: dict[str, Any]) -> float | None:
    budget = config.get("monthly_budget_usd")
    if not isinstance(budget, (int, float)) or isinstance(budget, bool):
        return None
    today = dt.datetime.now(ZoneInfo(config["timezone"])).date().isoformat()
    for override in config.get("budget_overrides", []):
        if not isinstance(override, dict):
            continue
        if override.get("start_date", "") <= today <= override.get("end_date", ""):
            value = override.get("budget_usd")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                return float(value)
    return float(budget)


def format_status(cache: dict[str, Any], config: dict[str, Any]) -> str:
    """Render cost, budget progress, pace, and data freshness explicitly."""
    parts = ["API-est."]
    costs_incomplete = False
    incomplete = False
    total = 0.0
    for label, key in (("Claude", "claude_usd"), ("Codex", "codex_usd")):
        value = cache.get(key)
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            parts.append(f"{label} {_format_money(float(value))}")
            total += float(value)
        else:
            parts.append(f"{label} ?")
            costs_incomplete = True
            incomplete = True

    budget = _budget_for_today(config)
    if isinstance(budget, (int, float)) and budget > 0 and not costs_incomplete:
        parts.append(f"{math.ceil(total / budget * 100)}% budget")
    elif budget is not None:
        parts.append("budget ?")

    pace = cache.get("pace_diff_usd")
    if isinstance(pace, (int, float)) and not isinstance(pace, bool):
        sign = "+" if pace > 0 else "-" if pace < 0 else ""
        parts.append(f"pace {sign}${abs(float(pace)):,.2f}")
    else:
        parts.append("pace ?")
        incomplete = True
    if incomplete:
        parts.append("incomplete")
    if cache.get("stale"):
        parts.append("stale")
    if cache.get("loading"):
        parts.append("loading")
    if cache.get("error"):
        parts.append("error")
    return " | ".join(parts)


def _config_path() -> Path:
    root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / "dotfiles" / "coding-agents-usage.json"


def _cache_path() -> Path:
    root = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    return root / "dotfiles" / "coding-agents-usage.json"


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


def _current_month(config: dict[str, Any]) -> str:
    return dt.datetime.now(ZoneInfo(config["timezone"])).strftime("%Y-%m")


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
    if name == "tasks":
        local_task = Path.home() / ".local/bin/tasks"
        if local_task.is_file() and os.access(local_task, os.X_OK):
            return str(local_task)
    return name


def _refresh(config: dict[str, Any], cache_path: Path) -> None:
    month = _current_month(config)
    old = _load_json(cache_path) or {}
    now = time.time()
    try:
        claude = monthly_cost(
            _run_json(
                [
                    _command_path("ccusage"),
                    "claude",
                    "monthly",
                    "--last",
                    "1",
                    "--mode",
                    "calculate",
                    "--timezone",
                    config["timezone"],
                    "--json",
                ]
            ),
            month,
        )
        codex = monthly_cost(
            _run_json(
                [
                    _command_path("ccusage"),
                    "codex",
                    "monthly",
                    "--last",
                    "1",
                    "--timezone",
                    config["timezone"],
                    "--json",
                ]
            ),
            month,
        )
        work = _run_json([_command_path("tasks"), "work", "summary"])
        if not isinstance(work, dict):
            work = {}
        target_hours = work.get("target_hours")
        cumulative_hours = work.get("cumulative_hours")
        pace_diff = None
        if (
            claude is not None
            and codex is not None
            and isinstance(target_hours, (int, float))
            and isinstance(cumulative_hours, (int, float))
            and target_hours > 0
        ):
            budget = float(config["monthly_budget_usd"])
            expected_spend = budget * cumulative_hours / target_hours
            pace_diff = round(claude + codex - expected_spend, 2)
        _atomic_json(
            cache_path,
            {
                "month": month,
                "claude_usd": claude,
                "codex_usd": codex,
                "pace_diff_usd": pace_diff,
                "updated_at": now,
                "last_attempt_at": now,
                "stale": False,
                "error": claude is None or codex is None or pace_diff is None,
            },
        )
    except (
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
        KeyError,
        TypeError,
        ValueError,
    ):
        # Keep the previous amounts visible but mark them stale; silently replacing
        # a failed refresh with zero could hide unexpectedly high usage.
        old.update({"stale": True, "error": True, "last_attempt_at": now})
        old.setdefault("month", month)
        old.setdefault("claude_usd", None)
        old.setdefault("codex_usd", None)
        old.setdefault("pace_diff_usd", None)
        _atomic_json(cache_path, old)


def _request_refresh(config: dict[str, Any], cache_path: Path) -> None:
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
            [sys.executable, str(Path(__file__).resolve()), "--refresh"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        lock.unlink(missing_ok=True)
        raise


def main() -> int:
    config_path = _config_path()
    config = _load_json(config_path)
    if config is None:
        print("API-est. settings missing")
        return 0
    budget = config.get("monthly_budget_usd")
    timezone = config.get("timezone")
    if (
        isinstance(budget, bool)
        or not isinstance(budget, (int, float))
        or budget <= 0
        or not isinstance(timezone, str)
    ):
        print("API-est. settings invalid")
        return 0
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        print("API-est. settings invalid")
        return 0
    cache_path = _cache_path()
    if len(sys.argv) > 1 and sys.argv[1] == "--refresh":
        try:
            _refresh(config, cache_path)
        finally:
            cache_path.with_suffix(".lock").unlink(missing_ok=True)
        return 0

    month = _current_month(config)
    cache = _load_json(cache_path)
    if cache is None or cache.get("month") != month:
        cache = {
            "month": month,
            "claude_usd": None,
            "codex_usd": None,
            "pace_diff_usd": None,
            "stale": False,
            "error": False,
        }
    age = time.time() - float(cache.get("last_attempt_at", cache.get("updated_at", 0)))
    if age >= REFRESH_SECONDS:
        try:
            _request_refresh(config, cache_path)
            cache["stale"] = cache.get("updated_at") is not None
            cache["loading"] = cache.get("updated_at") is None
        except OSError:
            cache["error"] = True
    print(format_status(cache, config))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
