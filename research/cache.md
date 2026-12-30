# What did the campsite cache miss?

**The original archive missed nine of 25 expected campsite forecasts.** Later downloads restored the model data for research. They cannot tell us what a camper would have seen during the gaps. The [live replay](repeat.md) still uses only 16 original forecasts and the same ten complete sequences of three runs.

[Check the cache](operations.md#missing-campsite-forecasts) · [Explore the counts in Python](learning.md#65-what-did-the-cache-miss) · [Coverage](summary/cache_coverage.csv) · [Changes](summary/cache_changes.csv)

## Two kinds of gap

![Seven gaps in coverage, the longest running from December 23 to late December 26 UTC](summary/cache_timeline.svg)

**Forecast files.** The expected runs were initialized every 12 hours from December 17 at 12 UTC to December 29 at 12 UTC, 2026. All nine missing runs fell in windows without a recorded station collection start. We checked from six hours after each initialization until the next campsite run became eligible, 18 hours after initialization. The station archive obtained all nine corresponding station forecasts later. That archive has a separate queue. Its receipts cannot replace the campsite files. We cannot establish why the collection starts were missing.

**Time without a fresh forecast.** The first run became eligible on December 17 at 18 UTC. The last receipt arrived on December 29 at 22:38:32 UTC. We counted a forecast as available from receipt of its final batch until 24 hours after initialization. Overlapping intervals count once. The cache left seven gaps totaling 126 hours and 14 minutes out of about 293 hours. That includes the first 75 minutes waiting for the initial receipt. The longest gap ran from December 23 at 00 UTC until December 26 at 23:14:31 UTC.

A file can arrive on the correct cycle and still leave a gap. For instance, the prior file expired at noon UTC on December 22 and the next file arrived at 17:29 UTC. These intervals measure the best coverage the cache could provide. A failed update or a device that never reloaded the file could leave the user without a current comparison for longer.

## Did missing runs change the picture?

We compared each pair of successive runs over the same five local dates. Each pair covered 29 distinct forecast points and local clocks among 32 eligible camps. A **sharp drop** means at least one daily Daytime score fell by 20 or more points to below 60. Each five-day window counts at most once.

| Inputs | Pairs | Five-day windows | Mean absolute change in Daytime score | Mean absolute change in comfortable hours | Windows with a sharp drop |
| --- | ---: | ---: | ---: | ---: | ---: |
| Two original files | 13 | 377 | 4.07 | 2.98 | 82 (21.8%) |
| At least one later retrieval | 11 | 319 | 4.02 | 3.22 | 46 (14.4%) |
| All pairs | 24 | 696 | 4.05 | 3.09 | 128 (18.4%) |

The average five-day score changed by about four points in both groups. Daily declines were less frequent in the recovered group for both later initialization times. For 00 UTC, the counts were 50 of 203 original windows and 25 of 145 recovered windows. For 12 UTC, they were 32 of 174 and 21 of 174. The dates overlap and multiple camps experience the same weather. A different set of weather events could change the contrast. This does not show that the missing files caused the difference.

These are changes between forecasts. No station observations or saved trips entered the analysis. The decline test uses complete daytime hours, without setup losses or past hours. The atlas checks a saved decision against its original forecast and accounts for hours still ahead. A sharp drop here cannot be counted as a missed trip warning.

## Reproduce the comparison

The [exploratory plan](cache_design.md) preceded historical retrieval. We used the same rounded requests to the [Open-Meteo Single Runs API](https://open-meteo.com/en/docs/single-runs-api) for ECMWF IFS and kept the later receipt times. The live files and [research archive](camp_history.py) have separate paths and formats. The provider's archived response can differ from what would have been served at the time. Source credit goes to [Open-Meteo](https://open-meteo.com/) and ECMWF. The calculations use the project's default preferences.

For each pair, start two calendar dates after the later initialization's UTC date. This puts both forecasts on a common horizon independent of when a copy was recovered. Match full local dates in both states. From 9 AM through 5 PM, calculate the unrounded daily Daytime score and count hours scoring at least 80. Compare the five-day means and total hours. Shared points with the same local clock count once. The cache validator checks all 216 hours and rejects conflicting series at shared points.

With the matching private inputs, run `python research/cache_study.py --verify`. The [Python study](cache_study.py) verifies the original archive and historical receipt digests. An [independent check](cache_study.js) uses the atlas local clocks and hour scoring for 6,960 daily comparisons. Use `--save` to retain the private evidence. The public changes table repeats the expected and unavailable pair counts across groups. Use one later initialization time or the pooled rows, and keep the combined row separate from its parts.
