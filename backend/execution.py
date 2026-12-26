import asyncio
import time
import httpx
from .demo import demo, sessions
from .schema import TEMPLATES
from .db import Session, Artifact, save

active = {}


def classify(case, status, body, elapsed):
    expected = case["expected"]
    if status >= 500:
        return False, "Server error"
    if expected == "reject" and 200 <= status < 300:
        return False, "Invalid input accepted"
    if expected == "accept" and not 200 <= status < 300:
        return False, "Valid input rejected"
    if expected == "reject" and status not in case.get("reject_statuses", [422]):
        return False, "Unexpected rejection response"
    if expected == "accept" and (not isinstance(body, dict) or "id" not in body or "data" not in body):
        return False, "Unexpected response structure"
    if expected == "accept" and "payload" in case and body["data"] != case["payload"]:
        return False, "Response data differs from request"
    if expected == "reject" and not isinstance(body, dict):
        return False, "Unexpected rejection structure"
    return True, ""


async def execute(run_id, project_id, cases, template, flawed):
    path = TEMPLATES[template]["path"]
    state = active[run_id] = {"stop": False}
    results = []
    try:
        transport = httpx.ASGITransport(app=demo)
        async with httpx.AsyncClient(transport=transport, base_url="http://local-demo", timeout=5) as client:
            for case in cases:
                if state["stop"]:
                    break
                start = time.perf_counter()
                try:
                    session = f"{run_id}-{case['id']}"
                    headers = {"X-EdgeGen-Demo": "flawed" if flawed else "normal",
                               "X-EdgeGen-Session": session}
                    if case.get("repeat"):
                        await client.post(path, json=case["payload"], headers=headers)
                    response = await client.post(path, json=case["payload"], headers=headers)
                    body = response.json()
                    status = response.status_code
                    elapsed = round((time.perf_counter()-start)*1000, 2)
                    passed, reason = classify(case, status, body, elapsed)
                except (httpx.HTTPError, ValueError) as exc:
                    status, body, passed, reason = 0, {"error": str(exc)}, False, "Request failed"
                    elapsed = round((time.perf_counter()-start)*1000, 2)
                results.append({"case": case, "status": status, "response": body, "passed": passed,
                                "reason": reason, "milliseconds": elapsed, "path": path, "method": "POST"})
                with Session() as db:
                    run = db.get(Artifact, run_id)
                    run.data = {**run.data, "results": results, "completed": len(results)}
                    db.commit()
                await asyncio.sleep(0.025)
        with Session() as db:
            run = db.get(Artifact, run_id)
            run.data = {**run.data, "status": "stopped" if state["stop"] else "completed"}
            db.commit()
            clusters = {}
            for result in results:
                if not result["passed"]:
                    key = (result["reason"], result["case"]["target"])
                    clusters.setdefault(key, []).append(result)
            for (reason, target), group in clusters.items():
                result = group[0]
                save(db, project_id, "defect", {"run_id": run_id, "hypothesis": True,
                     "category": reason, "target": target, "occurrences": len(group),
                     "case_ids": [r["case"]["id"] for r in group], "evidence": result,
                     "explanation": f"Observed {reason.lower()} for {result['case']['name']}. Review the documented validation rules."})
    except Exception as exc:
        with Session() as db:
            run = db.get(Artifact, run_id)
            if run:
                run.data = {**run.data, "status": "error", "error": str(exc)}
                db.commit()
    finally:
        for case in cases:
            sessions.pop(f"{run_id}-{case['id']}", None)
        active.pop(run_id, None)
