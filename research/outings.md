# Regional picks, birding and campsite imagery

## What earns a star

The December 2026 atlas compares camps, dive areas and birding areas separately in five broad travel regions. Boundaries run across both coasts at 29.5°, 26.5°, 24.8° and 23.6° N. The boundary itself belongs to the northern band. A campsite uses its latitude, a diving area uses the median latitude of its listed centers, and a birding area uses its town reference. These divisions group potential stops on a north–south trip. A road crossing can still be long.

The private review table records a publisher, source URL, activity and the named places the editor could match. Include a positive recommendation in a guide, a curated camping list or an expert itinerary that deliberately includes an area for that activity. Exclude passing mentions, generic directories, gallery links, venue self-promotion and reviews of a different site on the same stretch of coast. A recommended dive or birding destination can have multiple operators. The area receives one vote from the guide regardless of the number of businesses, reefs, tour options or pages.

Count each editorial family once per place. Merge repeat domains and related publications during review. Require at least two votes and keep all ties at the top of each group. The sample is purposive. Editors cover different stretches of the peninsula, particularly in birding. Stars indicate frequency in this sample. They cannot measure visitor numbers or which place has the happiest customers.

| Activity | Publishers reviewed | Matched recommendations | Stars | Still starred after dropping any one publisher |
| --- | ---: | ---: | ---: | ---: |
| Camping | 8 | 44 | 7 | 2 |
| Diving | 6 | 28 | 6 | 5 |
| Birding | 10 | 15 | 6 | 2 |

For the last column, repeat the comparison without each publisher in turn and intersect the resulting winner sets. Ten of the 19 stars depend on both of their two sources. The evidence links in the private guide make these visible. [Try the counting rule in Python](learning.md#72-when-does-a-regional-star-depend-on-one-guide).

## Trip references

Ten birding entries link to guided excursions, a reserve walk or a trip with birding as a secondary activity. Use selected [INEGI town references](places.md) and describe the outing separately. The reference can be far from the wetland. Never infer a meeting point, nest or parking location from it. A named tour is a lead, with no live availability check. The green markers and blue masks cluster separately. The guide chooser shows area-level support even when multiple providers share a marker.

## Evidence for the view

The private review includes seven reusable ground photographs. Check the file page, photographer, year, reuse license and subject. Compare available camera coordinates to the named place. Check the actual image. Keep the ground photo only when a specific named feature or property matches the record. The caption states what matches and distinguishes the scene from the parking pin. Retain each unmodified Commons preview, credit, original page, license, retrieval time and SHA-256 locally. A further source link can lead to a public listing or a captioned travel report. Exclude ambiguous or placeholder images. External pages can change and require a connection. They stay outside the offline cache.

The follow-up review brought external gallery or photo report coverage to 54 camps. Five of those also have a licensed offline ground photo. Two more have a ground photo alone. Six have only satellite imagery. For an overnight log spanning many camps, match the overnight entry and surrounding narrative to the images before the next departure. Label the area or offset when a scene covers a broader stretch of coast. Exclude a photo assigned to two different stops by the same publisher.

All 62 pins have different offline satellite crops. The [ESA WorldCover Sentinel-2 RGBNIR composite](https://registry.opendata.aws/esa-worldcover-vito-composites/) is an annual median at approximately 10 m resolution. Attribution for derived views is **ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium**, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Use the red, green and blue bands with a common display stretch and local latitude adjustment. North is up. The width is approximately 2.8 km. The center rounds to the nearest grid intersection. Seven frames contain gray no-data pixels away from the center. No gaps are filled from another place or date.

These views offer historical context for landmarks, terrain and the shape of the coast. They cannot establish an entrance, current road conditions, land ownership, permission to camp or an exact overnight position. They have no effect on the shoreline study or any forecast or planning code.

## Local rebuild and verification

The normal `python research/sites.py` build remains standard-library only. Two optional, untracked inputs live beside the private campsite CSV.

- `atlas-outings.json` version 1 holds `checked_utc`, `birding`, `guides` and `camps`. The camp dictionary uses the stable ID. Each record repeats the ID, current name and [longitude, latitude], plus an optional gallery and a licensed JPEG with its credit and source. A guide row has `activity`, `publisher`, `url` and `picks` using campsite IDs or exact activity area names. Bird records include town identity, point, trip name, notes, provider and URL. Keep the full nomination table private. Only winners and source links are needed in the atlas.
- `atlas-views.json` version 1 holds `views` keyed by the same identity fields, image digest, base64 JPEG, missing pixel count and block provenance. Changed camp names or positions invalidate their imagery. Recheck the associated nominations and galleries before restoring them.

To regenerate the satellite file in a separate environment use Python 3.12, NumPy 2.6, tifffile 2026.12.12 and Pillow 12.3 as tested here.

```text
python research/camp_views.py --fetch
python research/camp_views.py
python research/sites.py
python -m unittest discover -s research -p "test_outings.py"
node research/check_outings.js
```

Only the first command permits anonymous S3 byte ranges for missing source blocks. Requests identify one-degree tiles and compressed blocks. Camp names and coordinates stay local. The private cache at `data/experiments/atlas-views-v1/blocks` stores the original ranges with retrieval times, ETags and digests. The reviewed run used 24 headers and 90 distinct raster blocks. Four frames cross a tile boundary. Validate the range, product metadata, grid registration, coverage at the pin and output digest. A failed crop leaves the old file intact. Rebuilding from the same cache needs no network. Compare the result with the prior file and review all new scenes before distribution.

The Playwright Core check requires Chromium and the complete private build. It decodes all images offline, visits every trip and guide pick, checks fallback without supplements, and checks for changes to the camp list, wind picks and current camp.
