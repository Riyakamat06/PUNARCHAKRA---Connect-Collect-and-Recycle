# Ranking Timing – Engine 4 (Testing)

Run on 18 Dec 2026. Python only. This is NOT the database query time.

## What was measured
- Script: Backend/scripts/benchmark_ranking.py (written by Engine 2).
- It times rank_dealers() for 100, 1,000 and 10,000 dealers.
- Each size runs 5 times and the median is reported.
- The script was run 3 times, one after the other.

## Setup
- Computer: GitHub Codespace, 2 cores. Python 3.14.2.
- Data: synthetic (pretend) dealers from scripts/generate_test_data.py, seed 42. This is not real dealer data.
- Search: 100 kg of metal, search distance 25 km, Monday 7 Dec 2026.
- With this data, only the material and distance filters removed dealers. Capacity could not remove anyone (every dealer holds at least 200 kg). The verification filter does not apply to metal.

## Results (median time in ms)

| Dealers | Eligible | Run 1 | Run 2 | Run 3 |
|---|---|---|---|---|
| 100 | 67 | 0.46 | 0.46 | 0.48 |
| 1,000 | 666 | 3.93 | 3.82 | 3.73 |
| 10,000 | 6,694 | 48.34 | 44.81 | 42.32 |

- The eligible counts are the same in all 3 runs (fixed seed).
- About 67 percent of dealers were eligible at every size, so the sizes are a fair comparison.
- 10 times more dealers gave 7.7 to 8.6 times more time (100 to 1,000) and 11.3 to 12.3 times more time (1,000 to 10,000).
- 100 times more dealers (100 to 10,000) gave 88 to 105 times more time.

## What this means
- The growth is close to a straight line. This is consistent with the O(n) claim of the design. It does not prove it.
- The step from 1,000 to 10,000 dealers was above 10 times in all 3 runs. The cause was not investigated.
- Ranking 10,000 dealers took about 42 to 48 ms on this computer.

## What this does NOT cover
- Database query time with and without indexes (needs Engine 1's MySQL database).
- Other computers. Times depend on the machine.
- Other search settings (e-waste, a different category, a different distance).
- The case "3 or more pickups but no rating". This data never creates it.