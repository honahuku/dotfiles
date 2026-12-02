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
    return f"${value:.2f}"


def _budget_for_today(config: dict[str, Any]) -> float | None:
    budget = config.get("monthly_budget_usd")
    if not isinstance(budget, (int, float)) or isinstance(budget, bool):
        return None
    today = dt.datetime.now(ZoneInfo(config["timezone"])).date().isoformat()
    resolved_budget = float(budget)
    for override in config.get("budget_overrides", []):
        if not isinstance(override, dict):
            continue
        if override.get("start_date", "") <= today <= override.get("end_date", ""):
            value = override.get("budget_usd")
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                resolved_budget = max(resolved_budget, float(value))
    return resolved_budget


def format_status(cache: dict[str, Any], config: dict[str, Any]) -> str:
    """Render the same single-total summary previously shown in Neovim."""
    total = cache.get("cost_usd")
    if not isinstance(total, (int, float)) or isinstance(total, bool):
        claude = cache.get("claude_usd")
        codex = cache.get("codex_usd")
        if all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            for value in (claude, codex)
        ):
            total = float(claude) + float(codex)
    if (
        not isinstance(total, (int, float))
        or isinstance(total, bool)
        or not math.isfinite(total)
    ):
        return ""
    budget = _budget_for_today(config)
    if not isinstance(budget, (int, float)) or budget <= 0:
        return ""
    ratio = math.floor(float(total) / budget * 100 + 0.5)
    pace = cache.get("pace_percent")
    summary = (
        f"󰚩 ≈{_format_money(float(total))} / 上限 {_format_money(float(budget))} "
        f"({ratio}%"
    )
    if isinstance(pace, (int, float)) and not isinstance(pace, bool):
        diff = ratio - math.floor(float(pace) + 0.5)
        pace_label = f"ペース {diff:+d}pt" if diff else "ペース通り"
        summary += f", {pace_label}"
    return f"{summary})"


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
    if old.get("month") != month:
        old = {}
    now = time.time()
    previous_cost = old.get("cost_usd")
    if not isinstance(previous_cost, (int, float)) or isinstance(previous_cost, bool):
        claude = old.get("claude_usd")
        codex = old.get("codex_usd")
        if all(
            isinstance(value, (int, float)) and not isinstance(value, bool)
            for value in (claude, codex)
        ):
            previous_cost = float(claude) + float(codex)
    previous_pace = old.get("pace_percent") if old.get("month") == month else None

    def keep_previous_cost() -> None:
        old.update(
            {"month": month, "stale": True, "error": True, "last_attempt_at": now}
        )
        if isinstance(previous_cost, (int, float)) and not isinstance(
            previous_cost, bool
        ):
            old["cost_usd"] = previous_cost
        if isinstance(previous_pace, (int, float)) and not isinstance(
            previous_pace, bool
        ):
            old["pace_percent"] = previous_pace
        _atomic_json(cache_path, old)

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
        if claude is None:
            raise RuntimeError("Claude monthly usage unavailable")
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
        if codex is None:
            raise RuntimeError("Codex monthly usage unavailable")
    except (
        OSError,
        RuntimeError,
        subprocess.TimeoutExpired,
        KeyError,
        TypeError,
        ValueError,
    ):
        keep_previous_cost()
        return

    cache = {
        "month": month,
        "cost_usd": claude + codex,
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
            isinstance(target_hours, (int, float))
            and not isinstance(target_hours, bool)
            and isinstance(cumulative_hours, (int, float))
            and not isinstance(cumulative_hours, bool)
            and target_hours > 0
        ):
            cache["pace_percent"] = math.floor(
                cumulative_hours / target_hours * 100 + 0.5
            )
    except (OSError, RuntimeError, subprocess.TimeoutExpired, TypeError, ValueError):
        cache["error"] = True
    _atomic_json(cache_path, cache)


def _request_refresh(cache_path: Path) -> None:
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
        print()
        return 0
    budget = config.get("monthly_budget_usd")
    timezone = config.get("timezone")
    if (
        isinstance(budget, bool)
        or not isinstance(budget, (int, float))
        or budget <= 0
        or not isinstance(timezone, str)
    ):
        print()
        return 0
    try:
        ZoneInfo(timezone)
    except (ZoneInfoNotFoundError, ValueError):
        print()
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
            "cost_usd": None,
            "pace_percent": None,
        }
    age = time.time() - float(cache.get("last_attempt_at", cache.get("updated_at", 0)))
    if age >= REFRESH_SECONDS:
        try:
            _request_refresh(cache_path)
        except OSError:
            pass
    print(format_status(cache, config))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
