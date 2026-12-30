# Do two forecast hours hold together at the station?

December 30, 2026 UTC. Fix this exploratory comparison before computing new event labels, fits or counts. We know the [hourly study](local_hours.md), the [within-hour counts](sampling.md) and the [atlas replay](stretches.md). The opportunity to schedule a two-hour outing is a new outcome on familiar data. Keep the operational planner, reserved location and [winter protocol](protocol.md) separate.

## Question and observations

Use the frozen [local hours panel and checks](local_hours_design.md) without downloading anything. Six stations, four pairs, Monday 00 UTC runs and the next five local dates, 9 AM to 5 PM. Fit only on October 5, 12, 19 and 26. Exclude November 2. Report all five development issues from November 9 through December 7 by issue and sector with the last two issues pooled as the primary comparison and the earlier three separately. These are retrospective forecasts with their original receipt times. Never infer what was available live.

Consider seven two-hour windows starting on the hour each day. A success requires all 12 scheduled ten-minute reports at or below 9 mph, including exactly 9. A single higher report rules it out. With an unknown report and no observed excess, keep both possible outcomes. Reject duplicate minutes. Fit and score probabilities only on complete windows. For choices use the bounds on all days. Count hours and date boundaries separately at each station. No gusts, nights or measurements at camps. This strict sustained-speed proxy cannot establish continuous calm, instrument timing or independence from assimilation.

## Predicting a particular time

The primary model contrast is adding upwind exposure to a direction model for the two-hour event. Score mean squared probability error (Brier) once per complete station window. Windows overlap and stations share weather. Do not treat windows as independent replicates or choose a threshold from these data.

- Compare a hard raw IFS screen requiring both hourly speeds at most 9 mph and the donor region's October event frequency by local start hour.
- Fit ridge logistic models to the binary event in the opposite region. Reuse training-only standardization, solver and penalty of 0.01 from the hourly study. Use maximum forecast speed first, then add local start-hour indicators and lead day. Add the mean of the two east and north components. Next add the mean speed-weighted upwind horizon and sea anomalies over those two hours. As a diagnostic reverse the exposure bearings, keeping the forecast components. Refit without Cabo Pulmo as a donor only. Preserve all targets.
- Compare two references that require local history. Use the target's own October event frequency by start hour and the original hourly study's local speed offset followed by the two-hour screen. Use at least ten complete examples per donor station on average for each start hour and ten per hour at each local reference.
- Bind the entire prediction set, daily selections and paired decisions before attaching later station reports. Keep observations and measured directions out of predictors.

## Timing and moving

For each full station day choose the first two hours of the earliest longest qualifying raw stretch. Check separately whether the entire advertised stretch held. As a timing baseline also try the earliest qualifying pair with the lowest maximum forecast speed. Apply the longest rule to the local offset. For probabilities choose the highest value at or above 0.5, earliest on a tie. Without a qualifying window offer no time. Count definite successes, failures and unknowns for the chosen pair. Count cases where a failed pair still had a successful window elsewhere on the date. Among complete failed choices, count those where both top-of-hour reports passed. Avoid counting the same station more than once because of pairing.

Compare staying against moving across the four station pairs in both directions. Use noon setup on day one, with 9 AM and 3 PM as sensitivities. Staying keeps the full first date. A day qualifies if any allowed window qualifies. Count each date once. An illustrative move requires at least one additional qualifying day. This measures a flexible daily opportunity, irrespective of exact timing. Include always stay and always switch. Bound observed net days by combining the destination minimum with the origin maximum and vice versa. Report definite hits, definite shortfalls, unresolved calls, losses, missed definite gains and average days over staying across all starts. Count opportunities lost to setup using the same forecasts and dates. Keep setup times, methods and donor sets separate. Never convert this check into an automatic trip rule or campsite probability.
