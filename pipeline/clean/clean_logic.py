"""Clean-stage pure logic for PitCrew."""
import json
import math
from datetime import datetime
from typing import Any

REQUIRED_SENSOR_PATHS = [
    ("engine", "engine_rpm"),
    ("engine", "engine_load_pct"),
    ("engine", "engine_temp_c"),
    ("engine", "coolant_temp_c"),
    ("engine", "oil_pressure_psi"),
    ("engine", "oil_temp_c"),
    ("engine", "oil_level_pct"),
    ("cooling", "coolant_level_pct"),
    ("intake", "intake_air_temp_c"),
    ("intake", "intake_manifold_pressure_kpa"),
    ("electrical", "battery_voltage"),
    ("electrical", "alternator_voltage"),
    ("transmission", "transmission_temp_c"),
    ("brakes", "brake_temp_front_c"),
    ("brakes", "brake_temp_rear_c"),
    ("brakes", "brake_pad_wear_front_pct"),
    ("brakes", "brake_pad_wear_rear_pct"),
    ("tyres", "front_left_psi"),
    ("tyres", "front_right_psi"),
    ("tyres", "rear_left_psi"),
    ("tyres", "rear_right_psi"),
    ("vibration", "x"),
    ("vibration", "y"),
    ("vibration", "z"),
]

# (min_inclusive, max_inclusive) -- None means unbounded on that side.
# A hot engine or brake is physically possible (just bad). Reject only
# impossible values such as negative pressures or percentages outside 0-100.
SENSOR_RANGES: dict = {
    "engine_rpm":                   (0,    None),
    "engine_load_pct":              (0,    100),
    "engine_temp_c":                (-40,  None),
    "coolant_temp_c":               (-40,  None),
    "oil_pressure_psi":             (0,    None),
    "oil_temp_c":                   (-40,  None),
    "oil_level_pct":                (0,    100),
    "coolant_level_pct":            (0,    100),
    "intake_air_temp_c":            (-40,  None),
    "intake_manifold_pressure_kpa": (0,    None),
    "battery_voltage":              (0,    None),
    "alternator_voltage":           (0,    None),
    "transmission_temp_c":          (-40,  None),
    "brake_temp_front_c":           (0,    None),
    "brake_temp_rear_c":            (0,    None),
    "brake_pad_wear_front_pct":     (0,    100),
    "brake_pad_wear_rear_pct":      (0,    100),
    "front_left_psi":               (0,    None),
    "front_right_psi":              (0,    None),
    "rear_left_psi":                (0,    None),
    "rear_right_psi":               (0,    None),
    "x":                            (None, None),
    "y":                            (None, None),
    "z":                            (None, None),
}


def clean(raw_bytes: bytes) -> tuple:
    """
    Parse and validate a raw telemetry message.

    Returns:
        (flat_dict, None)   on success
        (None, reason_str)  on failure
    """
    # 1. JSON parse
    try:
        msg = json.loads(raw_bytes)
    except (json.JSONDecodeError, ValueError) as exc:
        return None, "invalid JSON: {}".format(exc)

    if not isinstance(msg, dict):
        return None, "message is not a JSON object"

    # 2. event_type
    if msg.get("event_type") != "vehicle_health":
        return None, "wrong event_type: {!r}".format(msg.get("event_type"))

    # 3. asset_id
    asset_id = msg.get("asset_id")
    if not asset_id:
        return None, "missing asset_id"

    # 4. timestamp
    ts_raw = msg.get("timestamp")
    try:
        datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None, "bad timestamp: {!r}".format(ts_raw)

    # 5. Sensor presence and type
    flat: dict = {
        "asset_id":    asset_id,
        "device_id":   msg.get("device_id"),
        "make_model":  msg.get("make_model"),
        "timestamp":   ts_raw,
        "odometer_km": msg.get("odometer_km"),
        "dtc":         msg.get("diagnostic_trouble_codes", []),
    }

    for group, key in REQUIRED_SENSOR_PATHS:
        try:
            val = msg[group][key]
        except (KeyError, TypeError):
            return None, "missing sensor {}.{}".format(group, key)

        if isinstance(val, bool):
            return None, "sensor {}.{} is boolean, expected numeric".format(group, key)
        if not isinstance(val, (int, float)):
            return None, "sensor {}.{} is not numeric: {!r}".format(group, key, val)
        if math.isnan(val) or math.isinf(val):
            return None, "sensor {}.{} is nan/inf".format(group, key)

        lo, hi = SENSOR_RANGES.get(key, (None, None))
        if lo is not None and val < lo:
            return None, "sensor {} out of range: {} < {}".format(key, val, lo)
        if hi is not None and val > hi:
            return None, "sensor {} out of range: {} > {}".format(key, val, hi)

        flat[key] = val

    # Rename vibration x/y/z to avoid collision
    flat["vibration_x"] = flat.pop("x")
    flat["vibration_y"] = flat.pop("y")
    flat["vibration_z"] = flat.pop("z")

    return flat, None


# ---------------------------------------------------------------------------
# Built-in tests
# ---------------------------------------------------------------------------
if __name__ == "__main__":

    def _make_valid():
        return {
            "schema_version": "1.0",
            "event_type": "vehicle_health",
            "asset_id": "TRUCK_001",
            "asset_type": "truck",
            "device_id": "DEV_001",
            "timestamp": "2026-01-01T00:00:00Z",
            "make_model": "Tata LPT 1613",
            "odometer_km": 50000,
            "engine": {
                "engine_rpm": 1500,
                "engine_load_pct": 60.0,
                "engine_temp_c": 90.0,
                "coolant_temp_c": 88.0,
                "oil_pressure_psi": 45.0,
                "oil_temp_c": 100.0,
                "oil_level_pct": 80.0,
            },
            "cooling": {"coolant_level_pct": 90.0},
            "intake": {
                "intake_air_temp_c": 35.0,
                "intake_manifold_pressure_kpa": 101.0,
            },
            "electrical": {"battery_voltage": 12.6, "alternator_voltage": 14.2},
            "transmission": {"transmission_temp_c": 80.0},
            "brakes": {
                "brake_temp_front_c": 150.0,
                "brake_temp_rear_c": 140.0,
                "brake_pad_wear_front_pct": 30.0,
                "brake_pad_wear_rear_pct": 25.0,
            },
            "tyres": {
                "front_left_psi": 110.0,
                "front_right_psi": 110.0,
                "rear_left_psi": 108.0,
                "rear_right_psi": 109.0,
            },
            "vibration": {"x": 0.1, "y": 0.2, "z": 0.3},
            "diagnostic_trouble_codes": [],
        }

    # Test 1: valid message
    raw = json.dumps(_make_valid()).encode()
    flat, reason = clean(raw)
    assert flat is not None, "Test 1 failed: {}".format(reason)
    assert flat["asset_id"] == "TRUCK_001"
    assert flat["vibration_x"] == 0.1
    print("Test 1 passed: valid message")

    # Test 2: invalid JSON
    flat2, reason2 = clean(b"{not json}")
    assert flat2 is None and "invalid JSON" in reason2, "Test 2 failed: {}".format(reason2)
    print("Test 2 passed: invalid JSON rejected")

    # Test 3: out-of-range (negative pressure)
    bad = _make_valid()
    bad["engine"]["oil_pressure_psi"] = -1
    flat3, reason3 = clean(json.dumps(bad).encode())
    assert flat3 is None and "out of range" in reason3, "Test 3 failed: {}".format(reason3)
    print("Test 3 passed: out-of-range rejected")

    # Test 4: missing group
    bad4 = _make_valid()
    del bad4["brakes"]
    flat4, reason4 = clean(json.dumps(bad4).encode())
    assert flat4 is None and "missing sensor" in reason4, "Test 4 failed: {}".format(reason4)
    print("Test 4 passed: missing group rejected")

    # Test 5: hot brake temp (must NOT be rejected -- physically possible, just bad)
    hot = _make_valid()
    hot["brakes"]["brake_temp_front_c"] = 450.0
    flat5, reason5 = clean(json.dumps(hot).encode())
    assert flat5 is not None, "Test 5 failed (hot brake rejected): {}".format(reason5)
    print("Test 5 passed: hot brake temp accepted as valid")

    print("all clean tests passed")
