import asyncio
import json
from hypothesis import given, strategies as st
from backend.schema import TEMPLATES, parse, errors, version
from backend.generation import dataset, edge_cases, mutations, pairwise, pairwise_cases
from backend.analytics import coverage
from backend.execution import classify
from backend.reports import csv_data, pdf_report, json_report
from backend.experiment import compare


def test_openapi_and_sample():
    doc = {"openapi": "3.0.3", "components": {"schemas": {"Person": {
        "type": "object", "properties": {"age": {"type": "integer", "minimum": 18}}, "required": ["age"]}}},
        "paths": {"/people": {"post": {"requestBody": {"content": {"application/json": {
            "schema": {"$ref": "#/components/schemas/Person"}}}}}}}}
    parsed = parse("openapi", json.dumps(doc))[0]
    assert parsed["schema"]["properties"]["age"]["minimum"] == 18
    assert parsed["path"] == "/people"
    assert parse("sample", '{"name":"Ada","active":true}')[0]["source"] == "sample-derived"
    assert parse("jsonschema", '{"type":"object"}')[0]["schema"]["type"] == "object"


@given(st.integers(min_value=0, max_value=100000))
def test_seed_reproducibility(seed):
    schema = TEMPLATES["users"]["schema"]
    a = dataset(schema, 2, seed)
    b = dataset(schema, 2, seed)
    assert a["records"] == b["records"]
    assert all(not errors(schema, r) for r in a["records"])
    assert a["schema_version"] == version(schema)


def test_edges_mutations_and_coverage():
    schema = TEMPLATES["users"]["schema"]
    cases = edge_cases(schema)
    assert len(cases) >= 20
    assert {"boundary", "missing", "invalid_type", "dependency", "unicode", "structure"} <= {c["category"] for c in cases}
    assert all(bool(errors(schema, c["payload"])) == (c["expected"] == "reject") for c in cases)
    assert all(c["expected"] == "reject" for c in mutations(schema, 42))
    metrics = coverage(schema, cases, cases[:2])
    assert metrics["generated"]["boundary"] > metrics["executed"]["boundary"]
    assert coverage(schema, cases, [])["executed"]["constraint"] == 0


def test_pairwise():
    values = [["a", "b"], [1, 2, 3], [False, True]]
    rows = pairwise(values)
    for i in range(len(values)):
        for j in range(i+1, len(values)):
            assert {(r[i], r[j]) for r in rows} == {(a, b) for a in values[i] for b in values[j]}
    result = pairwise_cases(TEMPLATES["users"]["schema"], 42)
    assert 0 < result["reduced"] <= result["full"]


def test_cross_field_relationship():
    schema = {"type": "object", "properties": {
        "start": {"type": "integer", "minimum": 1, "maximum": 20},
        "end": {"type": "integer", "minimum": 1, "maximum": 20}},
        "required": ["start", "end"], "x-relationships": [
            {"left": "start", "operator": "<=", "right": "end"}]}
    records = dataset(schema, 10, 42)["records"]
    assert all(r["start"] <= r["end"] for r in records)
    cases = edge_cases(schema)
    assert any(c["category"] == "dependency" and c["expected"] == "reject" for c in cases)


def test_random_mode():
    schema = TEMPLATES["products"]["schema"]
    rows = dataset(schema, 10, 42, "random")["records"]
    assert all(not errors(schema, row) for row in rows)
    assert rows == dataset(schema, 10, 42, "random")["records"]


def test_classification_and_exports():
    assert classify({"expected": "reject"}, 201, {}, 1)[0] is False
    assert classify({"expected": "reject"}, 422, {}, 1)[0] is True
    assert classify({"expected": "accept"}, 201, {}, 1)[0] is False
    assert csv_data([{"name": "Ada"}]).startswith(b"\xef\xbb\xbf")
    assert json.loads(json_report({"ok": True}))["ok"]
    assert pdf_report({"status": "completed", "results": []}).startswith(b"%PDF")


def test_experiment():
    result = asyncio.run(compare("products", 42, 20))
    assert result["results"]["random"]["cases"] == 20
    assert result["results"]["rules"]["cases"] == 20
    assert result["results"]["hybrid"]["status"] == "unavailable"
