# Baja Wind project journal

## Roadmap

1. Protect the station archive and verify scheduled capture and recovery.
2. Record a prospective comparison of raw forecasts and simple baselines before new outcomes arrive.
3. Compare the hours a traveler could actually enjoy after driving. Show the evidence for van access and distinguish unknown routes from short trips.
4. Address geographic gaps, evaluate directional exposure and test transfer across coastal sectors. Advance a correction only when it helps decisions on held-out data.

## 2026-12-15 UTC · Collection recovery

**Operational change.** The station collector now preserves rejected forecast and observation bodies separately with receipt times and digests. It records each run even when nothing is due. A confirmed location conflict holds the full station history out of geographic analysis. The [inspector](learning.md) demonstrates how overlapping model issues reuse observations.

**Research record.** A December 14 18 UTC issue initially lacked speed and direction at two station positions and gusts at two others for leads 73 through 144. A later response to the same request supplied all 432 missing values. Values already present were unchanged. Retain the receipt time of the complete run for prospective use. This single event does not establish typical publication delays. The Los Cabos location conflict remains unresolved. The six pilot stations exclude this identifier.

**Checks.** Replayed an incomplete forecast twice on an isolated database copy. Preserved the accepted rows and deduplicated identical rejected bodies. Compared the original archive to the live archive after recovery. Exercised a delayed complete forecast, a returning station location, a damaged response, an aborted run and a no-op. The first recovery was manual. An unattended run needs separate scheduler evidence.

**Limits.** The new coverage totals are descriptive. No validated improvement in prediction or camping outcomes is claimed. The archive has no direct measurement of the wind at a private campsite.

## 2026-12-14 · Earlier releases

| Revision | Change |
|---|---|
| 8a08d20 | Saved stay, move and watch comparisons with original forecast hours |
| 9f94022 | Visible daily wind picks and a free beach filter |
| 914cc0a | Adjustable Daytime and General comfort scores |
| f694734 | Seven-day offline forecast and cache recovery |
| 0e41651 | Continuous station archive and private campsite atlas |
| 0c2a992 | Exploratory station benchmark and comparison tables |
