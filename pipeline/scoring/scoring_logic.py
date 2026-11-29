"""Scoring and Explain pure logic for PitCrew.

Rule-based approach -- no trained models.
days_to_service_est is a heuristic rule table, not a trained prediction model.
"""
import datetime

# ---------------------------------------------------------------------------
# Threshold tables: (warn_value, critical_value, low_is_bad)
# low_is_bad=True  -> low values are dangerous (battery, pressure, tyres)
# low_is_bad=False -> high values are dangerous (temp, wear, vibration)
# ---------------------------------------------------------------------------
THRESHOLDS = {
    # Engine
    "engine_temp_c":               (105.0, 120.0, False),
    "coolant_temp_c":              (100.0, 112.0, False),
    "oil_pressure_psi":            (30.0,   20.0,  True),
    "oil_temp_c":                  (120.0, 140.0, False),
    # Brakes
    "brake_temp_front_c":          (350.0, 500.0, False),
    "brake_temp_rear_c":           (350.0, 500.0, False),
    "brake_pad_wear_front_pct":    (70.0,   90.0, False),
    "brake_pad_wear_rear_pct":     (70.0,   90.0, False),
    # Electrical
    "battery_voltage":             (12.2,   11.5,  True),
    "alternator_voltage":          (13.2,   12.5,  True),
    # Transmission
    "transmission_temp_c":         (110.0, 130.0, False),
    # Tyres
    "tyre_min_psi":                (90.0,   80.0,  True),
    "tyre_spread_psi":             (8.0,    16.0, False),
    # Vibration
    "vibration_mag":               (10.0,   18.0, False),
}

# System groupings for sub-score aggregation
SYSTEMS = {
    "engine":       ["engine_temp_c", "coolant_temp_c", "oil_pressure_psi", "oil_temp_c"],
    "brakes":       ["brake_temp_front_c", "brake_temp_rear_c",
                     "brake_pad_wear_front_pct", "brake_pad_wear_rear_pct"],
    "electrical":   ["battery_voltage", "alternator_voltage"],
    "transmission": ["transmission_temp_c"],
    "tyres":        ["tyre_min_psi", "tyre_spread_psi"],
    "vibration":    ["vibration_mag"],
}

# Trend caps: (slope_feature_key, operator, threshold, system_to_cap)
# If condition is true and system score > 75, cap it at 75 and add a reason.
TREND_CAPS = [
    ("brake_temp_front_c_slope", ">=", 5.0,   "brakes"),
    ("engine_temp_c_slope",      ">=", 2.0,   "engine"),
    ("battery_voltage_slope",    "<=", -0.05, "electrical"),
]


def _sensor_score(value, warn, critical, low_is_bad):
    """
    100 at or below/above warn (safe side), 10 at or beyond critical (dangerous side).
    Linear interpolation between warn and critical.
    """
    if low_is_bad:
        if value >= warn:
            return 100.0
        if value <= critical:
            return 10.0
        frac = (value - critical) / (warn - critical)
        return 10.0 + frac * 90.0
    else:
        if value <= warn:
            return 100.0
        if value >= critical:
            return 10.0
        frac = (value - warn) / (critical - warn)
        return 100.0 - frac * 90.0


def _system_scores(features):
    """Return (per-system score dict, list of trend-cap reason strings)."""
    system_scores = {}
    trend_cap_reasons = []

    for system, sensors in SYSTEMS.items():
        sensor_vals = []
        for s in sensors:
            avg_key = s + "_avg"
            val = features.get(avg_key, features.get(s))
            if val is None:
                continue
            warn, critical, low_is_bad = THRESHOLDS[s]
            sensor_vals.append(_sensor_score(val, warn, critical, low_is_bad))
        system_scores[system] = min(sensor_vals) if sensor_vals else 100.0

    capped_systems = set()
    for slope_key, op, threshold, system in TREND_CAPS:
        slope = features.get(slope_key, 0.0)
        triggered = (slope >= threshold) if op == ">=" else (slope <= threshold)
        if triggered and system not in capped_systems:
            if system_scores.get(system, 100.0) > 75.0:
                system_scores[system] = 75.0
            sensor_label = slope_key.replace("_slope", "").replace("_", " ")
            trend_cap_reasons.append("{}: rising {} trend".format(system, sensor_label))
            capped_systems.add(system)

    return system_scores, trend_cap_reasons


def _reasons(features, system_scores):
    """Generate plain-language reason strings, worst sensor per system (top 3)."""
    reasons = []
    for system, sensors in SYSTEMS.items():
        sys_score = system_scores.get(system, 100.0)
        if sys_score >= 100.0:
            continue
        worst_sensor = None
        worst_score  = 101.0
        for s in sensors:
            avg_key = s + "_avg"
            val = features.get(avg_key, features.get(s))
            if val is None:
                continue
            warn, critical, low_is_bad = THRESHOLDS[s]
            sc = _sensor_score(val, warn, critical, low_is_bad)
            if sc < worst_score:
                worst_score  = sc
                worst_sensor = (s, val)
        if worst_sensor:
            label = worst_sensor[0].replace("_", " ").capitalize()
            reasons.append("{}: {} {:.1f}".format(system, label, worst_sensor[1]))
    return reasons[:3]


def _days_to_service(health_score):
    """
    Rule-based heuristic -- not a trained prediction model.
    Maps health score to an estimated days-to-service.
    """
    if health_score < 30:
        return 0
    if health_score < 50:
        return 2
    if health_score < 70:
        return 7
    return 30


def score_truck(features):
    """Compute health score, band, action, reasons and days-to-service for one truck."""
    system_scores, trend_reasons = _system_scores(features)

    min_sys  = min(system_scores.values()) if system_scores else 100.0
    mean_sys = (sum(system_scores.values()) / len(system_scores)) if system_scores else 100.0

    dtc_list    = features.get("dtc", [])
    dtc_penalty = min(len(dtc_list) * 7, 20)

    health_score = 0.6 * min_sys + 0.4 * mean_sys - dtc_penalty
    health_score = max(0.0, min(100.0, health_score))

    if health_score < 40:
        band   = "critical"
        action = "Workshop today"
    elif health_score < 65:
        band   = "warning"
        action = "Within 3 days"
    elif health_score < 80:
        band   = "warning"
        action = "Within 7 days"
    else:
        band   = "ok"
        action = "No action"

    sensor_reasons = _reasons(features, system_scores)
    all_reasons    = (sensor_reasons + trend_reasons)[:3]

    days_est = _days_to_service(health_score)

    return {
        "asset_id":            features.get("asset_id"),
        "timestamp":           features.get("timestamp"),
        "health_score":        round(health_score, 2),
        "band":                band,
        "systems":             {k: round(v, 2) for k, v in system_scores.items()},
        "reasons":             all_reasons,
        "action":              action,
        "days_to_service_est": days_est,
        "dtc":                 dtc_list,
    }


def build_plan(latest_scores, workshop_slots=2):
    """
    Build the ranked daily workshop plan from latest scores per asset_id.
    Trucks with action "Workshop today" are limited to workshop_slots; overflow -> "Next free slot".
    """
    ranked = sorted(latest_scores.values(), key=lambda s: s["health_score"])

    today_count = 0
    plan = []
    for rank_idx, score in enumerate(ranked, start=1):
        action = score["action"]
        if action == "Workshop today":
            if today_count < workshop_slots:
                today_count += 1
            else:
                action = "Next free slot"
        plan.append({
            "rank":               rank_idx,
            "asset_id":           score["asset_id"],
            "health_score":       score["health_score"],
            "action":             action,
            "reasons":            score["reasons"],
            "days_to_service_est": score["days_to_service_est"],
        })

    return {
        "generated_at":   datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "workshop_slots": workshop_slots,
        "plan":           plan,
    }


# ---------------------------------------------------------------------------
# Built-in tests
# ---------------------------------------------------------------------------
if __name__ == "__main__":

    def _healthy(asset_id="TRUCK_001"):
        return {
            "asset_id":    asset_id,
            "timestamp":   "2026-01-01T00:00:00Z",
            "make_model":  "Tata LPT",
            "odometer_km": 1000,
            "dtc":         [],
            "window_n":    10,
            "engine_temp_c":        90.0, "engine_temp_c_avg":        90.0, "engine_temp_c_slope":        0.0,
            "coolant_temp_c":       88.0, "coolant_temp_c_avg":        88.0, "coolant_temp_c_slope":       0.0,
            "oil_pressure_psi":     45.0, "oil_pressure_psi_avg":      45.0, "oil_pressure_psi_slope":     0.0,
            "oil_temp_c":          100.0, "oil_temp_c_avg":           100.0, "oil_temp_c_slope":           0.0,
            "brake_temp_front_c":  150.0, "brake_temp_front_c_avg":   150.0, "brake_temp_front_c_slope":   0.0,
            "brake_temp_rear_c":   140.0, "brake_temp_rear_c_avg":    140.0, "brake_temp_rear_c_slope":    0.0,
            "brake_pad_wear_front_pct": 30.0, "brake_pad_wear_front_pct_avg": 30.0, "brake_pad_wear_front_pct_slope": 0.0,
            "brake_pad_wear_rear_pct":  25.0, "brake_pad_wear_rear_pct_avg":  25.0, "brake_pad_wear_rear_pct_slope":  0.0,
            "battery_voltage":    12.6, "battery_voltage_avg":    12.6, "battery_voltage_slope":    0.0,
            "alternator_voltage": 14.2, "alternator_voltage_avg": 14.2, "alternator_voltage_slope": 0.0,
            "transmission_temp_c": 80.0, "transmission_temp_c_avg": 80.0, "transmission_temp_c_slope": 0.0,
            "tyre_min_psi":    108.0, "tyre_min_psi_avg":    108.0, "tyre_min_psi_slope":    0.0,
            "tyre_spread_psi":   2.0, "tyre_spread_psi_avg":   2.0, "tyre_spread_psi_slope": 0.0,
            "vibration_mag":     0.5, "vibration_mag_avg":     0.5, "vibration_mag_slope":   0.0,
        }

    # Test 1: healthy truck scores high and band ok
    r1 = score_truck(_healthy())
    assert r1["band"] == "ok", "Test 1 failed: band={}, score={}".format(r1["band"], r1["health_score"])
    assert r1["health_score"] >= 95.0, "Test 1 failed: score={}".format(r1["health_score"])
    print("Test 1 passed: healthy truck score={}, band={}".format(r1["health_score"], r1["band"]))

    # Test 2: 95% pad wear + one DTC -> critical + "Workshop today"
    f2 = _healthy("TRUCK_002")
    f2["brake_pad_wear_front_pct"]     = 95.0
    f2["brake_pad_wear_front_pct_avg"] = 95.0
    f2["dtc"] = ["P0300"]
    r2 = score_truck(f2)
    assert r2["band"] == "critical", "Test 2 failed: band={}, score={}".format(r2["band"], r2["health_score"])
    assert r2["action"] == "Workshop today", "Test 2 failed: action={}".format(r2["action"])
    print("Test 2 passed: critical truck score={}, action={}".format(r2["health_score"], r2["action"]))

    # Test 3: trend cap adds "rising" reason
    f3 = _healthy("TRUCK_003")
    f3["engine_temp_c_slope"] = 3.0  # >= 2.0 triggers cap
    r3 = score_truck(f3)
    has_rising = any("rising" in reason for reason in r3["reasons"])
    assert has_rising, "Test 3 failed: reasons={}".format(r3["reasons"])
    print("Test 3 passed: trend cap reason present: {}".format(r3["reasons"]))

    # Test 4: slot overflow
    # 95% pad wear -> brakes score=10, overall = 0.6*10 + 0.4*85 = 40.0 (not < 40).
    # Add one DTC (-7) to push below 40 and get band=critical/action="Workshop today".
    f4a = _healthy("T1")
    f4b = {**_healthy("T2"), "brake_pad_wear_front_pct": 95.0, "brake_pad_wear_front_pct_avg": 95.0,
           "dtc": ["P0300"]}
    f4c = {**_healthy("T3"),
           "brake_pad_wear_front_pct": 95.0, "brake_pad_wear_front_pct_avg": 95.0,
           "brake_pad_wear_rear_pct":  95.0, "brake_pad_wear_rear_pct_avg":  95.0,
           "dtc": ["P0300"]}
    scores = {
        "T1": {**score_truck(f4a), "asset_id": "T1"},
        "T2": {**score_truck(f4b), "asset_id": "T2"},
        "T3": {**score_truck(f4c), "asset_id": "T3"},
    }
    plan = build_plan(scores, workshop_slots=1)
    plan_actions = [p["action"] for p in plan["plan"]]
    assert "Next free slot" in plan_actions, "Test 4 failed: actions={}".format(plan_actions)
    print("Test 4 passed: slot overflow -> 'Next free slot': {}".format(plan_actions))

    print("all scoring tests passed")
