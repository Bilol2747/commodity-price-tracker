"""Merges new quotes into data/prices.json, the project's small database."""

import json
from datetime import datetime, timedelta

LOG_LIMIT = 1000
STALE_AFTER = timedelta(days=7)


def load(path):
    """Read the database, or start an empty one."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"last_run": None, "materials": {}, "fetch_log": []}


def save(path, data):
    """Write the database as readable JSON, so every change is visible in Git."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def record_success(data, key, info, quote, now):
    """Store the new quote and add its days to the history."""
    old = data["materials"].get(key, {})
    history = {row["date"]: row for row in old.get("history", [])}
    published = {row["date"]: row for row in quote["history"]}
    history.update(published)

    # Until the site publishes the daily row, the quote stands in for its own trading day
    # and is replaced on every fetch, because the price still moves.
    day = quote["market_time"][:10]
    if day not in published and None not in (quote["open"], quote["high"], quote["low"]):
        history[day] = {
            "date": day,
            "open": quote["open"],
            "high": quote["high"],
            "low": quote["low"],
            "close": quote["last"],
        }

    data["materials"][key] = {
        **info,
        **quote,
        "history": [history[date] for date in sorted(history)],
        "fetched_at": now.isoformat(),
        "error": None,
    }
    _log(data, key, now, quote["last"], quote["currency"], quote["market_time"], "ok")


def record_failure(data, key, info, error, now):
    """Keep the last good price, but say that this attempt failed."""
    material = data["materials"].setdefault(key, {**info, "history": [], "fetched_at": None})
    material["error"] = str(error)
    _log(data, key, now, None, None, None, "error")


def is_stale(material, now):
    """True when the source itself has not published a new price for a week."""
    market_time = material.get("market_time")
    return bool(market_time) and now - datetime.fromisoformat(market_time) > STALE_AFTER


def _log(data, key, now, price, currency, market_time, status):
    data["fetch_log"].append(
        {
            "fetched_at": now.isoformat(),
            "material": key,
            "price": price,
            "currency": currency,
            "market_time": market_time,
            "status": status,
        }
    )
    data["fetch_log"] = data["fetch_log"][-LOG_LIMIT:]
