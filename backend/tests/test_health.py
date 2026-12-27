from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.health import router as health_router


def test_health_ok(client):
    test_client, _ = client
    response = test_client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_health_db_failure():
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise RuntimeError("db down")

        def close(self):
            pass

    def broken_get_db():
        db = BrokenSession()
        try:
            yield db
        finally:
            db.close()

    broken_app = FastAPI()
    broken_app.include_router(health_router)

    from app.db.session import get_db

    broken_app.dependency_overrides[get_db] = broken_get_db
    with TestClient(broken_app) as broken_client:
        response = broken_client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "unavailable"}
