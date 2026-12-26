import asyncio
import json
from contextlib import asynccontextmanager
from typing import Literal
from fastapi import FastAPI, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession
from .db import Base, engine, Session, Project, Artifact, save, latest
from .schema import TEMPLATES, template, parse, version, errors
from .generation import dataset, edge_cases, mutations, pairwise_cases
from .analytics import coverage, prioritize
from .execution import execute, active
from . import ai, reports
from .demo import demo
from .config import GEMINI_KEY


@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)
    with Session() as db:
        for run in db.query(Artifact).filter_by(kind="run"):
            if run.data.get("status") == "running":
                run.data = {**run.data, "status": "interrupted"}
        db.commit()
    yield


app = FastAPI(title="EdgeGen AI", version="1.0", lifespan=lifespan)
app.mount("/demo", demo)


def db_session():
    with Session() as db:
        yield db


def project(db, ident):
    row = db.get(Project, ident)
    if not row:
        raise HTTPException(404, "Project not found")
    return row


def artifact(row):
    return {"id": row.id, "kind": row.kind, "data": row.data, "created": row.created.isoformat()}


def project_view(row):
    return {"id": row.id, "name": row.name, "description": row.description,
            "domain": row.domain, "created": row.created.isoformat()}


def current_schema(db, ident):
    project(db, ident)
    row = latest(db, ident, "schema")
    if not row:
        raise HTTPException(400, "Select or import a schema first")
    return row.data


class ProjectInput(BaseModel):
    name: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=2000)
    domain: str = "users"


class SchemaInput(BaseModel):
    kind: Literal["template", "openapi", "jsonschema", "sample", "natural"]
    content: str = Field(default="", max_length=500000)
    choice: int = Field(default=0, ge=0)


class GenerationInput(BaseModel):
    count: Literal[10, 50, 100, 500, 1000] = 100
    seed: int = 42
    mode: Literal["realistic", "random"] = "realistic"


class ValidateInput(BaseModel):
    schema_definition: dict
    payload: object


class EdgeInput(BaseModel):
    seed: int = 42
    mode: Literal["rules", "mutation", "pairwise", "hybrid", "adaptive"] = "rules"


class RunInput(BaseModel):
    suite_id: int
    ids: list[str] | None = None
    flawed: bool = True


class ExperimentInput(BaseModel):
    seed: int = 42
    budget: int = Field(default=30, ge=10, le=40)
    include_ai: bool = False


@app.get("/api/config")
def config():
    return {"gemini_configured": bool(GEMINI_KEY), "templates": [
        {"key": k, "title": v["title"], "executable": bool(v["path"])} for k, v in TEMPLATES.items()]}


@app.get("/api/projects")
def projects(db: DBSession = Depends(db_session)):
    return [project_view(p) for p in db.query(Project).order_by(Project.id.desc())]


@app.post("/api/projects", status_code=201)
def create_project(body: ProjectInput, db: DBSession = Depends(db_session)):
    if body.domain not in TEMPLATES:
        raise HTTPException(400, "Unknown domain")
    row = Project(**body.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return project_view(row)


@app.delete("/api/projects/{ident}")
def delete_project(ident: int, db: DBSession = Depends(db_session)):
    row = project(db, ident)
    if any(a.kind == "run" and a.data.get("status") == "running" for a in row.artifacts):
        raise HTTPException(409, "Stop active runs before deleting the project")
    db.delete(row)
    db.commit()
    return {"deleted": ident}


@app.get("/api/projects/{ident}/artifacts")
def artifacts(ident: int, db: DBSession = Depends(db_session)):
    project(db, ident)
    return [artifact(a) for a in db.query(Artifact).filter_by(project_id=ident).order_by(Artifact.id.desc())]


@app.post("/api/schema/preview")
def preview(body: SchemaInput):
    try:
        if body.kind == "template":
            return [template(body.content)]
        if body.kind == "natural":
            return [ai.interpret(body.content)]
        return parse(body.kind, body.content)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/schema/validate")
def validate(body: ValidateInput):
    from jsonschema import Draft202012Validator
    from .schema import check_local_refs, check_relationships, resolve
    try:
        schema = body.schema_definition
        check_local_refs(schema)
        if "$ref" in json.dumps(schema):
            schema = resolve(schema, schema)
        Draft202012Validator.check_schema(schema)
        check_relationships(schema)
        issues = errors(schema, body.payload)
        return {"valid": not issues, "errors": issues}
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/projects/{ident}/schema")
def save_schema(ident: int, body: dict, db: DBSession = Depends(db_session)):
    project(db, ident)
    try:
        from jsonschema import Draft202012Validator
        from .schema import check_local_refs, check_relationships, resolve
        schema = body["schema"]
        check_local_refs(schema)
        if "$ref" in json.dumps(schema):
            schema = resolve(schema, schema)
        Draft202012Validator.check_schema(schema)
        if schema.get("type") != "object":
            raise ValueError("Root schema must be an object")
        check_relationships(schema)
        key = body.get("template")
        if key and key not in TEMPLATES:
            raise ValueError("Unknown template")
        # Only a matching local contract may be executed.
        if key and schema != TEMPLATES[key]["schema"]:
            key = None
        data = {"title": str(body.get("title", "Schema")), "schema": schema,
                "source": str(body.get("source", "user-configured")), "template": key,
                "path": str(body.get("path", "")), "method": str(body.get("method", "POST")),
                "assumptions": body.get("assumptions", []), "version": version(schema)}
        return artifact(save(db, ident, "schema", data))
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/projects/{ident}/datasets")
def generate_data(ident: int, body: GenerationInput, db: DBSession = Depends(db_session)):
    schema = current_schema(db, ident)["schema"]
    try:
        return artifact(save(db, ident, "dataset", dataset(schema, body.count, body.seed, body.mode)))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/projects/{ident}/suites")
def generate_suite(ident: int, body: EdgeInput, db: DBSession = Depends(db_session)):
    info = current_schema(db, ident)
    schema = info["schema"]
    try:
        cases = edge_cases(schema, body.seed)
        stats = {}
        if body.mode == "mutation":
            cases = mutations(schema, body.seed)
        elif body.mode == "pairwise":
            stats = pairwise_cases(schema, body.seed)
            cases = stats.pop("cases")
        elif body.mode == "hybrid":
            cases += ai.suggest(schema, cases, body.seed)
        elif body.mode == "adaptive":
            runs = db.query(Artifact).filter_by(project_id=ident, kind="run").all()
            executed = [r["case"] for run in runs for r in run.data.get("results", [])
                        if r["case"].get("schema_version") == info["version"]]
            # Preserve stable rule IDs to prioritize unexecuted cases.
            cases = prioritize(cases, executed)
            stats = {"previously_executed": len(executed), "remaining": len(cases)}
        if body.mode in ("rules", "adaptive") and info.get("template") == "users":
            from .schema import version
            from .generation import dataset
            duplicate = {"id": "DUP-0001", "name": "Duplicate registration", "category": "duplicate",
                         "target": "email", "constraint": "email:unique", "boundary": None,
                         "payload": dataset(schema, 1, body.seed)["records"][0], "expected": "reject",
                         "repeat": True, "reject_statuses": [409], "reason": "Email must be unique within the demo",
                         "severity": "high", "seed": body.seed, "schema_version": version(schema), "method": "rules"}
            if body.mode == "rules" or not any(c["case"]["id"] == duplicate["id"] for r in runs for c in r.data.get("results", [])):
                cases.append(duplicate)
        for case in cases:
            case.update({"endpoint": TEMPLATES[info["template"]]["path"] if info.get("template") else "",
                         "http_method": "POST", "headers": {"Content-Type": "application/json"},
                         "assertion": case["expected"], "priority": case["severity"]})
        data = {"cases": cases, "seed": body.seed, "mode": body.mode,
                "schema_version": info["version"], "template": info.get("template"), "stats": stats}
        return artifact(save(db, ident, "suite", data))
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.post("/api/projects/{ident}/runs")
async def start_run(ident: int, body: RunInput, db: DBSession = Depends(db_session)):
    project(db, ident)
    suite = db.get(Artifact, body.suite_id)
    if not suite or suite.project_id != ident or suite.kind != "suite":
        raise HTTPException(404, "Suite not found")
    key = suite.data.get("template")
    if key not in TEMPLATES or not TEMPLATES[key]["path"]:
        raise HTTPException(400, "Execution requires an unchanged local demonstration template")
    cases = [c for c in suite.data["cases"] if body.ids is None or c["id"] in body.ids]
    if not cases:
        raise HTTPException(400, "Select at least one case")
    run = save(db, ident, "run", {"status": "running", "completed": 0, "total": len(cases),
               "results": [], "suite_id": suite.id, "flawed": body.flawed, "template": key})
    asyncio.create_task(execute(run.id, ident, cases, key, body.flawed))
    return artifact(run)


@app.post("/api/runs/{ident}/stop")
def stop_run(ident: int):
    if ident in active:
        active[ident]["stop"] = True
    return {"stopping": ident in active}


@app.get("/api/runs/{ident}")
def get_run(ident: int, db: DBSession = Depends(db_session)):
    row = db.get(Artifact, ident)
    if not row or row.kind != "run":
        raise HTTPException(404, "Run not found")
    return artifact(row)


@app.post("/api/defects/{ident}/explain")
def explain_defect(ident: int, db: DBSession = Depends(db_session)):
    row = db.get(Artifact, ident)
    if not row or row.kind != "defect":
        raise HTTPException(404, "Defect not found")
    try:
        explanation = ai.explain(row.data["evidence"])
        row.data = {**row.data, "ai_hypothesis": explanation}
        db.commit()
        return artifact(row)
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/projects/{ident}/coverage")
def project_coverage(ident: int, db: DBSession = Depends(db_session)):
    info = current_schema(db, ident)
    suites = db.query(Artifact).filter_by(project_id=ident, kind="suite").all()
    runs = db.query(Artifact).filter_by(project_id=ident, kind="run").all()
    generated = [c for s in suites if s.data["schema_version"] == info["version"] for c in s.data["cases"]]
    executed = [r["case"] for run in runs for r in run.data.get("results", [])
                if r["case"].get("schema_version") == info["version"]]
    return {**coverage(info["schema"], generated, executed),
            "recommendations": prioritize(generated, executed)[:10]}


@app.post("/api/projects/{ident}/experiments")
async def experiment(ident: int, body: ExperimentInput, db: DBSession = Depends(db_session)):
    info = current_schema(db, ident)
    key = info.get("template")
    if key not in TEMPLATES or not TEMPLATES[key]["path"]:
        raise HTTPException(400, "Experiment requires an unchanged local demo template")
    from .experiment import compare
    try:
        result = await compare(key, body.seed, body.budget, body.include_ai)
        return artifact(save(db, ident, "experiment", result))
    except Exception as exc:
        raise HTTPException(400, str(exc)) from exc


@app.get("/api/overview")
def overview(db: DBSession = Depends(db_session)):
    rows = db.query(Artifact).all()
    runs = [a for a in rows if a.kind == "run"]
    results = [r for a in runs for r in a.data.get("results", [])]
    coverage_values = []
    boundary_values = []
    category_values = []
    for p in db.query(Project).all():
        schema = latest(db, p.id, "schema")
        if schema:
            suites = [a for a in rows if a.project_id == p.id and a.kind == "suite" and a.data["schema_version"] == schema.data["version"]]
            executed = [r["case"] for a in runs if a.project_id == p.id for r in a.data.get("results", [])
                        if r["case"].get("schema_version") == schema.data["version"]]
            coverage_data = coverage(schema.data["schema"], [c for a in suites for c in a.data["cases"]], executed)
            measure = coverage_data["executed"]
            coverage_values.append((measure["constraints_tested"], measure["constraints_total"]))
            boundary_values.append((measure["boundaries_tested"], measure["boundaries_total"]))
            category_values.append((len(set(measure["categories"]) & set(coverage_data["applicable_categories"])),
                                    len(coverage_data["applicable_categories"])))
    total = sum(v[1] for v in coverage_values)
    percent = lambda pairs: round(100*sum(v[0] for v in pairs)/sum(v[1] for v in pairs), 1) if sum(v[1] for v in pairs) else 0
    return {"constraint_coverage": round(100*sum(v[0] for v in coverage_values)/total, 1) if total else 0,
            "boundary_coverage": percent(boundary_values), "category_coverage": percent(category_values),
            "projects": db.query(Project).count(), "records": sum(a.data["count"] for a in rows if a.kind == "dataset"),
            "cases": sum(len(a.data["cases"]) for a in rows if a.kind == "suite"),
            "executed": len(results), "passed": sum(r["passed"] for r in results),
            "failed": sum(not r["passed"] for r in results), "defects": sum(a.kind == "defect" for a in rows),
            "categories": _counts(r["case"]["category"] for r in results),
            "endpoints": _counts(r["path"] for r in results),
            "timeline": [{"id": a.id, "completed": a.data["completed"], "status": a.data["status"],
                          "passed": sum(r["passed"] for r in a.data.get("results", [])),
                          "failed": sum(not r["passed"] for r in a.data.get("results", [])),
                          "created": a.created.isoformat()} for a in sorted(runs, key=lambda a: a.id)]}


def _counts(values):
    from collections import Counter
    return dict(Counter(values))


@app.get("/api/artifacts/{ident}/export/{fmt}")
def export(ident: int, fmt: Literal["json", "csv", "pdf"], db: DBSession = Depends(db_session)):
    row = db.get(Artifact, ident)
    if not row:
        raise HTTPException(404, "Artifact not found")
    if fmt == "json":
        content, media = reports.json_report(row.data), "application/json"
    elif fmt == "csv" and row.kind == "dataset":
        content, media = reports.csv_data(row.data["records"]), "text/csv"
    elif fmt == "pdf" and row.kind == "run":
        content, media = reports.pdf_report(row.data), "application/pdf"
    else:
        raise HTTPException(400, "Format is unavailable for this record")
    return Response(content, media_type=media, headers={"Content-Disposition": f'attachment; filename="edgegen-{ident}.{fmt}"'})
