"""
Backend test-suite (no GUI needed). Runs against a TEMPORARY copy of the
database, so your real data is never touched.   Run:  python tests/test_backend.py
"""
import os, shutil, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import database_setup, config
tmp = tempfile.mkdtemp()
database_setup.DATABASE_PATH = os.path.join(tmp, "test.db")   # isolate DB
database_setup.DATABASE_DIR = tmp

from database_setup import initialize_database
from utils.db_access import *
from models.hybrid_recommender import HybridRecommender
from config import HYBRID_WEIGHTS, TRAVEL_PACKAGES_CSV

passed = 0
def check(cond, msg):
    global passed
    assert cond, "FAILED: " + msg
    passed += 1; print("PASS", msg)

initialize_database(verbose=False); initialize_database(verbose=False)
check(get_package_count() == 300, "dataset loaded once (idempotent init)")
check(abs(sum(HYBRID_WEIGHTS.values()) - 1) < 1e-9 and HYBRID_WEIGHTS == {"content_based": .4, "collaborative": .3, "deep_learning": .3}, "weights are 40/30/30")
adm = authenticate_user("admin", "Admin@123"); check(adm and is_admin(adm), "default admin exists")
u = create_user("U One", "u1", "u1@x.com", "Pass1234")
check(authenticate_user("u1", "Pass1234") and not authenticate_user("u1", "bad"), "login ok / bad rejected")
try: create_user("X", "u1", "z@x.com", "Pass1234"); check(False, "dup")
except DatabaseError: check(True, "duplicate user rejected")
save_user_preferences(u, "Goa", 40000, 5, "Winter", "Standard", "Friends", "Beach, Food", "Scuba Diving")
prefs = get_user_preferences(u)
eng = HybridRecommender(TRAVEL_PACKAGES_CSV)
r = eng.recommend(u, prefs, top_n=5)
check(len(r) == 5 and [x["match_percentage"] for x in r] == sorted([x["match_percentage"] for x in r], reverse=True), "cold-start recs ranked")
check(r[0]["used_engines"] == ["content_based", "deep_learning"] and r[0]["collaborative_score"] is None, "cold start skips CF safely")
check(abs(sum(r[0]["applied_weights"].values()) - 1) < .01, "renormalised weights sum to 1")
check(all(x["match_reasons"] for x in r), "explanations present (from real feature overlap)")
check(len(get_history_sessions(u)) == 1, "history session saved")
pk = get_all_packages()
for i in range(2):
    o = create_user(f"o{i}", f"o{i}", f"o{i}@x.com", "Pass1234")
    for p in pk[:6]: upsert_package_rating(o, p["id"], 4)
for p in pk[:4]: upsert_package_rating(u, p["id"], 5)
upsert_package_rating(u, pk[0]["id"], 2); check(get_user_rating(u, pk[0]["id"]) == 2, "rating update (no duplicate)")
eng.refresh_ratings(); r2 = eng.recommend(u, prefs, top_n=5, log_history=False)
check("collaborative" in r2[0]["used_engines"] and r2[0]["applied_weights"]["collaborative"] == .3, "CF used once ratings exist")
s = eng.score_all(u, prefs); check(len(s) == 300 and all(0 <= x["final_score"] <= 1 for x in s), "all scores in [0,1]")
pid = add_package(dict(package_name="T", destination="Goa", budget=1, duration=1, season="Winter", hotel="Budget", travel_style="Solo", interests="Beach", activities="Camping", rating=4, description=""))
eng.refresh_catalog(); check(len(eng.score_all(u, prefs)) == 301, "admin-added package reaches the engine")
delete_package(pid); eng.refresh_catalog(); check(len(eng.score_all(u, prefs)) == 300, "deleted package removed from engine")
change_password(u, "Pass1234", "Newpass99"); check(authenticate_user("u1", "Newpass99"), "change password")
shutil.rmtree(tmp, ignore_errors=True)
print(f"\nBACKEND TESTS PASSED: {passed} checks")
