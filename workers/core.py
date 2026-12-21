"""Bounded, explicitly registered analysis functions for a single source."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from uuid import uuid4
from jsonschema import Draft202012Validator as Validator

from . import entities

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT / "workers/contracts/contract.json").read_text(encoding="utf8"))
REQUEST = Validator(SCHEMA["$defs"]["request"])
RESULT = Validator(SCHEMA["$defs"]["result"], format_checker=Validator.FORMAT_CHECKER)


@dataclass(frozen=True)
class Plugin:
    function: object
    kind: str = ""
    version: str = "1.0"


REGISTRY = {
    "normalize": Plugin(entities.normalize),
    "phone_metadata": Plugin(entities.phone_metadata, "phone"),
    "email_domain": Plugin(entities.email_domain, "email"),
    "evidence_match": Plugin(entities.evidence_match),
}


def key(*parts):
    return sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


class Limit(Exception):
    pass


class Context:
    def __init__(self, request):
        self.case = request["case_id"]
        self.source = request["source_id"]
        self.when = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.nodes = {}
        self.observations = []
        self.edges = []
        self.module = None
        self.invalid = set()
        for seed in request["seeds"]:
            try:
                self.entity(seed["kind"], entities.canonical(seed))
            except ValueError:
                self.invalid.add(seed['kind'])
        self.submitted = tuple(self.nodes.values())

    def entity(self, kind, value):
        uid = key(self.case, kind, value)
        return self.nodes.setdefault(uid, dict(id=uid, kind=kind, canonical=value))

    def of_kind(self, kind):
        return (n for n in self.submitted if n["kind"] == kind)

    def observe(self, node, attribute, value, basis):
        row = dict(entity_id=node["id"], module=self.module,
                   module_version=REGISTRY[self.module].version, attribute=attribute,
                   value=value, basis=basis, source_id=self.source, observed_at=self.when)
        if row not in self.observations:
            if len(self.observations) >= 200:
                raise Limit
            self.observations.append(row)

    def link(self, left, right, predicate):
        if len(self.edges) >= 200:
            raise Limit
        self.edges.append(dict(subject=left["id"], predicate=predicate,
                               target=right["id"], source_id=self.source))


def analyze(request):
    REQUEST.validate(request)
    ctx = Context(request)
    runs = []
    for name in request["modules"]:
        ctx.module = name
        plugin = REGISTRY[name]
        status, reason = "completed", None
        if not ctx.submitted or (plugin.kind in ctx.invalid and not any(ctx.of_kind(plugin.kind))):
            status, reason = "failed", "invalid_input"
        elif plugin.kind and not any(ctx.of_kind(plugin.kind)):
            status, reason = "skipped", "unsupported"
        else:
            before = ctx.nodes.copy(), len(ctx.observations), len(ctx.edges)
            try:
                plugin.function(ctx)
                if ctx.invalid and (not plugin.kind or plugin.kind in ctx.invalid):
                    status, reason = "failed", "invalid_input"
            except Limit:
                status, reason = "failed", "limit"
            except Exception:
                ctx.nodes, obs, edges = before
                del ctx.observations[obs:]
                del ctx.edges[edges:]
                status, reason = "failed", "internal_error"
        runs.append(dict(module=name, status=status, reason=reason))
    state = "completed"
    if ctx.invalid or any(run["status"] != "completed" for run in runs):
        state = "partial" if ctx.observations or ctx.edges or any(
            run["status"] == "completed" for run in runs) else "failed"
    result = dict(version="1.0", case_id=ctx.case, request_id=request["request_id"],
                  job_id=uuid4().hex, status=state, entities=list(ctx.nodes.values()),
                  observations=ctx.observations, edges=ctx.edges, runs=runs)
    RESULT.validate(result)
    return result
