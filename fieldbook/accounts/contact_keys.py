"""Retrieve a previously identified correspondent's published Proton encryption key."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import quote

from fieldbook import ROOT
CONTACTS = ROOT / ".fieldbook-pgp-contacts.json"
ENDPOINT = "https://api.protonmail.ch/pks/lookup?op=get&search="
# Public contact and PKS URL from https://proton.me/.well-known/security.txt.
# First observed fingerprint, not an independent attestation of identity.
EXAMPLE = "security@proton.me"
FIRST_SEEN = "c4bc9337cc23a0ba855a3ef32ee753bbba66ee76"


def expected(address):
    if not re.fullmatch(r"[a-z0-9_+.-]{1,64}@[a-z0-9.-]{1,90}\.[a-z]{2,24}", address):
        raise ValueError("pgp_contact")
    if address == EXAMPLE:
        return FIRST_SEEN
    try:
        configured = json.loads(CONTACTS.read_text(encoding="utf-8-sig"))
        pin = configured[address].replace(" ", "").lower()
        if re.fullmatch(r"(?:[a-f0-9]{40}|[a-f0-9]{64})", pin):
            return pin
    except (OSError, ValueError, KeyError, AttributeError, TypeError):
        pass
    raise ValueError("pgp_contact")


def read_key(url):
    from fieldbook.providers.sources import build_opener, NoRedirect, Request
    req = Request(url, headers={"User-Agent": "FieldbookLocal/1.0 (public key reader)", "Accept": "application/pgp-keys"})
    with build_opener(NoRedirect).open(req, timeout=14) as response:
        if response.status != 200 or response.headers.get_content_type() not in {"application/pgp-keys", "text/plain"}:
            raise ValueError()
        data = response.read(65537)
    if len(data) > 65536 or not data.startswith(b"-----BEGIN PGP PUBLIC KEY BLOCK-----") or not data.rstrip().endswith(b"-----END PGP PUBLIC KEY BLOCK-----"):
        raise ValueError()
    if data.count(b"-----BEGIN ") != 1:
        raise ValueError()
    return data.decode("ascii")


def inspect_key(armor, address, pin):
    node = shutil.which("node")
    if not node:
        raise ValueError()
    p = subprocess.run([node, str(Path(__file__).with_name("verify-public-key.cjs"))], cwd=ROOT,
                       input=json.dumps(dict(armoredKey=armor, recipient=address, pin=pin)).encode(),
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=8, check=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    result = json.loads(p.stdout)
    if result["fingerprint"].lower() != pin:
        raise ValueError()
    return result


def public_key(query):
    from fieldbook.providers.sources import row
    address = query.strip().lower()
    pin = expected(address)
    url = ENDPOINT + quote(address, safe="@")
    try:
        armored = read_key(url)
        key = inspect_key(armored, address, pin)
        meta = {"Primary fingerprint": key["fingerprint"], "Algorithm": key["algorithm"],
                "Created": key["created"], "Expires": key["expires"],
                "File SHA-256": hashlib.sha256(armored.encode("ascii")).hexdigest()}
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        raise ValueError("pgp_unverified") from None
    yield dict(row("Proton · public encryption key", url, key["algorithm"], key["fingerprint"]),
               metadata=meta, public_key=armored,
               provider_note="Matches the saved fingerprint and signed primary address. Verify trust independently before use.")

