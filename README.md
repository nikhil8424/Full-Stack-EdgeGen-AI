# EdgeGen AI

Generate. Stress-Test. Discover.

EdgeGen AI is a local functional-testing platform for academic demonstrations. It turns reviewed schemas into reproducible fictional datasets and functional scenarios, executes them against bundled applications, and records evidence and coverage.

## Quick start on Windows

Use Python 3.12 or 3.13 and Node.js 20 or newer. From the repository root, run these commands in PowerShell.


```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
npm.cmd ci --prefix frontend
```

Start the backend in one terminal.

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Start the frontend in a second terminal from the repository root.

```powershell
npm.cmd run dev --prefix frontend
```

Open [the local interface](http://127.0.0.1:5173) or [the API documentation](http://127.0.0.1:8000/docs). The Vite development server proxies API requests to the backend. Both servers bind to loopback.

## Demonstration

1. Create a project and choose User Management, E-commerce, or Student Management.
2. Review the template in API Workspace and Schema Inspector. OpenAPI JSON/YAML, JSON Schema, and sample JSON can also be imported.
3. In Data Studio, generate 100 records with seed 42. Export JSON or CSV.
4. In Edge Lab, generate rule-based scenarios. Inspect their payloads and expected outcomes.
5. In Execution Center, select the seeded-defect configuration and run the suite. Select a result to inspect its request and response, or reproduce it individually.
6. Review Coverage Analysis and AI Insights. Run the comparison experiment to measure random and rule-based generation.
7. Download the execution report as JSON or PDF in Reports.

The included SQLite database is created on first launch. This workspace also contains a persisted **Product validation demo** project created during verification. It can be deleted from Projects.

## Gemini

Set `GEMINI_API_KEY` in the root `.env` file and restart the backend to enable natural-language interpretation, hybrid suggestions, and evidence-based explanations. `GEMINI_MODEL` defaults to `gemini-2.5-flash`. The key stays on the backend.

Gemini requests send the selected requirements, schema and scenario context, or failure evidence to Google. Review the content before enabling the feature. Responses are validated with Pydantic and schema checks. Without a key, deterministic generation and execution remain available. AI actions are disabled or return a clear configuration error. AI explanations are hypotheses requiring review.

## Architecture

| Module | Responsibility |
| --- | --- |
| `backend/schema.py` | Templates, OpenAPI and JSON Schema parsing, validation and relationship checks |
| `backend/generation.py` | Seeded Faker data, boundaries, mutations and pairwise combinations |
| `backend/demo.py` | Local User Management, E-commerce and Student Management applications |
| `backend/execution.py` | HTTPX requests through an in-process ASGI transport, comparisons and defect clustering |
| `backend/analytics.py` | Constraint, boundary and category coverage, gap prioritization |
| `backend/ai.py` | Gemini structured responses and validated suggestions |
| `backend/experiment.py` | Measured comparison with equal request budgets |
| `backend/reports.py` | JSON, CSV and PDF exports |
| `backend/db.py` | SQLAlchemy projects and versioned SQLite artifacts |
| `backend/main.py` | FastAPI routes and orchestration |
| `frontend/src` | React, TypeScript, Tailwind CSS, Lucide and Recharts interface |
| `tests` | Engine, property-based and local integration tests |

Projects own typed artifacts for schemas, datasets, suites, runs, defects and experiments. Runs retain the payload, seed, schema version, response and timing. The database URL can be changed with `EDGEGEN_DATABASE_URL`. The default is `sqlite:///./edgegen.db`.

## Functional demo defects

The normal configuration enforces the documented template. The seeded configuration deliberately omits selected validation rules.

| Application | Deliberate behavior |
| --- | --- |
| User Management | Accepts ages below the minimum, malformed or empty email strings, and duplicate registrations |
| E-commerce products | Accepts prices below the minimum |
| E-commerce orders | Accepts quantities below the minimum |
| Student Management | Accepts grades above the maximum |

Execution is restricted to unchanged bundled templates. Imported schemas can be reviewed and used for generation but cannot direct requests to external APIs. Demo records used during a run are isolated by case. The standalone demo endpoints are available under `/demo`.

## Schema support

The generator handles objects, nested objects, arrays, strings, numbers, integers, booleans, enums, common formats and common bounds. Sample JSON supplies observed types and keys without inventing numeric or length limits. OpenAPI supports local references. Review and save the interpreted schema before generating.

JSON Schema `dependentRequired` supports field-presence dependencies. An optional project extension supports top-level comparisons between fields.

```json
{
  "type": "object",
  "properties": {
    "start": {"type": "integer", "minimum": 1, "maximum": 20},
    "end": {"type": "integer", "minimum": 1, "maximum": 20}
  },
  "required": ["start", "end"],
  "x-relationships": [
    {"left": "start", "operator": "<=", "right": "end"}
  ]
}
```

Supported comparison operators are `<=`, `<`, `==` and `!=`. Constraints outside the supported generation subset may require manual adjustment. Validation still uses JSON Schema.

## Measurement methodology

Coverage counts annotated constraints and boundary positions separately for generated and executed cases. Execution coverage increases only after an HTTPX request completes. Category coverage uses applicable rule categories plus generated categories. The adaptive mode prioritizes previously unexecuted payloads and uncovered constraints.

The comparison experiment uses the same template, seed and maximum request budget for random, rule-based and optional hybrid generation. It measures unique payloads, duplicate rate, annotated coverage, observed mismatches, and elapsed generation and execution time. Hybrid is marked unavailable unless Gemini is explicitly enabled and configured. Small local samples and annotation-based coverage limit generalization. A mismatch is evidence for review, and several mismatches can share one underlying defect.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
npm.cmd run build --prefix frontend
```

For a browser smoke test, stop the development servers first, then run the following with the virtual environment active. Chrome must be installed. Set `CHROME_PATH` if it is installed elsewhere.

```powershell
.\.venv\Scripts\Activate.ps1
Push-Location frontend
node scripts/run-ui-check.mjs
Pop-Location
```

The smoke test starts local servers, creates a temporary project, generates data and scenarios, executes the suite, runs the comparison, then removes the temporary project. Set `KEEP_DEMO=1` to retain it and save a dashboard screenshot in `docs/dashboard.png`.

## Limitations

- This is a single-user local academic application. It has no multi-user accounts or external deployment configuration.
- The local executor uses the bundled POST contracts. GET, PUT and login endpoints are available in the demo applications but are not generated as executable suites.
- Pairwise generation currently combines up to eight top-level enum fields, with up to eight values each.
- The deterministic generator supports a practical JSON Schema subset. Complex regular expressions, recursive schemas and advanced composition may need manual handling.
- Gemini requires a valid key and network access. Live Gemini calls were not verified without credentials.
- Demo application records are in memory. Project history and execution evidence persist in SQLite.
- PDF uses a standard Latin font and substitutes unsupported characters. JSON preserves full Unicode.
#   F u l l - S t a c k - E d g e G e n - A I 
 
 
