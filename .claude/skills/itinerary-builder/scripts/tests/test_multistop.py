"""Multi-stop trip support: stops, route label, per-stop distance base."""
from lib.common import (
    base_for_place,
    derive_distance_matrix,
    is_multi_stop,
    route_label,
    stops_of,
)
from lib.schema_check import validate


def _multi_meta():
    return {
        "dates_start": "2026-11-03",
        "dates_end": "2026-11-08",
        "nights": 5,
        "destination": "Ipoh → Penang",
        "base_hotel_area": "",
        "stops": [
            {"name": "Ipoh", "nights": 2, "base_hotel_area": "Old Town"},
            {"name": "Penang", "nights": 3, "base_hotel_area": "George Town"},
        ],
    }


def test_single_stop_falls_back_to_flat_metadata():
    meta = {"destination": "Da Nang", "nights": 4, "base_hotel_area": "My Khe"}
    stops = stops_of(meta)
    assert len(stops) == 1
    assert stops[0]["name"] == "Da Nang"
    assert stops[0]["base_hotel_area"] == "My Khe"
    assert is_multi_stop(meta) is False
    assert route_label(meta) == "Da Nang"


def test_route_label_multi():
    meta = _multi_meta()
    assert is_multi_stop(meta) is True
    assert route_label(meta) == "Ipoh → Penang"


def test_base_for_place_uses_stop():
    meta = _multi_meta()
    assert base_for_place(meta, {"stop": "Penang"}) == "George Town"
    assert base_for_place(meta, {"stop": "Ipoh"}) == "Old Town"
    assert base_for_place(meta, {}) == "Base hotel"  # flat fallback is empty here


def test_derive_distance_matrix_per_stop_base():
    data = {
        "metadata": _multi_meta(),
        "places": [
            {"name": "Concubine Lane", "stop": "Ipoh", "distance_km_from_base": 0.5,
             "travel_min_from_base": 5},
            {"name": "Chew Jetty", "stop": "Penang", "distance_km_from_base": 2.0,
             "travel_min_from_base": 8},
        ],
    }
    rows = derive_distance_matrix(data)
    by_to = {r["to"]: r for r in rows}
    assert by_to["Concubine Lane"]["from"] == "Old Town"
    assert by_to["Chew Jetty"]["from"] == "George Town"


def test_schema_accepts_stops_and_stop_tags(minimal_data):
    minimal_data["slug"] = "ipoh-penang-2026"
    minimal_data["metadata"]["destination"] = "Ipoh → Penang"
    minimal_data["metadata"]["stops"] = [
        {"name": "Ipoh", "nights": 2},
        {"name": "Penang", "nights": 3},
    ]
    minimal_data["places"] = [
        {"key": "lip", "name": "Concubine Lane", "stop": "Ipoh"},
    ]
    minimal_data["hotels"] = [
        {"name": "Hotel A", "tier": "Mid", "stop": "Ipoh"},
    ]
    minimal_data["itinerary"] = {
        "v1_standard": [{"day_label": "Day 1", "stop": "Ipoh", "rows": []}]
    }
    assert validate(minimal_data) == []
