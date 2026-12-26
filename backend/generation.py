import json
import random
import time
from copy import deepcopy
from itertools import combinations
from uuid import UUID
from faker import Faker
from .schema import errors, version


def value_for(schema, fake, rng, name="", mode="realistic"):
    if "const" in schema:
        return schema["const"]
    if schema.get("enum"):
        return rng.choice(schema["enum"])
    kind = schema.get("type", "string")
    if isinstance(kind, list):
        kind = next((k for k in kind if k != "null"), "null")
    if kind == "object":
        result = {k: value_for(v, fake, rng, k, mode) for k, v in schema.get("properties", {}).items()}
        for key, deps in schema.get("dependentRequired", {}).items():
            if key in result:
                for dep in deps:
                    if dep not in result:
                        result[dep] = value_for(schema.get("properties", {}).get(dep, {}), fake, rng, dep, mode)
        for rule in schema.get("x-relationships", []):
            left, right = rule.get("left"), rule.get("right")
            a, b, op = result.get(left), result.get(right), rule.get("operator")
            if isinstance(a, (int, float)) and isinstance(b, (int, float)):
                if op == "==":
                    result[right] = a
                elif op == "<=" and a > b:
                    result[right] = a
                elif op == "<" and a >= b:
                    result[right] = a + 1
                elif op == "!=" and a == b:
                    result[right] = a + 1
        return result
    if kind == "array":
        low = schema.get("minItems", 1)
        high = schema.get("maxItems", max(low, 3))
        if low > 100:
            raise ValueError("Array minimum exceeds generation limit")
        return [value_for(schema.get("items", {}), fake, rng, name, mode) for _ in range(min(high, max(low, 2), 100))]
    if kind in ("integer", "number"):
        low = schema.get("minimum", 0)
        high = schema.get("maximum", max(low + 100, 100))
        if "exclusiveMinimum" in schema:
            low = max(low, schema["exclusiveMinimum"] + (1 if kind == "integer" else 0.01))
        if "exclusiveMaximum" in schema:
            high = min(high, schema["exclusiveMaximum"] - (1 if kind == "integer" else 0.01))
        if high < low:
            raise ValueError("Inconsistent numeric limits")
        return rng.randint(int(-(-low // 1)), int(high // 1)) if kind == "integer" else round(rng.uniform(low, high), 2)
    if kind == "boolean":
        return bool(rng.getrandbits(1))
    if kind == "null":
        return None
    fmt = schema.get("format")
    if fmt == "email":
        return f"person{rng.randrange(1000000)}@example.com"
    if fmt == "uuid":
        return str(UUID(int=rng.getrandbits(128), version=4))
    if fmt == "date":
        from datetime import date
        return fake.date_between(start_date=date(1990, 1, 1), end_date=date(2025, 1, 1)).isoformat()
    if fmt == "date-time":
        return "2025-01-01T12:00:00Z"
    if mode == "random":
        import string
        low = schema.get("minLength", min(1, schema.get("maxLength", 1)))
        high = min(schema.get("maxLength", max(low, 24)), max(low, 24))
        if low > 10000:
            raise ValueError("String minimum exceeds generation limit")
        return "".join(rng.choices(string.ascii_letters, k=rng.randint(low, high)))
    if "name" in name.lower():
        s = fake.name()
    elif "product" in name.lower():
        s = fake.word().title() + " item"
    else:
        s = fake.word().capitalize()
    low, high = schema.get("minLength", 1), schema.get("maxLength", 100)
    if low > 10000:
        raise ValueError("String minimum exceeds generation limit")
    return (s + "x" * max(0, low - len(s)))[:high]


def dataset(schema, count, seed, mode="realistic"):
    start = time.perf_counter()
    fake = Faker()
    fake.seed_instance(seed)
    rng = random.Random(seed)
    records = []
    for _ in range(count):
        for attempt in range(30):
            row = value_for(schema, fake, rng, mode=mode)
            if not errors(schema, row):
                records.append(row)
                break
        else:
            raise ValueError("Cannot generate a valid record for this schema. Review unsupported constraints.")
    return {"records": records, "seed": seed, "schema_version": version(schema),
            "method": mode, "count": len(records), "milliseconds": round((time.perf_counter()-start)*1000, 2)}


def fields(schema, prefix=()):
    for name, spec in schema.get("properties", {}).items():
        path = (*prefix, name)
        yield path, spec, name in schema.get("required", [])
        if spec.get("type") == "object":
            yield from fields(spec, path)


def set_path(payload, path, value=None, remove=False):
    out = deepcopy(payload)
    cursor = out
    for part in path[:-1]:
        cursor = cursor[part]
    if remove:
        cursor.pop(path[-1], None)
    else:
        cursor[path[-1]] = value
    return out


def pairwise(values):
    """Incremental pairwise covering array, with deterministic tie breaking."""
    if not values:
        return []
    rows = [[v] for v in values[0]]
    for col in range(1, len(values)):
        missing = {(i, a, b) for i in range(col) for a in values[i] for b in values[col]}
        for row in rows:
            b = max(values[col], key=lambda v: sum((i, row[i], v) in missing for i in range(col)))
            row.append(b)
            for i in range(col):
                missing.discard((i, row[i], b))
        while missing:
            i, a, b = min(missing, key=repr)
            row = [values[j][0] for j in range(col)] + [b]
            row[i] = a
            for j in range(col):
                missing.discard((j, row[j], b))
            rows.append(row)
    return rows


def edge_cases(schema, seed=42):
    base = dataset(schema, 1, seed)["records"][0]
    if not isinstance(base, dict):
        raise ValueError("Edge generation requires an object schema")
    cases, seen = [], {}
    def add(path, category, label, value=None, remove=False, boundary=None, constraint=None):
        payload = set_path(base, path, value, remove)
        key = json.dumps(payload, sort_keys=True, ensure_ascii=True)
        if key in seen:
            existing = seen[key]
            if boundary:
                existing["boundaries"].append(boundary)
            if constraint:
                existing["constraints"].append(constraint)
            return
        invalid = errors(schema, payload)
        target = ".".join(path)
        if not constraint:
            constraint = target + (":type" if category in ("invalid_type", "null_empty") else "")
        case = {"id": f"EG-{len(cases)+1:04}", "category": category, "name": f"{target}: {label}",
                      "target": target, "payload": payload, "expected": "reject" if invalid else "accept",
                      "constraint": constraint or target, "boundary": boundary, "errors": invalid,
                      "constraints": [constraint], "boundaries": [boundary] if boundary else [],
                      "reason": f"Checks {label} for {target}", "severity": "high" if invalid else "normal",
                      "seed": seed, "schema_version": version(schema), "method": "rules"}
        cases.append(case)
        seen[key] = case
    for path, spec, required in fields(schema):
        target = ".".join(path)
        if required:
            add(path, "missing", "missing key", remove=True, constraint=target+":required")
        add(path, "null_empty", "null", None)
        add(path, "invalid_type", "incorrect type", [] if spec.get("type") != "array" else "text")
        kind = spec.get("type")
        if kind in ("integer", "number"):
            step = 1
            for key in ("minimum", "maximum"):
                if key in spec:
                    n = spec[key]
                    for delta in (-step, 0, step):
                        add(path, "boundary", f"{key} {delta:+g}", round(n+delta, 8),
                            boundary=f"{target}:{key}:{delta:+g}", constraint=f"{target}:{key}")
            add(path, "extreme", "large value", 10**9)
            add(path, "extreme", "small value", -(10**9))
        if kind == "string":
            if "enum" in spec:
                for option in spec["enum"]:
                    add(path, "enumeration", f"allowed {option}", option, constraint=target+":enum")
                add(path, "enumeration", "outside allowed values", "__other__", constraint=target+":enum")
            for label, val, cat in [("empty", "", "null_empty"), ("whitespace", "   ", "null_empty"),
                                    ("Unicode", "नमस्ते", "unicode"), ("emoji", "🌿✨", "unicode"),
                                    ("special characters", "a & b", "unicode"), ("long text", "x"*512, "extreme")]:
                add(path, cat, label, val)
            for key in ("minLength", "maxLength"):
                if key in spec:
                    for delta in (-1, 0, 1):
                        length = spec[key]+delta
                        if 0 <= length <= 10000:
                            add(path, "boundary", f"{key} {delta:+}", "x"*length,
                                boundary=f"{target}:{key}:{delta:+}", constraint=f"{target}:{key}")
            if spec.get("format") == "email":
                add(path, "invalid_format", "malformed email", "invalid", constraint=target+":format")
        if kind == "array":
            add(path, "nested", "empty array", [], constraint=target+":minItems")
            add(path, "nested", "incorrect array item", [None])
        if kind == "object":
            add(path, "nested", "empty object", {})
    for key, deps in schema.get("dependentRequired", {}).items():
        for dep in deps:
            if dep in base:
                add((dep,), "dependency", f"missing dependency of {key}", remove=True,
                    constraint=f"{key}:requires:{dep}")
    for rule in schema.get("x-relationships", []):
        left, right, op = rule.get("left"), rule.get("right"), rule.get("operator")
        if left in base and right in base and isinstance(base[left], (int, float)):
            a = base[left]
            violating = a-1 if op in ("<=", "<") else a if op == "!=" else a+1
            add((right,), "dependency", f"conflicting {left} and {right}", violating,
                constraint=f"{left}:{op}:{right}")
    raw = []
    key = json.dumps(raw)
    cases.append({"id": "STRUCT-0001", "category": "structure", "name": "Unexpected root array",
                  "target": "$", "payload": raw, "expected": "reject", "constraint": "$:type",
                  "boundary": None, "reason": "Root must be an object", "severity": "high",
                  "seed": seed, "schema_version": version(schema), "method": "rules"})
    return cases


def mutations(schema, seed):
    cases = edge_cases(schema, seed)
    return [{**c, "method": "mutation"} for c in cases if c["expected"] == "reject"]


def pairwise_cases(schema, seed):
    base = dataset(schema, 1, seed)["records"][0]
    choices = [(k, v["enum"]) for k, v in schema.get("properties", {}).items() if 1 < len(v.get("enum", [])) <= 8][:8]
    if len(choices) < 2:
        choices = [(k, v["enum"]) for k, v in choices]
        return {"full": 0, "reduced": 0, "cases": []}
    import math
    rows = pairwise([v for _, v in choices])
    cases = [{"id": f"PW-{i:04}", "category": "combinatorial", "name": f"Pairwise {i}",
              "payload": {**base, **dict(zip([k for k, _ in choices], row))},
              "expected": "accept", "target": ", ".join(k for k, _ in choices),
              "constraint": "pairwise", "boundary": None, "reason": "Covers field value pairs",
              "severity": "normal", "seed": seed, "schema_version": version(schema), "method": "pairwise"}
             for i, row in enumerate(rows, 1)]
    return {"full": math.prod(len(v) for _, v in choices), "reduced": len(rows), "cases": cases}
