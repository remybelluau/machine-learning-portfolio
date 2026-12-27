# Rules of the final test

Written on 27 December 2026, **before** the test year was opened. The commit that contains this file is the proof of the date.
The program is `src/final_test.py`. It refuses to run if the code or this file is not committed, or if the test was already run.

## The test year

1 December 2025 to 30 November 2026, 365 days. Until now, only the format of these TEPCO files was checked (missing or impossible
values). The weather forecasts of this year had not even been downloaded.

Same conditions as in development: forecast at 9:00 the day before, with `known_at_nine`. At the start of each month, the
models are trained again on all the days known at that moment. What is frozen is the recipe, not the trained model:
inputs, settings, limits at 16 and 24°C, 90 days of memory for the intervals.

## What is tested

| Question | Forecast tested | Compared with | Answer is yes if |
|---|---|---|---|
| **1. Main question.** Is the demand model better than the best simple rule? | main model: linear, then LightGBM | last similar day | the 95% interval of the gain is above zero |
| 2. Does the correction for Obon and New Year help? | second candidate: `src/closures.py` | main model | see below |
| 3. Do the intervals of the demand keep their promise? | corrected quantiles, 80% and 95% | the promise | within 3 points, at both levels |
| 4. Is the probability of a very high peak useful? | past errors, alert from 30% | usual frequency | the 95% interval of the gain (Brier score) is above zero |
| 5. Is the solar model better than the best simple rule? | linear model | average of last week | the 95% interval of the gain is above zero |
| 6. Do the solar intervals keep their promise? | corrected quantiles, in daylight | the promise | within 3 points, at both levels |

The linear model and LightGBM used alone are also scored, for information.

**Second candidate.** The headline score is the score of the main model, whatever happens: choosing the best of two after the test
would flatter it. The correction will be used for the daily forecast of step 9 only if it reduces the average error on the 31 or so dates
it touches *and* does not increase the error of the whole year. Its gain is called proven only if its 95% interval is above zero.

## What is not tested

The cost of the errors (notebook 09): the conditions of use of the prices were accepted for December 2024 to November 2025 only.

## Commitments

- One run. The results are published whatever they are.
- No model, setting or rule changes after the result to improve these scores.
- If the program stops because of a technical fault before showing a score, the fault is corrected, committed and described below.
- Anything explored on the test year afterwards is an explanation, not a new score.

## What to expect

On the development year the main model had an average error of 915 MW (2.8%). A slightly worse result would be normal: some choices
were made on that year. One reason could make it better: the model now knows a second winter.

## Rehearsal

The same program was first run on the development year (`--rehearsal`). It gave back every known score: 915 MW for the main model,
921 with the correction, 81% and 96% inside the intervals, 35 very high peaks announced out of 42, 899 MW for the solar output.

## Technical faults

None.
