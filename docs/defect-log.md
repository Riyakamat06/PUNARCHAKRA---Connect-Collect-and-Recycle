\# Defect Log – Engine 4 (Testing)



This file records every failed test and what happened to it.

Defects are reported to the engine owner as a message or comment.

Engine 4 never edits another engine's files.



\## How to fill an entry

\- ID: DEF-001, DEF-002, and so on.

\- Found by: the test name and scenario ID.

\- Engine owner: Engine 1 (Ananya), Engine 2 (Riya) or Engine 3 (Tanushree).

\- Steps to repeat: the exact input and the command used.

\- Expected result: what the rule says should happen.

\- Actual result: what really happened.

\- Root cause: filled in after the owner explains the fix.

\- Status: Open, Fixed, Retested or Closed.



\## Severity

\- High: wrong ranking, wrong payment, or two accepted requests for one listing.

\- Medium: wrong status, wrong filter, or a rule not enforced.

\- Low: wrong message, spelling, or layout.



\## Test results so far

\- Run date: 21 December 2026, on the Engine 4 laptop with WAMP MySQL 9.1.0.

\- Backend (pytest, branch engine4-api-tests, based on main d160eb0): 317 passed, 0 failed. This includes 30 API tests (test\_end\_to\_end.py and test\_api\_rules.py).

\- Frontend (Jest, Frontend/ folder): 71 passed, 0 failed.

\- Not run yet: concurrency test, database timing, manual tests, tests of the page contents in Frontend/ (the Jest tests check only role access, login state and helpers; the pages are replaced by fake text). No screen is claimed to be tested end to end.



\## Defects

| ID | Found by | Engine owner | Severity | Steps to repeat | Expected | Actual | Root cause | Status |

|---|---|---|---|---|---|---|---|---|

| DEF-001 | Engine 4 testing of the hard filter on distance (scenario H-06, values exactly on the limit) | Engine 2 (Riya) | Medium | Seller (15.3647, 75.1240), dealer (15.454632182141447, 75.1240), search distance 10 km. The raw distance is 10.0000024 km. | The dealer is kept, because a value exactly on the limit is allowed. | The distance was measured as slightly above 10 km (first seen as 10.0000000001), so the dealer was wrongly removed. | Floating-point error in the distance calculation. | Retested. Fixed by rounding the distance to 3 decimals. test\_def001\_dealer\_at\_10\_km\_by\_rounding\_is\_accepted\_at\_10\_km\_search passes on main. |

| DEF-002 | test\_after\_pickup\_the\_administrator\_can\_cancel (API, FR-16) | Engine 2 (Riya) | Medium | Register a seller, a dealer and an administrator. Accept and pick up a request. Call POST /requests/{id}/cancel as the administrator with a note. | The administrator can cancel after Picked Up (only the administrator can). | 403 ROLE\_NOT\_ALLOWED: "This action is for: SELLER, DEALER". | The cancel call did not allow the administrator. | Retested. Fixed by Riya (API merge d67e368). The test passes on 21 December 2026. |

| DEF-003 | test\_a\_3\_mb\_png\_is\_accepted\_because\_the\_limit\_is\_5\_mb (API, NFR-09) | Engine 2 (Riya) | Medium | Register a seller. Call POST /uploads with a 3 MB PNG. | The photo is accepted (limit is 5 MB). | 400 INVALID\_PHOTOS: "A photo must be at most 2 MB." | The code limit was 2 MB. | Retested. Fixed by Riya (API merge d67e368). The test passes on 21 December 2026. |



\## Decisions

\- BR-22 (few dealers warning), decided by Riya in writing, 18 December 2026:

&#x20; - 0 eligible dealers: only the no dealer found flag, no warning.

&#x20; - 1 or 2 eligible dealers: FEW\_DEALERS warning.

&#x20; - 3 or more: no warning.

&#x20; - Tests Z-01 to Z-04 in test\_zero\_dealers.py all pass (merged in PR #4).

\- Known limit (not a defect), Riya, 20 December 2026: the duplicate check rounds weights to the nearest 5 kg, and halves go to the even number. 7.5 kg and 12.5 kg both become 10 kg. Not changed; accepted for now.

\- A dealer with 3 or more finished pickups and no rating gets 50 for the rating half. This stays provisional until the dealer interviews (Riya, 20 December 2026).



\## Summary

\- Total defects: 3

\- Open: 0

\- Fixed: 0

\- Retested: 3

\- Closed: 0

