### Table 1: parser vs keyword baseline

| parser | sentences fully correct | rules extracted correctly | reject sentences correctly rejected |
|---|---|---|---|
| my parser | 29/29 (100%) | 36/36 (100%) | 12/12 (100%) |
| keyword baseline | 22/29 (76%) | 29/36 (81%) | 4/12 (33%) |

sentences: 29 to parse, 12 that must be rejected. the baseline never raises an error, so it counts as rejecting a sentence only when it returns no rules.

my parser got these wrong:
- none

keyword baseline got these wrong:
- "move gym to tuesday 12pm"
- "gym move to tuesday 12 pm"
- "move study group to friday morning"
- "gym 3 times, move gym to sunday 9pm"
- "no-bake dessert preferably evenings"
- "free-weights 2 times"
- "not-for-profit meeting for 2 hours"
- "gym 3" (should be rejected)
- "gym, , study" (should be rejected)
- "9pm" (should be rejected)
- "nothing monday tuesday" (should be rejected)
- "move gym to tuesday" (should be rejected)
- "move gym tuesday 12pm" (should be rejected)
- "move gym to weekdays 12pm" (should be rejected)
- "move gym to tuesday 6am" (should be rejected)
