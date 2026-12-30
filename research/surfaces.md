# Can a longer drive mean less unpaved road?

**Yes, on the map.** Across 24 free-beach previews with a road match inside the wind cutoff, every one had an alternative with at least 1 km less road marked unpaved. In 15 of those previews, at least 1 km more road had **no recorded surface**. Check both rows before counting on an easier drive.

[Use the road comparison](operations.md#compare-road-surfaces) · [Grouped results](summary/surfaces.csv) · [Study design](surface_design.md) · [Python exercise](learning.md#93-does-less-unpaved-road-mean-more-pavement)

## What the counts mean

The [earlier beach comparison](reach.md) asked whether the drive fit the maximum road distance justified by the forecast Daytime comfort gain. Here we ask how much marked unpaved road could be avoided within that distance. We keep the origin, destination and weather fixed.

| Beach filter | Proposed moves | No endpoint match | Over cutoff | Within cutoff | At least 1 km less marked unpaved | Of those, at least 1 km more unknown | Of those, combined distance down at least 1 km |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Free | 25 | 1 | 0 | 24 | 24 | 15 | 21 |
| All fees | 39 | 2 | 2 | 35 | 27 | 16 | 24 |

Both final columns count subsets of the reductions in marked unpaved distance. They can overlap. Combined distance adds marked unpaved and unknown kilometres. This asks what happens if every road without a surface label is unpaved. It gives no probability of encountering dirt.

The 24 free-beach comparisons represent only seven directed drives and nine forecast issues. In a follow-up check, **the same drive on three issues** accounted for all three cases where the combined distance failed to drop by at least 1 km. In each, the added unknown distance completely offset the reduction in marked unpaved road. The all-fees reductions cover ten directed drives and ten issues. The filters overlap, and several forecasts cover the same days. Keep the rows separate.

## What the atlas compares

- **Shortest** minimizes total mapped distance on the broad road network. Ties favor less marked unpaved road.
- **Less unpaved** minimizes distance marked unpaved within the Daytime cutoff. Ties favor a shorter total. Both comparisons use less unknown surface as a final tie-breaker.
- Both use road vertices within 1 km of each pin. The two tests can start or end at different vertices. Either may omit important stretches near camp. There is no substitution from the 3 km row.
- Fit uses total kilometres rounded down, matching the original table. The panel flags a fit that relies on rounding. Repeating the comparison without rounding changed no eligibility or selected combination here.

The atlas shows a single description if the unpaved distances look the same at display precision. The separate **Near camps only** test limits where unpaved rural links may occur. It can give a longer distance even when the second option here has little marked unpaved road.

These calculations omit turn restrictions, current conditions and access checks. They provide no directions or travel times. A road marked paved may still be in poor condition. The comparison leaves distance entry, trip selection and saved decisions alone.

## How we checked it

We inspected one later December 30 drive before writing the [design](surface_design.md). That example stays outside the counts. We replayed the same 16 earlier forecast receipts, 32 eligible starts, five complete local dates, either direction, default comfort settings, 100 km direct radius and no entered road distance. The [replay](surface_study.py) checks the original grouped results and verifies the browser choices in Python. It uses no actual trips or winter evaluation outcomes.

The [road calculation](surface_layer.py) covers 368 ordered pairs within 300 km direct. For 118, at least one pin had no eligible road vertex within 1 km. All 250 pairs with matching endpoints had a connection. In two directions the endpoint circles shared a road point, giving zero mapped length. The atlas labels the drive unmeasured. Neither case occurred in these previews. We retained each improvement in marked unpaved distance as total distance increased, up to the largest possible planner cutoff. We treated an unspecified surface as unknown throughout.

Two searches agreed on all 5,145 retained combinations of total, marked unpaved and unknown distance. The first starts at the origin and processes shorter distances first. The second reverses the arcs, starts at the destination and prioritizes less marked unpaved distance. It uses a separate geometry reader and a larger region. Both use the same underlying map and search routine. Agreement checks the computation only.

We split each source link at road vertices using cumulative lengths rounded to millimetres. Compared with the earlier floating-point shortest distances, 13 differed by at least 1 cm. The largest difference was about 17 mm. We allowed differences below 5 cm after observing this accumulation and required identical whole kilometres on every drive. All 250 passed. The computational tolerance says nothing about map accuracy.

### Reproduce the checks

Run the public synthetic examples from the project root with Python and Node. They include a comparison against every simple path on 150 small generated networks.

```text
python -S -m unittest discover -s research -p test_surface.py
node --test research/test_planner.js
```

The full calculation requires the [offline road build](operations.md#compare-road-surfaces), private roster and original [forecast receipts](reach.md). The browser check uses Playwright Core and Chromium. To reproduce the follow-up, select free-beach rows marked `reduced` in the private comparison and count those where the last two components of `least` sum to at least the corresponding sum in `shortest`. Group them by ordered origin and target.

```text
python -S research/surface_study.py --verify --save
node research/check_crossing.js
```

Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). Baja Wind calculated the map comparisons. [Road source and checks](rnc.md#sources-and-checks). Weather calculations use modified ECMWF IFS forecasts via [Open-Meteo Single Runs](https://open-meteo.com/en/docs/single-runs-api) under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
