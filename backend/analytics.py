import json
from .generation import fields


def inventory(schema):
    constraints, boundaries = {"$:type"}, set()
    for path, spec, required in fields(schema):
        field = ".".join(path)
        if required:
            constraints.add(field+":required")
        for key in ("type", "enum", "format", "minimum", "maximum", "minLength", "maxLength", "minItems", "maxItems"):
            if key not in spec:
                continue
            constraints.add(field+":"+key)
            if key in ("minimum", "maximum", "minLength", "maxLength"):
                for delta in (-1, 0, 1):
                    suffix = f"{delta:+g}" if key in ("minimum", "maximum") else f"{delta:+}"
                    boundaries.add(f"{field}:{key}:{suffix}")
    for key, deps in schema.get("dependentRequired", {}).items():
        constraints.update(f"{key}:requires:{dep}" for dep in deps)
    for rule in schema.get("x-relationships", []):
        constraints.add(f"{rule.get('left')}:{rule.get('operator')}:{rule.get('right')}")
    return constraints, boundaries


def applicable(schema):
    cats = {"structure", "null_empty", "invalid_type"}
    enum_fields = 0
    for _, spec, required in fields(schema):
        kind = spec.get("type")
        if required:
            cats.add("missing")
        if kind in ("integer", "number"):
            cats.add("extreme")
            if "minimum" in spec or "maximum" in spec:
                cats.add("boundary")
        if kind == "string":
            cats.update(("unicode", "extreme"))
            if "minLength" in spec or "maxLength" in spec:
                cats.add("boundary")
            if spec.get("format") == "email":
                cats.add("invalid_format")
            if spec.get("enum"):
                cats.add("enumeration")
                enum_fields += 1
        if kind in ("array", "object"):
            cats.add("nested")
    if schema.get("dependentRequired") or schema.get("x-relationships"):
        cats.add("dependency")
    if enum_fields >= 2:
        cats.add("combinatorial")
    return cats


def coverage(schema, generated, executed):
    constraints, boundaries = inventory(schema)
    categories = applicable(schema) | {c["category"] for c in generated}
    def measure(cases):
        tested_c = {v for c in cases for v in c.get("constraints", [c["constraint"]])} & constraints
        tested_b = {v for c in cases for v in c.get("boundaries", [c.get("boundary")]) if v} & boundaries
        pct = lambda a, b: round(100 * len(a) / len(b), 1) if b else 0
        return {"constraint": pct(tested_c, constraints), "boundary": pct(tested_b, boundaries),
                "constraints_tested": len(tested_c), "constraints_total": len(constraints),
                "boundaries_tested": len(tested_b), "boundaries_total": len(boundaries),
                "missing": sorted(constraints-tested_c), "categories": sorted({c["category"] for c in cases}),
                "category": pct({c["category"] for c in cases} & categories, categories),
                "fields": sorted({c["target"] for c in cases})}
    return {"generated": measure(generated), "executed": measure(executed),
            "applicable_categories": sorted(categories)}


def prioritize(cases, executed):
    fingerprint = lambda c: (c.get("schema_version"), json.dumps(c["payload"], sort_keys=True), bool(c.get("repeat")))
    done = {fingerprint(c) for c in executed}
    touched = {v for c in executed for v in c.get("constraints", [c["constraint"]])}
    unique = {}
    for c in cases:
        if fingerprint(c) not in done:
            unique.setdefault(fingerprint(c), c)
    return sorted(unique.values(),
                  key=lambda c: (c["constraint"] in touched, c["category"] != "boundary", c["id"]))
