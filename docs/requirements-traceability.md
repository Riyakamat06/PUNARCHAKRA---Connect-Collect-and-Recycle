# Requirements Traceability – Engine 4 (Testing)

This table links each business rule of the updated Punarchakra design to the test that checks it.
Rule IDs are proposed by Engine 4 and can be renamed by the team.
Scenario IDs (H, R, T, P, W, O) are in docs/ranking-test-list.md.
"Extra" means the test is outside the 20 planned scenarios.
Status values: Not written, Written, Passed, Failed, Blocked.

## 1. Hard filters
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| HF-01 | Dealer must accept the listing's material | H-01 | test_hard_filters.py | Not written |
| HF-02 | Listing must be inside the dealer's service radius | H-02 | test_hard_filters.py | Not written |
| HF-03 | Dealer must be within the seller's search distance | H-03 | test_hard_filters.py | Not written |
| HF-04 | Dealer capacity must cover the estimated weight | H-04 | test_hard_filters.py | Not written |
| HF-05 | E-waste results include only verified dealers | H-05 | test_hard_filters.py | Not written |
| HF-06 | Values exactly on the limit are kept | H-06 | test_hard_filters.py | Not written |

## 2. Ranking
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| RK-01 | Price score = dealer rate / highest eligible rate x 100 | R-01 | test_ranking_scores.py | Not written |
| RK-02 | Distance score falls from 100 at 0 km to 0 at the search limit | R-02 | test_ranking_scores.py | Not written |
| RK-03 | Availability is 100 if free on the preferred day, else 0 | R-03 | test_ranking_scores.py | Not written |
| RK-04 | Dealer with fewer than 3 completed pickups gets reliability 50 | R-04 | test_ranking_scores.py | Not written |
| RK-05 | Final score combines the four scores using the profile weights | R-05 | test_ranking_scores.py | Not written |
| RK-06 | Best Price is the default profile | P-01 | test_profiles.py | Not written |
| RK-07 | Nearest and Trusted profile gives its own order | P-02 | test_profiles.py | Not written |
| RK-08 | Weights are read from the ranking_weights table, not fixed in code | Extra | test_profiles.py | Not written |
| RK-09 | Equal score: higher reliability ranks first | T-01 | test_tie_break.py | Not written |
| RK-10 | Equal score and reliability: nearer dealer ranks first | T-02 | test_tie_break.py | Not written |
| RK-11 | Only the top 10 dealers are shown | Extra | test_ranking_scores.py | Not written |
| RK-12 | Manual Min-Heap returns the same top 10 as a full sort | Extra | test_ranking_scores.py | Not written |
| RK-13 | Every result carries a reason for its score | Extra | test_ranking_scores.py | Not written |
| RK-14 | No eligible dealer gives an empty result, not an error | Extra | test_ranking_scores.py | Not written |
| RK-15 | Verified badge does not raise the ranking score | Extra | test_ranking_scores.py | Not written |

## 3. Weight and payment
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| WP-01 | Difference of 10% or less is not flagged (to confirm) | W-01 | test_weight_payment.py | Not written |
| WP-02 | Difference above 10% goes to administrator review | W-02 | test_weight_payment.py | Not written |
| WP-03 | Seller disagreement goes to administrator review | W-03 | test_weight_payment.py | Not written |
| WP-04 | Administrator can approve the dealer's weight or cancel with a note | W-03 | test_weight_payment.py | Not written |
| WP-05 | Payable amount = final weight x agreed rate per kg | W-01 | test_weight_payment.py | Not written |

## 4. Request workflow and database rules
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| WF-01 | Status order is Requested, Accepted, Picked Up, Paid | O-02 | test_business_rules.py | Not written |
| WF-02 | Only one counter-offer round is allowed | O-02 | test_business_rules.py | Not written |
| WF-03 | An invalid status jump is refused | O-02 | test_business_rules.py | Not written |
| WF-04 | Seller can withdraw a pending request | Extra | test_business_rules.py | Not written |
| WF-05 | Only one accepted request per listing | Extra | test_concurrency.py | Not written |
| WF-06 | Two dealers accepting at the same time: only one succeeds | Extra | test_concurrency.py | Not written |

## 5. Other business rules
| Rule ID | Rule | Scenario | Test file | Status |
|---|---|---|---|---|
| BR-01 | Duplicate listing is detected | O-01 | test_business_rules.py | Not written |
| BR-02 | A listing must have 1 to 3 photos | Extra | test_business_rules.py | Not written |
| BR-03 | Important actions are written to the audit log | Extra | test_business_rules.py | Not written |
| BR-04 | Each role can use only its own actions (seller, dealer, administrator) | Extra | test_business_rules.py | Not written |

## 6. Summary
- Rules listed: 36
- Rules linked to the 20 planned scenarios: 24 (some rules share a scenario)
- Extra tests outside the 20 scenarios: 12
- Written: 0, Passed: 0, Failed: 0