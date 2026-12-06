### Table 2: search on the hand-made weeks

| week | kind | status | A* (cost / nodes / time) | UCS (cost / nodes / time) | DFS (cost / nodes / time) | A* = UCS? |
|---|---|---|---|---|---|---|
| light: gym x2 + study | light | ok | 0 / 3 / 1.46 ms | 0 / 3 / 0.67 ms | 2 / 3 / 0.30 ms | yes |
| light: with class and lab | light | ok | 0 / 4 / 1.98 ms | 0 / 4 / 1.16 ms | 3 / 4 / 0.32 ms | yes |
| light: two-hour study blocks | light | ok | 0 / 3 / 1.03 ms | 0 / 3 / 0.70 ms | 7 / 3 / 0.23 ms | yes |
| packed: 6 copies, 6 hours | packed | ok | 6 / 103 / 1.07 ms | 6 / 160 / 0.98 ms | 6 / 6 / 0.04 ms | yes |
| packed: 6 copies, 9 hours + lab | packed | ok | 4 / 6 / 0.17 ms | 4 / 33 / 0.25 ms | 6 / 6 / 0.05 ms | yes |
| packed: long tasks near 10pm | packed | ok | 3 / 11 / 0.22 ms | 3 / 25 / 0.17 ms | 9 / 3 / 0.03 ms | yes |
| clash: one open morning | clash | ok | 2 / 4 / 0.14 ms | 2 / 4 / 0.04 ms | 3 / 3 / 0.02 ms | yes |
| clash: three tasks, two slots | clash | ok | 1 / 6 / 0.16 ms | 1 / 6 / 0.11 ms | 1 / 3 / 0.03 ms | yes |
| repeated: gym x3 trade-off | repeated | ok | 2 / 6 / 0.13 ms | 2 / 7 / 0.07 ms | 2 / 3 / 0.02 ms | yes |
| repeated: gym x5 of 7 days | repeated | ok | 2 / 5 / 2.30 ms | 2 / 72 / 0.45 ms | 4 / 5 / 0.05 ms | yes |
| repeated: gym x3 + study x2 | repeated | ok | 0 / 5 / 0.30 ms | 0 / 5 / 0.13 ms | 3 / 5 / 0.07 ms | yes |
| re-plan: 'not monday morning' | replan | ok | 4 / 22 / 7.66 ms | 4 / 32 / 7.74 ms | 12 / 3 / 3.61 ms | yes |
| re-plan: 'not wednesday morning' | replan | ok | 4 / 5 / 0.26 ms | 4 / 11 / 0.39 ms | 14 / 5 / 0.06 ms | yes |
| impossible: gym 8 times | impossible | impossible | - / 0 / 0.27 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |
| impossible: one hour, two tasks | impossible | impossible | - / 2 / 0.04 ms | - / 2 / 0.01 ms | - / 2 / 0.01 ms | yes |
| impossible: no 3-hour window | impossible | impossible | - / 0 / 0.02 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |
