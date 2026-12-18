# Requirements Traceability – Engine 4 (Testing)

This table links each business rule of the updated Punarchakra design to the test that checks it.
Rule IDs are proposed by Engine 4 and can be renamed by the team.
Scenario IDs (H, R, T, P, W, O) are in docs/ranking-test-list.md.
"Extra" means the test is outside the 20 planned scenarios.
Status values: Passed, Partly passed, Blocked, Failed.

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

## 4. Request workflow and database rules
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| WF-01 | Status order is Requested, Accepted, Picked Up, Paid | O-02 | test_business_rules.py | Passed |
| WF-02 | Only one counter-offer round is allowed | O-02 | test_business_rules.py | Passed |
| WF-03 | An invalid status jump is refused | O-02 | test_business_rules.py | Passed |
| WF-04 | Seller can withdraw a pending request | Extra | test_business_rules.py | Passed |
| WF-05 | Only one accepted request per listing | Extra | test_concurrency.py | Blocked (needs database code) |
| WF-06 | Two dealers accepting at the same time: only one succeeds | Extra | test_concurrency.py | Blocked (needs database code) |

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

## 7. Frontend access rules (Jest)
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| AC-01 | Each role (seller, dealer, admin) can open only its own area; nobody can open one without logging in; unknown addresses go to login | Extra | ProtectedRoute.test.jsx, AppRoutes.test.jsx | Passed |
| AC-02 | Login stores one current user, logout clears it, a second login replaces the first | Extra | AuthContext.test.jsx | Passed |

## 8. Input checks and interface contract (Engine 2)
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| IC-01 | A listing is refused at once when the weight is not above 0 and at most 1000 kg, the search distance is not 1 to 50 km, the category is not one of the five, or the pin is off the map; values exactly on the limits are accepted | Extra | test_validation.py | Passed |
| IC-02 | A dealer is refused at once when radius or capacity is not above 0, a rate is not above 0 or has an unknown category, an open day is not 0 to 6, pickups are negative, completion is not 0 to 100, or the rating is not 1 to 5 | Extra | test_validation.py | Passed |
| IC-03 | Every error has an agreed code and HTTP status: 400 wrong input, 403 role not allowed, 409 rule or state conflict | Extra | test_validation.py | Passed |
| IC-04 | The error body has the shape success, code, message, details | Extra | test_validation.py | Passed |
| IC-05 | The search result can be sent to the screens as plain data (list, counts, warnings, two screen flags) and as JSON | Extra | test_validation.py | Passed |

## 9. Summary
- Rules listed: 45
- Passed: 40, Partly passed: 1, Blocked: 4, Failed: 0
- Blocked rules need the database code (Engine 1) or screens that are not built yet (Engine 3).
- Rule IDs BR-21 and BR-22 come from the Engine 2 code. The official BR list is still to be received from Engine 2.
- My own earlier IDs BR-01 to BR-04 were renamed OR-01 to OR-04 so they do not clash with the official BR numbers.
