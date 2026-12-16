# What could one missed forecast check change?

**December 16, 2026 UTC · Exploratory follow-up.** The [original replay](warning_study.md) found 9 three-day and 64 five-day plans with a first warning. We know the later checks on those plans, including one five-day warning on the final check. Record the following comparison before calculating its results. This is a stress test on the same sample.

## Question and comparison

Use the [same inputs, fixed plans, tests and times](warning_design.md). Keep all 23 origins, eight 2026 weeks, 96 forecast issues and both stay lengths. In the regular schedule the atlas opens at each issue plus ten hours. Skip **just the first check that would have raised a warning** for each affected plan. This is a deliberate choice with hindsight, not a proposed checking strategy or a probability of losing connectivity. No new forecasts, observations or thresholds.

Assume no attempt to download at that check. Test the retained issue at age 22 hours, the 24-hour cutoff and the next available issue at the usual opening time. A failed refresh has separate rules. Never treat the retained file as a new forecast. Resume with the original decision, its last checked issue and no warning from the missed check. Stop before the scheduled review. Verify that skipping an earlier uneventful check cannot change the first warning by comparing the same first detection from the original saved decision.

## Counting

- Count each warned plan once per length, separately reporting all plans and those with no later scheduled check. The primary measure is how many warned plans with follow-up still receive a **first warning strictly before the first affected hour of the original warning**. Separate a first warning at or after onset, no further warning, and right censoring. Also count how many original checks had positive notice.
- Split early recoveries by whether that first displayed interval covers exactly the same hours with the same test, overlaps in hours, or concerns entirely different hours. Also report the number of plans that regain any warning on the very next check. A different window is not recovery of the original event.
- Show counts by week and distinct planned forecast point and week for the primary measure. Check the first subsequent detection against a separate Python scan of raw hourly values. Do not pool lengths or treat plans as independent. Keep coordinates, plan data and raw responses private.

This tests information available in a simulation. It cannot establish the weather, the real time of publication, whether a notification was seen, the value of moving or the effectiveness of a particular interface.
