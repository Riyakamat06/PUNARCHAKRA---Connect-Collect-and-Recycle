# Test Plan – PickWise: Engine 4, Testing and Validation

Project: PickWise – A Smart Scrap Seller–Dealer Matching and Pickup Coordination Platform (earlier name Punarchakra; the database name and the GitHub repository keep the old name)
Theme: Theme 2 – Search and Ranking System
Guide: Prof. Rashmi Hiremath. KLE Technological University, BCA 5th Sem 'C', Academic Year 2026-2027
Owner of this document: Sonali G (Engine 4)
Last updated: 20 December 2026

## 1. Purpose
This plan says what we test, how we test it, and when we say testing is done.
The goal is to check that every business rule of PickWise works correctly.
The most important part to test is the dealer search and ranking system.

## 2. Source of truth
We follow the final project synopsis (22 features, four ranking factors, two ranking profiles).
Older Gate 0, Gate 1 and Gate 2 values that disagree with the final synopsis are outdated.
The number of database tables is to be confirmed with Engine 1 (the synopsis lists 15).
Gate 1 gives the requirement numbers (FR-01 to FR-24, NFR and AC). Gate 1 has no business rule (BR) section.
The BR-21 and BR-22 numbers come from the Engine 2 code. The official BR list is still to be received.
If a rule is unclear, we ask the owner of that engine before writing a test.

## 3. What we test
- Hard filters: material, service radius, search distance, capacity, verified dealer for e-waste.
- Ranking: price, distance, availability and reliability scores.
- Two ranking profiles: Best Price and Nearest and Trusted.
- Tie-breaking: reliability first, then distance, then lower dealer id.
- Top 10 results only.
- Soft warnings: BR-21 (low reliability) and BR-22 (few dealers; zero dealers gives only the no dealer found flag).
- Input checks and the error codes (400, 403, 409) and error body.
- Request flow: Requested, Accepted, Picked Up, Paid, and the branches Rejected, Counter-offer and Cancelled.
- Only one counter-offer round.
- When a request is accepted, the seller's other pending requests on that listing are cancelled.
- After Picked Up only the administrator can cancel.
- One request per listing and dealer.
- Weight check: seller agrees or disagrees, 10% mismatch limit, administrator review.
- Payment record: final weight x agreed rate. The method must be Cash, UPI or Bank transfer, and a reference number is needed unless the method is Cash.
- Duplicate listing detection.
- Database rules: one accepted request per listing, 1 to 3 photos per listing.
- Two users accepting the same listing at the same time.
- Screens: role access, login state and the route map (Jest).
- API (when the API is merged): role format (SELLER or DEALER), /auth/me, photo rules (JPG or PNG, 5 MB, 1 to 3 photos), payment gate.
- End to end (when the API is merged): full flow, weight mismatch over 10%, and seller cancel after Picked Up is blocked.

## 4. What we do not test
- Online payments. The platform only records payments.
- Delivery partners. They do not exist in this project.
- A map screen for the location pin. The location is entered as latitude and longitude.
- Dispute workflow and notifications. The synopsis excludes them; they are tested only if the team builds them.
- The contents of the screens (pages) until they are connected to the backend. They still use fixed sample data.

## 5. Test levels and tools
| Level | What it checks | Tool |
|---|---|---|
| Unit | One function at a time (filters, scores, heap, tie-break) | pytest |
| Integration | Parts working together with the real database | pytest and MySQL 8.0.16 or later |
| API | Real requests to the backend endpoints | pytest (planned, after the API is merged); Postman for manual checks |
| End to end | A full flow from register to payment | pytest (planned, after the API is merged) |
| Frontend | Role access, login state and routes in Frontend/ | Jest 29 and React Testing Library |
| Manual | Screens and flows that are hard to automate | Checklist in docs/manual-test-sheet.md (planned) |

Ranking tests run in plain Python without a database.
Constraint, row-lock and concurrency tests need real MySQL 8.0.16 or later.
Run backend tests from inside Backend: python -m pytest -q
Run frontend tests from inside Frontend: npm test

## 6. Test scenarios
There are 20 planned scenarios.

| Area | Scenarios |
|---|---:|
| Hard filters | 6 |
| Ranking scores | 5 |
| Tie-breaking | 2 |
| Dealer profiles | 2 |
| Weight and payment | 3 |
| Other business rules | 2 |
| Total | 20 |

The full list is in docs/ranking-test-list.md.
Extra tests: top 10 limit, empty result, zero dealers (Z-01 to Z-04), input checks, error codes, and the two-users-at-once test.
Every rule and Gate 1 requirement is linked to its test in docs/requirements-traceability.md.

## 7. Test data
- No real user data is used.
- A pretend-data script creates dealers (Backend/scripts/generate_test_data.py).
- About 50 dealers for ranking quality checks.
- 100, 1,000 and 10,000 dealers for timing.
- Expected results for ranking are calculated by hand before the code is run.

Ranking timing (Python only, no database) has been run. Riya's script Backend/scripts/benchmark_ranking.py was run 3 times on a 2-core Codespace with pretend data (seed 42, 100 kg of metal, search distance 25 km).

| Dealers | Eligible dealers | Time |
|---:|---:|---|
| 100 | 67 | about 0.5 ms |
| 1,000 | 666 | 3.7 to 3.9 ms |
| 10,000 | 6,694 | 42 to 48 ms |

The time grows close to a straight line, which is what we expect from an O(n) calculation. Details are in docs/ranking-timing.md.
Database timing with and without indexes has not been run. It needs the database code from Engine 1.

## 8. Rules we follow
- Expected results are written before we look at the code output.
- Tests never need the internet.
- Nobody tests their own code.
- Engine 4 does not write or edit other engines' files or the application code.
- Every failed test is written in docs/defect-log.md with steps, expected result and actual result, and is sent to the owner.
- We record only what really ran. Anything not run is written as "Expected" or "Not run yet".
- We do not claim a feature works until its test has run and passed.

## 9. When testing can start and when it is done
Start: the code for that part is pushed to GitHub.
Done when:
- all 20 scenarios have been run and the pass rate is reported honestly;
- every failure is in the defect log with a status;
- coverage on the ranking and weight-mismatch code is measured (target 70%, to be confirmed with the team);
- the two-users-at-once test has been run before we claim concurrency protection;
- the API and end-to-end tests have been run, or the report says clearly that they were not.

## 10. Defect handling
Each defect has an ID, the test that found it, steps to repeat it, expected and actual result, the engine owner, and a status (Open, Fixed, Retested, Closed).
Defects are reported to the owner as a message or comment, not by editing their files.

## 11. Roles
| Member | Engine | Role in testing |
|---|---|---|
| Ananya Jantli | Engine 1 – Database | Fixes database defects |
| Riya Kamat | Engine 2 – Logic | Calculates expected ranking results, fixes logic defects |
| Tanushree Hurali | Engine 3 – Interface | Fixes screen defects |
| Sonali G | Engine 4 – Testing | Writes and runs tests, keeps defect log and reports |

## 12. Open items
Answered:
- Reliability = 0.5 x completion% + 0.5 x (rating x 20). Fewer than 3 finished pickups gives 50.
- Availability = the dealer works on the weekday of the seller's preferred date.
- Tie-break after distance = lower dealer id.
- Weight limit: above 0 and at most 1000 kg (provisional). Search distance: 1 to 50 km (fixed).
- Mismatch limit: flagged only when the difference is above 10% (provisional).
- Riya, 18 Dec 2026: zero dealers shows no BR-22 warning, only the no dealer found flag. Warning only at 1 or 2 dealers. Tests Z-01 to Z-04 pass.
- Photo rules are in the synopsis and Gate 1 (1 to 3 photos, JPG or PNG, up to 5 MB). The photo code is not built yet, so the test is blocked.

Still open:
- Professor: is the concurrency test compulsory? Does testing count as a fourth engine?
- Riya: a dealer with 3 or more pickups and no rating gets 50 for the rating half. Is that final?
- Riya: what makes sure the payment gate is checked before a request is saved as Paid?
- Riya: duplicate check rounding. 7.5 kg and 12.5 kg both become 10 kg, and pins close to a 3-decimal boundary can land in different groups. Is that accepted?
- Riya: exact coordinates of the distance bug (DEF-001), so a reproducing test can be added.
- Riya: are the minimum rating and minimum price filters from Gate 1 (FL-02, FL-03) in the code?
- Riya: where is the official business-rule (BR) list? Who owns generate_test_data.py? When will the API be merged?
- Riya: the audit file says "227 of her own". The correct numbers are 42 by Engine 2 and 191 by Engine 4.
- Riya and Ananya: are these rules in the code? Cancel other pending requests on accept; administrator-only cancel after Picked Up; payment reference needed unless the method is Cash; one request per listing and dealer.
- Ananya: database code, needed for the concurrency test and the database timing with and without indexes.
- Ananya: how many tables are in the official schema (the synopsis lists 15)?
- Tanushree: connect the screens to the backend (only login and register reach it now). Needed for tests of the page contents.
- The repository has two schemas. Ananya's schema is the official one. The backend-api branch has its own schema and is not merged.

## 13. Current status (20 December 2026)
- Backend tests: 233 passed on main (42 written by Engine 2, 191 by Engine 4).
  Engine 4 files: hard filters 11, ranking scores 31, tie-break 5, profiles 6, weight and payment 32, business rules 22, validation 80, zero dealers 4.
- Frontend tests: 71 passed in Frontend/, run on the Engine 4 laptop on 20 December 2026 (helpers 14, ProtectedRoute 16, AuthContext 8, App routes 33). They check role access, login state and the route map only. The pages are replaced by fake text in these tests.
- Coverage of Backend/app measured with the Engine 4 tests only: 100% of lines (320 of 320). It was measured on 16 December, before the newest tests, and has not been measured again. Line coverage shows that every line ran, not that every behaviour is correct. Branch coverage has not been measured.
- All 20 planned scenarios have tests.
- Defects: 1 found and fixed. A dealer exactly 10 km away was measured as 10.0000000001 km and wrongly removed. It was fixed by rounding the distance to 3 decimals. See docs/defect-log.md.
- Ranking timing (Python only) is done. See section 7.
- Not run yet: concurrency test, database timing with and without indexes, API tests, end-to-end tests, manual test sheet, tests of the page contents.
- Requirements: Gate 1 requirements are linked to tests in docs/requirements-traceability.md. Some are partly covered and some have no test yet.
