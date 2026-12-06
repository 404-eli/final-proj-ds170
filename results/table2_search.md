### Table 2: search on the hand-made weeks

| week | kind | status | A* (cost / nodes / time) | UCS (cost / nodes / time) | DFS (cost / nodes / time) | A* = UCS? |
|---|---|---|---|---|---|---|
| light: gym x2 + study | light | ok | 0 / 3 / 0.98 ms | 0 / 3 / 0.48 ms | 2 / 3 / 0.21 ms | yes |
| light: with class and lab | light | ok | 0 / 4 / 0.53 ms | 0 / 4 / 0.32 ms | 3 / 4 / 0.14 ms | yes |
| light: two-hour study blocks | light | ok | 0 / 3 / 0.36 ms | 0 / 3 / 0.24 ms | 7 / 3 / 0.10 ms | yes |
| packed: 6 copies, 6 hours | packed | ok | 6 / 103 / 0.39 ms | 6 / 160 / 0.38 ms | 6 / 6 / 0.02 ms | yes |
| packed: 6 copies, 9 hours + lab | packed | ok | 4 / 6 / 0.07 ms | 4 / 33 / 0.10 ms | 6 / 6 / 0.02 ms | yes |
| packed: long tasks near 10pm | packed | ok | 3 / 11 / 0.09 ms | 3 / 25 / 0.07 ms | 9 / 3 / 0.01 ms | yes |
| clash: one open morning | clash | ok | 2 / 4 / 0.04 ms | 2 / 4 / 0.02 ms | 3 / 3 / 0.01 ms | yes |
| clash: three tasks, two slots | clash | ok | 1 / 6 / 0.06 ms | 1 / 6 / 0.04 ms | 1 / 3 / 0.01 ms | yes |
| repeated: gym x3 trade-off | repeated | ok | 2 / 6 / 0.05 ms | 2 / 7 / 0.03 ms | 2 / 3 / 0.01 ms | yes |
| repeated: gym x5 of 7 days | repeated | ok | 2 / 5 / 0.07 ms | 2 / 72 / 0.19 ms | 4 / 5 / 0.02 ms | yes |
| repeated: gym x3 + study x2 | repeated | ok | 0 / 5 / 0.10 ms | 0 / 5 / 0.05 ms | 3 / 5 / 0.03 ms | yes |
| re-plan: 'not monday morning' | replan | ok | 4 / 22 / 1.86 ms | 4 / 32 / 1.52 ms | 12 / 3 / 0.10 ms | yes |
| re-plan: 'not wednesday morning' | replan | ok | 4 / 5 / 0.09 ms | 4 / 11 / 0.07 ms | 14 / 5 / 0.03 ms | yes |
| move: fixed lab onto a gym session | move | ok | 7 / 4 / 0.05 ms | 7 / 15 / 0.16 ms | 7 / 4 / 0.03 ms | yes |
| move: one gym session, same order | move | ok | 8 / 4 / 0.07 ms | 8 / 9 / 0.04 ms | 12 / 4 / 0.02 ms | yes |
| move: first gym session past another | move | ok | 9 / 4 / 0.05 ms | 9 / 11 / 0.03 ms | 15 / 4 / 0.01 ms | yes |
| impossible: gym 8 times | impossible | impossible | - / 0 / 0.13 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |
| impossible: one hour, two tasks | impossible | impossible | - / 2 / 0.03 ms | - / 2 / 0.00 ms | - / 2 / 0.00 ms | yes |
| impossible: no 3-hour window | impossible | impossible | - / 0 / 0.01 ms | - / 0 / 0.00 ms | - / 0 / 0.00 ms | yes |
