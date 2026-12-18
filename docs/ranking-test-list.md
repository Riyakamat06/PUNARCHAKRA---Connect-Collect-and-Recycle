# Ranking Test List – Engine 4 (Testing)

Expected results below were calculated by hand from the project rules.
They were NOT copied from the program output.
Riya (Engine 2) should check the calculations before we run the tests.

## Common test setup
- Listing: metal, 200 kg, search distance 10 km, preferred date Monday 14 Dec 2026 (weekday 0).
- Dealers are placed due north of the seller's pin, so distance = the number of km given.
- Best Price weights: price 40, availability 25, reliability 20, distance 15.
- Nearest and Trusted weights: price 20, availability 15, reliability 30, distance 35.
- Reliability = 0.5 x completion% + 0.5 x (average rating x 20). Fewer than 3 finished pickups gives 50.
- Price score = rate / highest eligible rate x 100. Distance score = 100 x (1 - distance / search distance).
- Scores are compared with a tolerance of 0.01.

## 1. Hard filters (test_hard_filters.py)
Base dealer: metal rate 30, radius 20 km, capacity 500 kg, not verified, open every day.

| ID | Case | Expected |
|---|---|---|
| H-01 | Dealer has a rate only for wood | Removed. Material count 1. No dealer found |
| H-02 | Dealer 6 km away, own radius 5 km, search 10 km | Removed. Distance count 1 |
| H-03 | Dealer 12 km away, own radius 20 km, search 10 km | Removed. Distance count 1 |
| H-04 | Dealer capacity 150 kg, listing 200 kg | Removed. Capacity count 1 |
| H-05 | E-waste listing: one unverified and one verified dealer, both near | Unverified removed (verification count 1). Verified stays. A metal listing keeps an unverified dealer |
| H-06 | Dealer exactly 10 km away (radius 10, search 10) with capacity exactly 200 kg | Dealer stays. Eligible count 1 |
Extra: a dealer that fails both material and distance is counted under material only (first filter).

## 2. Ranking scores (test_ranking_scores.py)
| ID | Case | Expected |
|---|---|---|
| R-01 | Rates 40, 30, 20 | Price scores 100, 75, 50. Points under Best Price: 40, 30, 20 |
| R-02 | Distance 0, 2, 5, 10 km with search 10 km | Distance scores 100, 80, 50, 0 |
| R-03 | Preferred date Monday. Dealer open Monday, and dealer open only Tuesday and Wednesday | Availability 100, and 0. A Sunday date works the same way |
| R-04 | Dealer with 2 pickups, completion 100, rating 5. Dealer with exactly 3 pickups, completion 80, rating 4.0 | Reliability 50, and 80 |
| R-05 | Dealers A, B, C below, Best Price profile | Order A, C, B with totals 91.0, 82.0, 62.0 |

R-05 dealers:
- A: id 1, rate 36, 2 km, open Monday, 10 pickups, completion 90, rating 4.5. Reliability 90. Points: price 36, availability 25, reliability 18, distance 12. Total 91.0.
- B: id 2, rate 40, 6 km, not open Monday, 20 pickups, completion 80, rating 4.0. Reliability 80. Points: 40, 0, 16, 6. Total 62.0.
- C: id 3, rate 38, 4 km, open Monday, 2 pickups. Reliability 50. Points: 38, 25, 10, 9. Total 82.0.

## 3. Tie-breaking (test_tie_break.py)
| ID | Case | Expected |
|---|---|---|
| T-01 | Weights: distance 100, others 0. Dealer 1 (reliability 50) and dealer 2 (reliability 90), both 5 km away | Both score 50.0. Dealer 2 is first (more reliable), although its ID is higher |
| T-02 | Weights: availability 100, others 0. Both open Monday, both reliability 50. Dealer 1 is 7 km away, dealer 2 is 3 km away | Both score 100.0. Dealer 2 is first (nearer), although its ID is higher |
Extra: everything equal gives the lower dealer ID first.

## 4. Dealer profiles (test_profiles.py)
Dealers (all open Monday):
- X: id 1, rate 40, 8 km, reliability 60 (10 pickups, completion 60, rating 3.0).
- Y: id 2, rate 24, 1 km, reliability 95 (10 pickups, completion 95, rating 4.75).
- Z: id 3, rate 36, 4 km, reliability 80 (10 pickups, completion 80, rating 4.0).

| ID | Case | Expected |
|---|---|---|
| P-01 | Best Price (also the default when no profile is given) | Z 86.0, Y 81.5, X 80.0 |
| P-02 | Nearest and Trusted | Y 87.0, Z 78.0, X 60.0. The first place changes from Z to Y |
Extra: weights passed from a table give the same result as the named profile. Weights that do not add up to 100, a negative weight, or a missing factor are refused.

## 5. Weight and payment (test_weight_payment.py)
| ID | Case | Expected |
|---|---|---|
| W-01 | Estimate 100 kg. Actual 110 kg, 90 kg, 110.01 kg | 10.00% not flagged, 10.00% not flagged, 10.01% flagged. Payment 95 kg x 35 = 3325.00 and 110 kg x 20.50 = 2255.00 |
| W-02 | Estimate 200 kg, actual 230 kg, seller agrees | 15.00% flagged. Payment gate: needs administrator review |
| W-03 | Seller disagrees but no mismatch | Needs administrator review. Admin approves: allowed. Admin cancels: pickup cancelled |
Extra: seller has not answered gives waiting for seller. Seller agrees and no mismatch gives allowed. Weight 0 or negative is refused.

## 6. Other business rules (test_business_rules.py)
| ID | Case | Expected |
|---|---|---|
| O-01 | Same seller, metal, pins 15.36012/75.12034 and 15.3601/75.1203, weights 98 kg and 100 kg, posted 2 hours earlier | Duplicate found. Not duplicates if: different seller, different category, posted 25 hours earlier, weight 110 kg, or pin 15.37 |
| O-02 | Counter-offer to counter-offer, Requested to Paid, seller accepting at Requested stage | Refused: invalid move, invalid move, role not allowed. Rejected, Paid and Cancelled have no moves out |
Extra: the 12 allowed (move, role) pairs are accepted and the other 135 combinations are refused. The list of allowed moves is taken from the project rules, not from the program.

## 7. Extra tests outside the 20
- 15 eligible dealers: only 10 are returned, ranks 1 to 10, and "more than top 10" is true.
- No eligible dealer: empty result, "no dealer found" true, removal counts correct, no error.
- Soft warnings: 1 or 2 dealers shows BR-22; reliability below 50 shows BR-21; exactly 50 shows none.
- Min-heap result equals a full sort for 50 pretend dealers.
- Listing boundaries: weight 0 refused, 1000 accepted, 1000.01 refused; search distance 0.99 refused, 1 and 50 accepted, 50.01 refused; unknown category refused.
- Distance formula: same point gives 0, and one degree of latitude gives about 111.19 km.

## 8. Questions for Riya
- Dealer with 3 or more pickups and no rating gets 50 for the rating half. Is that final?
- Riya, 18 Dec 2026: zero dealers shows no BR-22 warning, only the no dealer found flag. Pending the official BR list.
- Duplicate check: weights 7.5 kg and 12.5 kg both round to 10 kg. Two pins 20 metres apart can fall into different 3-decimal buckets. Is this accepted?
- Which step makes sure payment gate and Picked Up to Paid are both checked before Paid is saved?