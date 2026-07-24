#!/usr/bin/env python3
"""
Backend test for MLB Dashboard - Settings & Sheet Persistence Endpoints
Tests the new GET /api/settings and POST /api/sheet/sync endpoints
"""

import requests
import json
import time
import sys

BASE_URL = "http://localhost:3000/api"
TIMEOUT = 30

def make_request(method, endpoint, headers=None, json_data=None, retry=True):
    """Make HTTP request with retry logic for connection errors"""
    url = f"{BASE_URL}{endpoint}"
    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=TIMEOUT)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=json_data, timeout=TIMEOUT)
        elif method == "DELETE":
            response = requests.delete(url, headers=headers, timeout=TIMEOUT)
        return response
    except requests.exceptions.ConnectionError as e:
        if retry:
            print(f"  ⚠️  Connection error, waiting 3s and retrying...")
            time.sleep(3)
            return make_request(method, endpoint, headers, json_data, retry=False)
        else:
            raise e

def test_case_1():
    """Test Case 1: GET /api/settings with fresh workspace returns defaults"""
    print("\n" + "="*80)
    print("TEST CASE 1: GET /api/settings with fresh workspace")
    print("="*80)
    
    try:
        headers = {"x-workspace-id": "set_ws_new"}
        response = make_request("GET", "/settings", headers=headers)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("sheetUrl") == "" and data.get("lastSynced") is None:
                print("✅ PASS: Returns default empty settings {sheetUrl:'', lastSynced:null}")
                return True
            else:
                print(f"❌ FAIL: Expected {{sheetUrl:'', lastSynced:null}}, got {data}")
                return False
        else:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ FAIL: Exception - {e}")
        return False

def test_case_2():
    """Test Case 2: POST /api/sheet/sync with invalid URL, verify settings NOT saved"""
    print("\n" + "="*80)
    print("TEST CASE 2: POST /api/sheet/sync with invalid URL + verify settings NOT saved")
    print("="*80)
    
    try:
        headers = {"x-workspace-id": "set_ws_new"}
        
        # Try to sync with invalid URL
        print("\nStep 1: POST /api/sheet/sync with invalid URL 'not-a-valid-sheet'")
        response = make_request("POST", "/sheet/sync", headers=headers, json_data={"url": "not-a-valid-sheet"})
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code != 400:
            print(f"❌ FAIL: Expected 400, got {response.status_code}")
            return False
        
        data = response.json()
        if "error" not in data:
            print(f"❌ FAIL: Expected error message in response")
            return False
        
        print(f"✅ Correctly returned 400 with error: {data['error']}")
        
        # Verify settings were NOT saved
        print("\nStep 2: GET /api/settings to verify settings NOT saved after failed sync")
        response = make_request("GET", "/settings", headers=headers)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("sheetUrl") == "" and data.get("lastSynced") is None:
                print("✅ PASS: Settings remain empty after failed sync")
                return True
            else:
                print(f"❌ FAIL: Settings were modified after failed sync: {data}")
                return False
        else:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ FAIL: Exception - {e}")
        return False

def test_case_3():
    """Test Case 3: POST /api/sheet/sync with non-spreadsheet URL"""
    print("\n" + "="*80)
    print("TEST CASE 3: POST /api/sheet/sync with non-spreadsheet URL")
    print("="*80)
    
    try:
        headers = {"x-workspace-id": "set_ws_new"}
        response = make_request("POST", "/sheet/sync", headers=headers, json_data={"url": "https://example.com/foo"})
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 400:
            data = response.json()
            if "error" in data:
                print(f"✅ PASS: Returns 400 with error: {data['error']}")
                return True
            else:
                print(f"❌ FAIL: Expected error message in response")
                return False
        else:
            print(f"❌ FAIL: Expected 400, got {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ FAIL: Exception - {e}")
        return False

def test_case_4():
    """Test Case 4: POST /api/sheet/sync with valid URL shape but fake sheet ID"""
    print("\n" + "="*80)
    print("TEST CASE 4: POST /api/sheet/sync with valid URL shape but fake sheet")
    print("="*80)
    
    try:
        headers = {"x-workspace-id": "set_ws_new"}
        
        # Try to sync with valid URL shape but fake sheet
        print("\nStep 1: POST /api/sheet/sync with fake sheet ID")
        response = make_request("POST", "/sheet/sync", headers=headers, 
                              json_data={"url": "https://docs.google.com/spreadsheets/d/FAKEID12345/edit"})
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code != 400:
            print(f"❌ FAIL: Expected 400, got {response.status_code}")
            return False
        
        data = response.json()
        if "error" not in data:
            print(f"❌ FAIL: Expected error message in response")
            return False
        
        if "Could not read any tabs" not in data["error"]:
            print(f"❌ FAIL: Expected 'Could not read any tabs...' message, got: {data['error']}")
            return False
        
        print(f"✅ Correctly returned 400 with expected error message")
        
        # Verify settings were NOT saved
        print("\nStep 2: GET /api/settings to verify settings NOT saved after failed sync")
        response = make_request("GET", "/settings", headers=headers)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("sheetUrl") == "" and data.get("lastSynced") is None:
                print("✅ PASS: Settings remain empty after failed sync with fake sheet")
                return True
            else:
                print(f"❌ FAIL: Settings were modified after failed sync: {data}")
                return False
        else:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
            
    except Exception as e:
        print(f"❌ FAIL: Exception - {e}")
        return False

def test_case_5():
    """Test Case 5: Regression - GET /api/health"""
    print("\n" + "="*80)
    print("TEST CASE 5: Regression - GET /api/health")
    print("="*80)
    
    try:
        response = make_request("GET", "/health", headers={})
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("ok") is True and data.get("model") == "claude-opus-4-8":
                print("✅ PASS: Health check returns {ok:true, model:'claude-opus-4-8'}")
                return True
            else:
                print(f"❌ FAIL: Expected {{ok:true, model:'claude-opus-4-8'}}, got {data}")
                return False
        else:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ FAIL: Exception - {e}")
        return False

def test_case_6():
    """Test Case 6: Workspace isolation for settings"""
    print("\n" + "="*80)
    print("TEST CASE 6: Workspace isolation - different workspace also has empty defaults")
    print("="*80)
    
    try:
        headers = {"x-workspace-id": "set_ws_other"}
        response = make_request("GET", "/settings", headers=headers)
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            data = response.json()
            if data.get("sheetUrl") == "" and data.get("lastSynced") is None:
                print("✅ PASS: Different workspace also has empty defaults (workspace isolation working)")
                return True
            else:
                print(f"❌ FAIL: Expected {{sheetUrl:'', lastSynced:null}}, got {data}")
                return False
        else:
            print(f"❌ FAIL: Expected 200, got {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ FAIL: Exception - {e}")
        return False

def main():
    print("\n" + "="*80)
    print("MLB DASHBOARD - SETTINGS & SHEET PERSISTENCE BACKEND TEST")
    print("="*80)
    print(f"Base URL: {BASE_URL}")
    print(f"Testing new endpoints: GET /api/settings, POST /api/sheet/sync")
    
    results = []
    
    # Run all test cases
    results.append(("Test Case 1: GET /api/settings defaults", test_case_1()))
    results.append(("Test Case 2: Invalid URL + settings NOT saved", test_case_2()))
    results.append(("Test Case 3: Non-spreadsheet URL", test_case_3()))
    results.append(("Test Case 4: Fake sheet ID + settings NOT saved", test_case_4()))
    results.append(("Test Case 5: Health check regression", test_case_5()))
    results.append(("Test Case 6: Workspace isolation", test_case_6()))
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status}: {name}")
    
    print("\n" + "="*80)
    print(f"TOTAL: {passed}/{total} tests passed")
    print("="*80)
    
    if passed == total:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print(f"\n⚠️  {total - passed} test(s) failed")
        return 1

if __name__ == "__main__":
    sys.exit(main())
