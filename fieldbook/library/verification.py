"""Short-lived proof of successful original provider requests, without queries or results."""
from datetime import datetime, timezone
import sqlite3
import time

from fieldbook.providers import original_sources as original


CONDITIONAL = {**original.BLOCKED, **original.KEYED}
WINDOW = 24 * 60 * 60


def initialize(db):
    db.execute("CREATE TABLE IF NOT EXISTS provider_checks (provider TEXT PRIMARY KEY, checked INTEGER NOT NULL)")
    db.execute("DELETE FROM provider_checks WHERE checked<=?", (int(time.time()) - WINDOW,))


def record(connect, result):
    """Called only for server-side results after consent and provider validation."""
    name = result["provider"]
    if name not in CONDITIONAL.values():
        return
    rows = result["rows"]
    success = not result.get("error") and any(
        row.get("kind") == name and row.get("retrieved") and row.get("title") for row in rows
    )
    if not success and result.get("error") in {
        original.ERRORS["publisher"], original.ERRORS["sender"], "Wait a moment before retrying"
    }:
        return
    try:
        with connect() as db:
            if success:
                db.execute("INSERT OR REPLACE INTO provider_checks(provider,checked) VALUES (?,?)",
                           (name, int(time.time())))
            else:
                db.execute("DELETE FROM provider_checks WHERE provider=?", (name,))
        result["check_updated"] = True
    except sqlite3.Error:
        # An unavailable local store must not discard an otherwise valid provider response.
        result["check_updated"] = False


def recent(connect):
    now = int(time.time())
    try:
        with connect() as db:
            checks = db.execute("SELECT provider, checked FROM provider_checks").fetchall()
            enabled = original.configured() if checks else {}
            active = {}
            for name, checked in checks:
                if (name not in CONDITIONAL.values() or not enabled.get(name, True)
                        or not isinstance(checked, int) or not now - WINDOW < checked <= now):
                    db.execute("DELETE FROM provider_checks WHERE provider=?", (name,))
                    continue
                active[name] = datetime.fromtimestamp(checked, timezone.utc).isoformat(timespec="seconds")
            return active
    except sqlite3.Error:
        return {}


def apply(data, verified):
    if not verified:
        return data
    forms = []
    for row in data["forms"]:
        key = CONDITIONAL.get((row["page"], row["number"]))
        if key and key in verified:
            when = verified[key]
            detail = original.CARDS[key][3] + " Last successful check on this device at " + when + "."
            row = dict(row, live=key, option=key, mode="search", inside=True, outcome="Live",
                       status="Provider", original_action=key, original_note=detail, description=detail,
                       verified_at=when, needed_key=original.KEYS.get(key, ""))
        forms.append(row)
    return dict(data, forms=forms)
