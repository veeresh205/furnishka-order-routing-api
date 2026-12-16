import math

from app.data_loader import DEPOT_COORDINATES

EARTH_RADIUS_KM = 6371


def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate straight-line distance between two coordinates in km."""

    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])

    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin(delta_lon / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return EARTH_RADIUS_KM * c


def calculate_trip_distance(depot, order):
    """Calculate depot-to-pickup and pickup-to-drop distance."""

    if depot not in DEPOT_COORDINATES:
        raise ValueError(f"Unknown depot: {depot}")

    depot_lat, depot_lon = DEPOT_COORDINATES[depot]

    depot_to_pickup = haversine_distance(
        depot_lat,
        depot_lon,
        order["pickup_lat"],
        order["pickup_lon"],
    )

    pickup_to_drop = haversine_distance(
        order["pickup_lat"],
        order["pickup_lon"],
        order["drop_lat"],
        order["drop_lon"],
    )

    return {
        "depot_to_pickup_km": round(depot_to_pickup, 2),
        "pickup_to_drop_km": round(pickup_to_drop, 2),
        "total_distance_km": round(depot_to_pickup + pickup_to_drop, 2),
    }


def estimate_trip_hours(distance_km):
    """Estimate trip duration at 40 km/h plus 30 minutes handling."""

    return round(distance_km / 40 + 0.5, 2)
