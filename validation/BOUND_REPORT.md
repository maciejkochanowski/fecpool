# Validation of the detection limit

162 cells: 6 methods x pool sizes (3, 10, 20) x prevalences (0.05, 0.1, 0.3) x thresholds (50, 200, 1000) EPG; 40000 simulated pools per cell and distribution; seed 20261130.
Four standard errors of a simulated share: 0.0100.

| Distribution of EPG among animals | Smallest (simulated - limit) over all cells |
|---|---|
| least favourable (share at the threshold, others 0) | -0.0073 |
| share above the threshold, others 0 | -0.0021 |
| share at the threshold, others just below | +0.0011 |
| zero-inflated gamma (shape 0.5) | +0.0011 |

Least favourable group: largest difference between simulation and limit 0.0073 (the limit is reached, so it cannot be raised without an assumption on the distribution).

Small groups (A. suum, pig faeces, whole chamber; carriers at 200 EPG, others 0):

| Group | Carriers | Pool size | Pools | Limit | Simulated |
|---|---|---|---|---|---|
| 30 | 3 | 5 | 4 | 0.9198 | 0.9207 |
| 20 | 2 | 10 | 2 | 0.8379 | 0.8367 |
| 60 | 6 | 5 | 8 | 0.9938 | 0.9940 |
| 12 | 2 | 3 | 4 | 0.9971 | 0.9970 |

Cells below the limit by more than four standard errors: 0.
Result: PASS
