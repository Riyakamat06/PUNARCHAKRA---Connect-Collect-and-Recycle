# Defect Log – Engine 4 (Testing)

This file records every failed test and what happened to it.
Defects are reported to the engine owner as a message or comment.
Engine 4 never edits another engine's files.

## How to fill an entry
- ID: DEF-001, DEF-002, and so on.
- Found by: the test name and scenario ID.
- Engine owner: Engine 1 (Ananya), Engine 2 (Riya) or Engine 3 (Tanushree).
- Steps to repeat: the exact input and the command used.
- Expected result: what the rule says should happen.
- Actual result: what really happened.
- Root cause: filled in after the owner explains the fix.
- Status: Open, Fixed, Retested or Closed.

## Severity
- High: wrong ranking, wrong payment, or two accepted requests for one listing.
- Medium: wrong status, wrong filter, or a rule not enforced.
- Low: wrong message, spelling, or layout.

## Test results so far
- Run date: ___ December 2026 (fill in the date you ran the tests)
- Backend (pytest, branch main): 233 passed, 0 failed. Engine 4 wrote 191 of them and Engine 2 wrote 42.
- Frontend (Jest, old lowercase frontend/ folder): 36 passed, 0 failed.
- Not run yet: concurrency test, database timing, API tests, end-to-end tests, tests of the real Frontend/ screens.
- Screens in Frontend/ still use fixed sample data. Only login and register reach the backend. No screen is claimed to be tested end to end.

## Defects
| ID | Found by | Engine owner | Severity | Steps to repeat | Expected | Actual | Root cause | Status |
|---|---|---|---|---|---|---|---|---|
| DEF-001 | Engine 4 testing of the hard filter on distance (scenario H-06, values exactly on the limit) | Engine 2 (Riya) | Medium | A dealer exactly 10 km from the listing with a search distance of 10 km. Exact coordinates not recorded; to be added from Riya. | The dealer is kept, because a value exactly on the limit is allowed. | The distance was measured as 10.0000000001 km, so the dealer was wrongly removed. | Floating-point error in the distance calculation. | Fixed (distance is now rounded to 3 decimals). H-06 passes on main. |

## Decisions
- BR-22 (few dealers warning), decided by Riya in writing, 18 December 2026:
  - 0 eligible dealers: only the no dealer found flag, no warning.
  - 1 or 2 eligible dealers: FEW_DEALERS warning.
  - 3 or more: no warning.
  - Tests Z-01 to Z-04 in test_zero_dealers.py all pass (merged in PR #4).

## Summary
- Total defects: 1
- Open: 0
- Fixed: 1
- Retested: 0
- Closed: 0
