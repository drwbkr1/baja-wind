# How much of the La Paz wind gap survives rounding?

**December 15, 2026 UTC · Exploratory follow-up.** The airport and SMN station sometimes reported substantially different winds despite sharing one forecast. The difference persists in some hours even after allowing for reporting precision and a ten-minute shift in the SMN reading. We still cannot say how much came from local shelter.

Of 149 matches with readings on both sides of the selected time, 77 had a gap of at least 2 mph. **34 kept a gap that large in the same direction** at all three times across both assumed rounding ranges. Of 48 cases with just one report above 9 mph, **19 kept the same split**. The other cases might still have differed. These checks ask how much the data can establish under the stated assumptions.

![Of 149 paired hours, the number with a gap of at least 2 mph fell from 77 to 48 to 46 to 34. For the 9 mph cutoff the counts were 48, 30, 28 and 19.](summary/reporting.svg)

[Original comparison](shared_cell.md) · [Design](reporting_design.md) · [Threshold counts](summary/reporting_observations.csv) · [Joint checks](summary/reporting_joint.csv) · [Error comparisons](summary/reporting_errors.csv) · [Python exercise](learning.md#47-can-rounding-change-the-winning-model)

## What the airport actually reported

We requested the original METAR text for MMLP from the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS) for November 9–29, 2026 UTC. The [request documentation](https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?help) identifies report type 3 as routine. All **366** reports matched the earlier download on station, UTC minute, speed, direction and gust availability. One text carried a correction flag. There were no conflicting or unmatched minutes. Both downloads come from the same provider. They verify the decoding without independently checking the weather.

All 52 zeros had the [calm code](https://aviationweather.gov/help/data/) `00000KT`. No report gave a speed of one knot. No report had a gust in the primary wind group. A missing gust cannot be read as zero. Keep these airport reports out of gust-based comfort scoring.

[Mexico's 2022 AFAC circular, section 4.1](https://dof.gob.mx/2022/SICT/co-av-20-3-07-r4.pdf#page=70) describes wind observations about 10 m above ground, a ten-minute METAR average that can shorten after a marked change, and whole-knot rounding where knots are used. Its [reporting rules](https://dof.gob.mx/2022/SICT/co-av-20-3-07-r4.pdf#page=71) treat speeds below one knot as calm and specify conditions for reporting gusts. We used this published convention as a scenario. We could not verify the instruments, averaging or precise siting at this airport for those dates.

- For calm allow zero through one knot. For a positive code allow half a knot either way with a one-knot floor. Include both limiting endpoints conservatively. The [earlier stress test](shared_cell.md) allowed only half a knot above zero for a calm code.
- Use the speed field in km/h and UTC clock in [Servicio Meteorológico Nacional, CONAGUA, SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php). We initially held each SMN value fixed. The selected and adjacent values were all multiples of 0.36 km/h, equivalent to 0.1 m/s. **After seeing that pattern** we also allowed ±0.18 km/h with a floor at zero. The pattern alone cannot distinguish rounding from truncation or establish sensor accuracy.
- A [CONUEE technical overview](https://www.conuee.gob.mx/transparencia/boletines/Cuadernos/cuaderno6NvoCiclo.pdf#page=8) describes ten-minute wind averages for Mexican networks. A [CICESE bulletin](https://ulp.cicese.mx/BoletinClimBCS/pdf/2026_01_BOLETIN-CLIMATICO-BCS.pdf#page=52) describes a La Paz ESIME. The frozen SMN catalog labels the study record ESMA. Neither publication proves the setup or exact time convention for this particular stream. We used the actual header and did not convert the numbers a second time as m/s.

## Keep the denominator visible

All 151 scheduled matches from the original 168 forecast targets survived the code audit. Of 79 original gaps at least 2 mph, 53 held under the previous half-knot test, 50 under the calm convention and 48 when also allowing the smaller SMN step. That last scenario allowed **up to 95** such gaps, including new ones. The lower count requires the same direction at every allowed value. The upper count asks whether the gap is possible at any value. Neither count estimates the probability of a windy day.

Two matches lacked a usable adjacent SMN report. The figure therefore starts with 149 matches and 77 gaps. It adds the SMN reading ten minutes before and ten minutes after the originally selected mark, keeping the airport report fixed. A difference must persist through all three readings. The two threshold counts can overlap. The 9 mph screen concerns sustained wind only. A gust can still lower the atlas score.

The same-minute subset had 95 matches, including 94 with both neighboring readings. Under both rounding steps and all three times, 20 of those 94 retained a 2 mph difference and 14 kept the 9 mph split. Same-minute membership refers to the original match. The neighboring readings deliberately change the clock. This does not locate the actual averaging interval or remove the earlier offset from the forecast hour.

## Which forecast comparison holds up?

Each method predicts the airport speed minus the SMN speed. The table compares **absolute error in that gap** for the same 151 reports. Negative means less error than the reference. A range that includes zero leaves the ordering uncertain. The model fits and predictions stayed frozen. Only the quantities used to check them varied.

| Method and reference | Reported difference in error, mph | Allow airport step | Allow both steps |
|---|---:|---:|---:|
| Terrain and ocean vs shared forecast | +0.0324 | +0.0070 to +0.0520 | −0.0007 to +0.0578 |
| Opposite bearing vs shared forecast | −0.0239 | −0.0400 to −0.0089 | −0.0433 to −0.0044 |
| Local constant vs shared forecast | −0.2373 | −0.4234 to −0.0349 | −0.4496 to −0.0020 |
| Local hourly gap vs shared forecast | −0.2920 | −0.5110 to −0.0459 | −0.5498 to −0.0022 |
| Local hourly gap vs local constant | −0.0546 | −0.1567 to +0.0580 | −0.1800 to +0.0796 |

Both local methods still beat a predicted tie in the 151 matches under these assumptions, by as little as about 0.002 mph. Neither consistently beat the other. In the 95 same-minute matches, **every** comparison in the last column admitted either ordering. The opposite-bearing check remains a diagnostic. Seeing it beat the intended geographic model offers little support for interpreting the model as a measure of shelter.

For each possible gap we subtract the reference's absolute error from the method's absolute error. Use the **same** gap for both. The loss changes linearly between the endpoints and the two predictions, so checking those points suffices. Average the smallest differences and the largest differences separately across disjoint cases. This allows rounding errors to vary freely from one report to the next. These limits describe only the stated scenarios. There is no uncertainty estimate here for new stations, weather, training data or sensor errors.

For three-day comparisons we preserved all 24 predictions, required six matched observations per day and gave days equal weight. Five of six windows qualified. With both steps, the direction persisted in three of five windows. The only gap at least 2 mph could drop below that threshold. The same-minute subset still supplied no qualifying windows. Leave the atlas's [shared forecast behavior](operations.md#other-camps-with-the-same-forecast) unchanged.

## Reproduce the result

The [tests](test_reporting.py), chart and exercise run from a public checkout with Python 3.12 and the standard library.

```sh
python -S -m unittest discover -s research -p test_reporting.py
python -S research/reporting_chart.py
```

The [driver](reporting.py) needs the original [private replay](shared_cell.md#reproduction-and-credits), the station archive and the extra METAR receipt. It reads the archive in a read-only transaction, checks holds, validates the prior code and input hashes, and rematches all 168 targets. The December 15 23:41:55 UTC METAR response has SHA-256 `a0d349b76dbd22295e566713ca687d4b0e50483fa28a9148a9abf2b0a03f6de5`. The saved request and response remain private. Use `--fetch` only to request a missing receipt. A changed response stops reproduction. No scheduled feed was added.

```sh
python -S research/reporting.py --verify
python -S research/reporting.py --save
```

The CSVs use `reported` for the point values, `half` for the earlier half-knot rule, `code` for the calm convention, and `both_steps` for the later SMN sensitivity. The `common` subset has all three station times. The `exact` clock selects the original same-minute matches. Blank error cells indicate no qualifying comparisons. Model names, location grouping and [geographic credits](exposure.md#data-credits-and-spatial-conventions) carry over from the original comparison. This study reuses modified ECMWF IFS predictions via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The reporting design was recorded locally before acquiring the new text. We did not register it independently.
