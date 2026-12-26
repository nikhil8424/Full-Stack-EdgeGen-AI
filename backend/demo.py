"""In-process demonstration applications with optional seeded functional defects."""
from copy import deepcopy
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from .schema import TEMPLATES, errors

demo = FastAPI(title="EdgeGen local demonstration APIs")
stores = {key: {} for key in ("users", "products", "orders", "students")}
sessions = {}


def create_endpoint(key):
    async def endpoint(request: Request):
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse({"detail": "Invalid JSON"}, status_code=422)
        schema = deepcopy(TEMPLATES[key]["schema"])
        flawed = request.headers.get("X-EdgeGen-Demo") == "flawed"
        if flawed:
            if key == "users":
                schema["properties"]["age"].pop("minimum", None)
                schema["properties"]["email"] = {"type": "string"}
            if key == "products":
                schema["properties"]["price"].pop("minimum", None)
            if key == "orders":
                schema["properties"]["quantity"].pop("minimum", None)
            if key == "students":
                schema["properties"]["grade"].pop("maximum", None)
        issues = errors(schema, payload)
        if issues:
            return JSONResponse({"detail": issues}, status_code=422)
        session = request.headers.get("X-EdgeGen-Session")
        store = sessions.setdefault(session, {}).setdefault(key, {}) if session else stores[key]
        if key == "users" and not flawed and any(
                v.get("email") == payload.get("email") for v in store.values()):
            return JSONResponse({"detail": "Email already registered"}, status_code=409)
        ident = str(len(store) + 1)
        store[ident] = payload
        return JSONResponse({"id": ident, "data": payload}, status_code=201)
    return endpoint


for key in stores:
    demo.add_api_route(TEMPLATES[key]["path"], create_endpoint(key), methods=["POST"], name=f"create_{key}")


@demo.post("/users/login")
async def login(payload: dict):
    if not isinstance(payload.get("email"), str):
        return JSONResponse({"detail": "Email required"}, status_code=422)
    return {"accepted": True}


def record_endpoint(key):
    async def endpoint(record_id: str, request: Request):
        if record_id not in stores[key]:
            return JSONResponse({"detail": "Record not found"}, status_code=404)
        if request.method == "PUT":
            payload = await request.json()
            issues = errors(TEMPLATES[key]["schema"], payload)
            if issues:
                return JSONResponse({"detail": issues}, status_code=422)
            stores[key][record_id] = payload
        return {"id": record_id, "data": stores[key][record_id]}
    return endpoint


demo.add_api_route("/users/{record_id}", record_endpoint("users"), methods=["GET", "PUT"])
demo.add_api_route("/students/{record_id}", record_endpoint("students"), methods=["GET", "PUT"])
demo.add_api_route("/orders/{record_id}", record_endpoint("orders"), methods=["GET"])
