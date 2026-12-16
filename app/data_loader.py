import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

DEPOTS = {"DEL", "BOM", "BLR", "HYD"}

DEPOT_COORDINATES = {
    "DEL": (28.6139, 77.2090),
    "BOM": (19.0760, 72.8777),
    "BLR": (12.9716, 77.5946),
    "HYD": (17.3850, 78.4867),
}


def read_csv(filename):
    path = DATA_DIR / filename

    with path.open("r", newline="", encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def to_bool(value):
    value = str(value).strip().lower()

    if value == "true":
        return True
    if value == "false":
        return False

    raise ValueError(f"Invalid boolean value: {value}")


def to_float(value, field):
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field} must be numeric")

    if not number == number:
        raise ValueError(f"{field} cannot be NaN")

    return number


def validate_unique_ids(rows, id_field, entity):
    seen = set()
    valid = []
    rejected = []

    for row in rows:
        record_id = str(row.get(id_field, "")).strip()

        if not record_id:
            rejected.append(
                {
                    "entity": entity,
                    "record_id": "",
                    "reason": f"Missing {id_field}",
                    "record": row,
                }
            )
            continue

        if record_id in seen:
            rejected.append(
                {
                    "entity": entity,
                    "record_id": record_id,
                    "reason": f"Duplicate {id_field}",
                    "record": row,
                }
            )
            continue

        seen.add(record_id)
        valid.append(row)

    return valid, rejected


def load_drivers():
    rows = read_csv("drivers.csv")
    rows, rejects = validate_unique_ids(rows, "driver_id", "driver")

    valid = []

    for row in rows:
        try:
            depot = row["depot"].strip().upper()
            licence = row["licence_class"].strip().upper()
            hours = to_float(row["hours_driven_today"], "hours_driven_today")
            rating = to_float(row["rating"], "rating")

            if depot not in DEPOTS:
                raise ValueError("Unknown depot")

            if licence not in {"LMV", "HMV"}:
                raise ValueError("Invalid licence class")

            if not 0 <= hours <= 24:
                raise ValueError("Invalid driving hours")

            if not 1 <= rating <= 5:
                raise ValueError("Rating must be between 1 and 5")

            row.update(
                {
                    "depot": depot,
                    "licence_class": licence,
                    "hours_driven_today": hours,
                    "rating": rating,
                    "hazmat_certified": to_bool(row["hazmat_certified"]),
                    "on_duty": to_bool(row["on_duty"]),
                }
            )

            valid.append(row)

        except (ValueError, KeyError) as error:
            rejects.append(
                {
                    "entity": "driver",
                    "record_id": row.get("driver_id", ""),
                    "reason": str(error),
                    "record": row,
                }
            )

    return valid, rejects


def load_trucks():
    rows = read_csv("trucks.csv")
    rows, rejects = validate_unique_ids(rows, "truck_id", "truck")

    valid = []

    for row in rows:
        try:
            depot = row["depot"].strip().upper()
            status = row["status"].strip().lower()

            if depot not in DEPOTS:
                raise ValueError("Unknown depot")

            if status not in {"available", "maintenance"}:
                raise ValueError("Invalid truck status")

            capacity_kg = to_float(row["capacity_kg"], "capacity_kg")
            capacity_m3 = to_float(row["capacity_m3"], "capacity_m3")
            gvw_kg = to_float(row["gvw_kg"], "gvw_kg")

            if min(capacity_kg, capacity_m3, gvw_kg) <= 0:
                raise ValueError("Truck capacities and GVW must be positive")

            row.update(
                {
                    "depot": depot,
                    "status": status,
                    "capacity_kg": capacity_kg,
                    "capacity_m3": capacity_m3,
                    "gvw_kg": gvw_kg,
                    "refrigerated": to_bool(row["refrigerated"]),
                    "hazmat_approved": to_bool(row["hazmat_approved"]),
                }
            )

            valid.append(row)

        except (ValueError, KeyError) as error:
            rejects.append(
                {
                    "entity": "truck",
                    "record_id": row.get("truck_id", ""),
                    "reason": str(error),
                    "record": row,
                }
            )

    return valid, rejects


def load_orders():
    rows = read_csv("orders.csv")
    rows, rejects = validate_unique_ids(rows, "order_id", "order")

    valid = []

    for row in rows:
        try:
            order = dict(row)

            for field in (
                "pickup_lat",
                "pickup_lon",
                "drop_lat",
                "drop_lon",
                "weight_kg",
                "volume_m3",
            ):
                order[field] = to_float(order[field], field)

            if order["weight_kg"] <= 0:
                raise ValueError("Order weight must be positive")

            if order["volume_m3"] <= 0:
                raise ValueError("Order volume must be positive")

            for field in ("pickup_lat", "drop_lat"):
                if not -90 <= order[field] <= 90:
                    raise ValueError(f"Invalid {field}")

            for field in ("pickup_lon", "drop_lon"):
                if not -180 <= order[field] <= 180:
                    raise ValueError(f"Invalid {field}")

            order["temp_controlled"] = to_bool(row["temp_controlled"])
            order["hazmat"] = to_bool(row["hazmat"])
            order["priority"] = row["priority"].strip().lower()

            if order["priority"] not in {"express", "standard"}:
                raise ValueError("Invalid priority")

            valid.append(order)

        except (ValueError, KeyError) as error:
            rejects.append(
                {
                    "entity": "order",
                    "record_id": row.get("order_id", ""),
                    "reason": str(error),
                    "record": row,
                }
            )

    return valid, rejects


def load_all_data():
    drivers, driver_rejects = load_drivers()
    trucks, truck_rejects = load_trucks()
    orders, order_rejects = load_orders()

    rejects = driver_rejects + truck_rejects + order_rejects

    return {
        "drivers": drivers,
        "trucks": trucks,
        "orders": orders,
        "rejects": rejects,
    }
