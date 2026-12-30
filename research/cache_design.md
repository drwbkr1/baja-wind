# What weather did the campsite archive miss?

Exploratory follow-up to the [December replay](repeat.md). We have already seen the original forecast decisions, the nine missing issues and the station collector start times. Write this plan before requesting missing forecasts or comparing their wind changes.

## Coverage

Keep the same 25 expected issues from December 17 at 12 UTC through December 29 at 12 UTC, 2026 and the same 62-location roster. Classify each original campsite issue separately from any later retrieval. Check for station collection starts from six hours after initialization up to but excluding 18 hours, when the next campsite issue becomes eligible. These records cannot identify the reason for a missed download.

Within the interval from the first issue's eligibility until the last original receipt, calculate the time without any matching full campsite forecast younger than 24 hours. Start each available interval at the actual final batch receipt. Merge overlapping intervals and retain the longest gap. These are best-case cache bounds. We cannot observe when a device loaded the file or whether a failed update paused a plan earlier.

## Separate historical sample

Request missing forecasts by original initialization from the same provider for the same rounded coordinates. Store every retrieved batch separately from the operational cache with its true retrieval time. Never replace an existing receipt, join a partial live download to a new one, fill a missing decision slot, alter a saved decision or inspect station outcomes. Keep the live replay unchanged.

For the 24 consecutive issue pairs, separate pairs with two original receipts from those needing at least one historical retrieval. Count any missing pairs. Compare the same five complete local dates starting two calendar dates after the later initialization's UTC date. This fixes a common forecast horizon without inventing a download time. Separate later 00 and 12 UTC starts as well as the pooled comparison.

Use the 32 eligible overnight camps. Count a shared model point and local clock once per pair. Require unchanged model points, complete matching hours and consistent series at shared points. Apply default wind and gust preferences for 9 AM through 5 PM local time. Measure absolute change in the five-day mean Daytime score, absolute change in the count of comfortable daytime hours and the count of windows with at least one daily drop of 20 or more points to below 60. Compare the two groups and the combined sample. Cross-check independently using the atlas hour scores. Do not estimate accuracy, warning performance or a causal effect of missed collection. These forecasts cover overlapping periods.
