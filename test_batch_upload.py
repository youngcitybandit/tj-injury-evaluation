#!/usr/bin/env python3
"""
Test script for batch CSV upload endpoint.
Tests auto-detection, accumulation, idempotency, validation, and workspace isolation.
"""

import requests
import json
import time
import sys

BASE_URL = "https://mlb-pitcher-intel.preview.emergentagent.com/api"
WORKSPACE = "batch_qa"
HEADERS = {"Content-Type": "application/json", "x-workspace-id": WORKSPACE}

def api_call(method, endpoint, data=None, workspace=WORKSPACE, retry=True):
    """Make API call with retry logic for memory watchdog restarts."""
    url = f"{BASE_URL}{endpoint}"
    headers = {"Content-Type": "application/json", "x-workspace-id": workspace}
    
    try:
        if method == "GET":
            resp = requests.get(url, headers=headers, timeout=30)
        elif method == "POST":
            resp = requests.post(url, headers=headers, json=data, timeout=30)
        elif method == "DELETE":
            resp = requests.delete(url, headers=headers, timeout=30)
        else:
            raise ValueError(f"Unsupported method: {method}")
        return resp
    except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as e:
        if retry:
            print(f"  ⚠️  Connection error, waiting 3s and retrying... ({e})")
            time.sleep(3)
            return api_call(method, endpoint, data, workspace, retry=False)
        else:
            raise

def test_setup():
    """Clear workspace before testing."""
    print("\n=== SETUP: Clear workspace ===")
    resp = api_call("DELETE", "/clear")
    assert resp.status_code == 200, f"Clear failed: {resp.status_code} {resp.text}"
    data = resp.json()
    assert data.get("cleared") == True, f"Clear response unexpected: {data}"
    print("✅ Workspace cleared")

def test_case_1_mixed_batch():
    """Test 1: Mixed batch with 6 files, auto-detection, accumulation."""
    print("\n=== TEST CASE 1: Mixed batch auto-detection ===")
    
    # Build 6 CSV files
    files = [
        {
            "name": "inj.csv",
            "csv": """mlbID,playerName,injuryType,injuryDate,ageAtInjury,gamesMissed,severity,team,position
100,Alpha One,Elbow Strain,2024-05-01,25,15,Moderate,KC,P
101,Beta Two,Shoulder Strain,2024-06-01,27,20,Severe,NYY,P"""
        },
        {
            "name": "inj_alt.csv",
            "csv": """MLBID,Player Name,injury,Date,age,missed,severity,team,pos
102,Gamma Three,Lat Strain,2024-07-01,26,10,Mild,BOS,P"""
        },
        {
            "name": "stats.csv",
            "csv": """player_id,first_name,last_name,year,player_age,p_game,p_formatted_ip,p_era,strikeout,walk,fastball_avg_speed,fastball_avg_spin
100,Alpha,One,2023,24,30,180.5,3.45,200,60,95.2,2400"""
        },
        {
            "name": "pA.csv",
            "csv": """pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension
900,Pitcher Nine,2024-04-01,FF,95.5,2350,1.2,5.8,6.2
900,Pitcher Nine,2024-04-01,SL,87.3,2580,1.1,5.9,6.1
900,Pitcher Nine,2024-04-01,CH,84.2,1820,1.3,5.7,6.3"""
        },
        {
            "name": "pB.csv",
            "csv": """pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension
900,Pitcher Nine,2024-04-05,FF,94.8,2340,1.2,5.8,6.2
900,Pitcher Nine,2024-04-05,CU,78.5,2720,1.0,6.0,6.0"""
        },
        {
            "name": "mystery.csv",
            "csv": """foo,bar,baz
1,2,3"""
        }
    ]
    
    # Send batch upload
    resp = api_call("POST", "/upload/batch", {"files": files})
    assert resp.status_code == 200, f"Batch upload failed: {resp.status_code} {resp.text}"
    
    data = resp.json()
    results = data.get("results", [])
    totals = data.get("totals", {})
    
    print(f"  Results: {json.dumps(results, indent=2)}")
    print(f"  Totals: {json.dumps(totals, indent=2)}")
    
    # Verify results array has 6 entries
    assert len(results) == 6, f"Expected 6 results, got {len(results)}"
    
    # Check each file result
    result_map = {r["name"]: r for r in results}
    
    # inj.csv: type injuries, count 2
    assert result_map["inj.csv"]["type"] == "injuries", f"inj.csv type wrong: {result_map['inj.csv']}"
    assert result_map["inj.csv"]["count"] == 2, f"inj.csv count wrong: {result_map['inj.csv']}"
    assert "error" not in result_map["inj.csv"], f"inj.csv has error: {result_map['inj.csv']}"
    
    # inj_alt.csv: type injuries, count 1
    assert result_map["inj_alt.csv"]["type"] == "injuries", f"inj_alt.csv type wrong: {result_map['inj_alt.csv']}"
    assert result_map["inj_alt.csv"]["count"] == 1, f"inj_alt.csv count wrong: {result_map['inj_alt.csv']}"
    assert "error" not in result_map["inj_alt.csv"], f"inj_alt.csv has error: {result_map['inj_alt.csv']}"
    
    # stats.csv: type stats, count 1
    assert result_map["stats.csv"]["type"] == "stats", f"stats.csv type wrong: {result_map['stats.csv']}"
    assert result_map["stats.csv"]["count"] == 1, f"stats.csv count wrong: {result_map['stats.csv']}"
    assert "error" not in result_map["stats.csv"], f"stats.csv has error: {result_map['stats.csv']}"
    
    # pA.csv: type pitches, count 3
    assert result_map["pA.csv"]["type"] == "pitches", f"pA.csv type wrong: {result_map['pA.csv']}"
    assert result_map["pA.csv"]["count"] == 3, f"pA.csv count wrong: {result_map['pA.csv']}"
    assert "error" not in result_map["pA.csv"], f"pA.csv has error: {result_map['pA.csv']}"
    
    # pB.csv: type pitches, count 2
    assert result_map["pB.csv"]["type"] == "pitches", f"pB.csv type wrong: {result_map['pB.csv']}"
    assert result_map["pB.csv"]["count"] == 2, f"pB.csv count wrong: {result_map['pB.csv']}"
    assert "error" not in result_map["pB.csv"], f"pB.csv has error: {result_map['pB.csv']}"
    
    # mystery.csv: type null, error "Could not detect CSV type"
    assert result_map["mystery.csv"]["type"] is None, f"mystery.csv type should be null: {result_map['mystery.csv']}"
    assert result_map["mystery.csv"]["count"] == 0, f"mystery.csv count should be 0: {result_map['mystery.csv']}"
    assert "Could not detect CSV type" in result_map["mystery.csv"].get("error", ""), f"mystery.csv error wrong: {result_map['mystery.csv']}"
    
    # Check totals
    assert totals["injuries"] == 3, f"Total injuries wrong: {totals}"
    assert totals["stats"] == 1, f"Total stats wrong: {totals}"
    assert totals["pitches"] == 5, f"Total pitches wrong: {totals}"
    
    print("✅ Test Case 1 PASSED: Auto-detection, accumulation, and totals correct")

def test_case_2_persistence():
    """Test 2: Verify persistence and accumulation across files."""
    print("\n=== TEST CASE 2: Persistence + accumulation ===")
    
    resp = api_call("GET", "/analysis")
    assert resp.status_code == 200, f"Analysis failed: {resp.status_code} {resp.text}"
    
    data = resp.json()
    injuries = data.get("injuries", [])
    stats = data.get("stats", [])
    pitches = data.get("pitches", [])
    
    print(f"  Injuries count: {len(injuries)}")
    print(f"  Stats count: {len(stats)}")
    print(f"  Pitches count: {len(pitches)}")
    
    # Verify counts
    assert len(injuries) == 3, f"Expected 3 injuries, got {len(injuries)}"
    assert len(stats) == 1, f"Expected 1 stat, got {len(stats)}"
    assert len(pitches) == 5, f"Expected 5 pitches, got {len(pitches)}"
    
    # Verify pitcher 900 has 5 pitch rows (accumulated from pA.csv and pB.csv)
    pitcher_900_pitches = [p for p in pitches if p.get("pitcher_id") == "900"]
    print(f"  Pitcher 900 pitches: {len(pitcher_900_pitches)}")
    assert len(pitcher_900_pitches) == 5, f"Expected 5 pitches for pitcher 900, got {len(pitcher_900_pitches)}"
    
    # Verify the dates are correct (3 from 2024-04-01, 2 from 2024-04-05)
    date_counts = {}
    for p in pitcher_900_pitches:
        date = p.get("game_date")
        date_counts[date] = date_counts.get(date, 0) + 1
    
    print(f"  Pitcher 900 pitch dates: {date_counts}")
    assert date_counts.get("2024-04-01") == 3, f"Expected 3 pitches on 2024-04-01, got {date_counts}"
    assert date_counts.get("2024-04-05") == 2, f"Expected 2 pitches on 2024-04-05, got {date_counts}"
    
    print("✅ Test Case 2 PASSED: Persistence and accumulation verified")

def test_case_3_idempotency():
    """Test 3: Re-upload same batch, verify idempotency (no duplicates)."""
    print("\n=== TEST CASE 3: Idempotency ===")
    
    # Re-upload the exact same 6 files
    files = [
        {
            "name": "inj.csv",
            "csv": """mlbID,playerName,injuryType,injuryDate,ageAtInjury,gamesMissed,severity,team,position
100,Alpha One,Elbow Strain,2024-05-01,25,15,Moderate,KC,P
101,Beta Two,Shoulder Strain,2024-06-01,27,20,Severe,NYY,P"""
        },
        {
            "name": "inj_alt.csv",
            "csv": """MLBID,Player Name,injury,Date,age,missed,severity,team,pos
102,Gamma Three,Lat Strain,2024-07-01,26,10,Mild,BOS,P"""
        },
        {
            "name": "stats.csv",
            "csv": """player_id,first_name,last_name,year,player_age,p_game,p_formatted_ip,p_era,strikeout,walk,fastball_avg_speed,fastball_avg_spin
100,Alpha,One,2023,24,30,180.5,3.45,200,60,95.2,2400"""
        },
        {
            "name": "pA.csv",
            "csv": """pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension
900,Pitcher Nine,2024-04-01,FF,95.5,2350,1.2,5.8,6.2
900,Pitcher Nine,2024-04-01,SL,87.3,2580,1.1,5.9,6.1
900,Pitcher Nine,2024-04-01,CH,84.2,1820,1.3,5.7,6.3"""
        },
        {
            "name": "pB.csv",
            "csv": """pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension
900,Pitcher Nine,2024-04-05,FF,94.8,2340,1.2,5.8,6.2
900,Pitcher Nine,2024-04-05,CU,78.5,2720,1.0,6.0,6.0"""
        },
        {
            "name": "mystery.csv",
            "csv": """foo,bar,baz
1,2,3"""
        }
    ]
    
    resp = api_call("POST", "/upload/batch", {"files": files})
    assert resp.status_code == 200, f"Batch upload failed: {resp.status_code} {resp.text}"
    
    # Now check counts again - should be UNCHANGED
    resp = api_call("GET", "/analysis")
    assert resp.status_code == 200, f"Analysis failed: {resp.status_code} {resp.text}"
    
    data = resp.json()
    injuries = data.get("injuries", [])
    stats = data.get("stats", [])
    pitches = data.get("pitches", [])
    
    print(f"  After re-upload - Injuries: {len(injuries)}, Stats: {len(stats)}, Pitches: {len(pitches)}")
    
    # Counts should be UNCHANGED (deduped)
    assert len(injuries) == 3, f"Expected 3 injuries (unchanged), got {len(injuries)}"
    assert len(stats) == 1, f"Expected 1 stat (unchanged), got {len(stats)}"
    assert len(pitches) == 5, f"Expected 5 pitches (unchanged), got {len(pitches)}"
    
    # Verify pitcher 900 still has 5 pitches (not duplicated)
    pitcher_900_pitches = [p for p in pitches if p.get("pitcher_id") == "900"]
    assert len(pitcher_900_pitches) == 5, f"Expected 5 pitches for pitcher 900 (unchanged), got {len(pitcher_900_pitches)}"
    
    print("✅ Test Case 3 PASSED: Idempotency verified (no duplicates)")

def test_case_4_validation():
    """Test 4: Validation errors."""
    print("\n=== TEST CASE 4: Validation ===")
    
    # Test 4a: Empty files array
    print("  Testing empty files array...")
    resp = api_call("POST", "/upload/batch", {"files": []})
    assert resp.status_code == 400, f"Expected 400 for empty files, got {resp.status_code}"
    data = resp.json()
    assert "error" in data, f"Expected error in response: {data}"
    print(f"    ✅ Empty files array returns 400: {data.get('error')}")
    
    # Test 4b: Missing files field
    print("  Testing missing files field...")
    resp = api_call("POST", "/upload/batch", {})
    assert resp.status_code == 400, f"Expected 400 for missing files, got {resp.status_code}"
    data = resp.json()
    assert "error" in data, f"Expected error in response: {data}"
    print(f"    ✅ Missing files field returns 400: {data.get('error')}")
    
    print("✅ Test Case 4 PASSED: Validation errors handled correctly")

def test_case_5_workspace_isolation():
    """Test 5: Workspace isolation."""
    print("\n=== TEST CASE 5: Workspace isolation ===")
    
    # Query a different workspace
    resp = api_call("GET", "/analysis", workspace="batch_qa_other")
    assert resp.status_code == 200, f"Analysis failed: {resp.status_code} {resp.text}"
    
    data = resp.json()
    injuries = data.get("injuries", [])
    stats = data.get("stats", [])
    pitches = data.get("pitches", [])
    
    print(f"  Other workspace - Injuries: {len(injuries)}, Stats: {len(stats)}, Pitches: {len(pitches)}")
    
    # All counts should be 0 (isolated)
    assert len(injuries) == 0, f"Expected 0 injuries in other workspace, got {len(injuries)}"
    assert len(stats) == 0, f"Expected 0 stats in other workspace, got {len(stats)}"
    assert len(pitches) == 0, f"Expected 0 pitches in other workspace, got {len(pitches)}"
    
    print("✅ Test Case 5 PASSED: Workspace isolation verified")

def main():
    """Run all test cases."""
    print("=" * 60)
    print("BATCH CSV UPLOAD ENDPOINT TESTING")
    print("=" * 60)
    print(f"Base URL: {BASE_URL}")
    print(f"Workspace: {WORKSPACE}")
    
    try:
        test_setup()
        test_case_1_mixed_batch()
        test_case_2_persistence()
        test_case_3_idempotency()
        test_case_4_validation()
        test_case_5_workspace_isolation()
        
        print("\n" + "=" * 60)
        print("✅ ALL TESTS PASSED (5/5)")
        print("=" * 60)
        return 0
        
    except AssertionError as e:
        print(f"\n❌ TEST FAILED: {e}")
        return 1
    except Exception as e:
        print(f"\n❌ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
