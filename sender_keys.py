"""Optional local, Windows account protected API keys. No keys in command arguments."""
import getpass
import os
from pathlib import Path
import secrets
import sys

from access import dpapi

FILE = Path(__file__).resolve().parent
NAMES = ("EMAILREP_API_KEY", "CLEANTALK_API_KEY")


def location(name):
    if name not in NAMES:
        raise ValueError("Unrecognized setting")
    return FILE / (".fieldbook-" + name.lower() + ".dpapi")


def read(name):
    path = location(name)
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        raw = dpapi(path.read_bytes(), True).decode("ascii")
    except (OSError, ValueError):
        return ""
    prefix = "Fieldbook/" + name + "/"
    return raw[len(prefix):] if raw.startswith(prefix) else ""


def store(name, value):
    path = location(name)
    if not 1 <= len(value) <= 1024 or not value.isascii() or any(not 33 <= ord(c) < 127 for c in value):
        raise ValueError("Expected a single API key without spaces.")
    raw = ("Fieldbook/" + name + "/" + value).encode("ascii")
    encrypted = dpapi(raw)
    if dpapi(encrypted, True) != raw:
        raise ValueError("Windows protection verification failed.")
    tmp = path.with_name(".fieldbook-" + secrets.token_hex(12) + ".dpapi")
    with tmp.open("xb") as stream:
        stream.write(encrypted)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def configure():
    if not sys.stdin.isatty():
        raise SystemExit("Open Configure-Sender-Keys.cmd in a local Windows console.")
    print("Fieldbook sender reputation | private to this Windows account")
    print("Press Enter to leave a key unchanged. Type REMOVE to forget a stored key.")
    for name in NAMES:
        if os.getenv(name, "").strip():
            print(name, "is provided by the environment and takes priority.")
        key = getpass.getpass(name + " (hidden): ").strip()
        if key == "REMOVE":
            location(name).unlink(missing_ok=True)
        elif key:
            store(name, key)
            print(name, "saved. Validation requires a confirmed provider request.")
    print("Refresh Fieldbook to recheck which keys are present.")


if __name__ == "__main__":
    configure()

