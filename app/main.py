from pathlib import Path
from threading import RLock
from typing import List

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.data_loader import load_all_data
from app.router import route_order
from app.database import (
    initialize_database,
    load_assignments,
    save_assignment,
    load_driver_hours,
    save_driver_hours,
)

# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = FastAPI(
    title="Furnishka Order Routing API",
    version="1.1.0",
    description="Driver and truck allocation service",
)


# --------------------------------------------------
# FRONTEND CONFIGURATION
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/frontend",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="frontend",
)


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(FRONTEND_DIR / "index.html")


# --------------------------------------------------
# DATABASE INITIALIZATION
# --------------------------------------------------

initialize_database()

data = load_all_data()

drivers = data["drivers"]
trucks = data["trucks"]
orders = data["orders"]

assignments = load_assignments()

saved_driver_hours = load_driver_hours()

for driver in drivers:
    if driver["driver_id"] in saved_driver_hours:
        driver["hours_driven_today"] = saved_driver_hours[driver["driver_id"]]

lock = RLock()


# --------------------------------------------------
# REQUEST MODELS
# --------------------------------------------------


class OrderRequest(BaseModel):
    order_id: str
    customer: str
    pickup_lat: float
    pickup_lon: float
    drop_lat: float
    drop_lon: float
    weight_kg: float
    volume_m3: float
    temp_controlled: bool
    hazmat: bool
    priority: str


class BatchRequest(BaseModel):
    orders: List[OrderRequest]


# --------------------------------------------------
# HEALTH CHECK
# --------------------------------------------------


@app.get("/health")
def health():
    return {
        "status": "healthy",
        "service": "Furnishka Order Routing API",
    }


# --------------------------------------------------
# DRIVER ENDPOINTS
# --------------------------------------------------


@app.get("/drivers")
def get_drivers(available_only: bool = False):

    result = drivers

    if available_only:

        used = {
            a["driver_id"] for a in assignments.values() if a["status"] == "assigned"
        }

        result = [d for d in drivers if d["on_duty"] and d["driver_id"] not in used]

    return result


# --------------------------------------------------
# TRUCK ENDPOINTS
# --------------------------------------------------


@app.get("/trucks")
def get_trucks(available_only: bool = False):

    result = trucks

    if available_only:

        used = {
            a["truck_id"] for a in assignments.values() if a["status"] == "assigned"
        }

        result = [
            t
            for t in trucks
            if t["status"] == "available" and t["truck_id"] not in used
        ]

    return result


# --------------------------------------------------
# ORDER VALIDATION
# --------------------------------------------------


def validate_order(order):

    if not order.order_id.strip():
        raise HTTPException(400, "order_id is required")

    if not order.customer.strip():
        raise HTTPException(400, "customer is required")

    if order.weight_kg <= 0:
        raise HTTPException(400, "weight_kg must be positive")

    if order.volume_m3 <= 0:
        raise HTTPException(400, "volume_m3 must be positive")

    if not -90 <= order.pickup_lat <= 90:
        raise HTTPException(400, "Invalid pickup latitude")

    if not -90 <= order.drop_lat <= 90:
        raise HTTPException(400, "Invalid drop latitude")

    if not -180 <= order.pickup_lon <= 180:
        raise HTTPException(400, "Invalid pickup longitude")

    if not -180 <= order.drop_lon <= 180:
        raise HTTPException(400, "Invalid drop longitude")

    if order.priority not in {"express", "standard"}:
        raise HTTPException(
            400,
            "Priority must be express or standard",
        )


# --------------------------------------------------
# SINGLE ORDER ROUTING
# --------------------------------------------------


@app.post("/orders/route")
def route_single_order(order: OrderRequest):

    validate_order(order)

    with lock:

        result = route_order(
            order.model_dump(),
            drivers,
            trucks,
            assignments,
        )

        if result.get("success") and result.get("assignment"):

            assignment = result["assignment"]

            save_assignment(
                assignment["order_id"],
                assignment,
            )

        return result


# --------------------------------------------------
# BATCH ORDER ROUTING
# --------------------------------------------------


@app.post("/orders/route-batch")
def route_batch(request: BatchRequest):

    results = []

    sorted_orders = sorted(
        request.orders,
        key=lambda x: 0 if x.priority == "express" else 1,
    )

    with lock:

        for order in sorted_orders:

            try:

                validate_order(order)

                result = route_order(
                    order.model_dump(),
                    drivers,
                    trucks,
                    assignments,
                )

                if result.get("success") and result.get("assignment"):

                    assignment = result["assignment"]

                    save_assignment(
                        assignment["order_id"],
                        assignment,
                    )

                results.append(result)

            except HTTPException as error:

                results.append(
                    {
                        "success": False,
                        "order_id": order.order_id,
                        "reason": error.detail,
                    }
                )

    return {
        "total_orders": len(results),
        "results": results,
    }


# --------------------------------------------------
# ASSIGNMENT ENDPOINTS
# --------------------------------------------------


@app.get("/assignments")
def get_assignments():

    return list(assignments.values())


@app.get("/assignments/{order_id}")
def get_assignment(order_id: str):

    if order_id not in assignments:
        raise HTTPException(
            404,
            "Assignment not found",
        )

    return assignments[order_id]


# --------------------------------------------------
# CANCEL ASSIGNMENT
# --------------------------------------------------


@app.delete("/assignments/{order_id}")
def cancel_assignment(order_id: str):

    with lock:

        if order_id not in assignments:
            raise HTTPException(
                404,
                "Assignment not found",
            )

        assignment = assignments[order_id]

        if assignment["status"] != "assigned":
            raise HTTPException(
                400,
                "Assignment is not active",
            )

        assignment["status"] = "cancelled"

        save_assignment(
            order_id,
            assignment,
        )

        return {
            "success": True,
            "message": "Assignment cancelled and resources released",
            "assignment": assignment,
        }


# --------------------------------------------------
# COMPLETE ASSIGNMENT
# --------------------------------------------------


@app.post("/assignments/{order_id}/complete")
def complete_assignment(order_id: str):

    with lock:

        if order_id not in assignments:
            raise HTTPException(
                404,
                "Assignment not found",
            )

        assignment = assignments[order_id]

        if assignment["status"] != "assigned":
            raise HTTPException(
                400,
                "Assignment is not active",
            )

        driver = next(d for d in drivers if d["driver_id"] == assignment["driver_id"])

        driver["hours_driven_today"] += assignment["estimated_hours"]

        assignment["status"] = "completed"

        save_assignment(
            order_id,
            assignment,
        )

        save_driver_hours(drivers)

        return {
            "success": True,
            "message": "Order marked as delivered",
            "driver_hours_today": round(
                driver["hours_driven_today"],
                2,
            ),
            "assignment": assignment,
        }
