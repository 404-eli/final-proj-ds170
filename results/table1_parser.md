### Table 1: parser vs keyword baseline

| parser | sentences fully correct | rules extracted correctly | reject sentences correctly rejected |
|---|---|---|---|
| my parser | 43/43 (100%) | 51/51 (100%) | 21/21 (100%) |
| keyword baseline | 27/43 (63%) | 35/51 (69%) | 6/21 (29%) |

sentences: 43 to parse, 21 that must be rejected. the baseline never raises an error, so it counts as rejecting a sentence only when it returns no rules.

my parser got these wrong:
- none

keyword baseline got these wrong:
- "i have geometry class on monday at 9am, for 2 hours"
- "gym 3 times, for 2 hours"
- "not tuesday 3pm"
- "move gym to tuesday 12pm"
- "gym move to tuesday 12 pm"
- "move study group to friday morning"
- "gym 3 times, move gym to sunday 9pm"
- "move geometry class from monday 9am to tuesday 3pm"
- "move geometry class from monday 9am to tuesday 3pm for 3 hours"
- "move geometry class from monday 9am to tuesday 3pm, for 3 hours"
- "move gym from friday 7am to friday 5pm"
- "Move Org Meeting From Fri 3 PM To Sat 12 pm"
- "gym 3 times, move gym from monday 7am to sunday 9pm"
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
- "move geometry class tuesday 3pm" (should be rejected)
- "move geometry class from monday 9am to tuesday" (should be rejected)
- "move geometry class from monday to tuesday 3pm" (should be rejected)
- "move gym from monday 9am to tuesday 5am" (should be rejected)
- "move gym from monday 9am to friday 9pm for 2 hours" (should be rejected)
- "move gym from weekdays 9am to tuesday 3pm" (should be rejected)
- "gym move from monday 9am to tuesday 3pm" (should be rejected)
