#!/usr/bin/env python3
"""
Backend test for NAME MATCHING feature in MLB Pitcher Injury Analysis Dashboard.
Tests that injury records with "Last, First" format correctly link to pitch data with "First Last" format.
"""

import requests
import json
import sys

BASE_URL = "https://mlb-pitcher-intel.preview.emergentagent.com/api"
WORKSPACE_ID = "namematch_qa"
HEADERS = {"Content-Type": "application/json", "x-workspace-id": WORKSPACE_ID}

def test_clear_workspace():
    """Test Case 1: Clear workspace"""
    print("\n" + "="*80)
    print("TEST 1: Clear workspace")
    print("="*80)
    try:
        response = requests.delete(f"{BASE_URL}/clear", headers=HEADERS, timeout=30)
        print(f"DELETE /api/clear: {response.status_code}")
        data = response.json()
        print(f"Response: {json.dumps(data, indent=2)}")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert data.get("cleared") == True, "Expected cleared=true"
        print("✅ TEST 1 PASSED: Workspace cleared successfully")
        return True
    except Exception as e:
        print(f"❌ TEST 1 FAILED: {str(e)}")
        return False

def test_upload_pitch_history():
    """Test Case 2: Upload pitch history with 'First Last' format"""
    print("\n" + "="*80)
    print("TEST 2: Upload pitch history with 'First Last' format (Angel Zerpa)")
    print("="*80)
    
    # Create CSV with Angel Zerpa pitch data (First Last format)
    # Using pitcher_id 656222 (real Angel Zerpa ID)
    pitch_csv = """pitcher,player_name,pitch_type,game_date,release_speed,release_spin_rate,release_extension,release_pos_x,release_pos_z
656222,Angel Zerpa,FF,2025-04-01,94.5,2300,6.5,1.5,6.0
656222,Angel Zerpa,SL,2025-04-01,86.2,2500,6.3,1.6,6.1
656222,Angel Zerpa,FF,2025-04-01,95.0,2280,6.4,1.5,6.0
656222,Angel Zerpa,CH,2025-04-01,88.1,1700,6.6,1.4,5.9
656222,Angel Zerpa,FF,2025-04-05,94.8,2310,6.5,1.5,6.0
656222,Angel Zerpa,SL,2025-04-05,85.9,2490,6.3,1.6,6.1
656222,Angel Zerpa,FF,2025-04-05,94.2,2270,6.4,1.5,6.0
656222,Angel Zerpa,CH,2025-04-05,87.8,1680,6.6,1.4,5.9"""
    
    try:
        payload = {
            "files": [
                {"name": "pit.csv", "csv": pitch_csv}
            ]
        }
        response = requests.post(f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
        print(f"POST /api/upload/batch: {response.status_code}")
        data = response.json()
        print(f"Response: {json.dumps(data, indent=2)}")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert len(data.get("results", [])) == 1, "Expected 1 file result"
        result = data["results"][0]
        assert result.get("type") == "pitches", f"Expected type=pitches, got {result.get('type')}"
        assert result.get("count") == 8, f"Expected count=8, got {result.get('count')}"
        print("✅ TEST 2 PASSED: Pitch history uploaded successfully (type=pitches, count=8)")
        return True
    except Exception as e:
        print(f"❌ TEST 2 FAILED: {str(e)}")
        return False

def test_upload_injury_last_first():
    """Test Case 3: Upload injury with 'Last, First' format WITHOUT pitcher_id"""
    print("\n" + "="*80)
    print("TEST 3: Upload injury with 'Last, First' format (Zerpa, Angel) - NO pitcher_id")
    print("="*80)
    
    # Create CSV with "Zerpa, Angel" (Last, First format) WITHOUT pitcher_id
    injury_csv = """Name,Injury Type,Injury Date,Team,Position
"Zerpa, Angel",Tommy John Surgery,2025-05-01,KCR,SP"""
    
    try:
        payload = {
            "files": [
                {"name": "inj.csv", "csv": injury_csv}
            ]
        }
        response = requests.post(f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
        print(f"POST /api/upload/batch: {response.status_code}")
        data = response.json()
        print(f"Response: {json.dumps(data, indent=2)}")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        assert len(data.get("results", [])) == 1, "Expected 1 file result"
        result = data["results"][0]
        assert result.get("type") == "injuries", f"Expected type=injuries, got {result.get('type')}"
        assert result.get("count") == 1, f"Expected count=1, got {result.get('count')}"
        print("✅ TEST 3 PASSED: Injury uploaded successfully (type=injuries, count=1)")
        return True
    except Exception as e:
        print(f"❌ TEST 3 FAILED: {str(e)}")
        return False

def test_name_matching_lead_up():
    """Test Case 4: Verify name matching creates lead_up object"""
    print("\n" + "="*80)
    print("TEST 4: Verify name matching - Angel Zerpa pitch data matches 'Zerpa, Angel' injury")
    print("="*80)
    
    try:
        response = requests.get(f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
        print(f"GET /api/analysis: {response.status_code}")
        data = response.json()
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Find Angel Zerpa in fatigue array
        fatigue = data.get("fatigue", [])
        print(f"\nFound {len(fatigue)} pitcher(s) in fatigue array")
        
        zerpa = None
        for pitcher in fatigue:
            print(f"  - {pitcher.get('pitcher')} (ID: {pitcher.get('pitcher_id')})")
            if "zerpa" in pitcher.get("pitcher", "").lower():
                zerpa = pitcher
                break
        
        assert zerpa is not None, "Angel Zerpa not found in fatigue array"
        print(f"\n✓ Found Angel Zerpa: {zerpa.get('pitcher')}")
        print(f"  Games: {zerpa.get('games')}, Pitches: {zerpa.get('pitches')}")
        
        # Check lead_up object
        lead_up = zerpa.get("lead_up")
        print(f"\n  lead_up object: {json.dumps(lead_up, indent=4)}")
        
        assert lead_up is not None, "lead_up is NULL - name matching FAILED"
        assert lead_up.get("injury_type") == "Tommy John Surgery", f"Expected injury_type='Tommy John Surgery', got {lead_up.get('injury_type')}"
        assert lead_up.get("injury_date") == "2025-05-01", f"Expected injury_date='2025-05-01', got {lead_up.get('injury_date')}"
        
        print(f"\n✅ TEST 4 PASSED: Name matching SUCCESS!")
        print(f"   'Angel Zerpa' pitch data correctly matched to 'Zerpa, Angel' injury record")
        print(f"   lead_up.injury_type = {lead_up.get('injury_type')}")
        print(f"   lead_up.injury_date = {lead_up.get('injury_date')}")
        return True
    except Exception as e:
        print(f"❌ TEST 4 FAILED: {str(e)}")
        return False

def test_negative_case_no_injury():
    """Test Case 5: Pitcher with NO injury should have lead_up = null"""
    print("\n" + "="*80)
    print("TEST 5: Negative case - Pitcher with NO injury should have lead_up = null")
    print("="*80)
    
    # Upload pitch data for a pitcher with no injury
    pitch_csv = """pitcher,player_name,pitch_type,game_date,release_speed,release_spin_rate,release_extension,release_pos_x,release_pos_z
999999,John Smith,FF,2025-04-01,95.0,2300,6.5,1.5,6.0
999999,John Smith,SL,2025-04-01,86.0,2500,6.3,1.6,6.1
999999,John Smith,FF,2025-04-05,94.5,2280,6.4,1.5,6.0
999999,John Smith,CH,2025-04-05,88.0,1700,6.6,1.4,5.9"""
    
    try:
        payload = {
            "files": [
                {"name": "pit_smith.csv", "csv": pitch_csv}
            ]
        }
        response = requests.post(f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
        print(f"POST /api/upload/batch: {response.status_code}")
        data = response.json()
        print(f"Response: {json.dumps(data, indent=2)}")
        
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Get analysis
        response = requests.get(f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
        data = response.json()
        
        # Find John Smith
        fatigue = data.get("fatigue", [])
        smith = None
        for pitcher in fatigue:
            if "smith" in pitcher.get("pitcher", "").lower():
                smith = pitcher
                break
        
        assert smith is not None, "John Smith not found in fatigue array"
        print(f"\n✓ Found John Smith: {smith.get('pitcher')}")
        
        # Check lead_up is null
        lead_up = smith.get("lead_up")
        print(f"  lead_up: {lead_up}")
        
        assert lead_up is None, f"Expected lead_up=null for pitcher with no injury, got {lead_up}"
        
        print(f"\n✅ TEST 5 PASSED: Pitcher with no injury correctly has lead_up = null")
        return True
    except Exception as e:
        print(f"❌ TEST 5 FAILED: {str(e)}")
        return False

def test_punctuation_variant():
    """Test Case 6: Accent/punctuation variants (O'Brien, Sean matches Sean O'Brien)"""
    print("\n" + "="*80)
    print("TEST 6: Punctuation variant - 'O'Brien, Sean' should match 'Sean O'Brien'")
    print("="*80)
    
    # Upload pitch data for Sean O'Brien (with apostrophe)
    pitch_csv = """pitcher,player_name,pitch_type,game_date,release_speed,release_spin_rate,release_extension,release_pos_x,release_pos_z
888888,Sean O'Brien,FF,2025-04-01,93.0,2200,6.4,1.5,6.0
888888,Sean O'Brien,SL,2025-04-01,84.0,2400,6.2,1.6,6.1
888888,Sean O'Brien,FF,2025-04-05,92.5,2180,6.3,1.5,6.0
888888,Sean O'Brien,CH,2025-04-05,86.0,1650,6.5,1.4,5.9"""
    
    # Upload injury for O'Brien, Sean (Last, First with apostrophe)
    injury_csv = """Name,Injury Type,Injury Date,Team,Position
"O'Brien, Sean",Shoulder Strain,2025-05-10,BOS,SP"""
    
    try:
        # Upload pitch data
        payload = {
            "files": [
                {"name": "pit_obrien.csv", "csv": pitch_csv}
            ]
        }
        response = requests.post(f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
        print(f"POST /api/upload/batch (pitches): {response.status_code}")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Upload injury data
        payload = {
            "files": [
                {"name": "inj_obrien.csv", "csv": injury_csv}
            ]
        }
        response = requests.post(f"{BASE_URL}/upload/batch", headers=HEADERS, json=payload, timeout=30)
        print(f"POST /api/upload/batch (injuries): {response.status_code}")
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Get analysis
        response = requests.get(f"{BASE_URL}/analysis", headers=HEADERS, timeout=30)
        data = response.json()
        
        # Find Sean O'Brien
        fatigue = data.get("fatigue", [])
        obrien = None
        for pitcher in fatigue:
            pitcher_name = pitcher.get("pitcher", "").lower().replace("'", "")
            if "obrien" in pitcher_name:
                obrien = pitcher
                break
        
        assert obrien is not None, "Sean O'Brien not found in fatigue array"
        print(f"\n✓ Found Sean O'Brien: {obrien.get('pitcher')}")
        
        # Check lead_up object
        lead_up = obrien.get("lead_up")
        print(f"  lead_up: {json.dumps(lead_up, indent=4)}")
        
        assert lead_up is not None, "lead_up is NULL - punctuation variant matching FAILED"
        assert lead_up.get("injury_type") == "Shoulder Strain", f"Expected injury_type='Shoulder Strain', got {lead_up.get('injury_type')}"
        assert lead_up.get("injury_date") == "2025-05-10", f"Expected injury_date='2025-05-10', got {lead_up.get('injury_date')}"
        
        print(f"\n✅ TEST 6 PASSED: Punctuation variant matching SUCCESS!")
        print(f"   'Sean O'Brien' pitch data correctly matched to 'O'Brien, Sean' injury record")
        print(f"   Apostrophe correctly normalized in name matching")
        return True
    except Exception as e:
        print(f"❌ TEST 6 FAILED: {str(e)}")
        return False

def main():
    print("\n" + "="*80)
    print("NAME MATCHING FEATURE VERIFICATION")
    print("MLB Pitcher Injury Analysis Dashboard Backend")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Workspace: {WORKSPACE_ID}")
    
    results = []
    
    # Run all tests
    results.append(("Clear workspace", test_clear_workspace()))
    results.append(("Upload pitch history (First Last)", test_upload_pitch_history()))
    results.append(("Upload injury (Last, First)", test_upload_injury_last_first()))
    results.append(("Verify name matching lead_up", test_name_matching_lead_up()))
    results.append(("Negative case (no injury)", test_negative_case_no_injury()))
    results.append(("Punctuation variant (O'Brien)", test_punctuation_variant()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {test_name}")
    
    print(f"\nTotal: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL TESTS PASSED - Name matching feature working correctly!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())
