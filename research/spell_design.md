# Can we anticipate the first windier stretch?

Exploratory specification, December 15, 2026 UTC. Set before computing the new autumn event counts. We already know the [speed and ranking results](exposure.md), the [within-hour study](sampling.md), station gaps and today's campsite forecast patterns. The dates and the sites are reused development data. This work leaves the [winter protocol](protocol.md), relocation thresholds and alert rules alone.

## Event and samples

The product question is whether averaging five days can hide consecutive uncomfortable hours. At the default settings, sustained wind above 9 mph alone pushes an hourly score below 80. Gusts can do so at lower speeds. No comparable gust measurement window has been established. In this study use only sustained speeds and the first two successive hourly targets **strictly above 9 mph** on a single date. Count a longer spell once at its start. Never join evenings to mornings. This is a pattern in sampled reports, not proof of two continuous hours of wind.

Use all six frozen autumn stations. Check the pilot receipts, station holds, geography, distinct land points, timestamps, units and saved model predictions as in the sampling study. Use the November 9, 16 and 23, 2026 Monday 00 UTC issues, Tuesday through Saturday (the next five complete dates), 16 through 23 UTC each day. This is the station benchmark clock. It can differ from the atlas local clock. Predict the start separately on each date and also the first start across each five-date window. Do not use issue time as retrieval time.

## Comparators and missingness

Keep the saved predictions from four October training weeks, a one-week gap and the three November issues. Compare land IFS, direction alone and direction plus geographic exposure trained in the opposite region. Keep the local speed offset and local hourly mean separate because they require measurements at the target. Add a constant no-event forecast. No new fit or threshold search. Repeat the main counts with the existing Cabo Pulmo omission and corresponding refits.

Use the four reference definitions below on a fixed set of dates for each comparison. Require all eight hourly targets for a date and all five complete dates for a stay. Never infer a missing report from its neighbors. Require every forecast before checking observation coverage.

- Primary reference is the minute-zero reading. Keep all complete nominal dates.
- For a sampling check use only dates with every minute-zero and every forward six-reading group available. Compare minute zero on this subset with a strict majority above 9 mph at minutes 00, 10, 20, 30, 40 and 50.
- As a stricter check require all six above 9 mph on that same subset. Treat these as sensitivity checks. They cannot settle the effective averaging interval.

## Reporting

For each method give possible and usable counts, observed events, forecast events, both, misses, false calls, correct absences, exact starts and starts within one hour on the same date. For five dates also count starts on the right date, earlier dates and later dates. Count the first onset only, regardless of later spells. Compare raw predictions with and without a mean-speed screen by reporting how often mean speed at or below 9 mph still includes a predicted spell and how often an observed spell occurs in those windows.

Report full and reduced panels. Show the primary full panel by sector and issue week. Compare direction and geography on the same dates, counting gains and losses of a correctly timed event and of false calls. Keep individual records private. Do not infer independent trials across sites, a general model improvement, campsite accuracy or relocation value from these descriptive counts.
