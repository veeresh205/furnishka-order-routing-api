from app.geo import calculate_trip_distance, estimate_trip_hours


def route_order(order, drivers, trucks, assignments):
    """
    Find the best valid driver and truck for an order.

    assignments format:
    {
        "order_id": {
            "driver_id": "...",
            "truck_id": "...",
            "status": "assigned"
        }
    }
    """

    order_id = order["order_id"]

    # Idempotency: do not assign the same order twice.
    if order_id in assignments:
        existing = assignments[order_id]

        return {
            "success": True,
            "already_assigned": True,
            "assignment": existing,
            "reason": "This order already has an assignment.",
        }

    used_drivers = {
        a["driver_id"] for a in assignments.values() if a.get("status") == "assigned"
    }

    used_trucks = {
        a["truck_id"] for a in assignments.values() if a.get("status") == "assigned"
    }

    candidates = []
    blocked = set()

    for truck in trucks:
        if truck["status"] != "available":
            blocked.add("Truck is not available")
            continue

        if truck["truck_id"] in used_trucks:
            blocked.add("Truck already assigned")
            continue

        if truck["capacity_kg"] < order["weight_kg"]:
            blocked.add("Insufficient truck weight capacity")
            continue

        if truck["capacity_m3"] < order["volume_m3"]:
            blocked.add("Insufficient truck volume capacity")
            continue

        if order["temp_controlled"] and not truck["refrigerated"]:
            blocked.add("Refrigerated truck required")
            continue

        if order["hazmat"] and not truck["hazmat_approved"]:
            blocked.add("Truck is not hazmat approved")
            continue

        try:
            distance = calculate_trip_distance(truck["depot"], order)
        except ValueError:
            blocked.add("Unknown truck depot")
            continue

        # Hard rule: pickup must be within 100 km of depot.
        if distance["depot_to_pickup_km"] > 100:
            blocked.add("Pickup is more than 100 km from depot")
            continue

        trip_hours = estimate_trip_hours(distance["total_distance_km"])

        for driver in drivers:
            if driver["depot"] != truck["depot"]:
                blocked.add("Driver and truck are at different depots")
                continue

            if not driver["on_duty"]:
                blocked.add("Driver is not on duty")
                continue

            if driver["driver_id"] in used_drivers:
                blocked.add("Driver already assigned")
                continue

            if order["hazmat"] and not driver["hazmat_certified"]:
                blocked.add("Hazmat-certified driver required")
                continue

            if truck["gvw_kg"] > 7500 and driver["licence_class"] != "HMV":
                blocked.add("HMV licence required")
                continue

            if driver["hours_driven_today"] + trip_hours > 9:
                blocked.add("Driver would exceed 9 driving hours")
                continue

            # Smaller trucks are preferred when they have enough capacity.
            capacity_waste = (truck["capacity_kg"] - order["weight_kg"]) / truck[
                "capacity_kg"
            ] + (truck["capacity_m3"] - order["volume_m3"]) / truck["capacity_m3"]

            # Express orders prefer higher-rated drivers.
            rating_bonus = driver["rating"] if order["priority"] == "express" else 0

            score = capacity_waste * 10 - rating_bonus

            candidates.append(
                {
                    "driver": driver,
                    "truck": truck,
                    "distance": distance,
                    "estimated_hours": trip_hours,
                    "score": score,
                }
            )

    if not candidates:
        return {
            "success": False,
            "order_id": order_id,
            "reason": "No valid driver and truck pair found.",
            "blocked_by": sorted(blocked),
        }

    best = min(candidates, key=lambda item: item["score"])

    assignment = {
        "order_id": order_id,
        "driver_id": best["driver"]["driver_id"],
        "driver_name": best["driver"]["name"],
        "truck_id": best["truck"]["truck_id"],
        "truck_type": best["truck"]["type"],
        "depot": best["truck"]["depot"],
        "distance": best["distance"],
        "estimated_hours": best["estimated_hours"],
        "priority": order["priority"],
        "status": "assigned",
        "reason": (
            "Selected because the pair satisfies all hard constraints. "
            "The scoring rule prefers less unused truck capacity and, "
            "for express orders, higher driver ratings."
        ),
    }

    assignments[order_id] = assignment

    return {
        "success": True,
        "already_assigned": False,
        "assignment": assignment,
    }
