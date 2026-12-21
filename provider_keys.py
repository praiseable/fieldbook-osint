"""Library API credentials. One encrypted record per provider, scoped to this Windows user."""
import json
import os
from pathlib import Path
import secrets

from access import dpapi

ROOT = Path(__file__).resolve().parent
GROUPS = {
    "serpapi": ("SERPAPI_KEY",),
    "youtube": ("YOUTUBE_API_KEY",),
    "courtlistener": ("COURTLISTENER_TOKEN",),
    "muckrock": ("MUCKROCK_API_KEY",),
    "core": ("CORE_API_KEY",),
    "opencorporates": ("OPENCORPORATES_API_TOKEN",),
    "google": ("GOOGLE_SEARCH_KEY", "GOOGLE_SEARCH_CX"),
    "brave": ("BRAVE_SEARCH_API_KEY",),
    "ebay": ("EBAY_ACCESS_TOKEN",),
    "blockchair": ("BLOCKCHAIR_KEY",),
}
OWNER = {field: group for group, fields in GROUPS.items() for field in fields}


def location(group):
    if group not in GROUPS:
        raise ValueError("Unknown credential group")
    return ROOT / (".fieldbook-provider-" + group + ".dpapi")


def valid(value):
    return isinstance(value, str) and 3 <= len(value) <= 8192 and all(33 <= ord(c) <= 126 for c in value)


def read_group(group):
    fields = GROUPS[group]
    values = {key: os.getenv(key, "").strip() for key in fields}
    if not all(values.values()):
        try:
            record = json.loads(dpapi(location(group).read_bytes(), True))
            if record["group"] == group and isinstance(record["values"], dict):
                for field in fields:
                    stored = record["values"].get(field)
                    if not values[field] and valid(stored):
                        values[field] = stored
        except (ValueError, TypeError, OSError, KeyError):
            pass
    return values


def read(field):
    return read_group(OWNER[field])[field]


def store(group, values):
    path = location(group)
    fields = {k for k in GROUPS[group] if not os.getenv(k, "").strip()}
    if not fields or set(values) != fields or not all(map(valid, values.values())):
        raise ValueError("Enter all required values without spaces. Environment settings have priority.")
    raw = json.dumps(dict(group=group, values=values)).encode("ascii")
    encrypted = dpapi(raw)
    if dpapi(encrypted, True) != raw:
        raise ValueError("Windows protection verification failed")
    tmp = path.with_name(".fieldbook-" + secrets.token_hex(12) + ".dpapi")
    try:
        with tmp.open("xb") as stream:
            stream.write(encrypted)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)

