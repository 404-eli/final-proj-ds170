### Table 3: scaling with the number of tasks

| tasks | A* status | A* nodes (avg) | A* ms (avg) | UCS status | UCS nodes (avg) | UCS ms (avg) |
|---|---|---|---|---|---|---|
| 2 | ok | 2 | 0.79 | ok | 2 | 0.43 |
| 3 | ok | 3 | 1.10 | ok | 3 | 0.67 |
| 4 | ok | 5 | 1.71 | ok | 5 | 1.59 |
| 5 | ok | 7 | 4.67 | ok | 7 | 3.17 |
| 6 | ok | 10 | 6.49 | ok | 10 | 4.36 |
| 7 | ok | 7220 | 13530.64 | ok | 7220 | 4898.19 |
| 8 | limit hit in 2/3 runs | 33843 | 29551.24 | limit hit in 2/3 runs | 33843 | 10822.31 |

each row averages 3 random weeks (seed 170) of one-session tasks with one random preference each. node limit for this table: 50,000 (a run that reaches it is reported as a limit hit; its nodes and time are those spent before stopping).
