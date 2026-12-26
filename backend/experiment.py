import random
import time
import json
import httpx
from .generation import edge_cases, dataset, fields, set_path
from .analytics import coverage
from .execution import classify
from .demo import demo, sessions
from .schema import TEMPLATES, errors, version
from .config import GEMINI_KEY
from . import ai


async def compare(key, seed, budget, include_ai=False):
    schema = TEMPLATES[key]["schema"]
    path = TEMPLATES[key]["path"]
    results = {}
    for method in ("random", "rules", "hybrid"):
        if method == "hybrid" and not (include_ai and GEMINI_KEY):
            results[method] = {"status": "unavailable", "reason": "Gemini was not enabled for this experiment."}
            continue
        start = time.perf_counter()
        if method == "random":
            rng = random.Random(seed)
            base = dataset(schema, 1, seed)["records"][0]
            paths = [p for p, _, _ in fields(schema)]
            candidates = []
            for i in range(budget):
                p = rng.choice(paths)
                payload = set_path(base, p, rng.choice([None, "", -1, 0, 1000000, [], "random", True]))
                candidates.append({"id": f"R-{i}", "category": "random", "target": ".".join(p),
                    "payload": payload, "expected": "reject" if errors(schema, payload) else "accept",
                    "constraint": ".".join(p)+":type", "boundary": None, "schema_version": version(schema)})
        else:
            candidates = edge_cases(schema, seed)
            if method == "hybrid":
                candidates = ai.suggest(schema, candidates, seed) + candidates
            candidates = candidates[:budget]
        generation_ms = round((time.perf_counter()-start)*1000, 2)
        start = time.perf_counter()
        observed = []
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=demo), base_url="http://local-demo") as client:
            for i, case in enumerate(candidates):
                session = f"experiment-{method}-{seed}-{i}"
                r = await client.post(path, json=case["payload"],
                    headers={"X-EdgeGen-Demo": "flawed", "X-EdgeGen-Session": session})
                passed, reason = classify(case, r.status_code, r.json(), 0)
                observed.append({"passed": passed, "reason": reason})
                sessions.pop(session, None)
        execution_ms = round((time.perf_counter()-start)*1000, 2)
        unique = len({json.dumps(c["payload"], sort_keys=True) for c in candidates})
        measured = coverage(schema, candidates, candidates)["executed"]
        results[method] = {"status": "measured", "cases": len(candidates), "unique": unique,
            "duplicate_rate": round(100*(len(candidates)-unique)/len(candidates), 1),
            "constraint_coverage": measured["constraint"], "boundary_coverage": measured["boundary"],
            "mismatches": sum(not r["passed"] for r in observed),
            "defect_types": sorted({r["reason"] for r in observed if not r["passed"]}),
            "generation_ms": generation_ms, "execution_ms": execution_ms}
    return {"template": key, "seed": seed, "budget": budget, "results": results,
            "methodology": "Same schema, seed and maximum request budget against the local seeded demo. "
            "Random uses single-field substitutions. Rules use ordered deterministic cases. Hybrid adds Gemini suggestions.",
            "limitations": "Small local sample. Coverage depends on scenario annotations. Mismatches are observations, "
            "and distinct failure classes may represent multiple underlying defects. Timings vary by machine."}
