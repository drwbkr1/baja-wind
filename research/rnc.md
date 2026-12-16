# Does the wind gain survive a longer road trip?

[Follow-up with three references for the same destination](entry.md)

**Five of 32 wider-search options went over their distance cutoff when unpaved roads were limited to the approaches.** They came from three distinct drives, all toward the same approximate destination. All 17 local options fit the cutoff under each tested surface rule. This is one forecast and seven drives. We have no measured routes.

[Try it in Python](learning.md#59-how-many-drives-change-when-you-avoid-unpaved-roads) · [Grouped counts](summary/rnc.csv) · [Check the road in the atlas](operations.md#check-the-road-distance)

![Counts by map and surface assumption for wider and nearby offers](summary/rnc.svg)

## What a traveler should check

On the first five days, the most marginal crossing looked plausible on the optimistic OSM check. Even the broad RNC motor network put it over the cutoff. The atlas now displays **Check the crossing** when the shortcut fits but the stricter OSM network cannot supply a distance between opposite coasts. This occurs 31 times here. The remaining wider option gets the existing **Detour risk** warning.

The atlas uses its existing offline OSM layer for that message. The national road experiment stays separate. The warning asks you to check the drive between the actual entrances. It cannot establish a viable route, road closure or travel time. Entering a one-way distance still tests the same cutoff. Saving, ranking and wind alerts retain their previous rules.

## Why the endpoint matters

At a 3 km allowance around each pin, the motor network put 30 wider choices within the cutoff and two over. Limiting unpaved rural roads to the approaches left 25 within and seven over. Removing even the approach exception left **all 32 without a qualifying endpoint**. The strict 1 km allowance also left all 32 without a qualifying endpoint even on the motor network.

All four wider drives share a destination. In a follow-up, a local point-to-segment calculation found that the nearest motor link there was a little over 1 km away. It was the sole pin among the five endpoints that lacked a retained line within 1 km. The problem persisted when checking full road segments instead of vertices alone. Because this is an area pin, verifying one entrance could change the interpretation of all four crossings.

After inspecting that gap, we added a **1.25 km** endpoint allowance. This was outside the original plan. It produced the same grouped cutoff and missing counts as 3 km, while still omitting the approach inside each circle. Neither radius locates the van. The local offers span three other directed pairs with one shared destination of their own.

## How the comparison works

Start with [the same 49 qualifying options](offers.md) after changing one search filter. The fixed [comparison plan](rnc_design.md) was written after the forecast and OpenStreetMap results were known, before measuring the new network. All seven directed trips are in northern Baja California. We replayed 630 searches, including every 2–7 day window between 16 and 22 December. Repeated opportunities on one issue tell us how the planner behaves under a range of dates. They cannot establish how often a map check works for travelers.

The atlas allows a longer drive when the gain in Daytime comfort is larger. With either travel direction selected, a gain of 20 points allows 100 km. A longer drive loses the required margin. Each offer has its own cutoff. For this distance test we keep the same camp and dates, before subtracting time for setup. We take the floor of mapped kilometres, so a partial kilometre goes in favor of moving. A missing value is always separate from a distance over the cutoff.

- **OpenStreetMap**. The two [existing offline checks](shortcuts.md) use the same source but very different assumptions. The first even allows walking paths and travel against one-way signs. The second excludes tracks, fords and many other links. Neither is a navigation service. We use the original directional results from the December map layer.
- **RNC motor network**. Connect lines by their junction identifiers. Keep enabled, operating, one-way and two-way links. Drop private administration, private streets, pedestrian streets, walkways, trails and emergency braking ramps. Use the digitized direction for one-way streets. We omit turn restrictions. A remaining connection could still involve a prohibited turn or a road unsuitable for a van.
- **Local unpaved links only**. For highways and rural roads, require a paved classification except for whole links within 15 km of either pin. That radius is a sensitivity assumption. A line extending outside that circle can fail even when part of it is an approach.
- **Paved rural links only**. Remove the approach exception. Urban streets and links can lack pavement data in both surface tests. Neither guarantees pavement all the way.

The RNC calculation allows a free start and finish at any qualifying road vertex within 3 km of each pin. This generous assumption removes some of the journey. At a vertex inside a road line, it counts only the remaining fraction of that line, in proportion to spherical length. It never joins separate roads at a shape vertex. We also repeat the exercise within 1 km. Some camp pins mark areas, and a suitable vehicle entrance could be farther away.

### Reading the data

In [the CSV](summary/rnc.csv), `calls` counts qualifying offers and `pairs` counts distinct directed trips. A single search can have two qualifying offers. The first-five and all-window samples overlap. Use one radius at a time. The OSM comparison stays fixed across the RNC radius rows.

- `within` and `over` require a measured network length. `endpoint` means at least one pin has no matching vertex. `disconnected` means both have candidates but no link between their candidate sets. OSM combines these as `missing`.
- `new_over` counts motor-network results within the cutoff that exceed it with unpaved links limited to the approaches. `lost` counts those within the cutoff that instead lose their distance result. The corresponding `pairs` fields deduplicate trips within those cases.
- The offer type `local` means a change of scope within the original search radius. The road columns prefixed with `local_` refer to the separate 15 km assumption.

### Sources and checks

Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). Baja Wind selected links and calculated these scenarios. INEGI has no role in our interpretation. The [2026 data dictionary](https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/889463934028.pdf#page=26) defines the road attributes, junctions and length in metres. The [technical document](https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/889463934035.pdf#page=25) explains the direction of travel. Its [limitations](https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/nueva_estruc/889463934035.pdf#page=48) address pavement and turn data. [INEGI terms](https://www.inegi.org.mx/inegi/terminos.html) checked 16 December 2026 UTC.

RNC and OpenStreetMap are separate products. They may share underlying sources. Agreement does not validate either against a real drive. The map results were computed separately and compared only at the level of a drive and its forecast cutoff. Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via [OpenStreetMap France](https://download.openstreetmap.fr/). Modified ECMWF IFS via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

**Integrity and geographic checks.** Retrieved the national ZIP on 16 December 2026 UTC from 03:09:18 to 03:32:57. The [source reader](rnc_source.py) records both SHA-256 fingerprints. All member CRCs and SQLite checks passed. Both reference PDFs matched the copies inside the archive byte for byte. The archive contains 5,573,343 road records. In the study box, 178,340 of 190,106 links entered the motor graph, including 21,283 one-way links. We compared decimal-degree pins with geographic Mexico ITRF2008 coordinates (EPSG 6365) without an epoch adjustment. Interpret gaps at planning scale.

The [second calculation](rnc_verify.py) read line envelopes directly inside a tighter box, reversed travel, expanded every vertex and measured relative segment lengths using three-dimensional unit vectors. It reproduced all 42 planned comparisons and 21 follow-up comparisons, including missing results. Finite sums matched within one millimetre. This is numerical agreement using the same source lengths. Total spherical length was 99.48% of the stored metres in the smaller area. That aggregate check supports the units but cannot validate an individual link. The [main implementation](rnc_network.py) uses the spatial index, splits only at potential endpoint vertices and checks that tightening a rule never shortens the minimum.

### Reproduce

The [public tests](test_rnc.py) use synthetic coordinates, including a crossing without a junction. The [chart](rnc_chart.py) uses only the grouped CSV. From the project root run these commands with Python 3.12.

```text
python -S -m unittest discover -s research -p test_rnc.py
python -S research/rnc_chart.py
```

For the full calculation, keep the original [national archive](https://www.inegi.org.mx/contenidos/productos/prod_serv/contenidos/espanol/bvinegi/productos/geografia/caminos/2026/794551207567_gpk.zip) with its metadata in `data/roads/rnc2026`. The [source reader](rnc_source.py) checks the pinned artifact and opens only the expected GeoPackage read-only. The original archive and extracted package together occupy about 4 GB. The [study](rnc_study.py) also needs Node, the private roster and verified forecast from the [beach audit](beach_change.md), and the frozen OSM and detour layers. No camp or route queries are sent to a server.

```text
python -S research/rnc_study.py --validate --verify --save
```

Keep entrances, pin identities, layered road files, per-trip values and the replay under `data/experiments/rnc-v1` private. An actual test would use a confirmed start and destination, actual road length, road conditions and setup time, and simultaneous wind observations at both ends.
