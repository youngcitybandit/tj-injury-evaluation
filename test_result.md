#====================================================================================================
# START - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

# THIS SECTION CONTAINS CRITICAL TESTING INSTRUCTIONS FOR BOTH AGENTS
# BOTH MAIN_AGENT AND TESTING_AGENT MUST PRESERVE THIS ENTIRE BLOCK

# Communication Protocol:
# If the `testing_agent` is available, main agent should delegate all testing tasks to it.
#
# You have access to a file called `test_result.md`. This file contains the complete testing state
# and history, and is the primary means of communication between main and the testing agent.
#
# Main and testing agents must follow this exact format to maintain testing data.
# The testing data must be entered in yaml format Below is the data structure:
#
## user_problem_statement: {problem_statement}
## backend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.py"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## frontend:
##   - task: "Task name"
##     implemented: true
##     working: true  # or false or "NA"
##     file: "file_path.js"
##     stuck_count: 0
##     priority: "high"  # or "medium" or "low"
##     needs_retesting: false
##     status_history:
##         -working: true  # or false or "NA"
##         -agent: "main"  # or "testing" or "user"
##         -comment: "Detailed comment about status"
##
## metadata:
##   created_by: "main_agent"
##   version: "1.0"
##   test_sequence: 0
##   run_ui: false
##
## test_plan:
##   current_focus:
##     - "Task name 1"
##     - "Task name 2"
##   stuck_tasks:
##     - "Task name with persistent issues"
##   test_all: false
##   test_priority: "high_first"  # or "sequential" or "stuck_first"
##
## agent_communication:
##     -agent: "main"  # or "testing" or "user"
#====================================================================================================
# END - Testing Protocol - DO NOT EDIT OR REMOVE THIS SECTION
#====================================================================================================

user_problem_statement: >
  Full-stack MLB Pitcher Injury Analysis Dashboard. Server-side CSV processing (3 types) with
  flexible column mapping, MongoDB storage per workspace with merge/dedupe, EXACT fatigue-scoring
  engine port, Google Sheet sync (public CSV), Angel Zerpa preset, and Anthropic Claude AI analysis
  (report + grounded chat) via emergentintegrations + Emergent universal key (model claude-opus-4-8).

backend:
  - task: "CSV upload with flexible column mapping + merge/dedupe (injuries pitcher+date+type, stats pitcher+year, pitches replaced per pitcher)"
    implemented: true
    working: true
    file: "/app/app/api/[[...path]]/route.js, /app/lib/csv.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        -working: true
        -agent: "main"
        -comment: "Verified preset load persists 1 injury / 1 stat / 216 pitches. Need testing of re-upload dedupe and column-alias variations."
        -working: true
        -agent: "testing"
        -comment: "FULLY TESTED: Flexible column mapping works with alternate headers (MLBID, Player Name, injury, Date). Dedupe verified for injuries (pitcher_id+injury_date+injury_type), stats (pitcher_id+year), and pitches (replace per pitcher). All 10 test cases passed including validation errors and workspace isolation."
  - task: "Fatigue scoring engine (exact port) exposed via GET /api/analysis"
    implemented: true
    working: true
    file: "/app/lib/fatigue.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        -working: true
        -agent: "main"
        -comment: "Numbers match live reference app EXACTLY: 12 games, 216 pitches, latest 87 EXTREME, peak 100, Release drift 108/69.7%, Sinker 80/147, identical timeline/first-signals/cadence alerts."
  - task: "Google Sheet sync (public gviz CSV, no API key)"
    implemented: true
    working: true
    file: "/app/app/api/[[...path]]/route.js"
    stuck_count: 0
    priority: "medium"
    needs_retesting: false
    status_history:
        -working: "NA"
        -agent: "main"
        -comment: "Validates sheet URL, tries tab names injuries/stats/pitches via gviz CSV export. Needs test with invalid URL (400) and a real public sheet."
        -working: true
        -agent: "testing"
        -comment: "TESTED: Invalid sheet URL correctly returns 400 with helpful error message 'Invalid Google Sheet URL'. Validation working as expected."
  - task: "Preset/sample load + clear"
    implemented: true
    working: true
    file: "/app/app/api/[[...path]]/route.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        -working: true
        -agent: "main"
        -comment: "preset/load and sample/load both load bundled Zerpa CSVs; clear deletes workspace data. Verified."
  - task: "Anthropic Claude AI report + chat (emergentintegrations, claude-opus-4-8)"
    implemented: true
    working: true
    file: "/app/app/api/[[...path]]/route.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        -working: true
        -agent: "main"
        -comment: "AI report and grounded chat both return real Claude output; chat correctly cited Release point drift 108 flags 69.7% from dataset context."
  - task: "Record CRUD (create/update/delete individual injury/stat/pitch records)"
    implemented: true
    working: true
    file: "/app/app/api/[[...path]]/route.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        -working: "NA"
        -agent: "main"
        -comment: "New endpoints POST /api/record/create, /api/record/update, /api/record/delete. Records keyed by workspaceId+id (uuid). normalizeRecord coerces numeric fields per type."
        -working: true
        -agent: "testing"
        -comment: "FULLY TESTED: All 10 CRUD test cases passed (10/10). CREATE endpoints return uuid and correctly coerce numeric fields (games_missed=40 as int, year=2023, era=3.5, velocity=95.2, release_pos_x=1.5). UPDATE works correctly, returns {updated:true}, does not duplicate records. UPDATE non-existent id returns 404 with error. DELETE returns {deleted:true}, subsequent delete of same id returns {deleted:false}. Validation errors (invalid type, missing id) return 400. Workspace isolation verified - records in crud_ws do not appear in crud_ws_other."

frontend:
  - task: "8-tab dashboard + overview + top-5 injuries + upload/sheet/preset UI + AI Analyst"
    implemented: true
    working: "NA"
    file: "/app/app/page.js"
    stuck_count: 0
    priority: "high"
    needs_retesting: false
    status_history:
        -working: "NA"
        -agent: "main"
        -comment: "Renders; not yet formally UI-tested. Awaiting user go-ahead before frontend testing."

metadata:
  created_by: "main_agent"
  version: "1.0"
  test_sequence: 3
  run_ui: false

test_plan:
  current_focus: []
  stuck_tasks: []
  test_all: false
  test_priority: "high_first"

agent_communication:
    -agent: "main"
    -comment: >
      Please test backend endpoints (base uses /api prefix; send header x-workspace-id to isolate a workspace).
      1) POST /api/preset/load -> expect {loaded:{injuries:1,stats:1,pitches:216}}.
      2) GET /api/analysis -> verify counts, fatigue[0] (Zerpa, Angel) games=12 pitches=216 latest_score=87 latest_category=EXTREME season_peak=100, drivers Release=108, overview totals.
      3) POST /api/upload with type=injuries and a small CSV using ALTERNATE header names (e.g. MLBID, Player Name, injury, Date) -> should still map; re-upload same row -> dedupe (no duplicate). Same for stats (pitcher+year) and pitches (replaced per pitcher).
      4) POST /api/sheet/sync with an invalid url -> 400 with helpful error.
      5) DELETE /api/clear -> clears workspace; subsequent GET /api/analysis returns zero counts.
      6) POST /api/ai/report {pitcher_id} and POST /api/ai/chat {sessionId,message} after loading preset -> expect non-empty report/reply (Claude). These call the live LLM; allow up to ~30s.
      Note: dev server has a 512MB memory watchdog that may briefly restart under load; retry once on ECONNRESET.
    -agent: "testing"
    -comment: >
      BACKEND TESTING COMPLETE - ALL 10 TEST CASES PASSED (10/10):
      ✅ Health check (GET /api/health) returns {ok:true, model:"claude-opus-4-8"}
      ✅ Clear workspace (DELETE /api/clear) and verify empty counts
      ✅ Preset load (POST /api/preset/load) returns {loaded:{injuries:1,stats:1,pitches:216}}
      ✅ Analysis after preset verified: Zerpa Angel, 12 games, 216 pitches, score 87 EXTREME, peak 100, Release drift 108 flags, overview/topInjuries/riskFlags all present
      ✅ Flexible column mapping with alternate headers (MLBID, Player Name, injury, Date) works correctly
      ✅ Dedupe working: injuries (pitcher_id+injury_date+injury_type), stats (pitcher_id+year), pitches (replace per pitcher)
      ✅ Validation errors: invalid CSV headers, invalid type, invalid sheet URL all return 400 with helpful messages
      ✅ AI endpoints: report generated (4880 chars), chat reply references fatigue data (117 chars), both using live Claude LLM
      ✅ Workspace isolation: data in workspace 1 does not leak to workspace 2
      
      All backend APIs are working correctly. No critical issues found. Ready for user acceptance.
    -agent: "testing"
    -comment: >
      RECORD CRUD TESTING COMPLETE - ALL 10 TEST CASES PASSED (10/10):
      ✅ Setup: Clear workspace (DELETE /api/clear with header x-workspace-id:crud_ws)
      ✅ CREATE injury: POST /api/record/create returns 200 with uuid, games_missed=40 (numeric int)
      ✅ Verify via GET /api/analysis: injuries count=1, injury_type='UCL Sprain', games_missed=40 (numeric)
      ✅ UPDATE injury: POST /api/record/update returns {updated:true}, injury_type changed to 'UCL Tear', games_missed=120, count still 1 (not duplicated)
      ✅ UPDATE non-existent id: returns 404 with error 'Record not found'
      ✅ CREATE stat: POST /api/record/create returns 200 with uuid, year=2023 (numeric), era=3.5 (numeric)
      ✅ CREATE pitch: POST /api/record/create returns 200 with uuid, velocity=95.2 (numeric), release_pos_x=1.5 (numeric)
      ✅ DELETE record: POST /api/record/delete returns {deleted:true}, injuries count back to 0, second delete returns {deleted:false}
      ✅ Validation errors: invalid type returns 400 'Invalid type', missing id on update/delete returns 400 'Missing id'
      ✅ Workspace isolation: records created in 'crud_ws' do NOT appear in 'crud_ws_other'
      
      All CRUD endpoints working correctly with proper numeric coercion, validation, and workspace isolation. No critical issues found.
