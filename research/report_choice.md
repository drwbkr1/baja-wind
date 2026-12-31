# Can the timing of a wind check-in change the answer?

**Stage 126 · 31 December 2026 · Retrospective sensitivity analysis**

With all the usable comparisons, the destination averaged **1.8 fewer
calm hours per 40**. If a windy hour at home made a check-in four times
as likely, the destination appeared to offer **7.0 more**. We changed
only which hours received the most weight.

![Mean change in calm hours per 40 was minus 1.8 for all matches and uniform sampling, minus 8.3 for calm triggers, plus 7.0 for windy triggers and plus 0.6 for windy forecast triggers.](summary/report_choice.svg)

There is a simple reason for the reversal. When the home airport is windy,
a move can gain a calm hour or make no difference. It cannot lose a calm
hour. Sampling mostly at those moments leaves out many opportunities to
see the cost of moving.

**In the van**, pick some daytime check-in times before looking at the
wind. An unusually gusty moment is still worth recording. Use the optional
[Why now?](operations.md#wind-check-ins) question to distinguish the two.
A single camp log cannot tell us what happened at the other camp.

[Design](report_choice_design.md) · [Python exercise](learning.md#126-how-often-does-a-short-log-disagree) ·
[Rates](summary/choice_rates.csv) · [Errors](summary/choice_errors.csv) ·
[Appointments](summary/choice_appointments.csv)

## What changed in the comparison?

We reused [six airports and three November windows](airport_turns.md).
Each of four pairs had a home airport chosen by its October advantage
in hours at or below **9 mph**. We kept Tuesday through Saturday,
09 to 16 local starts. A usable report had to be the unique nearest
within 20 minutes of its target and include a speed. Both reports
in a pair had to be within five minutes of each other. That left
**299 of 480** planned comparisons.

For each pair and week, give qualifying hours at the destination +1
and qualifying hours at home −1. Hours when both qualify or neither
qualifies contribute zero. Divide the weighted sum by the total weight
of matched hours and multiply by 40. Average the 12 resulting rates equally.
Shared airports and overlapping weather make these comparisons dependent.

| What favors a report at home? | Expected reports out of 299 | Mean change per 40 | Windows reaching +5 | Newly above / newly below |
|---|---:|---:|---:|---:|
| Use every match | 299 | −1.82 | 3 | 0 / 0 |
| Equal chance, 50% | 149.5 | −1.82 | 3 | 0 / 0 |
| Measured speed ≤9 mph | 181.0 | −8.34 | 1 | 0 / 2 |
| Measured speed >9 mph | 118.0 | +6.95 | 5 | 2 / 0 |
| Raw forecast >9 mph | 110.2 | +0.56 | 4 | 1 / 0 |

The last three rules use an 80% chance when favored and 20% otherwise.
These are illustrative choices. The rates divide expected totals, as if
we could repeat the same calendar many times. The actual diary of a
traveler could be much shorter and more variable.

**The five-hour cutoff here is a research comparison.** With the full
calendar, every missing pair can cost or gain an hour. Keeping the original
bounds, three windows fell below five hours and nine remained unresolved.
None guaranteed five extra hours. The atlas still uses its separate
comfort, gust, travel and setup rules.

## Which forecast looks more accurate?

Here we use each of **703 available single-airport hours out of 720** once
before applying weights. Every method sees the same hours under a given rule.
The table gives mean absolute speed errors in mph. Lower is better.

| Reporting rule | Raw IFS | Site correction | Local hourly mean | Transfer using time and speed | Transfer adding direction |
|---|---:|---:|---:|---:|---:|
| All available | 3.76 | 3.55 | 3.60 | 3.58 | 3.58 |
| Equal chance | 3.76 | 3.55 | 3.60 | 3.58 | 3.58 |
| Favor calm | 3.28 | 3.73 | 3.56 | 3.79 | 3.54 |
| Favor windy | 4.35 | 3.34 | 3.63 | 3.32 | 3.62 |
| Favor a windy forecast | 3.87 | 3.88 | 3.97 | 3.89 | 3.87 |

The October site correction looked slightly better than raw IFS overall.
When calm hours were favored, raw IFS looked better by 0.46 mph. The mean
signed error for raw IFS shifted from −0.98 mph overall to +0.36 mph with
calm weighting and −2.61 mph with windy weighting. A negative error means
the forecast was lower than the report. We left every October fit unchanged.
The [models](airport_turns.md#what-changes-with-the-predictor) include
site history and two ridge regressions trained in the opposite region.
No model was selected for deployment.

## What if I plan one time each day?

We enumerated the eight possible daytime hours on each of five days.
A missing pair stays missing. Schedules with no usable pairs have no
classification. For the others we compared the rate from the scheduled
matches to the rate from all matches in that same window.

| Plan | Schedules across 12 windows | No matches | All five matched | Different side of +5 among nonempty schedules |
|---|---:|---:|---:|---:|
| Choose independently each day | 393,216 | 8,193 | 53,415 (13.6%) | 71,499 / 385,023 (18.6%) |
| Same hour each day | 96 | 5 | 15 (15.6%) | 17 / 91 (18.7%) |

Even with five successful matches, 5,490 of 53,415 schedules in the first
row disagreed. One net gain among five matches already scales to eight
hours per 40. Sparse readings are useful context but give a coarse estimate.
The fixed schedules are a subset of the first row. These are hypothetical
schedules over 12 windows, with no extra independent weather samples.

## Limits and reproduction

We already knew the earlier airport results before specifying this
[analysis](report_choice_design.md). None of the four pairs passed the
coastal screen at both ends. Airport reports may contribute to forecast
inputs. They cannot establish wind at a sheltered pitch, subjective
comfort, reporting behavior, or a drive's value. Check-ins have no
denominator of missed opportunities. No personal logs or winter outcomes
were used.

From the public checkout run `python -S research/report_choice_chart.py --verify`
and `python -S -m unittest discover -s research -p test_report_choice.py`.
In the appointment CSV, `above` includes equality and `empty` has zero
matches. In the rates CSV, `above` uses the available-hour rate while
`supported`, `below` and `unresolved` retain the full-calendar bounds.

With the original private inputs, frozen replay and scientific environment,
run `python research/report_choice.py --verify`. Add `--save` for an
immutable private replay. The driver rebuilds all seven issues, fits
and predictions and compares them to the earlier replay before applying
weights. Separate calculations by repeating rows and enumerating every
schedule reproduced the published results.

Derived from retrospective ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api)
under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) and airport
reports via the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS).
We converted speeds to mph, aligned timestamps and calculated weighted
errors, rates and schedule counts.
