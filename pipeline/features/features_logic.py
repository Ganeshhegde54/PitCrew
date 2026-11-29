"""Features stage pure logic for PitCrew."""
import math
from collections import defaultdict, deque

ROLLING_SENSORS = [
    "engine_temp_c",
    "coolant_temp_c",
    "oil_pressure_psi",
    "oil_temp_c",
    "battery_voltage",
    "alternator_voltage",
    "transmission_temp_c",
    "brake_temp_front_c",
    "brake_temp_rear_c",
    "brake_pad_wear_front_pct",
    "brake_pad_wear_rear_pct",
    "vibration_mag",
    "tyre_min_psi",
    "tyre_spread_psi",
]

WINDOW_SIZE = 10


class TruckWindow:
    """Rolling window of readings for one truck."""

    def __init__(self, maxlen=WINDOW_SIZE):
        self._buf = deque(maxlen=maxlen)

    def push(self, reading):
        self._buf.append(reading)

    def __len__(self):
        return len(self._buf)

    def values_for(self, key):
        return [r[key] for r in self._buf if key in r]


def _least_squares_slope(ys):
    """Return slope (change per reading) via ordinary least squares. 0 if < 3 points."""
    n = len(ys)
    if n < 3:
        return 0.0
    xs = list(range(n))
    x_mean = (n - 1) / 2.0
    y_mean = sum(ys) / n
    num = sum((xs[i] - x_mean) * (ys[i] - y_mean) for i in range(n))
    den = sum((xs[i] - x_mean) ** 2 for i in range(n))
    return num / den if den != 0 else 0.0


def _derived(flat):
    """Compute derived features from a flat clean message."""
    vx = flat.get("vibration_x", 0.0)
    vy = flat.get("vibration_y", 0.0)
    vz = flat.get("vibration_z", 0.0)
    vibration_mag = math.sqrt(vx**2 + vy**2 + vz**2)

    tyre_psix = [
        flat.get("front_left_psi",  0.0),
        flat.get("front_right_psi", 0.0),
        flat.get("rear_left_psi",   0.0),
        flat.get("rear_right_psi",  0.0),
    ]
    tyre_min_psi    = min(tyre_psix)
    tyre_spread_psi = max(tyre_psix) - min(tyre_psix)

    return {
        "vibration_mag":   vibration_mag,
        "tyre_min_psi":    tyre_min_psi,
        "tyre_spread_psi": tyre_spread_psi,
    }


# Per-process state: asset_id -> TruckWindow
_windows = defaultdict(TruckWindow)


def compute_features(flat):
    """
    Push a clean reading into the per-truck window and return a feature dict.
    Modifies module-level _windows state.
    """
    asset_id = flat["asset_id"]
    derived  = _derived(flat)
    reading  = {**flat, **derived}

    win = _windows[asset_id]
    win.push(reading)
    n = len(win)

    out = {
        "asset_id":    asset_id,
        "timestamp":   flat.get("timestamp"),
        "make_model":  flat.get("make_model"),
        "odometer_km": flat.get("odometer_km"),
        "dtc":         flat.get("dtc", []),
        "window_n":    n,
    }

    for sensor in ROLLING_SENSORS:
        vals   = win.values_for(sensor)
        latest = vals[-1] if vals else 0.0
        avg    = sum(vals) / len(vals) if vals else 0.0
        slope  = _least_squares_slope(vals)
        out[sensor]              = latest
        out[sensor + "_avg"]    = avg
        out[sensor + "_slope"]  = slope

    return out


def reset_windows():
    """Clear all per-truck windows (used in tests)."""
    _windows.clear()


# ---------------------------------------------------------------------------
# Built-in tests
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    reset_windows()

    def _base_flat(asset_id="TRUCK_001", **overrides):
        base = {
            "asset_id":    asset_id,
            "timestamp":   "2026-01-01T00:00:00Z",
            "make_model":  "Tata LPT",
            "odometer_km": 1000,
            "dtc":         [],
            "engine_temp_c":             90.0,
            "coolant_temp_c":            88.0,
            "oil_pressure_psi":          45.0,
            "oil_temp_c":               100.0,
            "battery_voltage":           12.6,
            "alternator_voltage":        14.2,
            "transmission_temp_c":       80.0,
            "brake_temp_front_c":       150.0,
            "brake_temp_rear_c":        140.0,
            "brake_pad_wear_front_pct":  30.0,
            "brake_pad_wear_rear_pct":   25.0,
            "vibration_x": 0.0,
            "vibration_y": 0.0,
            "vibration_z": 0.0,
            "front_left_psi":  110.0,
            "front_right_psi": 110.0,
            "rear_left_psi":   108.0,
            "rear_right_psi":  109.0,
        }
        base.update(overrides)
        return base

    # Test 1: slope of a known ramp is exact
    reset_windows()
    for i in range(5):
        f = compute_features(_base_flat(engine_temp_c=float(i * 10)))
    slope = f["engine_temp_c_slope"]
    assert abs(slope - 10.0) < 1e-9, "Test 1 failed: slope={}".format(slope)
    print("Test 1 passed: slope of ramp is exact")

    # Test 2: window caps at WINDOW_SIZE
    reset_windows()
    for i in range(15):
        f = compute_features(_base_flat())
    assert f["window_n"] == WINDOW_SIZE, "Test 2 failed: window_n={}".format(f["window_n"])
    print("Test 2 passed: window caps at", WINDOW_SIZE)

    # Test 3: derived fields correct
    reset_windows()
    f = compute_features(_base_flat(
        vibration_x=3.0, vibration_y=4.0, vibration_z=0.0,
        front_left_psi=100.0, front_right_psi=110.0,
        rear_left_psi=105.0,  rear_right_psi=108.0,
    ))
    assert abs(f["vibration_mag"] - 5.0) < 1e-9, "Test 3a failed: {}".format(f["vibration_mag"])
    assert f["tyre_min_psi"]    == 100.0,  "Test 3b failed: {}".format(f["tyre_min_psi"])
    assert f["tyre_spread_psi"] == 10.0,   "Test 3c failed: {}".format(f["tyre_spread_psi"])
    print("Test 3 passed: derived fields correct")

    # Test 4: slope = 0 with fewer than 3 readings
    reset_windows()
    compute_features(_base_flat(engine_temp_c=90.0))
    f2 = compute_features(_base_flat(engine_temp_c=100.0))
    assert f2["engine_temp_c_slope"] == 0.0, "Test 4 failed: {}".format(f2["engine_temp_c_slope"])
    print("Test 4 passed: slope=0 with <3 readings")

    print("all features tests passed")
