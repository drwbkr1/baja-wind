# How much travel do both forecasts support?

**For free camps starting tomorrow, the earlier forecast allowed a shorter drive in four of ten comparisons where both runs favored moving.** Adding 25 km to the rounded straight-line distance still left all ten above the cutoff. With a later departure, one proposed move still passed at 3 PM in the current forecast but needed earlier setup in the previous one.

[Use the comparison](operations.md#did-the-previous-forecast-agree) · [Grouped counts](summary/agreement.csv) · [Design](agreement_design.md) · [Python exercise](learning.md#95-how-late-can-we-set-up)

## Why the setup time matters

Imagine a five-day drive that would add seven comfortable hours in the earlier forecast and twelve in the new one. The planner needs at least five extra hours. Suppose the first four comfortable hours at the destination start at 9, 10, 11 and noon. The earlier forecast can give up two of those hours. Setting up by 11 AM still works. Arriving at noon leaves just four extra hours, even though the current forecast could still favor the trip.

With setup unknown, **Extra hours** now shows the results for a late and early setup in each run. The summary uses the earlier of the two setup deadlines and the shorter one-way limit. The two limits may come from different forecasts. The road limit uses the full-day Daytime score. Setup changes the number of usable comfortable hours. It does not change the score. A change to one input cannot offset a failure on the other.

## How often did the agreement depend on travel?

We held the dates, starting camp and destination fixed for each move from the [original December replay](repeat.md). The first table compares direct distances and setup by 9 AM. The last three columns describe the moves that passed both runs. They overlap.

| Camp search | Departure | Current moves | Both pass | Setup matters in either run | Previous setup deadline earlier | Previous road limit shorter |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Free | Tomorrow | 16 | 10 | 0 | 0 | 4 |
| Free | Wait one day | 24 | 17 | 3 | 1 | 7 |
| Beach, all fees | Tomorrow | 24 | 15 | 2 | 0 | 5 |
| Beach, all fees | Wait one day | 39 | 26 | 5 | 2 | 11 |

The ten free-camp agreements for tomorrow involve just **three distinct drives and four forecast issues**. The three delayed free-camp agreements sensitive to setup all involve the same drive.

### What changed at 3 PM or after a detour?

Each entry shows the number that passed **both forecasts / current forecast** after the edit. A trip that already failed the earlier forecast can still pass the current one. The final column counts trips that initially passed both, then failed only the earlier forecast after both edits.

| Camp search | Departure | Set up 3 PM | Add 25 km | Both edits | Lost earlier agreement only |
| --- | --- | ---: | ---: | ---: | ---: |
| Free | Tomorrow | 10 / 16 | 10 / 16 | 10 / 16 | 0 |
| Free | Wait one day | 15 / 21 | 17 / 23 | 15 / 21 | 1 |
| Beach, all fees | Tomorrow | 13 / 21 | 14 / 22 | 13 / 21 | 0 |
| Beach, all fees | Wait one day | 22 / 32 | 26 / 37 | 22 / 31 | 1 |

The delayed free and beach scenarios can feature the same trip. Keep the searches separate. A 25 km detour tests sensitivity to a fixed increment. Actual one-way road length and time to set up are unknown. See the [mapped surface comparison](surfaces.md) for a different question about the roads themselves.

The two forecasts come from the same model, cover the same hours and share much of the same weather. Agreement measures consistency. The replay has no observations of wind at the camps, trips taken or comfort after arrival. The atlas retains the current forecast's recommendation. A preview never changes a saved plan.

## What we verified

The study repeats 320 searches per setting over ten middle issues, 32 starting camps and a 100 km radius. Each move has five full local dates from departure, after waiting when requested. The [original study](repeat_design.md) required complete three-issue sequences. For this question we can compare the previous and current runs even if the third arrived after the drive date began. The atlas itself needs only the two consecutive runs. We excluded the December 30 example that motivated this check.

The [browser calculation](agreement_study.js) replayed 103 overlapping move previews and 4,896 input combinations. It checked each setup hour from 9 AM to 5 PM, the direct distance, a 25 km detour and both road limits including the next kilometre where available. The [Python check](agreement_study.py) reconstructed local hours from the original forecast files, tested all possible whole-kilometre distances and reapplied each travel edit. It also checked the original grouped results. The public table includes distinct ordered drives and issue counts. Columns before `scenario` repeat across edits.

Run the synthetic examples with Python and Node from the repository root.

```text
python -S -m unittest discover -s research -p test_agreement.py
node --test research/test_planner.js
```

With the [private December records](repeat.md), a matching local atlas, Playwright Core and Chromium, run the replay and offline interaction checks.

```text
python -S research/agreement_study.py --verify --save
node research/check_repeat.js
```

Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Baja Wind aligned hourly forecasts to local dates, scored wind and gusts, and compared travel assumptions.
