import time
from fastapi.testclient import TestClient
from backend.main import app


def test_full_local_workflow():
    with TestClient(app) as client:
        p = client.post("/api/projects", json={"name": "Integration", "domain": "products"}).json()
        root = f"/api/projects/{p['id']}"
        schema = client.post("/api/schema/preview", json={"kind": "template", "content": "products"}).json()[0]
        assert client.post(root+"/schema", json=schema).status_code == 200
        data = client.post(root+"/datasets", json={"count": 100, "seed": 42}).json()
        assert len(data["data"]["records"]) == 100
        assert client.get(f"/api/artifacts/{data['id']}/export/csv").status_code == 200
        suite = client.post(root+"/suites", json={"seed": 42, "mode": "rules"}).json()
        assert len(suite["data"]["cases"]) >= 20
        run = client.post(root+"/runs", json={"suite_id": suite["id"], "flawed": True}).json()
        for _ in range(150):
            run = client.get(f"/api/runs/{run['id']}").json()
            if run["data"]["status"] != "running":
                break
            time.sleep(.05)
        assert run["data"]["status"] == "completed"
        failures = [r for r in run["data"]["results"] if not r["passed"]]
        assert any(r["reason"] == "Invalid input accepted" for r in failures)
        assert all("response" in r for r in failures)
        assert client.get(root+"/coverage").json()["executed"]["constraint"] > 0
        assert client.get(f"/api/artifacts/{run['id']}/export/pdf").content.startswith(b"%PDF")
        case = failures[0]["case"]["id"]
        rerun = client.post(root+"/runs", json={"suite_id": suite["id"], "ids": [case], "flawed": True}).json()
        for _ in range(50):
            rerun = client.get(f"/api/runs/{rerun['id']}").json()
            if rerun["data"]["status"] != "running":
                break
            time.sleep(.05)
        assert rerun["data"]["results"][0]["passed"] is False
        assert client.delete(root).status_code == 200


def test_demo_valid_and_invalid():
    with TestClient(app) as client:
        valid = {"name": "Notebook", "price": 25, "stock": 5, "category": "books"}
        assert client.post("/demo/products", json=valid).status_code == 201
        assert client.post("/demo/products", json={**valid, "price": -5}).status_code == 422
        assert client.post("/demo/products", json={**valid, "price": -5},
                           headers={"X-EdgeGen-Demo": "flawed"}).status_code == 201


def test_duplicate_registration_and_persistence():
    with TestClient(app) as client:
        p = client.post("/api/projects", json={"name": "Duplicate test", "domain": "users"}).json()
        root = f"/api/projects/{p['id']}"
        schema = client.post("/api/schema/preview", json={"kind": "template", "content": "users"}).json()[0]
        assert client.post(root+"/schema", json=schema).status_code == 200
        suite = client.post(root+"/suites", json={"mode": "rules", "seed": 42}).json()
        run = client.post(root+"/runs", json={"suite_id": suite["id"], "ids": ["DUP-0001"], "flawed": False}).json()
        for _ in range(50):
            result = client.get(f"/api/runs/{run['id']}").json()["data"]
            if result["status"] != "running":
                break
            time.sleep(.05)
        assert result["results"][0]["status"] == 409
        assert result["results"][0]["passed"]
    with TestClient(app) as restarted:
        assert restarted.get(f"/api/runs/{run['id']}").json()["data"]["status"] == "completed"
        assert restarted.delete(root).status_code == 200
