# Which extra hours last until the next forecast?

Stage 127 · 31 December 2026 · Exploratory forecast comparison.
Written after the [earlier replay](repeat.md) and an initial look at setup
on the December 31 12 UTC forecast, before counting the transitions below.

## Calendar and selection

Use the archived 62-camp roster and every 00 and 12 UTC cycle from
December 17 at 12 UTC through December 31 at 12 UTC. The last issue
is follow-up only. Verify the frozen set of files, request identities,
units, UTC hours and receipt order. Report missing forecasts separately.
Never skip over a missing cycle. Use no user records or station outcomes.

At each available initial receipt use the [original five-day search](repeat_design.md).
For each of the 32 eligible starts use default comfort, either direction,
100 km direct, free camps, departure tomorrow. Keep all-fee beaches and
waiting one day while retaining five days after departure as separate
sensitivity checks. Count watches, stays, moves, distinct directed routes
and issues with moves. Lock the original move, dates, model points and
preferences. Check the next scheduled issue for the same comparison.
Require receipt by 9 AM on departure day at both ends. Report missing,
late or incomparable follow-ups, and wind warnings separately. Keep
alerts out of the interactive comparison. Do not infer a full-day
decision from a partial day.

## Identical times in both forecasts

For both runs use local hours starting at 9 AM through 4 PM inclusive
on each date and scores at least 80 before rounding. Staying keeps all
hours. For moving, drop the first day's destination hours before setup.
Compare the same local date and clock hour at both camps. Check every
whole setup time from 9 AM through 5 PM. Report 9 AM, noon and 3 PM.
An extra hour is comfortable only if moving. A loss is comfortable only
if staying. Net gain subtracts losses from extra hours.

Count original, retained, newly added and lost extra hours. Check the
intersection by local date and hour. Compare the net gain with the
five-hour minimum in the initial forecast and the next one at the same
setup. Count cases where at least five remain but individual extra
hours changed, including unchanged net gains. As a separate stress test,
remove the longest uninterrupted block of extra hours on a single day.
Count original passes that would then miss five and compare their
next-issue retention to the others. Use only the original forecast to
define the groups. Do not treat overlapping dates, searches, locations
or setups as independent trials.

Check against independent Python calculations and the atlas on the
same inputs. Keep only grouped results public. This measures persistence
of one part of a wind comparison, without actual driving, parking times,
wind observations or evidence for a new decision rule.
