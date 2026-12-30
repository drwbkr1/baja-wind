# How much depends on the hours between model steps?

Exploratory plan, December 30, 2026 UTC. We know the prior [gust check](gust_timing.md), the earlier five-day results and the [published IFS schedule](https://open-meteo.com/en/docs/ecmwf-api). Record this plan before counting differences in the archive. We have no raw GRIB step ranges or record of the provider version deployed for each file.

## Inputs

Use the 25 scheduled campsite issues and frozen 62-site roster of the [December replay](repeat_design.md). Use each complete issue independently. Preserve missing slots, exact requests and receipt clocks. Work in UTC leads from initialization. For these 00 and 12 UTC runs, mark every hour through 90, every third through 144, then every sixth as scheduled steps. Exclude any incomplete gap at the far end. No station reports, saved plans, new downloads or winter outcomes.

## Does the spacing show up in the supplied gusts?

Compare each intermediate value with two reconstructions from the returned gust samples at scheduled steps. Use a straight line and a cubic Hermite curve with centered slopes, clipped at zero. Use only gaps with four equally spaced scheduled points surrounding the gap. Keep 3 and 6 hour spacing separate. As a control repeat on the initial hourly portion using the same strides from hour 6 through 90. Here we deliberately withhold reported hours inside each gap. Report sample counts, mean absolute difference in km/h, fraction within 0.5 km/h and fraction outside the range of the two bracketing values. Count each model point once per issue. Reconstruction is a check on spacing, without establishing native gust duration, deployed software or wind accuracy.

## Do the choices change?

At receipt, keep the next five full local days and separately the next seven. Check all 32 eligible starts. Use the default comfort settings, either direction, 100 km direct, free camps, no setup time and no delay. Recompute the same decisions with linear gusts between scheduled steps. Then also linearly interpolate the wind vector using the supplied speed and direction at the scheduled steps. Retain the original values at the steps. Use full precision for the replacements. No direction adjustment enters the scores. Check that all evaluated hours are bracketed. Rebuild the date alignment, scores, candidates and move decisions independently.

Report counts of switches across the 80 threshold and changes in the earliest longest daytime stretch per date, once per eligible model point and local clock per issue. Keep five and seven days separate. Count original stays, watches, moves, new and lost moves and changes of destination. Report results by issue and pooled. Repeated locations, dates and overlapping forecasts preclude independent-event claims. This tests sensitivity to a processing choice. It cannot validate either interpolation or justify changing the planner.
