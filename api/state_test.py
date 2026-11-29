"""Pure-function test for PitCrew API in-memory state."""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import main as _m

# Reset module state before each test run
_m._latest_scores.clear()
_m._alerts.clear()
_m._latest_plan.clear()

from main import apply_score, apply_alert, apply_plan, get_scores, get_alerts, get_plan

# Test 1: apply_score and get_scores
apply_score({"asset_id": "T1", "health_score": 80.0, "band": "ok"})
apply_score({"asset_id": "T2", "health_score": 50.0, "band": "warning"})
scores = get_scores()
ids = {s["asset_id"] for s in scores}
assert ids == {"T1", "T2"}, "Test 1 failed: {}".format(ids)
print("Test 1 passed: get_scores returns both trucks")

# Test 2: second apply_score for same asset replaces
apply_score({"asset_id": "T1", "health_score": 70.0, "band": "warning"})
scores2 = get_scores()
t1 = next(s for s in scores2 if s["asset_id"] == "T1")
assert t1["health_score"] == 70.0, "Test 2 failed: {}".format(t1)
print("Test 2 passed: score replaced for same asset_id")

# Test 3: apply_alert and get_alerts -- capped at 50
for i in range(55):
    apply_alert({"asset_id": "T{}".format(i), "new_band": "critical"})
alerts = get_alerts()
assert len(alerts) == 50, "Test 3 failed: len={}".format(len(alerts))
print("Test 3 passed: alerts capped at 50")

# Test 4: apply_plan and get_plan
apply_plan({"generated_at": "2026-01-01", "workshop_slots": 2, "plan": []})
plan = get_plan()
assert plan["workshop_slots"] == 2, "Test 4 failed: {}".format(plan)
print("Test 4 passed: plan stored and retrieved")

print("all api tests passed")
