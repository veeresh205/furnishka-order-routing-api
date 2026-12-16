from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_get_drivers():
    response = client.get("/drivers")
    assert response.status_code == 200
    assert len(response.json()) == 30


def test_get_trucks():
    response = client.get("/trucks")
    assert response.status_code == 200
    assert len(response.json()) == 32


def test_available_drivers():
    response = client.get("/drivers?available_only=true")
    assert response.status_code == 200
    assert all(driver["on_duty"] for driver in response.json())


def test_available_trucks():
    response = client.get("/trucks?available_only=true")
    assert response.status_code == 200
    assert all(truck["status"] == "available" for truck in response.json())


def test_invalid_weight():
    order = {
        "order_id": "INVALID_TEST",
        "customer": "Test",
        "pickup_lat": 19.0625,
        "pickup_lon": 72.8046,
        "drop_lat": 19.8629,
        "drop_lon": 73.0565,
        "weight_kg": -100,
        "volume_m3": 10,
        "temp_controlled": False,
        "hazmat": False,
        "priority": "standard",
    }

    response = client.post("/orders/route", json=order)
    assert response.status_code == 400
    assert response.json()["detail"] == "weight_kg must be positive"


def test_get_saved_assignments():
    response = client.get("/assignments")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
