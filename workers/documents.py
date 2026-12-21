"""File worker boundary. Original bytes are never saved by the worker."""
import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator as Validator
from .core import ROOT

SCHEMA = json.loads(Path(__file__).with_name("file-contract.json").read_text())
REQUEST = Validator(SCHEMA["$defs"]["request"])
RESULT = Validator(SCHEMA["$defs"]["result"], format_checker=Validator.FORMAT_CHECKER)
MAX = 10 * 1024 * 1024


def inspect_file(request):
    REQUEST.validate(request)
    raw = base64.b64decode(request["content_base64"], validate=True)
    if not 0 < len(raw) <= MAX:
        raise ValueError("File size")
    result = {k:request[k] for k in ("version","case_id","request_id","source_id")}
    result.update(sha256=hashlib.sha256(raw).hexdigest(), md5=hashlib.md5(raw,usedforsecurity=False).hexdigest(), size=len(raw),
                  observed_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  kind="Binary", extracted={}, metadata={}, excerpt="", references=[], reason=None)
    try:
        proc = subprocess.run([sys.executable, "-I", str(ROOT / "workers/reader.py")],
            input=raw, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=12,
            env={k:v for k,v in os.environ.items() if k.upper() in
                 ("SYSTEMROOT","WINDIR","TEMP","TMP","LANG")})
        if proc.returncode:
            result["reason"] = "invalid_input"
        else:
            fields = json.loads(proc.stdout)
            for k in ("kind","metadata","excerpt","references","reason","extracted"):
                result[k] = fields[k]
    except subprocess.TimeoutExpired:
        result["reason"] = "timeout"
    except (OSError, KeyError, ValueError):
        result["reason"] = "internal_error"
    result["status"] = "partial" if result["reason"] else "completed"
    RESULT.validate(result)
    return result
