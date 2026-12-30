# Does the difference in upwind water help explain forecast error?

**December 30, 2026 UTC.** Exploratory reuse of the [local hours study](local_hours_design.md). Specify this feature and comparisons before computing its results. We already know the development outcomes and earlier models. This is an internal analysis plan, with no claim of independent registration or new validation. Leave winter, Ensenada and personal observations out.

## Two locations per forecast

At the requested coordinate and the returned IFS point, repeat the [shoreline sampling](exposure.md) using the same full resolution GSHHG level 1 land geometry. For each of 16 wind **from** bearings measure the fraction of samples on mapped ocean at the sector center and ±7.5°, every 250 m through 10 km (120 samples). A positive difference means more water upwind of the requested point. These are equally weighted samples along rays. They cannot identify the model's land mask, local shelter, uninterrupted fetch or actual wind. Check the station fractions against the original profiles and check ray locations independently.

Separately describe the private atlas snapshot using all pins with a returned point. Count pins and distinct returned points represented by at least one pin with a strong contrast in **any** sector (one share ≥75% and the other ≤25%). Also check adjacent sectors agreeing in sign and meeting both limits, and repeat the any-sector count using just 5 km. These are descriptive cutoffs. They do not measure frequency, risk or accuracy. Include approximate and apparently offshore pins with a caveat. Show the forecast sector for the selected hour only. Never change a score, ranking or recommendation.

## Fixed comparisons

Reuse the six public stations, identical cells and four pairs, local clocks, report checks, training rules and baselines in the previous design. Fit only October 5–26 Monday issues from the opposite region, skipping November 2. Use all five previously examined Monday issues November 9 through December 7 together for the main comparison. Report each week, the first three and last two, and each region. Repeat without Cabo Pulmo as donor. No tuning or replacement dates.

Add one feature to the direction logistic model with its original ridge penalty of 0.01. Multiply IFS speed in mph by the signed fraction difference (station minus returned point) for the nearest forecast sector. As a control rotate only this new feature by 180°. Keep the clock, direction, station geography, raw threshold, regional and local reference models. Fit and predict before joining evaluation observations.

Compare Brier scores per scheduled reading over complete six-reading hours for wind ≤9 mph, Tuesday through Saturday 9 AM to 5 PM local. Lower is better. Compare with direction first, then check against simpler baselines. For each ordered trip, call a switch at five additional equivalent hours after noon setup. Check 9 AM and 3 PM too. Use the original missing-report bounds, report calls, definite gains meeting the threshold, shortfalls, unresolved calls and missed opportunities, and include always staying and always switching. Shared stations and weeks make these dependent cases. Neither individual readings nor trips are independent replicates. No promotion to the app from this sample.
