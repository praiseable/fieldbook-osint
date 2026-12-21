"""Combine already validated results from one case without persistent storage."""
from .core import RESULT, key
from .documents import RESULT as FILE_RESULT


def combine(case_id, results):
    nodes, files, evidence, edges = {}, {}, {}, {}
    for record in results:
        if record["case_id"] != case_id:
            raise ValueError("Cross-case input")
        if "sha256" in record:
            FILE_RESULT.validate(record)
            group = files.setdefault(record["sha256"], {})
            group.setdefault(record["source_id"], record)
            continue
        RESULT.validate(record)
        ids = {}
        for entity in record["entities"]:
            uid = key(case_id, entity["kind"], entity["canonical"])
            if entity["id"] in ids:
                raise ValueError("Duplicate entity ID")
            ids[entity["id"]] = uid
            nodes[uid] = dict(entity,id=uid)
        for obs in record["observations"]:
            value = dict(obs, entity_id=ids[obs["entity_id"]])
            signature = tuple(sorted((k,v) for k,v in value.items() if k!="observed_at"))
            evidence.setdefault(signature, value)
        for edge in record["edges"]:
            left,right = ids[edge["subject"]],ids[edge["target"]]
            if edge["predicate"]=="co_mentioned":
                left,right = sorted((left,right))
            value = dict(edge,subject=left,target=right)
            edges[tuple(sorted(value.items()))] = value
    return dict(case_id=case_id,entities=list(nodes.values()),observations=list(evidence.values()),
                edges=list(edges.values()),files=[dict(sha256=k,sources=list(v.values())) for k,v in files.items()])
