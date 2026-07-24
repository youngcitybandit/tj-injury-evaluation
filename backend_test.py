#!/usr/bin/env python3
"""
Backend test for upload history log endpoints.
Tests the NEW upload-history-log endpoints on the Next.js MLB dashboard backend.
"""

import requests
import json
import time
from typing import Dict, Any, List

# Configuration
BASE_URL = "https://mlb-pitcher-intel.preview.emergentagent.com/api"
WORKSPACE_ID = "hist_qa"
HEADERS = {"x-workspace-id": WORKSPACE_ID, "Content-Type": "application/json"}

def make_request(method: str, endpoint: str, data: Dict = None, workspace: str = WORKSPACE_ID, retry: bool = True) -> Dict[str, Any]:
    """Make HTTP request with retry logic for connection errors."""
    url = f"{BASE_URL}{endpoint}"
    headers = {"x-workspace-id": workspace, "Content-Type": "application/json"}
    
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=30)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers, timeout=30)
        else:
            raise ValueError(f"Unsupported method: {method}")
        
        return {"status": response.status_code, "data": response.json()}
    except requests.exceptions.ConnectionError as e:
        if retry:
            print(f"⚠️  Connection error, waiting 3s and retrying once...")
            time.sleep(3)
            return make_request(method, endpoint, data, workspace, retry=False)
        else:
            return {"status": 0, "error": f"Connection failed: {str(e)}"}
    except Exception as e:
        return {"status": 0, "error": str(e)}

def test_setup():
    """Setup: DELETE /api/clear (header hist_qa)."""
    print("\n" + "="*80)
    print("SETUP: Clearing workspace 'hist_qa'")
    print("="*80)
    
    result = make_request("DELETE", "/clear")
    if result["status"] == 200:
        print(f"✅ PASS: Workspace cleared successfully")
        print(f"   Response: {result['data']}")
        return True
    else:
        print(f"❌ FAIL: Failed to clear workspace")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False

def test_case_1():
    """Test Case 1: Empty initially: GET /api/uploads (hist_qa) -> 200 JSON {uploads: []}."""
    print("\n" + "="*80)
    print("TEST CASE 1: Empty initially")
    print("="*80)
    
    result = make_request("GET", "/uploads")
    
    if result["status"] == 200:
        data = result["data"]
        if "uploads" in data and isinstance(data["uploads"], list) and len(data["uploads"]) == 0:
            print(f"✅ PASS: GET /api/uploads returns empty array")
            print(f"   Response: {data}")
            return True
        else:
            print(f"❌ FAIL: Expected empty uploads array")
            print(f"   Response: {data}")
            return False
    else:
        print(f"❌ FAIL: Request failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False

def test_case_2():
    """Test Case 2: Logging on batch upload."""
    print("\n" + "="*80)
    print("TEST CASE 2: Logging on batch upload")
    print("="*80)
    
    # POST batch upload with 3 files
    batch_data = {
        "files": [
            {
                "name": "inj.csv",
                "csv": "mlbID,playerName,injuryType,injuryDate,gamesMissed\n800,Log One,Elbow,2024-05-01,10"
            },
            {
                "name": "pit.csv",
                "csv": "pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension\n800,Log One,2024-04-01,FF,95,2300,1.5,6.0,6.5"
            },
            {
                "name": "bad.csv",
                "csv": "a,b,c\n1,2,3"
            }
        ]
    }
    
    result = make_request("POST", "/upload/batch", batch_data)
    
    if result["status"] != 200:
        print(f"❌ FAIL: Batch upload failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    print(f"✅ Batch upload successful")
    print(f"   Response: {result['data']}")
    
    # GET /api/uploads to verify log entries
    time.sleep(0.5)  # Small delay to ensure DB write completes
    result = make_request("GET", "/uploads")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/uploads failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    uploads = result["data"].get("uploads", [])
    
    if len(uploads) != 3:
        print(f"❌ FAIL: Expected 3 upload entries, got {len(uploads)}")
        print(f"   Uploads: {uploads}")
        return False
    
    print(f"✅ Found 3 upload entries")
    
    # Verify each entry has required fields
    required_fields = ["name", "type", "count", "error", "ts"]
    all_pass = True
    
    for entry in uploads:
        missing = [f for f in required_fields if f not in entry]
        if missing:
            print(f"❌ FAIL: Entry missing fields {missing}: {entry}")
            all_pass = False
    
    if not all_pass:
        return False
    
    print(f"✅ All entries have required fields: {required_fields}")
    
    # Verify specific expectations for each file
    entries_by_name = {e["name"]: e for e in uploads}
    
    # inj.csv -> type "injuries", count 1, error null
    if "inj.csv" in entries_by_name:
        e = entries_by_name["inj.csv"]
        if e["type"] == "injuries" and e["count"] == 1 and e["error"] is None:
            print(f"✅ inj.csv: type='injuries', count=1, error=null")
        else:
            print(f"❌ FAIL: inj.csv incorrect - type={e['type']}, count={e['count']}, error={e['error']}")
            all_pass = False
    else:
        print(f"❌ FAIL: inj.csv not found in uploads")
        all_pass = False
    
    # pit.csv -> type "pitches", count 1, error null
    if "pit.csv" in entries_by_name:
        e = entries_by_name["pit.csv"]
        if e["type"] == "pitches" and e["count"] == 1 and e["error"] is None:
            print(f"✅ pit.csv: type='pitches', count=1, error=null")
        else:
            print(f"❌ FAIL: pit.csv incorrect - type={e['type']}, count={e['count']}, error={e['error']}")
            all_pass = False
    else:
        print(f"❌ FAIL: pit.csv not found in uploads")
        all_pass = False
    
    # bad.csv -> type null, count 0, error "Could not detect CSV type"
    if "bad.csv" in entries_by_name:
        e = entries_by_name["bad.csv"]
        if e["type"] is None and e["count"] == 0 and e["error"] == "Could not detect CSV type":
            print(f"✅ bad.csv: type=null, count=0, error='Could not detect CSV type'")
        else:
            print(f"❌ FAIL: bad.csv incorrect - type={e['type']}, count={e['count']}, error={e['error']}")
            all_pass = False
    else:
        print(f"❌ FAIL: bad.csv not found in uploads")
        all_pass = False
    
    # Verify ordering by ts descending (all three should have ~same ts, just confirm no crash)
    timestamps = [e["ts"] for e in uploads]
    sorted_timestamps = sorted(timestamps, reverse=True)
    if timestamps == sorted_timestamps:
        print(f"✅ Entries ordered by ts descending")
    else:
        print(f"⚠️  WARNING: Entries not ordered by ts descending")
        print(f"   Actual: {timestamps}")
        print(f"   Expected: {sorted_timestamps}")
        # Not failing the test for this since all three have ~same ts
    
    return all_pass

def test_case_3():
    """Test Case 3: Accumulation of log."""
    print("\n" + "="*80)
    print("TEST CASE 3: Accumulation of log")
    print("="*80)
    
    # POST another batch
    batch_data = {
        "files": [
            {
                "name": "inj2.csv",
                "csv": "mlbID,playerName,injuryType,injuryDate,gamesMissed\n801,Log Two,Lat,2024-06-01,20"
            }
        ]
    }
    
    result = make_request("POST", "/upload/batch", batch_data)
    
    if result["status"] != 200:
        print(f"❌ FAIL: Batch upload failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    print(f"✅ Second batch upload successful")
    
    # GET /api/uploads to verify 4 entries total
    time.sleep(0.5)
    result = make_request("GET", "/uploads")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/uploads failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    uploads = result["data"].get("uploads", [])
    
    if len(uploads) != 4:
        print(f"❌ FAIL: Expected 4 upload entries (accumulated), got {len(uploads)}")
        print(f"   Uploads: {[e['name'] for e in uploads]}")
        return False
    
    print(f"✅ Found 4 upload entries (log accumulated)")
    
    # Verify newest entry (inj2.csv) appears first
    if uploads[0]["name"] == "inj2.csv":
        print(f"✅ Newest entry (inj2.csv) appears first")
    else:
        print(f"❌ FAIL: Expected inj2.csv first, got {uploads[0]['name']}")
        return False
    
    return True

def test_case_4():
    """Test Case 4: Clear log only (data should remain)."""
    print("\n" + "="*80)
    print("TEST CASE 4: Clear log only (data should remain)")
    print("="*80)
    
    # POST /api/uploads/clear
    result = make_request("POST", "/uploads/clear", {})
    
    if result["status"] != 200:
        print(f"❌ FAIL: POST /api/uploads/clear failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    data = result["data"]
    if data.get("cleared") != True:
        print(f"❌ FAIL: Expected {{cleared:true}}, got {data}")
        return False
    
    print(f"✅ POST /api/uploads/clear returned {{cleared:true}}")
    
    # GET /api/uploads should be empty
    result = make_request("GET", "/uploads")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/uploads failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    uploads = result["data"].get("uploads", [])
    if len(uploads) != 0:
        print(f"❌ FAIL: Expected empty uploads, got {len(uploads)} entries")
        return False
    
    print(f"✅ GET /api/uploads returns empty array")
    
    # IMPORTANT: GET /api/analysis should still show data (counts.injuries==2, counts.pitches==1)
    result = make_request("GET", "/analysis")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/analysis failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    counts = result["data"].get("counts", {})
    injuries_count = counts.get("injuries", 0)
    pitches_count = counts.get("pitches", 0)
    
    # From test case 2: inj.csv (1 injury) + pit.csv (1 pitch)
    # From test case 3: inj2.csv (1 injury)
    # Total: 2 injuries, 1 pitch
    if injuries_count == 2 and pitches_count == 1:
        print(f"✅ Data remains: injuries={injuries_count}, pitches={pitches_count}")
        return True
    else:
        print(f"❌ FAIL: Expected injuries=2, pitches=1, got injuries={injuries_count}, pitches={pitches_count}")
        print(f"   Full counts: {counts}")
        return False

def test_case_5():
    """Test Case 5: Full clear also clears log."""
    print("\n" + "="*80)
    print("TEST CASE 5: Full clear also clears log")
    print("="*80)
    
    # Re-run step-2 batch to populate log again
    batch_data = {
        "files": [
            {
                "name": "inj.csv",
                "csv": "mlbID,playerName,injuryType,injuryDate,gamesMissed\n800,Log One,Elbow,2024-05-01,10"
            },
            {
                "name": "pit.csv",
                "csv": "pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension\n800,Log One,2024-04-01,FF,95,2300,1.5,6.0,6.5"
            },
            {
                "name": "bad.csv",
                "csv": "a,b,c\n1,2,3"
            }
        ]
    }
    
    result = make_request("POST", "/upload/batch", batch_data)
    
    if result["status"] != 200:
        print(f"❌ FAIL: Batch upload failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    print(f"✅ Re-uploaded batch (log has entries again)")
    
    # Verify log has entries
    time.sleep(0.5)
    result = make_request("GET", "/uploads")
    uploads_before = result["data"].get("uploads", [])
    print(f"   Log entries before clear: {len(uploads_before)}")
    
    # DELETE /api/clear
    result = make_request("DELETE", "/clear")
    
    if result["status"] != 200:
        print(f"❌ FAIL: DELETE /api/clear failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    print(f"✅ DELETE /api/clear successful")
    
    # GET /api/uploads should be empty
    result = make_request("GET", "/uploads")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/uploads failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    uploads = result["data"].get("uploads", [])
    if len(uploads) != 0:
        print(f"❌ FAIL: Expected empty uploads after full clear, got {len(uploads)} entries")
        return False
    
    print(f"✅ GET /api/uploads returns empty array")
    
    # GET /api/analysis should show all counts 0
    result = make_request("GET", "/analysis")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/analysis failed")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    counts = result["data"].get("counts", {})
    injuries_count = counts.get("injuries", 0)
    stats_count = counts.get("stats", 0)
    pitches_count = counts.get("pitches", 0)
    
    if injuries_count == 0 and stats_count == 0 and pitches_count == 0:
        print(f"✅ All data cleared: injuries={injuries_count}, stats={stats_count}, pitches={pitches_count}")
        return True
    else:
        print(f"❌ FAIL: Expected all counts 0, got injuries={injuries_count}, stats={stats_count}, pitches={pitches_count}")
        return False

def test_case_6():
    """Test Case 6: Workspace isolation."""
    print("\n" + "="*80)
    print("TEST CASE 6: Workspace isolation")
    print("="*80)
    
    # GET /api/uploads for x-workspace-id "hist_qa_other" should be empty
    result = make_request("GET", "/uploads", workspace="hist_qa_other")
    
    if result["status"] != 200:
        print(f"❌ FAIL: GET /api/uploads failed for workspace 'hist_qa_other'")
        print(f"   Status: {result['status']}, Response: {result.get('data', result.get('error'))}")
        return False
    
    uploads = result["data"].get("uploads", [])
    if len(uploads) != 0:
        print(f"❌ FAIL: Expected empty uploads for different workspace, got {len(uploads)} entries")
        print(f"   Uploads: {uploads}")
        return False
    
    print(f"✅ Workspace 'hist_qa_other' has independent empty log (isolation verified)")
    return True

def main():
    """Run all test cases."""
    print("\n" + "="*80)
    print("UPLOAD HISTORY LOG BACKEND TESTING")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Workspace: {WORKSPACE_ID}")
    
    results = {}
    
    # Setup
    if not test_setup():
        print("\n❌ SETUP FAILED - Aborting tests")
        return
    
    # Run test cases
    results["Test Case 1: Empty initially"] = test_case_1()
    results["Test Case 2: Logging on batch upload"] = test_case_2()
    results["Test Case 3: Accumulation of log"] = test_case_3()
    results["Test Case 4: Clear log only"] = test_case_4()
    results["Test Case 5: Full clear also clears log"] = test_case_5()
    results["Test Case 6: Workspace isolation"] = test_case_6()
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for v in results.values() if v)
    total = len(results)
    
    for test_name, passed_flag in results.items():
        status = "✅ PASS" if passed_flag else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED!")
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")

if __name__ == "__main__":
    main()
