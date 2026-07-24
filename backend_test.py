#!/usr/bin/env python3
"""
Backend API Test Suite for MLB Pitcher Injury Analysis Dashboard
Tests all API endpoints with flexible column mapping, dedupe, validation, AI, and workspace isolation
"""

import requests
import time
import sys
import json

# Configuration
BASE_URL = "http://localhost:3000/api"
WORKSPACE_ID = "qa_ws_1"
WORKSPACE_ID_2 = "qa_ws_2"
TIMEOUT = 45  # seconds for AI endpoints

def headers(workspace_id=WORKSPACE_ID):
    """Return headers with workspace ID"""
    return {"x-workspace-id": workspace_id, "Content-Type": "application/json"}

def retry_request(method, url, max_retries=1, **kwargs):
    """Retry request once on connection reset"""
    for attempt in range(max_retries + 1):
        try:
            response = method(url, **kwargs)
            return response
        except (requests.exceptions.ConnectionError, requests.exceptions.ChunkedEncodingError) as e:
            if attempt < max_retries:
                print(f"  ⚠️  Connection reset, waiting 3s and retrying...")
                time.sleep(3)
            else:
                raise e

def test_1_health():
    """Test 1: GET /api/health -> 200, JSON {ok:true, model:'claude-opus-4-8'}"""
    print("\n" + "="*80)
    print("TEST 1: Health Check")
    print("="*80)
    try:
        response = retry_request(requests.get, f"{BASE_URL}/health", timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("ok") == True, f"Expected ok=true, got {data.get('ok')}"
        assert data.get("model") == "claude-opus-4-8", f"Expected model='claude-opus-4-8', got {data.get('model')}"
        print("✅ PASS: Health check returned correct response")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_2_clear_and_empty():
    """Test 2: DELETE /api/clear -> {cleared:true}, then GET /api/analysis -> counts all 0"""
    print("\n" + "="*80)
    print("TEST 2: Clear Workspace and Verify Empty")
    print("="*80)
    try:
        # Clear workspace
        response = retry_request(requests.delete, f"{BASE_URL}/clear", headers=headers(), timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("cleared") == True, f"Expected cleared=true, got {data.get('cleared')}"
        print("✅ Clear successful")
        
        # Verify empty
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        counts = data.get("counts", {})
        assert counts.get("injuries") == 0, f"Expected injuries=0, got {counts.get('injuries')}"
        assert counts.get("stats") == 0, f"Expected stats=0, got {counts.get('stats')}"
        assert counts.get("pitches") == 0, f"Expected pitches=0, got {counts.get('pitches')}"
        assert counts.get("pitchers") == 0, f"Expected pitchers=0, got {counts.get('pitchers')}"
        print("✅ PASS: Workspace cleared and verified empty")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_3_preset_load():
    """Test 3: POST /api/preset/load -> {loaded:{injuries:1,stats:1,pitches:216}}"""
    print("\n" + "="*80)
    print("TEST 3: Preset Load")
    print("="*80)
    try:
        response = retry_request(requests.post, f"{BASE_URL}/preset/load", 
                                headers=headers(), json={}, timeout=15)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        loaded = data.get("loaded", {})
        assert loaded.get("injuries") == 1, f"Expected injuries=1, got {loaded.get('injuries')}"
        assert loaded.get("stats") == 1, f"Expected stats=1, got {loaded.get('stats')}"
        assert loaded.get("pitches") == 216, f"Expected pitches=216, got {loaded.get('pitches')}"
        print("✅ PASS: Preset loaded correctly (1 injury, 1 stat, 216 pitches)")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_4_analysis_after_preset():
    """Test 4: GET /api/analysis after preset -> verify detailed data"""
    print("\n" + "="*80)
    print("TEST 4: Analysis After Preset Load")
    print("="*80)
    try:
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=15)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        
        # Verify counts
        counts = data.get("counts", {})
        assert counts.get("injuries") == 1, f"Expected injuries=1, got {counts.get('injuries')}"
        assert counts.get("stats") == 1, f"Expected stats=1, got {counts.get('stats')}"
        assert counts.get("pitches") == 216, f"Expected pitches=216, got {counts.get('pitches')}"
        assert counts.get("pitchers") == 1, f"Expected pitchers=1, got {counts.get('pitchers')}"
        print("✅ Counts verified")
        
        # Verify fatigue data
        fatigue = data.get("fatigue", [])
        assert len(fatigue) > 0, "Expected at least one fatigue entry"
        f = fatigue[0]
        assert f.get("pitcher") == "Zerpa, Angel", f"Expected 'Zerpa, Angel', got {f.get('pitcher')}"
        assert f.get("games") == 12, f"Expected games=12, got {f.get('games')}"
        assert f.get("pitches") == 216, f"Expected pitches=216, got {f.get('pitches')}"
        assert f.get("latest_score") == 87, f"Expected latest_score=87, got {f.get('latest_score')}"
        assert f.get("latest_category") == "EXTREME", f"Expected EXTREME, got {f.get('latest_category')}"
        assert f.get("season_peak") == 100, f"Expected season_peak=100, got {f.get('season_peak')}"
        print("✅ Fatigue data verified (Zerpa, Angel: 12 games, 216 pitches, score 87 EXTREME, peak 100)")
        
        # Verify drivers
        drivers = f.get("drivers", [])
        release_driver = next((d for d in drivers if d.get("label") == "Release point drift"), None)
        assert release_driver is not None, "Expected 'Release point drift' driver"
        assert release_driver.get("flags") == 108, f"Expected 108 flags, got {release_driver.get('flags')}"
        print(f"✅ Drivers verified (Release point drift: {release_driver.get('flags')} flags)")
        
        # Verify overview
        overview = data.get("overview", {})
        most_common = overview.get("mostCommon", {})
        assert most_common.get("type") == "Tommy John Surgery", f"Expected 'Tommy John Surgery', got {most_common.get('type')}"
        print("✅ Overview verified (most common: Tommy John Surgery)")
        
        # Verify topInjuries
        top_injuries = data.get("topInjuries", {})
        top = top_injuries.get("top", [])
        assert len(top) >= 1, "Expected at least 1 top injury"
        print("✅ Top injuries present")
        
        # Verify riskFlags
        risk_flags = data.get("riskFlags", {})
        flags = risk_flags.get("flags", [])
        assert len(flags) > 0, "Expected risk flags"
        # Check that each flag has 'available' boolean
        for flag in flags:
            assert "available" in flag, f"Flag missing 'available' field: {flag}"
        print("✅ Risk flags present with 'available' field")
        
        print("✅ PASS: Analysis data fully verified")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_5_flexible_mapping_dedupe_injuries():
    """Test 5: Flexible column mapping + dedupe for injuries"""
    print("\n" + "="*80)
    print("TEST 5: Flexible Column Mapping + Dedupe (Injuries)")
    print("="*80)
    try:
        # Get initial count
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        initial_count = response.json().get("counts", {}).get("injuries", 0)
        print(f"  Initial injury count: {initial_count}")
        
        # Upload with ALTERNATE header names
        csv_data = """MLBID,Player Name,injury,Date,age,missed,severity,team,pos
111,John Doe,Elbow Strain,2024-05-01,28,20,Moderate,NYY,P"""
        
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "injuries", "csv": csv_data},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        assert data.get("count") == 1, f"Expected count=1, got {data.get('count')}"
        print("✅ Upload with alternate headers successful")
        
        # Verify count increased
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        new_count = response.json().get("counts", {}).get("injuries", 0)
        assert new_count == initial_count + 1, f"Expected {initial_count + 1}, got {new_count}"
        
        # Verify the injury data
        injuries = response.json().get("injuries", [])
        john_doe = next((i for i in injuries if i.get("pitcher_name") == "John Doe"), None)
        assert john_doe is not None, "John Doe injury not found"
        assert john_doe.get("injury_type") == "Elbow Strain", f"Expected 'Elbow Strain', got {john_doe.get('injury_type')}"
        print("✅ Injury data verified (John Doe, Elbow Strain)")
        
        # Re-upload same data (should dedupe)
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "injuries", "csv": csv_data},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Verify count did NOT increase (dedupe worked)
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        final_count = response.json().get("counts", {}).get("injuries", 0)
        assert final_count == new_count, f"Expected {new_count} (no increase), got {final_count}"
        print("✅ PASS: Dedupe working (pitcher_id + injury_date + injury_type)")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_6_dedupe_stats_pitcher_year():
    """Test 6: Dedupe stats by pitcher+year"""
    print("\n" + "="*80)
    print("TEST 6: Dedupe Stats (pitcher + year)")
    print("="*80)
    try:
        # Get initial count
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        initial_count = response.json().get("counts", {}).get("stats", 0)
        print(f"  Initial stats count: {initial_count}")
        
        # Upload stats
        csv_data = """player_id,first_name,last_name,year,player_age,p_game,p_formatted_ip,p_era,strikeout,walk,fastball_avg_speed,fastball_avg_spin
222,Jane,Roe,2023,29,30,180,3.2,200,50,94,2200"""
        
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "stats", "csv": csv_data},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        print("✅ First upload successful")
        
        # Verify count increased
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        new_count = response.json().get("counts", {}).get("stats", 0)
        assert new_count == initial_count + 1, f"Expected {initial_count + 1}, got {new_count}"
        print(f"✅ Stats count increased to {new_count}")
        
        # Re-upload same data (should dedupe)
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "stats", "csv": csv_data},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Verify count did NOT increase
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        after_dedupe = response.json().get("counts", {}).get("stats", 0)
        assert after_dedupe == new_count, f"Expected {new_count} (no increase), got {after_dedupe}"
        print("✅ Dedupe working for same pitcher+year")
        
        # Upload same pitcher, different year (should increase)
        csv_data_2024 = """player_id,first_name,last_name,year,player_age,p_game,p_formatted_ip,p_era,strikeout,walk,fastball_avg_speed,fastball_avg_spin
222,Jane,Roe,2024,30,32,190,3.0,210,45,95,2250"""
        
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "stats", "csv": csv_data_2024},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        
        # Verify count increased
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        final_count = response.json().get("counts", {}).get("stats", 0)
        assert final_count == after_dedupe + 1, f"Expected {after_dedupe + 1}, got {final_count}"
        print("✅ PASS: Different year for same pitcher correctly added")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_7_replace_pitches_per_pitcher():
    """Test 7: Replace pitches per pitcher"""
    print("\n" + "="*80)
    print("TEST 7: Replace Pitches Per Pitcher")
    print("="*80)
    try:
        # Upload 3 pitches for pitcher 333
        csv_data_3 = """pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension
333,Test Pitcher,2024-04-01,FF,95,2300,-1.5,5.8,6.2
333,Test Pitcher,2024-04-01,SL,88,2500,-1.4,5.7,6.1
333,Test Pitcher,2024-04-01,CH,85,1800,-1.6,5.9,6.3"""
        
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "pitches", "csv": csv_data_3},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        print("✅ Uploaded 3 pitches for pitcher 333")
        
        # Get total pitch count
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        data = response.json()
        pitches_after_3 = data.get("counts", {}).get("pitches", 0)
        print(f"  Total pitches after upload: {pitches_after_3}")
        
        # Re-upload with only 2 pitches for same pitcher (should replace)
        csv_data_2 = """pitcher,player_name,game_date,pitch_type,release_speed,release_spin_rate,release_pos_x,release_pos_z,release_extension
333,Test Pitcher,2024-04-01,FF,94,2280,-1.5,5.8,6.2
333,Test Pitcher,2024-04-01,SL,87,2480,-1.4,5.7,6.1"""
        
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "pitches", "csv": csv_data_2},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        print("✅ Re-uploaded 2 pitches for pitcher 333 (should replace)")
        
        # Verify replacement (total should decrease by 1)
        response = retry_request(requests.get, f"{BASE_URL}/analysis", headers=headers(), timeout=10)
        data = response.json()
        pitches_after_2 = data.get("counts", {}).get("pitches", 0)
        expected = pitches_after_3 - 1  # 3 removed, 2 added = net -1
        assert pitches_after_2 == expected, f"Expected {expected}, got {pitches_after_2}"
        print(f"✅ PASS: Pitches replaced correctly (was {pitches_after_3}, now {pitches_after_2})")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_8_validation():
    """Test 8: Validation errors"""
    print("\n" + "="*80)
    print("TEST 8: Validation Errors")
    print("="*80)
    try:
        # Test invalid CSV headers
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "injuries", "csv": "garbage,no,valid,columns\n1,2,3,4"},
                                timeout=10)
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        error_msg = response.json().get("error", "")
        assert "Headers:" in error_msg or "No valid rows" in error_msg, f"Expected error about headers, got: {error_msg}"
        print("✅ Invalid CSV headers rejected with 400")
        
        # Test invalid type
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(), 
                                json={"type": "bogus"},
                                timeout=10)
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        error_msg = response.json().get("error", "")
        assert "Invalid type" in error_msg, f"Expected 'Invalid type' error, got: {error_msg}"
        print("✅ Invalid type rejected with 400")
        
        # Test invalid sheet URL
        response = retry_request(requests.post, f"{BASE_URL}/sheet/sync", 
                                headers=headers(), 
                                json={"url": "not-a-sheet"},
                                timeout=10)
        assert response.status_code == 400, f"Expected 400, got {response.status_code}"
        error_msg = response.json().get("error", "")
        assert "Invalid" in error_msg or "Google Sheet" in error_msg, f"Expected helpful error, got: {error_msg}"
        print("✅ Invalid sheet URL rejected with helpful error")
        
        print("✅ PASS: All validation errors working correctly")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_9_ai_endpoints():
    """Test 9: AI endpoints (live LLM with retries)"""
    print("\n" + "="*80)
    print("TEST 9: AI Endpoints (Live LLM)")
    print("="*80)
    try:
        # Test AI report
        print("  Testing AI report (may take up to 40s)...")
        response = retry_request(requests.post, f"{BASE_URL}/ai/report", 
                                headers=headers(), 
                                json={"pitcher_id": "672582"},
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        report = data.get("report", "")
        assert len(report) > 0, "Expected non-empty report"
        assert isinstance(report, str), f"Expected string report, got {type(report)}"
        print(f"✅ AI report generated ({len(report)} chars)")
        
        # Test AI chat
        print("  Testing AI chat (may take up to 40s)...")
        response = retry_request(requests.post, f"{BASE_URL}/ai/chat", 
                                headers=headers(), 
                                json={
                                    "sessionId": "qa1",
                                    "message": "What is the biggest fatigue driver and its flag share?"
                                },
                                timeout=TIMEOUT)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        data = response.json()
        reply = data.get("reply", "")
        assert len(reply) > 0, "Expected non-empty reply"
        assert isinstance(reply, str), f"Expected string reply, got {type(reply)}"
        # Check if reply references release/drift or percentage
        reply_lower = reply.lower()
        has_reference = any(keyword in reply_lower for keyword in ["release", "drift", "%", "percent"])
        if has_reference:
            print(f"✅ AI chat reply references fatigue data ({len(reply)} chars)")
        else:
            print(f"⚠️  AI chat reply may not reference specific data, but is non-empty ({len(reply)} chars)")
        
        print("✅ PASS: AI endpoints working (live LLM)")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def test_10_workspace_isolation():
    """Test 10: Workspace isolation"""
    print("\n" + "="*80)
    print("TEST 10: Workspace Isolation")
    print("="*80)
    try:
        # Clear workspace 1
        retry_request(requests.delete, f"{BASE_URL}/clear", headers=headers(WORKSPACE_ID), timeout=10)
        
        # Upload data to workspace 1
        csv_data = """MLBID,Player Name,injury,Date,age,missed,severity,team,pos
999,Workspace One,Test Injury,2024-06-01,30,15,Moderate,BOS,P"""
        
        response = retry_request(requests.post, f"{BASE_URL}/upload", 
                                headers=headers(WORKSPACE_ID), 
                                json={"type": "injuries", "csv": csv_data},
                                timeout=10)
        assert response.status_code == 200, f"Expected 200, got {response.status_code}"
        print("✅ Data uploaded to workspace 1")
        
        # Verify data in workspace 1
        response = retry_request(requests.get, f"{BASE_URL}/analysis", 
                                headers=headers(WORKSPACE_ID), timeout=10)
        ws1_count = response.json().get("counts", {}).get("injuries", 0)
        assert ws1_count > 0, f"Expected injuries in workspace 1, got {ws1_count}"
        print(f"✅ Workspace 1 has {ws1_count} injuries")
        
        # Check workspace 2 (should be empty or not have workspace 1 data)
        response = retry_request(requests.get, f"{BASE_URL}/analysis", 
                                headers=headers(WORKSPACE_ID_2), timeout=10)
        data = response.json()
        injuries = data.get("injuries", [])
        
        # Check that workspace 1 data is NOT in workspace 2
        workspace_one_injury = next((i for i in injuries if i.get("pitcher_name") == "Workspace One"), None)
        assert workspace_one_injury is None, "Workspace 1 data leaked into workspace 2!"
        print("✅ PASS: Workspace isolation working (data not leaked)")
        return True
    except Exception as e:
        print(f"❌ FAIL: {str(e)}")
        return False

def main():
    """Run all tests"""
    print("\n" + "="*80)
    print("MLB PITCHER INJURY ANALYSIS DASHBOARD - BACKEND API TEST SUITE")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Workspace ID: {WORKSPACE_ID}")
    print("="*80)
    
    results = []
    
    # Run all tests
    results.append(("Health Check", test_1_health()))
    results.append(("Clear & Empty", test_2_clear_and_empty()))
    results.append(("Preset Load", test_3_preset_load()))
    results.append(("Analysis After Preset", test_4_analysis_after_preset()))
    results.append(("Flexible Mapping + Dedupe (Injuries)", test_5_flexible_mapping_dedupe_injuries()))
    results.append(("Dedupe Stats (pitcher+year)", test_6_dedupe_stats_pitcher_year()))
    results.append(("Replace Pitches Per Pitcher", test_7_replace_pitches_per_pitcher()))
    results.append(("Validation Errors", test_8_validation()))
    results.append(("AI Endpoints (Live LLM)", test_9_ai_endpoints()))
    results.append(("Workspace Isolation", test_10_workspace_isolation()))
    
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
