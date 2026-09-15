"""
Haversine formula and anomaly detection logic — FR-TF-05.

Used by the Trip and Fuel services to flag suspicious entries before they
enter the cost ledger.  No external dependency — pure Python math.
"""

import math
from typing import Optional


# ---------------------------------------------------------------------------
# Haversine distance
# ---------------------------------------------------------------------------

def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Compute the great-circle distance in km between two GPS points.
    Confirmed in PRD §10.3 / §19 Q5: used instead of PostGIS because the DB
    is MySQL (PlanetScale), which lacks native spatial distance functions.
    """
    R = 6371.0  # Earth radius in km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.asin(math.sqrt(a))


# ---------------------------------------------------------------------------
# Trip anomaly check  (FR-TF-05)
# ---------------------------------------------------------------------------

# Road-distance factor: straight-line GPS distance * this factor ≈ actual road km.
# 1.3 is a widely used empirical value for mixed urban/highway India routes.
ROAD_FACTOR = 1.3

# Flag a trip if claimed odometer distance > GPS-adjusted distance by more than
# this percentage.  E.g. 0.40 = flag if odometer reads 40% more than GPS*1.3.
TRIP_DISTANCE_DEVIATION_THRESHOLD = 0.40


def check_trip_anomaly(
    odometer_distance_km: int,
    start_lat: Optional[float],
    start_lng: Optional[float],
    end_lat: Optional[float],
    end_lng: Optional[float],
) -> tuple[Optional[float], Optional[str]]:
    """
    Returns (gps_distance_km, anomaly_flag_message | None).

    If GPS coordinates are not provided, GPS distance is None and no anomaly
    flag is raised (we can't check without coordinates).

    Anomaly is flagged when:
        odometer_distance > gps_straight_line * ROAD_FACTOR * (1 + THRESHOLD)
    """
    if None in (start_lat, start_lng, end_lat, end_lng):
        return None, None

    gps_km = haversine_km(start_lat, start_lng, end_lat, end_lng)
    adjusted_km = gps_km * ROAD_FACTOR

    flag = None
    if odometer_distance_km > adjusted_km * (1 + TRIP_DISTANCE_DEVIATION_THRESHOLD):
        flag = (
            f"Odometer distance ({odometer_distance_km} km) exceeds "
            f"GPS-adjusted estimate ({adjusted_km:.1f} km) by more than "
            f"{int(TRIP_DISTANCE_DEVIATION_THRESHOLD * 100)}%. Flagged for review."
        )

    return round(gps_km, 2), flag


# ---------------------------------------------------------------------------
# Fuel anomaly check  (FR-TF-05)
# ---------------------------------------------------------------------------

# Default tank capacity upper bound in litres when vehicle-specific data is unavailable.
# Set conservatively high; individual vehicle tank capacities should be stored in future.
DEFAULT_MAX_TANK_LITRES = 200.0


def check_fuel_anomaly(
    quantity_litres: float,
    max_tank_litres: float = DEFAULT_MAX_TANK_LITRES,
) -> Optional[str]:
    """
    Flag fuel entries exceeding the vehicle's tank capacity.
    Returns an anomaly message string, or None if no anomaly.
    """
    if quantity_litres > max_tank_litres:
        return (
            f"Fuel quantity ({quantity_litres} L) exceeds maximum tank capacity "
            f"({max_tank_litres} L). Flagged for review."
        )
    return None
