# Could we have noticed the reporting gap sooner?

Stage 135 · December 31, 2026 UTC · Retrospective operations check.
The [December gap](station_delay.md), the latest timestamps seen at
the two destination references and the existing December 18 flag
are known. The dates and number of collector runs are also known.
Fix these comparisons before counting outcomes. This is a check of
one known episode against other downloads, with no held-out claim.

## Denominator and clocks

Take the seven accepted station files for each of the six core SMN
stations from December 14–20. All files, observations and collection
records must precede December 21 at 00 UTC. Verify the frozen catalog,
identities, holds, timestamps, source files, recorded metadata and
the 30 collection attempts with reports. Use the two previously
identified destination references separately, then the remaining
four as a group. Count each station download once, even if several
routes use it or the collector retries a forecast. Do not replace a
missing file or infer a launch from a scheduled time.

For each accepted file, compare the latest unconflicted report time
in **that file** with the actual retrieval time. An exact six-hour
delay stays inside the limit. Use six hours as the main threshold
because that is one nominal collection interval. Compare strict
three-, twelve- and twenty-four-hour cutoffs. Separately ask whether
the latest report failed to advance over the preceding accepted
file at the same station. Include the first receipt in timing and
mark its advance unknown. Keep missing metadata, empty files, future
reports and conflicting clocks separate from measured delays.

The current rule checks the availability of wind speeds.
Use the recorded operational status at the first completed check
containing each new file. Reconstruct these states from the files
available then. Retain all subsequent checks for verifying the first
flag but never count retries as additional downloads. Show when the
new signal would first have been visible at a completed check, the
delay to the existing flag, and whether the report advanced that
day. The first two rounds of downloads predate the available run
history. Do not backdate a notification to a download time.

## Follow-up

For each receipt, take six consecutive one-hour intervals starting
at the next whole UTC hour, skipping the partial hour of retrieval.
Require a subsequent file for that station received at or after
the end of the last interval and before the cutoff. Without that
follow-up label the window unresolved, even if it appears empty.
Count hours with at least one usable speed anywhere in the hour.
Use the last copy received before cutoff for each timestamp. Reject
an ambiguous latest copy, a timestamp first received before it
occurred and multiple timestamps in one printed minute. A valid zero
counts. Check every original copy. Use only availability for this
comparison.

Group windows into zero, one to five, all six and unresolved. Report
both signals and misses for each rule, with and without the known
gap station. Count the number of distinct stations affected. Show
whether a signal appears before the first existing warning on the
known episode, separating the onset from repeats after detection.
Compare the six-hour rule against no advance, the 24-hour status and
their overlap. Flagged windows with full follow-up coverage are
potential nuisance warnings. No reports in the archive cannot prove
an instrument failed. Consecutive windows may overlap or cover the
same outage. Do not infer population rates or select a threshold
by its performance here.

Keep this diagnostic advisory and read-only. Preserve the request
schedule, operational flags, exit codes, atlas, saved decisions and
winter evaluation. No new observations, location hold changes,
forecast errors, reserved station reports or private trip details.
Publish grouped counts and elapsed durations only.
