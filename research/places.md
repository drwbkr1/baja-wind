# Resupply towns and dive centers

Both optional layers are for orientation. They never enter the inputs to the forecast, stay scores or planner. The layers use public geography from both Baja states. All source files, reviewed lists and rendered maps stay in the ignored `data/` tree. Regular atlas refreshes reuse the compiled files without contacting a map provider.

## How the lists were made

**Resupply towns.** The December 2026 review selected 63 border, highway and coastal stops. Use the locality polygons supplied by [INEGI's geographic catalog](https://www.inegi.org.mx/servicios/descargas/Consulta_info_vectorial.pdf). The outlines represent built-up localities and may have holes and separate pieces. Municipal territory can extend well beyond these footprints. The map simplifies the rings for display. A few labels use familiar road names such as Vizcaíno. The nine-digit INEGI key identifies each underlying locality.

The selection favors route coverage and includes small, isolated communities. Match grocery stores, supermarkets and minisupers in [INEGI's business directory](https://www.inegi.org.mx/app/descarga/) by state, municipality and locality codes. Use activity codes 461110, 462111 and 462112. The reviewed list records alternative evidence from mapped stores or a local directory where that match was missing. A town outline provides no guarantee of store hours, fuel, water or stock.

**Dive centers.** The December 2026 review found 73 listings in 16 areas, including dive shops, schools, freediving centers and dive tour operators. Start with the two state extracts from [OpenStreetMap France](https://download.openstreetmap.fr/extracts/north-america/mexico/), DENUE and [Overture Places](https://docs.overturemaps.org/guides/places/). Look for diving categories and Spanish and English business names. Check names, addresses, operator websites and duplicate branches. Exclude dive sites, reefs, equipment-only retailers, fishing cooperatives and unrelated businesses. Where a shop and resort share an operation, keep one record. Keep separate public offices and dive bases when supported.

The directory is a snapshot. Open status, accreditation and meeting points are unverified, and some operators can be absent. All dive points are approximate. The map groups nearby points in screen space. A leader line connects a displaced marker to its anchor. A group spans more geography at a wider zoom.

## Rebuild

The local `data/places/` folder contains the following inputs.

| File | Contents |
| --- | --- |
| `loc02.json`, `loc03.json` | INEGI locality polygons for [BC](https://gaia.inegi.org.mx/wscatgeo/v2/geo/localidades/pol/02) and [BCS](https://gaia.inegi.org.mx/wscatgeo/v2/geo/localidades/pol/03) |
| `resupply.csv` | `cvegeo,label,evidence` with optional display name and required source evidence |
| `dive-centers.csv` | `name,area,lat,lon,source` with a source ID or operator URL for each reviewed location |
| `source-hashes.json` | Digests for the review snapshots and lists at intake |

Keep local IDs, evidence and source files with the review. Check editions and reconcile any moved, renamed or duplicate records before replacing a list. Update the edition and credit strings when changing releases. To rebuild both layers, use Python with Shapely 2.1 for geometry processing.

```
python research/places.py
python research/sites.py
```

Pass `resupply` or `diving` to the first command to compile one layer. Each file in `data/sites/` is validated and written atomically. Atlas builds check each digest, shape, coordinate range and identifier separately. A missing or damaged layer leaves the other displays usable. The final HTML embeds the overlays and contains no business contact fields or source tables.

Run `python -m unittest discover -s research -p "test_places.py"` for synthetic fixtures. Run `node research/check_places.js` with Playwright Core and Chromium for offline browser checks against the complete local atlas.

## Credits

- Fuente: INEGI, Marco Geoestadístico, diciembre de 2025. Selected polygons simplified for this map. Fuente: INEGI, Directorio Estadístico Nacional de Unidades Económicas, noviembre de 2026. [INEGI terms](https://www.inegi.org.mx/contenidos/inegi/doc/terminos_info.pdf).
- © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0, via OpenStreetMap France.
- [Overture Maps Foundation](https://docs.overturemaps.org/attribution/), [Places release 2026-12-16.0](https://stac.overturemaps.org/2026-12-16.0/places/place/collection.json), Meta and Microsoft. The selected Places records carry [CDLA Permissive 2.0](https://cdla.dev/permissive-2-0/).
- Operator references include [Baja Blue Diver](https://bajabluediver.com/), [Dive Boutique by Cabo Private Guide](https://caboprivateguide.com/scuba-diving-todos-santos) and [Hammerhead Divers](https://hammerheaddivers.com/contact/).
