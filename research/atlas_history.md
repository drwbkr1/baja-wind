# Was the atlas built before departure?

On December 22, 2026 the last weather batch arrived at **17:29:30 UTC**. The successful refresh result was logged at **17:29:31.593 UTC**. The builder wrote the local HTML before printing the success line. On those clocks, that left at least **28.407 seconds** before a simulated 10:30 AM departure in Baja California Sur. Whether a traveler could open an updated copy in that interval remains unknown.

## December evidence

We revisited the [morning comparisons](morning.md) after seeing how close one receipt came to the cutoff. The [fixed archive](repeat_design.md) has 16 original issues in 25 scheduled slots. We found a matching successful build report for each of the 16. The other nine slots remain gaps. Later research downloads cannot repair historical availability.

| First morning check at the starting camp | State and date combinations with an evening build | New issue received | New build reported in time | Smallest margin before cutoff |
| --- | ---: | ---: | ---: | ---: |
| 8 AM | 12 | 10 | 10 | 59 min 30.871 s |
| 10:30 AM | 12 | 12 | 12 | 28.407 s |

The counts are unchanged when we require evidence of a local build. They cover the same six evenings in each of the two states. Both additional comparisons at 10:30 AM depended on one download. We cannot infer that leaving later improves a camping decision.

Across the 16 issues, the interval from the recorded last batch to the success report ranged from 0.570 to 3.174 seconds, with a median of 1.224 seconds. These are **upper bounds** on the interval to local replacement, assuming the host and log clocks agree. The batch time is truncated to seconds. The result can include output collection and logging time. Neither timestamp measures when someone saw the file.

## How we checked

1. Select the first successful local refresh report for each original forecast in the study. Match the refresh command to its completed result, including any continuation of the same process. Require exit code zero, 62 sites, 216 hours per site and the exact initialization and final receipt in the original cache. Exclude fallback warnings. The [builder in use for these runs](https://github.com/drwbkr1/baja-wind/blob/6fa7441/research/sites.py) wrote the HTML before reporting the issue.
2. Preserve just the issue, receipt, result timestamp, exit code and counts in a private, fixed extract. [The replay](build_bounds.py) checks its digest, the original manifest, the one-to-one joins and timestamp order. The extract predates direct HTML verification. A historical report cannot recover the bytes of a superseded file.
3. Reapply the same opening times from the [morning design](morning_design.md). The evening issue must have a successful report by 8 PM. For each first morning opening, compare the latest usable issue received by that cutoff with its corresponding build report. Reject future confirmations even when the inputs arrived on time.
4. With the private extract and archived inputs, run `python research/build_bounds.py --verify` to reproduce the [aggregate table](summary/build_bounds.csv). The public [synthetic tests](test_atlas_history.py) include a receipt before the cutoff with a build reported one millisecond too late. The [Python exercise](learning.md#90-was-the-file-ready) uses the December clocks.

## Evidence going forward

The [local history check](operations.md#checking-the-local-build) records a separate confirmation after reading the installed HTML back. It keeps earlier confirmations through cached rebuilds and distinguishes failed and incomplete attempts. It never imports historical command reports as new build records.

A local file, an open browser tab and a copy on another device can have different forecasts. This check observes only the computer build. It logs no browser activity, GPS position or saved travel choices.

### Rechecking an identical page

Through December 31 at 19:03 UTC there were 104 recorded attempts. One failed during installation. Of 103 confirmations, 35 had the same HTML digest as the preceding confirmation. The first file has no predecessor. Cached rebuilds contributed 34 of those repeats. Development builds dominate this sample, so it cannot estimate file lock rates during travel.

The builder now checks identical files in place. New receipts distinguish replacements from unchanged files and record local retries. Original receipt times still determine weather availability. The [delay replay](build_waits.md) checks how the added waits compare with the historical morning margins.
