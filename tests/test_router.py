from copy import deepcopy

from app.router import route_order


def make_order(**overrides):
    order = {
        "order_id": "ROUTER_TEST_001",
        "customer": "Test Customer",
        "pickup_lat": 19.0625,
        "pickup_lon": 72.8046,
        "drop_lat": 19.8629,
        "drop_lon": 73.0565,
        "weight_kg": 1500,
        "volume_m3": 10,
        "temp_controlled": False,
        "hazmat": False,
        "priority": "standard",
    }
    order.update(overrides)
    return order


def load_test_data():
    from app.data_loader import load_all_data

    data = load_all_data()
    return deepcopy(data["drivers"]), deepcopy(data["trucks"])


def test_successful_routing():
    drivers, trucks = load_test_data()
    assignments = {}

    result = route_order(make_order(), drivers, trucks, assignments)

    assert result["success"] is True
    assert result["assignment"]["status"] == "assigned"


def test_idempotent_retry():
    drivers, trucks = load_test_data()
    assignments = {}

    order = make_order()

    first = route_order(order, drivers, trucks, assignments)
    second = route_order(order, drivers, trucks, assignments)

    assert first["success"] is True
    assert second["already_assigned"] is True
    assert len(assignments) == 1


def test_rejects_excessive_weight():
    drivers, trucks = load_test_data()

    result = route_order(
        make_order(weight_kg=999999),
        drivers,
        trucks,
        {},
    )

    assert result["success"] is False
    assert "Insufficient truck weight capacity" in result["blocked_by"]


def test_rejects_excessive_volume():
    drivers, trucks = load_test_data()

    result = route_order(
        make_order(volume_m3=9999),
        drivers,
        trucks,
        {},
    )

    assert result["success"] is False
    assert "Insufficient truck volume capacity" in result["blocked_by"]


def test_requires_refrigerated_truck():
    drivers, trucks = load_test_data()

    result = route_order(
        make_order(temp_controlled=True),
        drivers,
        trucks,
        {},
    )

    assert result["success"] is True
    assert result["assignment"]["truck_type"] in {
        "reefer",
        "reefer_hv",
    }


def test_requires_hazmat_approval():
    drivers, trucks = load_test_data()

    result = route_order(
        make_order(hazmat=True),
        drivers,
        trucks,
        {},
    )

    if result["success"]:
        truck = next(
            t for t in trucks if t["truck_id"] == result["assignment"]["truck_id"]
        )
        driver = next(
            d for d in drivers if d["driver_id"] == result["assignment"]["driver_id"]
        )

        assert truck["hazmat_approved"] is True
        assert driver["hazmat_certified"] is True
    else:
        assert result["success"] is False


def test_rejects_pickup_beyond_100_km():
    drivers, trucks = load_test_data()

    result = route_order(
        make_order(
            pickup_lat=0.0,
            pickup_lon=0.0,
            drop_lat=1.0,
            drop_lon=1.0,
        ),
        drivers,
        trucks,
        {},
    )

    assert result["success"] is False
    assert "Pickup is more than 100 km from depot" in result["blocked_by"]


def test_rejects_driver_over_daily_limit():
    drivers, trucks = load_test_data()

    for driver in drivers:
        driver["hours_driven_today"] = 8.9

    result = route_order(
        make_order(),
        drivers,
        trucks,
        {},
    )

    assert result["success"] is False
    assert "Driver would exceed 9 driving hours" in result["blocked_by"]
