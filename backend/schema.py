import hashlib
import json
from copy import deepcopy
from typing import Any
import yaml
from jsonschema import Draft202012Validator, FormatChecker


def obj(properties, required=None, **extra):
    return {"type": "object", "properties": properties,
            "required": list(properties) if required is None else required, **extra}


def string(minimum=1, maximum=80, **extra):
    return {"type": "string", "minLength": minimum, "maxLength": maximum, **extra}


def integer(low, high):
    return {"type": "integer", "minimum": low, "maximum": high}


TEMPLATES = {
    "users": {"title": "User registration", "path": "/users/register", "method": "POST",
              "schema": obj({"name": string(2, 60), "email": string(5, 100, format="email"),
                             "age": integer(18, 100), "role": string(enum=["student", "member", "admin"]),
                             "status": string(enum=["active", "pending"]),
                             "organization": string(2, 60), "department": string(2, 60)},
                            required=["name", "email", "age", "role", "status"],
                            dependentRequired={"department": ["organization"]})},
    "products": {"title": "Product catalog", "path": "/products", "method": "POST",
                 "schema": obj({"name": string(2, 80), "price": {"type": "number", "minimum": 0.01, "maximum": 100000},
                                "stock": integer(0, 10000), "category": string(enum=["electronics", "books", "home"])})},
    "orders": {"title": "Order creation", "path": "/orders", "method": "POST",
               "schema": obj({"product_id": string(3, 30), "quantity": integer(1, 100),
                              "shipping": string(enum=["standard", "express"])})},
    "students": {"title": "Student enrollment", "path": "/students", "method": "POST",
                 "schema": obj({"name": string(2, 60), "age": integer(5, 100), "grade": integer(1, 12),
                                "subjects": {"type": "array", "minItems": 1, "maxItems": 5,
                                             "items": string(2, 30)}})},
    "finance": {"title": "Financial transaction", "path": "", "method": "POST",
                "schema": obj({"reference": string(4, 30), "amount": {"type": "number", "minimum": 0.01, "maximum": 10000},
                               "currency": string(enum=["USD", "EUR", "INR"])})},
    "healthcare": {"title": "Healthcare record", "path": "", "method": "POST",
                   "schema": obj({"record_id": string(4, 30), "age": integer(0, 120),
                                  "visit_type": string(enum=["routine", "follow-up", "consultation"])})},
}


def version(schema):
    return hashlib.sha256(json.dumps(schema, sort_keys=True).encode()).hexdigest()[:12]


def errors(schema, payload):
    issues = [f"{'/'.join(map(str, e.absolute_path)) or '$'}: {e.message}"
              for e in Draft202012Validator(schema, format_checker=FormatChecker()).iter_errors(payload)]
    if isinstance(payload, dict):
        for rule in schema.get("x-relationships", []):
            left, right = rule.get("left"), rule.get("right")
            if left not in payload or right not in payload:
                continue
            a, b, op = payload[left], payload[right], rule.get("operator")
            try:
                valid = {"<=": lambda: a <= b, "<": lambda: a < b,
                         "==": lambda: a == b, "!=": lambda: a != b}[op]()
            except (TypeError, KeyError):
                valid = False
            if not valid:
                issues.append(f"{left}: relationship {left} {op} {right} failed")
    return issues


def infer(value):
    if isinstance(value, dict):
        return obj({k: infer(v) for k, v in value.items()})
    if isinstance(value, list):
        return {"type": "array", "items": infer(value[0]) if value else {}}
    return {"type": "null" if value is None else "boolean" if isinstance(value, bool)
            else "integer" if isinstance(value, int) else "number" if isinstance(value, float) else "string"}


def resolve(node, root, seen=()):
    if isinstance(node, list):
        return [resolve(v, root, seen) for v in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/") or ref in seen:
            raise ValueError("Only non-recursive local schema references are supported")
        target = root
        for part in ref[2:].split("/"):
            target = target[part.replace("~1", "/").replace("~0", "~")]
        return resolve(target, root, (*seen, ref))
    return {k: resolve(v, root, seen) for k, v in node.items()}


def check_local_refs(node):
    if isinstance(node, dict):
        if "$ref" in node and not node["$ref"].startswith("#/"):
            raise ValueError("Only local schema references are supported")
        for value in node.values():
            check_local_refs(value)
    elif isinstance(node, list):
        for value in node:
            check_local_refs(value)


def check_relationships(schema):
    rules = schema.get("x-relationships", [])
    if not isinstance(rules, list):
        raise ValueError("x-relationships must be a list")
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("operator") not in ("<=", "<", "==", "!="):
            raise ValueError("Relationship operators must be <=, <, == or !=")
        if any(rule.get(k) not in schema.get("properties", {}) for k in ("left", "right")):
            raise ValueError("Relationship fields must exist in properties")


def parse(kind: str, content: str) -> list[dict[str, Any]]:
    if len(content) > 500000:
        raise ValueError("Input is too large")
    if kind == "natural":
        raise ValueError("Natural-language input requires Gemini or manual schema entry")
    doc = yaml.safe_load(content)
    if not isinstance(doc, dict):
        raise ValueError("Expected an object")
    if kind == "openapi":
        result = []
        for path, item in doc.get("paths", {}).items():
            for method, operation in item.items():
                if method.lower() not in ("post", "put", "patch", "get", "delete"):
                    continue
                body = operation.get("requestBody", {})
                if "$ref" in body:
                    body = resolve(body, doc)
                schema = body.get("content", {}).get("application/json", {}).get("schema", {"type": "object"})
                schema = resolve(schema, doc)
                Draft202012Validator.check_schema(schema)
                result.append({"title": operation.get("summary", f"{method.upper()} {path}"),
                               "path": path, "method": method.upper(), "schema": schema,
                               "source": "explicit"})
        if not result:
            raise ValueError("No supported OpenAPI operations found")
        return result
    schema = infer(doc) if kind == "sample" else doc
    check_local_refs(schema)
    Draft202012Validator.check_schema(schema)
    if kind != "sample":
        schema = resolve(schema, schema)
    return [{"title": "Imported schema", "path": "", "method": "POST",
             "schema": schema, "source": "sample-derived" if kind == "sample" else "explicit"}]


def template(key):
    return {**deepcopy(TEMPLATES[key]), "source": "explicit", "template": key}
