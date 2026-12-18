# Test Plan – Punarchakra (Engine 4: Testing and Validation)

Project: Punarchakra – Scrap and Recyclables Pickup Matching Platform
Theme: Theme 2 – Search and Ranking System
Owner of this document: Sonali G (Engine 4)

## 1. Purpose
This plan says what we test, how we test it, and when we say testing is done.
The goal is to check that every business rule of Punarchakra works correctly.
The most important part to test is the dealer search and ranking system.

## 2. Source of truth
We follow the updated project design (22 features, 14 tables, four ranking factors).
Older Synopsis, Gate 0, Gate 1 and Gate 2 values that disagree with it are outdated.
If a rule is unclear, we ask the owner of that engine before writing a test.

## 3. What we test
- Hard filters: material, service radius, search distance, capacity, verified dealer for e-waste.
- Ranking: price, distance, availability and reliability scores.
- Two ranking profiles: Best Price and Nearest and Trusted.
- Tie-breaking: reliability first, then distance.
- Top 10 results only.
- Request flow: Requested, Accepted, Picked Up, Paid, and the branches Rejected, Counter-offer and Cancelled.
- Only one counter-offer round.
- Weight check: seller agrees or disagrees, 10% mismatch limit, administrator review.
- Payment record: final weight x agreed rate.
- Duplicate listing detection.
- Database rules: one accepted request per listing, 1 to 3 photos per listing.
- Two users accepting the same listing at the same time.

## 4. What we do not test
- Online payments. The platform only records payments.
- Delivery partners. They do not exist in this project.
- Tier 3 features (disputes, notifications) unless the team builds them.

## 5. Test levels and tools
| Level | What it checks | Tool |
|---|---|---|
| Unit | One function at a time (filters, scores, heap, tie-break) | pytest |
| Integration | Parts working together with the real database | pytest and MySQL 8.0.16 or later |
| Frontend | React screens and forms | Jest |
| Manual | Screens and flows that are hard to automate | Checklist |

Ranking tests run in plain Python without a database.
Constraint, row-lock and concurrency tests need real MySQL 8.0.16 or later.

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
Extra tests: top 10 limit, empty result, and the two-users-at-once test.

## 7. Test data
- No real user data is used.
- A pretend-data script will create dealers.
- About 50 dealers for ranking quality checks.
- 100, 1,000 and 10,000 dealers for query timing.
- Timing with and without indexes will be compared.
- Expected results for ranking are calculated by hand before the code is run.

## 8. Rules we follow
- Expected results are written before we look at the code output.
- Tests never need the internet.
- Nobody tests their own code.
- Engine 4 does not edit other engines' files.
- Every failed test is written in docs/defect-log.md.
- We do not claim a feature works until its test has run and passed.

## 9. When testing can start and when it is done
Start: the code for that part is pushed to GitHub.
Done when:
- all 20 scenarios have been run and the pass rate is reported honestly;
- every failure is in the defect log with a status;
- coverage on the ranking and weight-mismatch code is measured (target 70%, to be confirmed with the team);
- the two-users-at-once test has been run before we claim concurrency protection.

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
Answered (from the Engine 2 code, December 2026):
- Reliability = 0.5 x completion% + 0.5 x (rating x 20). Fewer than 3 finished pickups gives 50.
- Availability = the dealer works on the weekday of the seller's preferred date.
- Tie-break after distance = lower dealer id.
- Weight limit: above 0 and at most 1000 kg (provisional). Search distance: 1 to 50 km (fixed).
- Mismatch limit: flagged only when the difference is above 10% (provisional).

Still open:
- Professor: is the concurrency test compulsory? Does testing count as a fourth engine?
- Riya: a dealer with 3 or more pickups and no rating gets 50 for the rating half. Is that final?
- Riya, 18 Dec 2026: zero dealers shows no BR-22 warning, only the no dealer found flag. Pending the official BR list.
- Riya: duplicate check rounding. 7.5 kg and 12.5 kg both become 10 kg, and pins close to a 3-decimal boundary can land in different groups. Is that accepted?
- Riya: what makes sure the payment gate is checked before a request is saved as Paid?
- Riya: where is the official business-rule (BR) list?
- Ananya and Tanushree: photo type and size limits.
- Ananya: database code, needed for the concurrency test.
- Tanushree: ranking, request and weight screens, needed for the remaining Jest tests.

## 13. Current status (16 December 2026)
- Backend tests: 227 passed (40 written by Engine 2, 187 written by Engine 4).
- Coverage of Backend/app measured with the Engine 4 tests only: 100% of lines (320 of 320). The target was 70%. Line coverage shows that every line ran, not that every behaviour is correct. Branch coverage has not been measured, and the database and screens are not covered yet.
- Frontend tests: 36 passed (access control, login state, route map).
- All 20 planned scenarios have tests. No defects have been found so far.
- Not done yet: concurrency test, tests for the ranking, request and weight screens, pretend-data timing runs.
