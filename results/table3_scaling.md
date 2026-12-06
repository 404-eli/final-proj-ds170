### Table 3: scaling with the number of tasks

| tasks | A* status | A* nodes (avg) | A* ms (avg) | UCS status | UCS nodes (avg) | UCS ms (avg) |
|---|---|---|---|---|---|---|
| 2 | ok | 2 | 0.36 | ok | 2 | 0.22 |
| 3 | ok | 3 | 0.52 | ok | 3 | 0.35 |
| 4 | ok | 5 | 0.62 | ok | 5 | 0.43 |
| 5 | ok | 7 | 1.04 | ok | 7 | 0.64 |
| 6 | ok | 10 | 1.27 | ok | 10 | 0.88 |
| 7 | ok | 7220 | 2207.14 | ok | 7220 | 1532.21 |
| 8 | limit hit in 2/3 runs | 33843 | 15287.17 | limit hit in 2/3 runs | 33843 | 11549.92 |

each row averages 3 random weeks (seed 170) of one-session tasks with one random preference each. node limit for this table: 50,000 (a run that reaches it is reported as a limit hit; its nodes and time are those spent before stopping).
