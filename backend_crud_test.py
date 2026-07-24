#!/usr/bin/env python3
"""
Backend CRUD API Test Suite for MLB Pitcher Injury Analysis Dashboard
Tests record/create, record/update, record/delete endpoints with validation and workspace isolation
"""

import requests
import time
import sys
import json

# Configuration - use public URL from .env
BASE_URL = "https://mlb-pitcher-intel.preview.emergentagent.com/api"
WORKSPACE_ID = "crud_ws"
WORKSPACE_ID_2 = "crud_ws_other"
TIMEOUT = 10

def headers(workspace_id=WORKSPACE_ID):
    """Return headers with workspace ID"""
    return {"x-workspace-id": workspace_id, "Content-Type": "application/json"}

def retry_request(method, url, max_retries=1, **kwargs):
    """Retry request once on connection reset (ECONNRESET)"""
    for attempt in range(max_retries + 1):
        try:
            response = method(url, **kwargs)
            return response
        except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError) as e:
            if attempt < max_retries:
                print(f"  ⚠️  Connection reset (ECONNRESET), waiting 3s and retrying...")
                time.sleep(3)
            else:
                raise e

def test_0_setup_clear():
    """Setup: DELETE /api/clear to start clean"""
    print("\n" + "="*80)
    print("SETUP: Clear Workspace")
    print("="*80)
    try:
        response = retry_request(requests.delete, f"{BASE_URL}/clear", headers=headers(), timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("cleared") == True, f"Expected cleared=true, got {data.get('cleared')}"
        print("✅ Workspace cleared successfully")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_1_create_injury():
    """Test 1: CREATE injury with numeric validation"""
    print("\n" + "="*80)
    print("TEST 1: CREATE Injury Record")
    print("="*80)
    try:
        payload = {
            "type": "injuries",
            "record": {
                "pitcher_name": "Test Pitcher",
                "pitcher_id": "999",
                "injury_type": "UCL Sprain",
                "injury_date": "2024-06-01",
                "severity": "Moderate",
                "games_missed": "40",
                "age_at_injury": "27",
                "team": "BOS",
                "position": "P"
            }
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/create", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        
        # Verify response has record with id
        record = data.get("record")
        assert record is not None, "Expected 'record' in response"
        assert "id" in record, "Expected 'id' field in record"
        
        # Save the id for later tests
        global injury_id
        injury_id = record["id"]
        print(f"✅ Created injury with id: {injury_id}")
        
        # Verify games_missed is numeric (not string)
        games_missed = record.get("games_missed")
        assert isinstance(games_missed, (int, float)), f"Expected numeric games_missed, got {type(games_missed)}: {games_missed}"
        assert games_missed == 40, f"Expected games_missed=40, got {games_missed}"
        print(f"✅ games_missed is numeric: {games_missed} (type: {type(games_missed).__name__})")
        
        print("✅ PASS: Injury created with uuid and numeric validation")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_2_verify_via_analysis():
    """Test 2: Verify via GET /api/analysis"""
    print("\n" + "="*80)
    print("TEST 2: Verify Created Injury via Analysis")
    print("="*80)
    try:
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        
        # Verify counts
        counts = data.get("counts", {})
        assert counts.get("injuries") == 1, f"Expected injuries=1, got {counts.get('injuries')}"
        print("✅ Injury count is 1")
        
        # Verify the injury appears with correct data
        injuries = data.get("injuries", [])
        assert len(injuries) == 1, f"Expected 1 injury, got {len(injuries)}"
        
        injury = injuries[0]
        assert injury.get("injury_type") == "UCL Sprain", f"Expected 'UCL Sprain', got {injury.get('injury_type')}"
        
        # Verify games_missed is numeric
        games_missed = injury.get("games_missed")
        assert isinstance(games_missed, (int, float)), f"Expected numeric games_missed, got {type(games_missed)}"
        assert games_missed == 40, f"Expected games_missed=40, got {games_missed}"
        print(f"✅ Injury data verified: injury_type='UCL Sprain', games_missed=40 (numeric)")
        
        print("✅ PASS: Injury verified via analysis endpoint")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_3_update_injury():
    """Test 3: UPDATE existing injury record"""
    print("\n" + "="*80)
    print("TEST 3: UPDATE Existing Injury Record")
    print("="*80)
    try:
        payload = {
            "type": "injuries",
            "id": injury_id,
            "record": {
                "pitcher_name": "Test Pitcher",
                "pitcher_id": "999",
                "injury_type": "UCL Tear",
                "injury_date": "2024-06-01",
                "severity": "Severe",
                "games_missed": "120",
                "age_at_injury": "27",
                "team": "BOS",
                "position": "P"
            }
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/update", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("updated") == True, f"Expected updated=true, got {data.get('updated')}"
        print("✅ Update returned {updated:true}")
        
        # Verify via analysis
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=TIMEOUT)
        data = response.json()
        
        # Verify count is still 1 (updated, not duplicated)
        counts = data.get("counts", {})
        assert counts.get("injuries") == 1, f"Expected injuries=1 (not duplicated), got {counts.get('injuries')}"
        print("✅ Injury count still 1 (not duplicated)")
        
        # Verify updated data
        injuries = data.get("injuries", [])
        injury = injuries[0]
        assert injury.get("injury_type") == "UCL Tear", f"Expected 'UCL Tear', got {injury.get('injury_type')}"
        
        games_missed = injury.get("games_missed")
        assert isinstance(games_missed, (int, float)), f"Expected numeric games_missed, got {type(games_missed)}"
        assert games_missed == 120, f"Expected games_missed=120, got {games_missed}"
        print(f"✅ Updated data verified: injury_type='UCL Tear', games_missed=120 (numeric)")
        
        print("✅ PASS: Injury updated successfully")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_4_update_nonexistent():
    """Test 4: UPDATE non-existent id -> 404"""
    print("\n" + "="*80)
    print("TEST 4: UPDATE Non-existent Record (404)")
    print("="*80)
    try:
        payload = {
            "type": "injuries",
            "id": "does-not-exist",
            "record": {
                "pitcher_name": "Test",
                "pitcher_id": "999",
                "injury_type": "Test",
                "injury_date": "2024-01-01",
                "severity": "Moderate",
                "games_missed": "10",
                "age_at_injury": "25",
                "team": "NYY",
                "position": "P"
            }
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/update", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 404, f"Expected 404, got {response.status_code}"
        data = response.json()
        assert "error" in data, "Expected 'error' field in response"
        print(f"✅ Returned 404 with error: {data.get('error')}")
        
        print("✅ PASS: Non-existent id correctly returns 404")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_5_create_stat():
    """Test 5: CREATE stat record"""
    print("\n" + "="*80)
    print("TEST 5: CREATE Stat Record")
    print("="*80)
    try:
        payload = {
            "type": "stats",
            "record": {
                "pitcher_name": "Test Pitcher",
                "pitcher_id": "999",
                "year": "2023",
                "age": "26",
                "games": "30",
                "innings_pitched": "180",
                "era": "3.5",
                "strikeouts": "200",
                "walks": "55",
                "velocity_avg": "95",
                "spin_rate_avg": "2300"
            }
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/create", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        
        record = data.get("record")
        assert record is not None, "Expected 'record' in response"
        assert "id" in record, "Expected 'id' field in record"
        
        global stat_id
        stat_id = record["id"]
        print(f"✅ Created stat with id: {stat_id}")
        
        # Verify via analysis
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=TIMEOUT)
        data = response.json()
        
        counts = data.get("counts", {})
        assert counts.get("stats") == 1, f"Expected stats=1, got {counts.get('stats')}"
        print("✅ Stats count is 1")
        
        # Verify numeric fields
        stats = data.get("stats", [])
        stat = stats[0]
        
        year = stat.get("year")
        assert isinstance(year, (int, float)), f"Expected numeric year, got {type(year)}"
        assert year == 2023, f"Expected year=2023, got {year}"
        
        era = stat.get("era")
        assert isinstance(era, (int, float)), f"Expected numeric era, got {type(era)}"
        assert era == 3.5, f"Expected era=3.5, got {era}"
        
        print(f"✅ Stat data verified: year=2023 (numeric), era=3.5 (numeric)")
        
        print("✅ PASS: Stat created successfully")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_6_create_pitch():
    """Test 6: CREATE pitch record"""
    print("\n" + "="*80)
    print("TEST 6: CREATE Pitch Record")
    print("="*80)
    try:
        payload = {
            "type": "pitches",
            "record": {
                "pitcher_name": "Test Pitcher",
                "pitcher_id": "999",
                "game_date": "2024-04-01",
                "pitch_no": "1",
                "pitch_type": "FF",
                "velocity": "95.2",
                "spin_rate": "2300",
                "release_pos_x": "1.5",
                "release_pos_z": "6.0",
                "extension": "6.5"
            }
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/create", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        
        record = data.get("record")
        assert record is not None, "Expected 'record' in response"
        assert "id" in record, "Expected 'id' field in record"
        
        global pitch_id
        pitch_id = record["id"]
        print(f"✅ Created pitch with id: {pitch_id}")
        
        # Verify via analysis
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=TIMEOUT)
        data = response.json()
        
        counts = data.get("counts", {})
        assert counts.get("pitches") == 1, f"Expected pitches=1, got {counts.get('pitches')}"
        print("✅ Pitches count is 1")
        
        # Verify numeric fields
        pitches = data.get("pitches", [])
        pitch = pitches[0]
        
        velocity = pitch.get("velocity")
        assert isinstance(velocity, (int, float)), f"Expected numeric velocity, got {type(velocity)}"
        assert velocity == 95.2, f"Expected velocity=95.2, got {velocity}"
        
        release_pos_x = pitch.get("release_pos_x")
        assert isinstance(release_pos_x, (int, float)), f"Expected numeric release_pos_x, got {type(release_pos_x)}"
        assert release_pos_x == 1.5, f"Expected release_pos_x=1.5, got {release_pos_x}"
        
        print(f"✅ Pitch data verified: velocity=95.2 (numeric), release_pos_x=1.5 (numeric)")
        
        print("✅ PASS: Pitch created successfully")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_7_delete_record():
    """Test 7: DELETE record and verify"""
    print("\n" + "="*80)
    print("TEST 7: DELETE Record")
    print("="*80)
    try:
        # Delete the injury
        payload = {
            "type": "injuries",
            "id": injury_id
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/delete", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("deleted") == True, f"Expected deleted=true, got {data.get('deleted')}"
        print("✅ Delete returned {deleted:true}")
        
        # Verify via analysis - injuries count should be 0
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=TIMEOUT)
        data = response.json()
        
        counts = data.get("counts", {})
        assert counts.get("injuries") == 0, f"Expected injuries=0, got {counts.get('injuries')}"
        print("✅ Injuries count back to 0")
        
        # Delete same id again - should return {deleted:false}
        response = retry_request(requests.post, f"{BASE_URL}/record/delete", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("deleted") == False, f"Expected deleted=false, got {data.get('deleted')}"
        print("✅ Delete same id again returned {deleted:false}")
        
        print("✅ PASS: Delete working correctly")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_8_validation():
    """Test 8: VALIDATION errors"""
    print("\n" + "="*80)
    print("TEST 8: Validation Errors")
    print("="*80)
    try:
        # Test invalid type on create
        payload = {
            "type": "bogus",
            "record": {}
        }
        response = retry_request(requests.post, f"{BASE_URL}/record/create", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        data = response.json()
        assert "error" in data, "Expected 'error' field"
        print(f"✅ Invalid type on create returned 400: {data.get('error')}")
        
        # Test missing id on update
        payload = {
            "type": "injuries",
            "record": {}
        }
        response = retry_request(requests.post, f"{BASE_URL}/record/update", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        data = response.json()
        assert "error" in data, "Expected 'error' field"
        print(f"✅ Missing id on update returned 400: {data.get('error')}")
        
        # Test missing id on delete
        payload = {
            "type": "stats"
        }
        response = retry_request(requests.post, f"{BASE_URL}/record/delete", 
                                headers=headers(), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        data = response.json()
        assert "error" in data, "Expected 'error' field"
        print(f"✅ Missing id on delete returned 400: {data.get('error')}")
        
        print("✅ PASS: All validation errors working correctly")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_9_workspace_isolation():
    """Test 9: WORKSPACE ISOLATION"""
    print("\n" + "="*80)
    print("TEST 9: Workspace Isolation")
    print("="*80)
    try:
        # Create a record in crud_ws
        payload = {
            "type": "injuries",
            "record": {
                "pitcher_name": "Workspace Test",
                "pitcher_id": "888",
                "injury_type": "Test Injury",
                "injury_date": "2024-07-01",
                "severity": "Moderate",
                "games_missed": "25",
                "age_at_injury": "28",
                "team": "LAD",
                "position": "P"
            }
        }
        
        response = retry_request(requests.post, f"{BASE_URL}/record/create", 
                                headers=headers(WORKSPACE_ID), 
                                json=payload,
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        print(f"✅ Created record in workspace '{WORKSPACE_ID}'")
        
        # Verify it appears in crud_ws
        response = retry_request(requests.get, f"{BASE_URL}/analysis", 
                                headers=headers(WORKSPACE_ID), 
                                timeout=TIMEOUT)
        data = response.json()
        injuries_ws1 = data.get("injuries", [])
        workspace_test = next((i for i in injuries_ws1 if i.get("pitcher_name") == "Workspace Test"), None)
        assert workspace_test is not None, "Record not found in workspace crud_ws"
        print(f"✅ Record appears in workspace '{WORKSPACE_ID}'")
        
        # Check it does NOT appear in crud_ws_other
        response = retry_request(requests.get, f"{BASE_URL}/analysis", 
                                headers=headers(WORKSPACE_ID_2), 
                                timeout=TIMEOUT)
        data = response.json()
        injuries_ws2 = data.get("injuries", [])
        workspace_test_ws2 = next((i for i in injuries_ws2 if i.get("pitcher_name") == "Workspace Test"), None)
        assert workspace_test_ws2 is None, f"Record leaked into workspace '{WORKSPACE_ID_2}'!"
        print(f"✅ Record does NOT appear in workspace '{WORKSPACE_ID_2}'")
        
        print("✅ PASS: Workspace isolation working correctly")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def main():
    """Run all CRUD tests"""
    print("\n" + "="*80)
    print("MLB PITCHER INJURY ANALYSIS - RECORD CRUD API TEST SUITE")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Workspace ID: {WORKSPACE_ID}")
    print("="*80)
    
    results = []
    
    # Run all tests in sequence
    results.append(("Setup: Clear Workspace", test_0_setup_clear()))
    results.append(("CREATE Injury", test_1_create_injury()))
    results.append(("Verify via Analysis", test_2_verify_via_analysis()))
    results.append(("UPDATE Injury", test_3_update_injury()))
    results.append(("UPDATE Non-existent (404)", test_4_update_nonexistent()))
    results.append(("CREATE Stat", test_5_create_stat()))
    results.append(("CREATE Pitch", test_6_create_pitch()))
    results.append(("DELETE Record", test_7_delete_record()))
    results.append(("Validation Errors", test_8_validation()))
    results.append(("Workspace Isolation", test_9_workspace_isolation()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print("="*80)
    print(f"TOTAL: {passed}/{total} tests passed")
    print("="*80)
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
