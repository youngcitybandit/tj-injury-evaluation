#!/usr/bin/env python3
"""
Backend test for CSV auto-detection bug fix verification.
Tests that Statcast pitch-history files are NEVER misclassified as injuries.
"""

import requests
import time
import json

# Configuration
BASE_URL = "https://mlb-pitcher-intel.preview.emergentagent.com/api"
WORKSPACE_ID = "sniff_qa"
HEADERS = {"x-workspace-id": WORKSPACE_ID, "Content-Type": "application/json"}

def make_request(method, endpoint, data=None, retry=True):
    """Make HTTP request with retry on connection error."""
    url = f"{BASE_URL}/{endpoint}"
    try:
        if method == "GET":
            response = requests.get(url, headers=HEADERS, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=HEADERS, json=data, timeout=30)
        elif method == "DELETE":
            response = requests.delete(url, headers=HEADERS, timeout=30)
        return response
    except requests.exceptions.ConnectionError as e:
        if retry:
            print(f"Connection error, waiting 3s and retrying: {e}")
            time.sleep(3)
            return make_request(method, endpoint, data, retry=False)
        raise

def test_csv_auto_detection_bug_fix():
    """
    Verify CSV auto-detection bug fix:
    - Statcast pitch-history files must NEVER be misclassified as injuries
    - Test with 5 different CSV files in ONE batch upload
    """
    print("=" * 80)
    print("CSV AUTO-DETECTION BUG FIX VERIFICATION")
    print("=" * 80)
    
    # Step 1: Clear workspace
    print("\n[STEP 1] Clearing workspace 'sniff_qa'...")
    try:
        response = make_request("DELETE", "clear")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("cleared") == True, f"Expected cleared=true, got {data}"
        print("✅ Workspace cleared successfully")
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False
    
    # Step 2: Build CSV files
    print("\n[STEP 2] Building 5 CSV files...")
    
    # File A: Statcast pitch file WITH game_date
    csv_a = """game_id,game_pitch_count,pitch_type,game_date,release_speed,release_pos_x,release_pos_z,player_name,pitcher,release_spin_rate,release_extension,game_type
123,1,FF,2026-04-01,94,1.5,6.0,"Smith, Joe",657376,2200,6.4,R
123,2,FF,2026-04-01,94,1.5,6.0,"Smith, Joe",657376,2200,6.4,R
123,3,FF,2026-04-01,94,1.5,6.0,"Smith, Joe",657376,2200,6.4,R
123,4,FF,2026-04-01,94,1.5,6.0,"Smith, Joe",657376,2200,6.4,R
123,5,FF,2026-04-01,94,1.5,6.0,"Smith, Joe",657376,2200,6.4,R
123,6,FF,2026-04-01,94,1.5,6.0,"Smith, Joe",657376,2200,6.4,R"""
    
    # File B: Statcast pitch file WITHOUT game_date (CRITICAL TEST CASE)
    csv_b = """pitcher,player_name,pitch_type,release_speed,release_spin_rate,release_extension,release_pos_x,release_pos_z,game_pk
686730,"Jones, Bob",SI,92,2400,6.3,1.4,5.9,2026040201
686730,"Jones, Bob",SI,92,2400,6.3,1.4,5.9,2026040202
686730,"Jones, Bob",SI,92,2400,6.3,1.4,5.9,2026040203
686730,"Jones, Bob",SI,92,2400,6.3,1.4,5.9,2026040204"""
    
    # File C: Injury schema (2026 style)
    csv_c = """Name,Team,Position,Injury Date,Injury Type,Last Appearance,Savant Pages
Zach Eflin,Orioles,SP,04/08/26,Tommy John Surgery,04/07/26,https://baseballsavant.mlb.com/savant-player/zach-eflin-621107
Cade Horton,Cubs,SP,04/16/26,Tommy John Surgery,04/15/26,https://baseballsavant.mlb.com/savant-player/cade-horton-681546"""
    
    # File D: Injury surgery-tracking schema (2025 style)
    csv_d = """Name,First High Fatigue Date,Fatigue,Days to Injury,Team,Pos,Injury / Surgery Date,Injury / Surgery,Status
Angel Zerpa,04/20/26,HIGH,21,Brewers,RP,05/11/26,Tommy John Surgery,IL-60"""
    
    # File E: Savant stats
    csv_e = """player_id,first_name,last_name,year,player_age,p_game,p_formatted_ip,p_era,strikeout,walk,fastball_avg_speed,fastball_avg_spin
657376,Joe,Smith,2026,28,20,110,3.4,90,30,94,2200"""
    
    files = [
        {"name": "657376-pitch-history.csv", "csv": csv_a},
        {"name": "686730-pitch-history.csv", "csv": csv_b},
        {"name": "TJ 2026 Confirmed.csv", "csv": csv_c},
        {"name": "TJ 2025 Confirmed.csv", "csv": csv_d},
        {"name": "season.csv", "csv": csv_e}
    ]
    
    print(f"✅ Built {len(files)} CSV files")
    
    # Step 3: Upload all files in ONE batch
    print("\n[STEP 3] Uploading all 5 files in ONE batch to POST /api/upload/batch...")
    try:
        response = make_request("POST", "upload/batch", {"files": files})
        assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"
        data = response.json()
        print(f"✅ Batch upload successful")
        print(f"Response: {json.dumps(data, indent=2)}")
        
        # Verify results structure
        assert "results" in data, "Missing 'results' in response"
        assert "totals" in data, "Missing 'totals' in response"
        results = data["results"]
        totals = data["totals"]
        
        print(f"\n[STEP 4] Verifying per-file detection results...")
        
        # Build results map by filename
        results_map = {r["name"]: r for r in results}
        
        # CRITICAL ASSERTION 1: File A (657376-pitch-history.csv) detected as "pitches"
        file_a_result = results_map.get("657376-pitch-history.csv")
        assert file_a_result is not None, "File A result not found"
        assert file_a_result["type"] == "pitches", f"File A: Expected type='pitches', got '{file_a_result['type']}'"
        assert file_a_result["count"] == 6, f"File A: Expected count=6, got {file_a_result['count']}"
        print(f"✅ File A (657376-pitch-history.csv): type='pitches', count=6")
        
        # CRITICAL ASSERTION 2: File B (686730-pitch-history.csv) detected as "pitches" NOT "injuries"
        file_b_result = results_map.get("686730-pitch-history.csv")
        assert file_b_result is not None, "File B result not found"
        assert file_b_result["type"] == "pitches", f"❌ CRITICAL BUG: File B detected as '{file_b_result['type']}' instead of 'pitches'"
        # Count may be 0 if rows lack game_date - that's acceptable
        print(f"✅ File B (686730-pitch-history.csv): type='pitches', count={file_b_result['count']} (count may be 0, KEY is type=='pitches')")
        
        # File C (TJ 2026 Confirmed.csv) detected as "injuries"
        file_c_result = results_map.get("TJ 2026 Confirmed.csv")
        assert file_c_result is not None, "File C result not found"
        assert file_c_result["type"] == "injuries", f"File C: Expected type='injuries', got '{file_c_result['type']}'"
        assert file_c_result["count"] == 2, f"File C: Expected count=2, got {file_c_result['count']}"
        print(f"✅ File C (TJ 2026 Confirmed.csv): type='injuries', count=2")
        
        # File D (TJ 2025 Confirmed.csv) detected as "injuries"
        file_d_result = results_map.get("TJ 2025 Confirmed.csv")
        assert file_d_result is not None, "File D result not found"
        assert file_d_result["type"] == "injuries", f"File D: Expected type='injuries', got '{file_d_result['type']}'"
        assert file_d_result["count"] == 1, f"File D: Expected count=1, got {file_d_result['count']}"
        print(f"✅ File D (TJ 2025 Confirmed.csv): type='injuries', count=1")
        
        # File E (season.csv) detected as "stats"
        file_e_result = results_map.get("season.csv")
        assert file_e_result is not None, "File E result not found"
        assert file_e_result["type"] == "stats", f"File E: Expected type='stats', got '{file_e_result['type']}'"
        assert file_e_result["count"] == 1, f"File E: Expected count=1, got {file_e_result['count']}"
        print(f"✅ File E (season.csv): type='stats', count=1")
        
        print(f"\n[STEP 5] Verifying totals from batch upload...")
        # Totals: pitches should be 6 (from file A; file B may add 0)
        expected_pitches = 6  # File A contributes 6, File B may contribute 0
        assert totals["pitches"] >= expected_pitches, f"Expected pitches>={expected_pitches}, got {totals['pitches']}"
        assert totals["injuries"] == 3, f"Expected injuries=3, got {totals['injuries']}"
        assert totals["stats"] == 1, f"Expected stats=1, got {totals['stats']}"
        print(f"✅ Totals: pitches={totals['pitches']}, injuries={totals['injuries']}, stats={totals['stats']}")
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False
    
    # Step 6: Verify via GET /api/analysis
    print("\n[STEP 6] Verifying data via GET /api/analysis...")
    try:
        response = make_request("GET", "analysis")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        
        counts = data.get("counts", {})
        injuries = data.get("injuries", [])
        pitches = data.get("pitches", [])
        stats = data.get("stats", [])
        
        print(f"Analysis counts: pitches={counts.get('pitches')}, injuries={counts.get('injuries')}, stats={counts.get('stats')}")
        
        # CRITICAL ASSERTION 3: Verify injury records are ONLY the 3 real Tommy John entries
        print(f"\n[STEP 7] Verifying injury records (must be ONLY 3 Tommy John entries)...")
        assert len(injuries) == 3, f"Expected 3 injury records, got {len(injuries)}"
        
        # Check each injury record
        injury_names = [inj.get("pitcher_name") for inj in injuries]
        print(f"Injury records: {injury_names}")
        
        # Verify all injuries are Tommy John Surgery
        for inj in injuries:
            injury_type = inj.get("injury_type", "")
            assert "Tommy John" in injury_type, f"Expected Tommy John Surgery, got '{injury_type}' for {inj.get('pitcher_name')}"
        
        print(f"✅ All 3 injury records are Tommy John Surgery")
        
        # Verify specific injury records
        eflin = next((i for i in injuries if "Eflin" in i.get("pitcher_name", "")), None)
        horton = next((i for i in injuries if "Horton" in i.get("pitcher_name", "")), None)
        zerpa = next((i for i in injuries if "Zerpa" in i.get("pitcher_name", "")), None)
        
        assert eflin is not None, "Zach Eflin injury record not found"
        assert horton is not None, "Cade Horton injury record not found"
        assert zerpa is not None, "Angel Zerpa injury record not found"
        
        print(f"✅ Found all 3 expected injury records: Eflin, Horton, Zerpa")
        
        # Verify Zerpa record (from 2025 schema with "Injury / Surgery Date")
        assert zerpa.get("injury_type") == "Tommy John Surgery", f"Zerpa: Expected 'Tommy John Surgery', got '{zerpa.get('injury_type')}'"
        assert "05" in zerpa.get("injury_date", ""), f"Zerpa: Expected injury_date with '05' (May), got '{zerpa.get('injury_date')}'"
        print(f"✅ Zerpa record correctly mapped from 2025 schema (Injury / Surgery Date)")
        
        # CRITICAL ASSERTION 4: Confirm NO bogus injury rows leaked from pitch files
        print(f"\n[STEP 8] Verifying NO bogus injury rows leaked from pitch files...")
        # Check that no injury records have pitcher_id 657376 or 686730 (the pitch file pitchers)
        pitch_pitcher_ids = ["657376", "686730"]
        for inj in injuries:
            pitcher_id = str(inj.get("pitcher_id", ""))
            pitcher_name = inj.get("pitcher_name", "")
            assert pitcher_id not in pitch_pitcher_ids, f"❌ CRITICAL BUG: Pitch file pitcher {pitcher_id} leaked into injuries!"
            assert "Smith, Joe" not in pitcher_name, f"❌ CRITICAL BUG: Pitch file pitcher 'Smith, Joe' leaked into injuries!"
            assert "Jones, Bob" not in pitcher_name, f"❌ CRITICAL BUG: Pitch file pitcher 'Jones, Bob' leaked into injuries!"
        
        print(f"✅ NO bogus injury rows leaked from pitch files")
        
        # Verify pitch counts
        print(f"\n[STEP 9] Verifying pitch data...")
        assert counts.get("pitches") == 6, f"Expected 6 pitches (from file A), got {counts.get('pitches')}"
        print(f"✅ Pitch count correct: {counts.get('pitches')} pitches")
        
        # Verify stats
        print(f"\n[STEP 10] Verifying stats data...")
        assert counts.get("stats") == 1, f"Expected 1 stat record, got {counts.get('stats')}"
        assert len(stats) == 1, f"Expected 1 stat record, got {len(stats)}"
        stat = stats[0]
        assert stat.get("pitcher_id") == "657376", f"Expected pitcher_id=657376, got {stat.get('pitcher_id')}"
        print(f"✅ Stats correct: 1 record for pitcher 657376")
        
    except Exception as e:
        print(f"❌ FAILED: {e}")
        return False
    
    print("\n" + "=" * 80)
    print("✅ ALL TESTS PASSED - BUG FIX VERIFIED")
    print("=" * 80)
    print("\nCRITICAL ASSERTIONS VERIFIED:")
    print("1. ✅ File A (657376-pitch-history.csv) detected as 'pitches', count=6")
    print("2. ✅ File B (686730-pitch-history.csv) detected as 'pitches' (NOT 'injuries')")
    print("3. ✅ File C (TJ 2026 Confirmed.csv) detected as 'injuries', count=2")
    print("4. ✅ File D (TJ 2025 Confirmed.csv) detected as 'injuries', count=1")
    print("5. ✅ File E (season.csv) detected as 'stats', count=1")
    print("6. ✅ Analysis counts: pitches=6, injuries=3, stats=1")
    print("7. ✅ All 3 injury records are Tommy John Surgery (Eflin, Horton, Zerpa)")
    print("8. ✅ NO bogus injury rows leaked from pitch files")
    print("\n")
    return True

if __name__ == "__main__":
    try:
        success = test_csv_auto_detection_bug_fix()
        exit(0 if success else 1)
    except Exception as e:
        print(f"\n❌ TEST FAILED WITH EXCEPTION: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
