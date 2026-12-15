# Could reporting precision change which model wins?

**December 15, 2026 UTC · Follow-up design.** We already know the [La Paz comparison](shared_cell.md), including the 20 airport zeros, three SMN zeros, high frequency of eight-knot reports and direction of threshold splits. Fix the following checks before retrieving METAR text or calculating new ranges. This is an exploratory audit of one previously selected pair. Do not change the [winter protocol](protocol.md), operational advice, schedule or archive.

## Check the observations

Use the original 168 test targets, 151 scheduled matches and 95 same-minute matches from November 9–29. Keep the original predictions for all five methods. Confirm source and code digests, archived station identities and holds, paired timestamps and speeds. Request only the routine MMLP observations from the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?help) for these three UTC weeks, including METAR text, speed, direction and gust fields. Save the receipt and bytes privately. This is a second retrieval from the same provider.

Check the station, UTC day and minute, knot units and primary wind group at the front of each report. Compare to both the accompanying numeric fields and the earlier download. Keep variable bearings distinct from calm. Do not take wind from remarks or infer gusts from missing fields. Count missing, invalid, conflicting or changed reports and retain the original denominator. Use only unambiguous matched primary speeds for the range analysis. Disclose any losses or discrepancies before interpreting a result. Do not repair the archive.

## Which wind differences could disappear?

Consider three representations of each verified airport speed. Use the code itself, then plus or minus half a knot with a floor at zero as in the previous study. Finally use the [Mexican aviation reporting guidance](https://dof.gob.mx/2022/SICT/co-av-20-3-07-r4.pdf#page=70) as a scenario. Use 0 to 1 knot for a calm code. For positive codes use the nearest whole knot with a 1-knot floor. Include limiting endpoints conservatively. Multiply by 1.852 and divide by 1.609344 to obtain mph. Treat the SMN report in km/h as fixed for each comparison. These are conditional ranges for the reported quantities. They cannot bound instrument, siting or weather errors.

Measure how many original orderings, gaps of at least 2 mph and opposite sides of 9 mph persist **in the same direction throughout** each range. Also report how many could reach each threshold in either direction. Keep both clocks and the original three-day rules. Use all 24 predictions and average paired observations within day then equally across the three days. Do not count a missing window as a tie. No duration or gust claims.

## Which forecast comparisons survive?

The target is still airport minus SMN speed. Evaluate mean absolute gap error, comparing the geographic model, opposite bearing check, local constant and hourly gap to predicting zero. Also compare the local hourly gap to the local constant. At each target compute the smallest and largest **paired difference in absolute error** over the possible reported gaps. Both methods must face the very same hypothetical gap. Evaluate both ends and both predictions clipped to the interval. Average the extrema across targets, allowing separate choices at each. Repeat for disjoint three-day windows. No parameter changes, refitting or selection among methods.

As a separate timing stress test, compare the selected SMN reading to the ten-minute marks immediately before and after it. Require all three usable and apply each shift uniformly across the common subset. Keep the original airport report, nominal forecast and clock membership fixed. Compare each shifted series under the reporting guidance scenario. Do not choose a mark using a wind value. Check both the individual clocks and joint persistence of hourly threshold differences across these three marks. This deliberately changes the SMN observation time. It cannot establish when either instrument averaged its readings.

Keep all individual readings, profiles and source files private. Publish only aggregate results, methods, synthetic tests and a learning exercise. No claim that this design was independently registered.
