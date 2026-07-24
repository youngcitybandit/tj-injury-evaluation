#!/usr/bin/env python3
"""
Backend test for CSV type detection + mapping bug fix.
Tests real-world Statcast and injury/surgery tracking schemas.
"""
import requests
import time
import sys

BASE_URL = "https://mlb-pitcher-intel.preview.emergentagent.com/api"
WORKSPACE = "realfmt_qa"
HEADERS = {"x-workspace-id": WORKSPACE, "Content-Type": "application/json"}

def retry_request(method, url, **kwargs):
    """Retry once on connection error (dev server memory watchdog)."""
    try:
        return method(url, **kwargs)
    except requests.exceptions.ConnectionError:
        print("  ⚠️  Connection error, waiting 3s and retrying...")
        time.sleep(3)
        return method(url, **kwargs)

def test_case_1_statcast_pitch_file():
    """Test Case 1: Statcast pitch file with many columns."""
    print("\n" + "="*80)
    print("TEST CASE 1: STATCAST PITCH FILE (many-column export)")
    print("="*80)
    
    # Build CSV with Statcast headers
    csv_lines = [
        'game_id,game_pitch_count,pitch_type,game_date,release_speed,release_pos_x,release_pos_z,player_name,pitcher,release_spin_rate,release_extension,game_type'
    ]
    
    # 12 data rows: pitch_count 1-12, 6 on 2025-04-01, 6 on 2025-04-06
    for i in range(1, 13):
        game_date = "2025-04-01" if i <= 6 else "2025-04-06"
        csv_lines.append(f'G001,{i},FF,{game_date},95,1.5,6.0,"Doe, John",900,2300,6.5,R')
    
    csv_content = "\n".join(csv_lines)
    
    print(f"📄 CSV preview (first 3 lines):")
    for line in csv_lines[:3]:
        print(f"   {line}")
    print(f"   ... ({len(csv_lines)-1} data rows total)")
    
    # POST batch upload
    payload = {"files": [{"name": "statcast.csv", "csv": csv_content}]}
    print(f"\n🔄 POST {BASE_URL}/upload/batch")
    resp = retry_request(requests.post, f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        print(f"   Response: {resp.text}")
        return False
    
    data = resp.json()
    print(f"   Response: {data}")
    
    # Verify results
    if not data.get("results") or len(data["results"]) == 0:
        print(f"   ❌ FAIL: No results returned")
        return False
    
    result = data["results"][0]
    if result.get("type") != "pitches":
        print(f"   ❌ FAIL: Expected type='pitches', got '{result.get('type')}'")
        return False
    
    if result.get("count") != 12:
        print(f"   ❌ FAIL: Expected count=12, got {result.get('count')}")
        return False
    
    if result.get("error"):
        print(f"   ❌ FAIL: Unexpected error: {result.get('error')}")
        return False
    
    print(f"   ✅ PASS: type='pitches', count=12, no error")
    
    # Verify via GET /api/analysis
    print(f"\n🔄 GET {BASE_URL}/analysis")
    resp = retry_request(requests.get, f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        return False
    
    analysis = resp.json()
    counts = analysis.get("counts", {})
    print(f"   Counts: pitches={counts.get('pitches')}, pitchers={counts.get('pitchers')}")
    
    if counts.get("pitches") != 12:
        print(f"   ❌ FAIL: Expected pitches=12, got {counts.get('pitches')}")
        return False
    
    if counts.get("pitchers") != 1:
        print(f"   ❌ FAIL: Expected pitchers=1, got {counts.get('pitchers')}")
        return False
    
    # Check sample pitch
    pitches = analysis.get("pitches", [])
    if not pitches:
        print(f"   ❌ FAIL: No pitches in analysis")
        return False
    
    sample = pitches[0]
    print(f"   Sample pitch: velocity={sample.get('velocity')}, spin_rate={sample.get('spin_rate')}, extension={sample.get('extension')}, pitch_type={sample.get('pitch_type')}, pitch_no={sample.get('pitch_no')}")
    
    if sample.get("velocity") != 95:
        print(f"   ❌ FAIL: Expected velocity=95, got {sample.get('velocity')}")
        return False
    
    if sample.get("spin_rate") != 2300:
        print(f"   ❌ FAIL: Expected spin_rate=2300, got {sample.get('spin_rate')}")
        return False
    
    if sample.get("extension") != 6.5:
        print(f"   ❌ FAIL: Expected extension=6.5, got {sample.get('extension')}")
        return False
    
    if sample.get("pitch_type") != "FF":
        print(f"   ❌ FAIL: Expected pitch_type='FF', got '{sample.get('pitch_type')}'")
        return False
    
    if sample.get("pitch_no") not in range(1, 13):
        print(f"   ❌ FAIL: Expected pitch_no in 1..12, got {sample.get('pitch_no')}")
        return False
    
    # Check fatigue analysis
    fatigue = analysis.get("fatigue", [])
    if not fatigue:
        print(f"   ❌ FAIL: No fatigue analysis")
        return False
    
    pitcher_fatigue = fatigue[0]
    print(f"   Fatigue: games={pitcher_fatigue.get('games')}")
    
    if pitcher_fatigue.get("games") != 2:
        print(f"   ❌ FAIL: Expected games=2 (2025-04-01 and 2025-04-06), got {pitcher_fatigue.get('games')}")
        return False
    
    print(f"   ✅ PASS: All pitch data verified (velocity=95, spin_rate=2300, extension=6.5, pitch_type='FF', pitch_no in 1..12, games=2)")
    
    return True

def test_case_2_injury_tracking_2025():
    """Test Case 2: Injury/surgery tracking schema (2025 style)."""
    print("\n" + "="*80)
    print("TEST CASE 2: INJURY/SURGERY TRACKING SCHEMA (2025 style, no mlbID)")
    print("="*80)
    
    # Build CSV with injury tracking headers
    csv_content = """Name,First High Fatigue Date,Fatigue,Last Observed Fatigue Date,Fatigue,Days Between,Days to Injury,Team,Pos,Injury / Surgery Date,Injury / Surgery,Status,IL Retro Date,Eligible to Return,IL-Duration,Return Date,Actual Return,Latest Update,2025 Salary
John Doe,2025-03-15,HIGH,2025-04-20,EXTREME,36,6,NYY,SP,2025-04-26,Tommy John Surgery,IL-60,2025-04-26,2025-06-25,60,2025-07-01,2025-07-05,Progressing well,5000000"""
    
    print(f"📄 CSV preview (first 2 lines):")
    lines = csv_content.strip().split("\n")
    for line in lines[:2]:
        print(f"   {line[:120]}{'...' if len(line) > 120 else ''}")
    
    # POST batch upload
    payload = {"files": [{"name": "injury_2025.csv", "csv": csv_content}]}
    print(f"\n🔄 POST {BASE_URL}/upload/batch")
    resp = retry_request(requests.post, f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        print(f"   Response: {resp.text}")
        return False
    
    data = resp.json()
    print(f"   Response: {data}")
    
    # Verify results
    if not data.get("results") or len(data["results"]) == 0:
        print(f"   ❌ FAIL: No results returned")
        return False
    
    result = data["results"][0]
    if result.get("type") != "injuries":
        print(f"   ❌ FAIL: Expected type='injuries', got '{result.get('type')}'")
        return False
    
    if result.get("count") != 1:
        print(f"   ❌ FAIL: Expected count=1, got {result.get('count')}")
        return False
    
    if result.get("error"):
        print(f"   ❌ FAIL: Unexpected error: {result.get('error')}")
        return False
    
    print(f"   ✅ PASS: type='injuries', count=1, no error")
    
    # Verify via GET /api/analysis
    print(f"\n🔄 GET {BASE_URL}/analysis")
    resp = retry_request(requests.get, f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        return False
    
    analysis = resp.json()
    counts = analysis.get("counts", {})
    print(f"   Counts: injuries={counts.get('injuries')}")
    
    if counts.get("injuries") != 1:
        print(f"   ❌ FAIL: Expected injuries=1, got {counts.get('injuries')}")
        return False
    
    # Check injury record
    injuries = analysis.get("injuries", [])
    if not injuries:
        print(f"   ❌ FAIL: No injuries in analysis")
        return False
    
    injury = injuries[0]
    print(f"   Injury: pitcher_name='{injury.get('pitcher_name')}', injury_type='{injury.get('injury_type')}', injury_date='{injury.get('injury_date')}', team='{injury.get('team')}', position='{injury.get('position')}'")
    
    if injury.get("pitcher_name") != "John Doe":
        print(f"   ❌ FAIL: Expected pitcher_name='John Doe', got '{injury.get('pitcher_name')}'")
        return False
    
    if injury.get("injury_type") != "Tommy John Surgery":
        print(f"   ❌ FAIL: Expected injury_type='Tommy John Surgery', got '{injury.get('injury_type')}'")
        return False
    
    if injury.get("injury_date") != "2025-04-26":
        print(f"   ❌ FAIL: Expected injury_date='2025-04-26', got '{injury.get('injury_date')}'")
        return False
    
    if injury.get("team") != "NYY":
        print(f"   ❌ FAIL: Expected team='NYY', got '{injury.get('team')}'")
        return False
    
    if injury.get("position") != "SP":
        print(f"   ❌ FAIL: Expected position='SP', got '{injury.get('position')}'")
        return False
    
    print(f"   ✅ PASS: All injury fields verified")
    
    return True

def test_case_3_injury_2026_style():
    """Test Case 3: Second injury schema (2026 style)."""
    print("\n" + "="*80)
    print("TEST CASE 3: SECOND INJURY SCHEMA (2026 style)")
    print("="*80)
    
    # Build CSV with 2026 injury headers
    csv_content = """Name,Team,Position,Injury Date,Injury Type,Last Appearance,Savant Pages
Jane Roe,BOS,SP,2026-05-01,UCL Sprain,2026-04-28,https://baseballsavant.mlb.com/savant-player/jane-roe-123456"""
    
    print(f"📄 CSV preview:")
    lines = csv_content.strip().split("\n")
    for line in lines:
        print(f"   {line}")
    
    # POST batch upload
    payload = {"files": [{"name": "injury_2026.csv", "csv": csv_content}]}
    print(f"\n🔄 POST {BASE_URL}/upload/batch")
    resp = retry_request(requests.post, f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        print(f"   Response: {resp.text}")
        return False
    
    data = resp.json()
    print(f"   Response: {data}")
    
    # Verify results
    if not data.get("results") or len(data["results"]) == 0:
        print(f"   ❌ FAIL: No results returned")
        return False
    
    result = data["results"][0]
    if result.get("type") != "injuries":
        print(f"   ❌ FAIL: Expected type='injuries', got '{result.get('type')}'")
        return False
    
    if result.get("count") != 1:
        print(f"   ❌ FAIL: Expected count=1, got {result.get('count')}")
        return False
    
    if result.get("error"):
        print(f"   ❌ FAIL: Unexpected error: {result.get('error')}")
        return False
    
    print(f"   ✅ PASS: type='injuries', count=1, no error")
    
    # Verify via GET /api/analysis
    print(f"\n🔄 GET {BASE_URL}/analysis")
    resp = retry_request(requests.get, f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        return False
    
    analysis = resp.json()
    counts = analysis.get("counts", {})
    print(f"   Counts: injuries={counts.get('injuries')} (should be 2 now)")
    
    if counts.get("injuries") != 2:
        print(f"   ❌ FAIL: Expected injuries=2 (John Doe + Jane Roe), got {counts.get('injuries')}")
        return False
    
    # Check for Jane Roe record
    injuries = analysis.get("injuries", [])
    jane_roe = next((inj for inj in injuries if inj.get("pitcher_name") == "Jane Roe"), None)
    
    if not jane_roe:
        print(f"   ❌ FAIL: Jane Roe injury not found")
        print(f"   Available injuries: {[inj.get('pitcher_name') for inj in injuries]}")
        return False
    
    print(f"   Jane Roe injury: injury_type='{jane_roe.get('injury_type')}', injury_date='{jane_roe.get('injury_date')}', team='{jane_roe.get('team')}', position='{jane_roe.get('position')}'")
    
    if jane_roe.get("injury_type") != "UCL Sprain":
        print(f"   ❌ FAIL: Expected injury_type='UCL Sprain', got '{jane_roe.get('injury_type')}'")
        return False
    
    if jane_roe.get("injury_date") != "2026-05-01":
        print(f"   ❌ FAIL: Expected injury_date='2026-05-01', got '{jane_roe.get('injury_date')}'")
        return False
    
    if jane_roe.get("team") != "BOS":
        print(f"   ❌ FAIL: Expected team='BOS', got '{jane_roe.get('team')}'")
        return False
    
    if jane_roe.get("position") != "SP":
        print(f"   ❌ FAIL: Expected position='SP', got '{jane_roe.get('position')}'")
        return False
    
    print(f"   ✅ PASS: Jane Roe injury verified (UCL Sprain, 2026-05-01, BOS, SP)")
    
    return True

def test_case_4_dedupe_by_name():
    """Test Case 4: Dedupe by name (no mlbID)."""
    print("\n" + "="*80)
    print("TEST CASE 4: DEDUPE BY NAME (no mlbID)")
    print("="*80)
    
    # Re-upload the exact same injury file from test case 2
    csv_content = """Name,First High Fatigue Date,Fatigue,Last Observed Fatigue Date,Fatigue,Days Between,Days to Injury,Team,Pos,Injury / Surgery Date,Injury / Surgery,Status,IL Retro Date,Eligible to Return,IL-Duration,Return Date,Actual Return,Latest Update,2025 Salary
John Doe,2025-03-15,HIGH,2025-04-20,EXTREME,36,6,NYY,SP,2025-04-26,Tommy John Surgery,IL-60,2025-04-26,2025-06-25,60,2025-07-01,2025-07-05,Progressing well,5000000"""
    
    print(f"📄 Re-uploading exact same injury file (John Doe, Tommy John Surgery, 2025-04-26)")
    
    # POST batch upload
    payload = {"files": [{"name": "injury_2025_duplicate.csv", "csv": csv_content}]}
    print(f"\n🔄 POST {BASE_URL}/upload/batch")
    resp = retry_request(requests.post, f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        print(f"   Response: {resp.text}")
        return False
    
    data = resp.json()
    print(f"   Response: {data}")
    
    # Verify via GET /api/analysis
    print(f"\n🔄 GET {BASE_URL}/analysis")
    resp = retry_request(requests.get, f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        return False
    
    analysis = resp.json()
    counts = analysis.get("counts", {})
    print(f"   Counts: injuries={counts.get('injuries')} (should STILL be 2, not 3)")
    
    if counts.get("injuries") != 2:
        print(f"   ❌ FAIL: Expected injuries=2 (deduped), got {counts.get('injuries')}")
        print(f"   Dedupe by pitcher_name+injury_date+injury_type should prevent duplicate")
        return False
    
    print(f"   ✅ PASS: Dedupe working correctly (injuries count still 2, not duplicated)")
    
    return True

def test_case_5_unknown_file():
    """Test Case 5: Unknown file type."""
    print("\n" + "="*80)
    print("TEST CASE 5: UNKNOWN FILE TYPE")
    print("="*80)
    
    # Build CSV with unknown headers
    csv_content = """foo,bar,baz
value1,value2,value3"""
    
    print(f"📄 CSV with unknown headers: foo,bar,baz")
    
    # POST batch upload
    payload = {"files": [{"name": "unknown.csv", "csv": csv_content}]}
    print(f"\n🔄 POST {BASE_URL}/upload/batch")
    resp = retry_request(requests.post, f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        print(f"   Response: {resp.text}")
        return False
    
    data = resp.json()
    print(f"   Response: {data}")
    
    # Verify results
    if not data.get("results") or len(data["results"]) == 0:
        print(f"   ❌ FAIL: No results returned")
        return False
    
    result = data["results"][0]
    if result.get("type") is not None:
        print(f"   ❌ FAIL: Expected type=null, got '{result.get('type')}'")
        return False
    
    if not result.get("error"):
        print(f"   ❌ FAIL: Expected error message, got none")
        return False
    
    if "Could not detect CSV type" not in result.get("error", ""):
        print(f"   ❌ FAIL: Expected error 'Could not detect CSV type', got '{result.get('error')}'")
        return False
    
    print(f"   ✅ PASS: type=null, error='Could not detect CSV type'")
    
    # Verify totals unaffected
    print(f"\n🔄 GET {BASE_URL}/analysis")
    resp = retry_request(requests.get, f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
    print(f"   Status: {resp.status_code}")
    
    if resp.status_code != 200:
        print(f"   ❌ FAIL: Expected 200, got {resp.status_code}")
        return False
    
    analysis = resp.json()
    counts = analysis.get("counts", {})
    print(f"   Counts: injuries={counts.get('injuries')}, pitches={counts.get('pitches')} (should be unchanged)")
    
    if counts.get("injuries") != 2 or counts.get("pitches") != 12:
        print(f"   ❌ FAIL: Totals affected by unknown file (injuries={counts.get('injuries')}, pitches={counts.get('pitches')})")
        return False
    
    print(f"   ✅ PASS: Totals unaffected (injuries=2, pitches=12)")
    
    return True

def main():
    print("\n" + "="*80)
    print("BACKEND TEST: CSV TYPE DETECTION + MAPPING BUG FIX")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Workspace: {WORKSPACE}")
    
    # Setup: Clear workspace
    print("\n" + "="*80)
    print("SETUP: Clear workspace")
    print("="*80)
    print(f"🔄 DELETE {BASE_URL}/clear")
    resp = retry_request(requests.delete, f"{BASE_URL}/clear", headers=HEADERS, timeout=30)
    print(f"   Status: {resp.status_code}")
    if resp.status_code != 200:
        print(f"   ⚠️  Warning: Clear failed with status {resp.status_code}")
    else:
        print(f"   ✅ Workspace cleared")
    
    # Run test cases
    results = []
    
    results.append(("Test Case 1: Statcast pitch file", test_case_1_statcast_pitch_file()))
    results.append(("Test Case 2: Injury tracking 2025", test_case_2_injury_tracking_2025()))
    results.append(("Test Case 3: Injury 2026 style", test_case_3_injury_2026_style()))
    results.append(("Test Case 4: Dedupe by name", test_case_4_dedupe_by_name()))
    results.append(("Test Case 5: Unknown file type", test_case_5_unknown_file()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
        return 0
    else:
        print(f"\n❌ {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())
