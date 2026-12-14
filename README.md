# Baja Wind

Can a seven-day wind forecast help a van camper choose between a few days here and a few days farther down the Baja California peninsula?

**Stage 1 · Feasibility study.** The repository contains a station data collector, an evaluation of archived ECMWF forecasts and an offline research viewer. Campsite recommendations, routing and terrain models are still in design.

[Read the study](research/feasibility.md) · [Station coverage](research/summary/coverage.csv) · [Three-day comparisons](research/summary/pairs.csv) · [Baselines](research/summary/baseline.csv)

## First result

In eight weeks of autumn 2026, a 9 km forecast had a mean absolute error of **2.90 mph** across 2,638 daytime station observations. For pairs within 200 km, the forecast picked the calmer station **15 out of 32 times** when the predicted difference was below 2 mph. Small differences provide little reason to pack up camp.

This pilot measures wind speeds at selected weather stations. Campsite shelter, winter performance and the benefit of changing locations remain open questions.

## Run the analysis

Python 3.12, standard library only. The tests use synthetic cases and the public aggregate tables.

```sh
python -m unittest discover -s research -v
```

To collect a snapshot and evaluate the pilot, run these commands in order. Use a fresh folder for new observations. The 90-day reports roll forward. **Exact reconstruction requires the original December 14 snapshot**, which is stored privately. Fresh reports will eventually lack the study dates. The scoring script is specific to the study period and station roster.

```sh
python research/acquire.py data/pilot obs
python research/acquire.py data/pilot historical
python research/acquire.py data/pilot local
python research/evaluate.py data/pilot data/results
python research/explore.py data/pilot
```

Open `data/pilot/explore.html` offline. Select a station and initialization to compare each daytime hour. The underlying `matched.csv` includes forecast features and observation columns. Keep both files private.

To save a single available forecast by initialization time, use the following command with the desired UTC cycle. No scheduler runs in this repository.

```sh
python research/acquire.py data/pilot run --run 2026-12-14T12:00
```

Each download has a URL, UTC acquisition time, byte count and SHA-256 digest in a local manifest. The collector reuses matching files. Git tracks only approved source, documentation and summary paths. Keep travel history, private sites and raw provider files outside the public tree.

## Data credits

- Mexico's Servicio Meteorológico Nacional, CONAGUA, and SEMAR via [SIVEA](https://smn.conagua.gob.mx/tools/GUI/sivea_v3/sivea.php).
- Modified ECMWF forecast data, ECMWF IFS via [Open-Meteo](https://open-meteo.com/en/docs/single-runs-api), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Transformations include grid selection, hourly interpolation by the provider, unit conversion, pairing and aggregation.
- Airport observations via the [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/request/download.phtml?network=MX__ASOS).

Source-specific terms apply. Raw station reports are excluded pending redistribution review.
