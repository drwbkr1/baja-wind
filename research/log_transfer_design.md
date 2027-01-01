# Can the current atlas recover earlier check-in exports?

**Stage 152 · January 1, 2027 UTC · Offline compatibility test**

Use the eight distinct revisions of `research/wind_log.js` on main through Stage 151. Load each with its own `wind.js` at the same commit. Run the comparison using invented values and a temporary store. No field observations, archive data, private locations or locked outcomes.

- Simulate a listed camp in each state and, when supported, one private spot per state. At 08, 09, 17, 18, 19, 20 and 21 UTC on November 1, 2026 use two active forecasts, missing weather, a failed update, an earlier run, a late receipt and a conflict respectively. Check the repeated northern hour using the UTC offset. Preserve local and UTC time, meter readings and scores. A missing forecast stays missing.
- Give every camp-hour two distinct impressions at 30 and 47 minutes past. Add a ten-minute average ending at minute 45 to the second entry when the version supports a meter. Add the optional reason and exposure only when supported. Use the same names at different spots. Count impressions and meter reports separately.
- Load a full export and overlapping half-export in both orders. Start with every fourth record already in storage. Require identical counts and a complete round trip, checking each field against the source. Repeat without changes. Introduce a changed impression under one existing ID and a disagreement across files. Neither conflict may replace the existing record or create a new one.
- Compare the first impressions and first meter observations by location and UTC hour before and after import using the independent Python summary. Count how many available meter readings would disappear if only the first impression per camp-hour were retained. These counts follow from the scenario design and are not estimates of field behavior. Publish only aggregate counts and public revision references.
