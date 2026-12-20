# Requirements Traceability – Engine 4 (Testing)

This table links each business rule of the PickWise design to the test that checks it.
Rule IDs are proposed by Engine 4 and can be renamed by the team.
Scenario IDs (H, R, T, P, W, O) are in docs/ranking-test-list.md.
"Extra" means the test is outside the 20 planned scenarios.
Status values: Passed, Partly passed, Blocked, Failed, No test yet.
"Passed" means the rule in the Python code or the screen guard. The API and the page contents are not tested.

## 1. Hard filters
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| HF-01 | Dealer must accept the listing's material | H-01 | test_hard_filters.py | Passed |
| HF-02 | Listing must be inside the dealer's service radius | H-02 | test_hard_filters.py | Passed |
| HF-03 | Dealer must be within the seller's search distance | H-03 | test_hard_filters.py | Passed |
| HF-04 | Dealer capacity must cover the estimated weight | H-04 | test_hard_filters.py | Passed |
| HF-05 | E-waste results include only verified dealers | H-05 | test_hard_filters.py | Passed |
| HF-06 | Values exactly on the limit are kept | H-06 | test_hard_filters.py | Passed |

## 2. Ranking
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| RK-01 | Price score = dealer rate / highest eligible rate x 100 | R-01 | test_ranking_scores.py | Passed |
| RK-02 | Distance score falls from 100 at 0 km to 0 at the search limit | R-02 | test_ranking_scores.py | Passed |
| RK-03 | Availability is 100 if free on the preferred day, else 0 | R-03 | test_ranking_scores.py | Passed |
| RK-04 | Dealer with fewer than 3 completed pickups gets reliability 50 | R-04 | test_ranking_scores.py | Passed |
| RK-05 | Final score combines the four scores using the profile weights | R-05 | test_ranking_scores.py | Passed |
| RK-06 | Best Price is the default profile | P-01 | test_profiles.py | Passed |
| RK-07 | Nearest and Trusted profile gives its own order | P-02 | test_profiles.py | Passed |
| RK-08 | Weights are read from the ranking_weights table, not fixed in code | Extra | test_profiles.py | Passed (function level; table needs database) |
| RK-09 | Equal score: higher reliability ranks first | T-01 | test_tie_break.py | Passed |
| RK-10 | Equal score and reliability: nearer dealer ranks first | T-02 | test_tie_break.py | Passed |
| RK-11 | Only the top 10 dealers are shown | Extra | test_ranking_scores.py | Passed |
| RK-12 | Manual Min-Heap returns the same top 10 as a full sort | Extra | test_ranking_scores.py | Passed |
| RK-13 | Every result carries a reason for its score | Extra | test_ranking_scores.py | Passed |
| RK-14 | No eligible dealer gives an empty result, not an error | Extra | test_ranking_scores.py | Passed |
| RK-15 | Verified badge does not raise the ranking score | Extra | test_ranking_scores.py | Passed |

## 3. Weight and payment
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| WP-01 | Difference of 10% or less is not flagged (to confirm) | W-01 | test_weight_payment.py | Passed |
| WP-02 | Difference above 10% goes to administrator review | W-02 | test_weight_payment.py | Passed |
| WP-03 | Seller disagreement goes to administrator review | W-03 | test_weight_payment.py | Passed |
| WP-04 | Administrator can approve the dealer's weight or cancel with a note | W-03 | test_weight_payment.py | Passed |
| WP-05 | Payable amount = final weight x agreed rate per kg | W-01 | test_weight_payment.py | Passed |
| WP-06 | Payment method must be Cash, UPI or Bank transfer; a reference number is needed unless the method is Cash | Extra | - | No test yet |

## 4. Request workflow and database rules
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| WF-01 | Status order is Requested, Accepted, Picked Up, Paid | O-02 | test_business_rules.py | Passed |
| WF-02 | Only one counter-offer round is allowed | O-02 | test_business_rules.py | Passed |
| WF-03 | An invalid status jump is refused | O-02 | test_business_rules.py | Passed |
| WF-04 | Seller can withdraw a pending request | Extra | test_business_rules.py | Passed |
| WF-05 | Only one accepted request per listing | Extra | test_concurrency.py | Blocked (needs database code) |
| WF-06 | Two dealers accepting at the same time: only one succeeds | Extra | test_concurrency.py | Blocked (needs database code) |
| WF-07 | When a request is accepted, the seller's other pending requests on that listing are cancelled | Extra | - | No test yet |
| WF-08 | After Picked Up only the administrator can cancel | O-02 | test_business_rules.py (test_o02_after_pickup_only_the_administrator_can_cancel) | Passed (workflow rule only; API not tested) |
| WF-09 | One request per listing and dealer | Extra | - | No test yet (database rule) |

## 5. Other business rules
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| OR-01 | Duplicate listing is detected | O-01 | test_business_rules.py | Passed |
| OR-02 | A listing must have 1 to 3 photos | Extra | test_business_rules.py | Blocked (not built yet) |
| OR-03 | Important actions are written to the audit log | Extra | test_business_rules.py | Blocked (not built yet) |
| OR-04 | Each role can use only its own actions (seller, dealer, administrator) | Extra | test_business_rules.py, ProtectedRoute.test.jsx | Partly passed (workflow and screen access only) |

## 6. Soft warnings (rule IDs from the Engine 2 code)
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| BR-21 | A listed dealer with reliability below 50 shows a warning; exactly 50 does not; the dealer stays listed | Extra | test_ranking_scores.py | Passed |
| BR-22 | 1 or 2 matching dealers shows a warning (0 dealers: only the no dealer found flag); the search is never blocked | Extra | test_ranking_scores.py, test_zero_dealers.py | Passed |

## 7. Frontend access rules (Jest, in Frontend/)
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| AC-01 | Each role (SELLER, DEALER, ADMIN) can open only its own area; nobody can open one without logging in; unknown addresses go to login or home; the payment page is open to SELLER and DEALER only | Extra | ProtectedRoute.test.jsx, AppRoutes.test.jsx | Passed |
| AC-02 | Login stores one current user, a second login replaces the first, logout clears it, an expired token (401) clears the session | Extra | AuthContext.test.jsx | Passed |
| AC-03 | Helper functions: role home pages (uppercase roles only), text and money formats | Extra | utils.test.js | Passed |

## 8. Input checks and interface contract (Engine 2)
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| IC-01 | A listing is refused at once when the weight is not above 0 and at most 1000 kg, the search distance is not 1 to 50 km, the category is not one of the five, or the pin is off the map; values exactly on the limits are accepted | Extra | test_validation.py | Passed |
| IC-02 | A dealer is refused at once when radius or capacity is not above 0, a rate is not above 0 or has an unknown category, an open day is not 0 to 6, pickups are negative, completion is not 0 to 100, or the rating is not 1 to 5 | Extra | test_validation.py | Passed |
| IC-03 | Every error has an agreed code and HTTP status: 400 wrong input, 403 role not allowed, 409 rule or state conflict | Extra | test_validation.py | Passed |
| IC-04 | The error body has the shape success, code, message, details | Extra | test_validation.py | Passed |
| IC-05 | The search result can be sent to the screens as plain data (list, counts, warnings, two screen flags) and as JSON | Extra | test_validation.py | Passed |

## 9. Summary
- Rules listed: 50
- Passed: 42, Partly passed: 1, Blocked: 4, No test yet: 3, Failed: 0
- Blocked rules need the database code (Engine 1) or screens that are not built yet (Engine 3).
- "No test yet" rules (WP-06, WF-07, WF-09) wait for an answer from Engine 2 and Engine 1 about whether the code has them.
- Rule IDs BR-21 and BR-22 come from the Engine 2 code. The official BR list is still to be received from Engine 2. Gate 1 has no BR section.
- My own earlier IDs BR-01 to BR-04 were renamed OR-01 to OR-04 so they do not clash with the official BR numbers.

## 10. Gate 1 functional requirements (FR) to tests
FR numbers are from the Gate 1 document. A test name is the rule ID from sections 1 to 8 above.
"Passed" means the rule in the Python code. The API and the screens are not tested.

| FR | Requirement (short) | Tests | Status |
|---|---|---|---|
| FR-01 | Login, roles, server-side role check | OR-04, IC-03, AC-01 | Partly passed (workflow and screen access only; API not tested) |
| FR-02 | Listing: category, weight, 1 to 3 photos, pin | IC-01, OR-02 | Partly passed (photos blocked: not built yet) |
| FR-03 | Dealer registration | IC-02 | Partly passed (radius and capacity values only) |
| FR-04 | Dealer accepted materials | HF-01 | Partly passed (filter only; selecting materials not tested) |
| FR-05 | Dealer service radius | HF-02, IC-02 | Partly passed (changing the radius not tested) |
| FR-06 | Dealer price per kg | RK-01, IC-02 | Partly passed (price change: No test yet) |
| FR-07 | Admin verifies dealer, badge | HF-05, RK-15 | Partly passed (admin verify action: No test yet) |
| FR-08 | Dealers within search distance | HF-03, HF-06 | Passed |
| FR-09 | Ranking, 2 profiles, top 10, tie-break, reasons | RK-01 to RK-07, RK-09 to RK-14 | Passed (screen not tested) |
| FR-10 | E-waste only verified dealers | HF-05 | Passed |
| FR-11 | Weights kept in a table | RK-08 | Partly passed (function level; table needs database) |
| FR-12 | Send pickup request | - | No test yet |
| FR-13 | Accept, reject, one counter-offer; cancel other pending | WF-02, WF-03, WF-05, WF-06, WF-07 | Partly passed (cancel others: No test yet; concurrency blocked) |
| FR-14 | Chat and offer card | - | No test yet |
| FR-15 | Status flow and timeline | WF-01, WF-03 | Partly passed (timeline: No test yet) |
| FR-16 | Cancel and withdraw | WF-04, WF-08 | Passed (workflow rule only; API not tested) |
| FR-17 | Pickup history | - | No test yet |
| FR-18 | Record and compare weight, seller agrees | WP-01, WP-03 | Partly passed (storing weights needs database) |
| FR-19 | Weight mismatch and admin review | WP-02, WP-03, WP-04 | Passed |
| FR-20 | Payment record | WP-05, WP-06 | Partly passed (method and reference rule: No test yet) |
| FR-21 | Rating after paid pickup | IC-02 | Partly passed (rating before payment refused: No test yet) |
| FR-22 | Reliability score | RK-04 | Partly passed (screen not tested) |
| FR-23 | Duplicate listing | OR-01 | Passed |
| FR-24 | Audit log | OR-03 | Blocked (not built yet) |

## 11. Gate 1 hard filters and ordering rule to tests
| Gate 1 ID | Rule (short) | Tests | Status |
|---|---|---|---|
| H1 | Material | HF-01 | Passed |
| H2 | Service radius or search distance | HF-02, HF-03, HF-06 | Passed |
| H3 | Capacity | HF-04 | Passed |
| H4 | E-waste only verified dealers | HF-05 | Passed |
| FL-01 | Verified dealers only (optional switch; always on for e-waste) | HF-05 | Partly passed (e-waste case only; the optional switch is not in the code on main) |
| FL-02 | Minimum rating | - | No test yet (not in the code on main) |
| FL-03 | Minimum price per kg | - | No test yet (not in the code on main) |
| Step 2 and 3 | Four factor scores, weighted total, weights from the table | RK-01 to RK-05, RK-08 | Passed (table needs database) |
| Step 5 | Tie-break: reliability, then distance, then lower dealer ID | RK-09, RK-10, test_everything_equal_lower_dealer_id_comes_first | Partly passed (the 4-decimal rounding of scores has no test) |
| Step 6 | Top 10 with a min-heap, factor reasons, "best 10 of N" flag | RK-11, RK-12, RK-13 | Passed |

Summary: 24 FRs. Passed 6, Partly passed 14, No test yet 3, Blocked 1.

Gate 1 items with no test: FL-02 and FL-03 (minimum rating and minimum price) and the optional FL-01 switch are not in the code on main. SF-05 (preferred date within the next 7 days) and NFR-09 (photos JPG or PNG, up to 5 MB) are not tested.
