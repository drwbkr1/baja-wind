# What if the map links point to different places?

**The point often determined whether we could measure anything.** At a 1 km allowance, one reference left all 32 wind comparisons without a road length. Each of the other two supplied a length for all 32 on the motor network. Where all three yielded lengths, only one comparison crossed a cutoff, and even that result depended on rounding.

[Try the counts in Python](learning.md#60-what-changes-when-the-pin-moves) · [Paired results](summary/entry_pairs.csv) · [Counts by reference](summary/entry_refs.csv) · [Design](entry_design.md)

## One place, three references

The [previous study](rnc.md) found four distinct drives to the same destination across 32 overlapping stay choices. On 16 December 2026 UTC we checked three links published by the operator. A place link, the destination of a directions link and a place link in the FAQ encoded different points. Two referenced the same named feature, which can change on a live map. The publisher's schematic shows several camping areas. None of the links establishes an overnight van entrance.

The atlas keeps the existing area pin. An [access alert](operations.md#access-alerts) now explains what needs confirmation. Only the separate research replay uses the other two points. There were no extra weather requests.

## What changed on the road network?

We held the original wind gain and its distance cutoff fixed. This table shows the scenario that permits unpaved rural links only near either end. Each row covers the same 32 comparisons. The allowance around each pin omits part of the trip. At 3 km, the model can skip a substantial part of the approach.

| Allowance | Within at all three | Over at all three | Crossed cutoff | Some lengths missing | All missing |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 km | 0 | 0 | 0 | 32 | 0 |
| 1.25 km | 25 | 7 | 0 | 0 | 0 |
| 3 km | 25 | 6 | 1 | 0 | 0 |

- **At 1 km**, the original point had no eligible vertex. The two alternatives each put the same 25 comparisons within the cutoff and seven over. Both also gave the same 30 within and two over when longer unpaved links were allowed.
- **At 1.25 and 3 km**, allowing all unpaved roads on the motor network gave 30 within and two over for every reference. Under both rules with unpaved approaches, the initial five-day comparison gave the same three within and one over for all three references.
- **When all unpaved rural links were excluded**, none of the references supplied both endpoints at any radius. An absent endpoint cannot establish that a drive is impossible.

The only split occurred for a two-day stay. The [original convention](rnc_design.md) rounds the mapped length down to whole kilometres, which favors a move. We added a follow-up check with rounding to the nearest kilometre, half up. That one split disappeared and no others appeared. There is little basis here for revising any recommendation based on a substituted point.

## Reproduce and interpret

[The script](entry_study.py) rebuilds the selected offers from the 15 December 12 UTC forecast. It measures 4 starts × 3 references × 3 allowances × 3 surface rules. The exception for short unpaved approaches is centered on the chosen reference each time. For each offer, we compare all three lengths to the same whole-kilometre cutoff. The original reference reproduced the prior counts. A [reverse graph calculation](rnc_verify.py) agreed on all 108 outcomes, with finite lengths matching within one millimetre. Both calculations use the same map.

In the paired file, `all_within`, `all_over`, `split`, `partial` and `none` partition the comparisons. The last two identify some or all lengths missing. `any_split` includes disagreements between measured results even when the third is missing. `nearest_split` applies the follow-up rounding rule to the same available lengths. The two drive columns deduplicate observed disagreements and partial results by origin. In the reference file, `endpoint` means at least one point lacked a qualifying vertex, while `disconnected` means no retained path connected the candidate vertices.

The public tests use invented distances. The [Python exercise](learning.md#60-what-changes-when-the-pin-moves) uses only the public CSVs.

```text
python -S -m unittest discover -s research -p test_entry_study.py
```

The full replay also requires the [frozen national road inputs](rnc.md#reproduce) and the three private coordinate pairs and review record under `data/review/entry-20261216`. The script checks the reference and design fingerprints. Run from the project root with Python 3.12 and Node.

```text
python -S research/entry_study.py --validate --verify --save
```

Fuente: [INEGI, Red Nacional de Caminos 2026](https://www.inegi.org.mx/programas/rnc/#descargas). Baja Wind selected the links and calculated these scenarios. See [input provenance and limitations](rnc.md#sources-and-checks). One operator, one forecast and four drives cannot establish a general error rate. A vehicle entrance, an overnight space and a wind forecast location can all be different. The next useful evidence is a confirmed entrance and a dated drive between the actual stops.
