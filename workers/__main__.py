"""Non-interactive worker commands. Read one UTF-8 JSON object from stdin."""
import json
import sys
from jsonschema import ValidationError
from .core import analyze
from .documents import inspect_file
from .evidence import combine


def merge(payload):
    if (not isinstance(payload,dict) or set(payload)!={"case_id","results"}
            or not isinstance(payload["results"],list) or not 1<=len(payload["results"])<=200):
        raise ValueError()
    return combine(payload["case_id"],payload["results"])


def main():
    actions = {"entities": analyze, "file": inspect_file, "combine": merge}
    if len(sys.argv)!=2 or sys.argv[1] not in actions:
        print(json.dumps({"error":"expected_entities_file_or_combine"}))
        return 2
    try:
        raw = sys.stdin.buffer.read(14000001)
        if len(raw)>14000000:
            raise ValueError()
        request = json.loads(raw.decode("utf-8-sig"))
        result = actions[sys.argv[1]](request)
    except (ValueError, ValidationError, RecursionError, KeyError, TypeError):
        print(json.dumps({"error":"invalid_input"}))
        return 2
    except Exception:
        print(json.dumps({"error":"internal_error"}))
        return 1
    print(json.dumps(result,indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
