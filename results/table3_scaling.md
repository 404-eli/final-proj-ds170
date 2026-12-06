### Table 3: scaling with the number of tasks

| tasks | A* status | A* nodes (avg) | A* ms (avg) | UCS status | UCS nodes (avg) | UCS ms (avg) |
|---|---|---|---|---|---|---|
| 2 | ok | 2 | 0.35 | ok | 2 | 0.18 |
| 3 | ok | 3 | 0.39 | ok | 3 | 0.27 |
| 4 | ok | 5 | 0.68 | ok | 5 | 0.42 |
| 5 | ok | 7 | 0.95 | ok | 7 | 0.63 |
| 6 | ok | 10 | 1.26 | ok | 10 | 0.88 |
| 7 | ok | 7220 | 2043.62 | ok | 7220 | 1437.50 |
| 8 | limit hit in 2/3 runs | 33843 | 13672.09 | limit hit in 2/3 runs | 33843 | 9208.98 |

each row averages 3 random weeks (seed 170) of one-session tasks with one random preference each. node limit for this table: 50,000 (a run that reaches it is reported as a limit hit; its nodes and time are those spent before stopping).
