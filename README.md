# PoolScope · Can one hour change the volume leader?

A Solana desk editor has two ways to compare trading volume. Which comparison belongs in the headline? And would a single busy hour change the winner? PoolScope measures both effects, shows every tested omission and stops when a shared observation is missing.

[Long Tail · Analytics, Data & Media](https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data/) · [Powered by CoinGecko API](https://www.coingecko.com/en/api) · [Powered by GeckoTerminal](https://www.geckoterminal.com/)

## Two ways to review the study

The hosted **Saved study** replays derived comparisons calculated on December 15, 2026 at 13:03:55 UTC from a keyless GeckoTerminal v2 collection. The two observation windows start on December 8 and December 11. The request table records the original collection. The hosted app makes no market calls, even at startup. A claim checks agreement with those computed results.

Use the commands below to run a separate **keyless calculation** from the same public study design. This needs a network connection and remains subject to historical availability, corrections and shared-IP limits. Check the film hashes to detect changes.

## Run from a clean checkout

Use Python 3.10+ with HTTPS support, an internet connection and a modern browser. The local server and offline tests use the standard library. Run these commands in the repository root.

```sh
python -B -m unittest test_study test_release test_fixed test_snapshot
python -B server.py
```

Open [the local app](http://127.0.0.1:8765/). No sign-in, wallet, database, API key, package install or browser extension is needed for this local run. Keep that terminal open. Ctrl+C stops the process. In a second terminal, after all 14 pools have loaded, run the optional consistency check.

```sh
python -B check.py --film
```

The film check prints one verdict for each of three scenes. It hashes the two computed example results (including the interval grids) and the seven follow-up summaries. It ignores fetch times and transport. Exit 0 means those derived outputs match the filmed study. Exit 2 means the study is incomplete. Exit 3 flags a difference. Use `python -B check.py` to inspect a run without comparing it to the film. The hashes check repeatability only. They do not authenticate the underlying provider.

### First visit and readiness for a new keyless calculation

Start one process before review. It immediately requests the metadata and three histories needed for the two featured examples. Until a pair is computed there is no verdict. The other eleven histories arrive in the background. A first-time visitor can use the featured pairs while the full study finishes. Multiple browsers share this single calculation. Each launch requires network access and historical coverage. No uploaded archive, synthetic runtime or silent fallback is provided.

For a judge walkthrough, start the process in advance and wait for [full readiness](http://127.0.0.1:8765/readyz/full) to return 200. The normal app also works during collection.

| Local probe | HTTP 200 requires | Otherwise |
| --- | --- | --- |
| `/readyz` | Both featured comparisons have usable tests | 503 |
| `/readyz/full` | Both featured comparisons plus all 14 histories and 182 pair summaries | 503 |

Readiness reports computation status only. Use `check.py --film` separately to confirm agreement with the filmed outputs. Individual comparisons can lack coverage even after all requests succeed. Fixed historical records may change. The default local session exposes results for up to six hours, without scheduled refresh. Start a fresh process if expired. Do not spin up one worker per visit.

**Request handling.** The keyless adapter starts its four priority requests 160 ms apart. A single rolling budget covers all calls and retries. No more than four start within 63 seconds per process. The remaining histories use a slower schedule, so the full panel takes several minutes. Other IP traffic also counts toward the provider's shared, variable limits. A 401, 403 or launch-stage 429 halts dispatch. In-flight requests may finish. During sequential keyless collection only, the first 429 pauses the queue for at least 75 seconds and honors a longer Retry-After. An invalid delay or one above five minutes stops collection. Only the affected background request may be retried once after this pause. A second 429 stops collection. Network and 5xx errors allow one delayed retry subject to the same budget. Inspect Method for request outcomes. A failed or missing observation never supplies a zero.

### Hosted operation

The optional single-process WSGI entry uses [Waitress](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html). Both launchers default to loopback. The WSGI entry honors PORT and POOLSCOPE_BIND. The local standard-library command stays on loopback. Try WSGI in an isolated Python environment, with the original server stopped.

```sh
python -m pip install --no-deps --only-binary=:all: --require-hashes -r requirements.txt
python -B serve.py
```

The [Render template](render.yaml) selects one Python service with POOLSCOPE_SOURCE=snapshot and POOLSCOPE_BIND=0.0.0.0. The host must supply POOLSCOPE_SAMPLE_B64 separately. The source contains a SHA-256 pin and no sample. The snapshot loader checks size, digest, study identity, pair order, interval counts and coverage before opening the port. A missing or changed projection stops startup. Only comparison views are exposed. There is no refresh, acquisition thread, file export or raw response store. The ordinary source checkout needs no host configuration.

To run a new keyless study with Waitress, omit POOLSCOPE_SAMPLE_B64 and select POOLSCOPE_SOURCE=keyless. Public binding in this mode requires POOLSCOPE_PUBLIC_KEYLESS=1. Use one process and instance. A complete keyless run in this opt-in mode holds derived results in process memory until shutdown. Other runs expire after six hours. Do not restart in a loop.

Use /healthz for platform health. Check /readyz and /readyz/full before review. Both become available after snapshot validation. [Free instance sleep](https://render.com/docs/free) can still add a platform delay.

## Follow the 89-second walkthrough

1. Choose **RUMORS / LIANG → Check the numbers**. Compare the full window with the 15 common full hours. One pool opened partway through the day. Removing the strongest allowed block still leaves the same leader in the filmed run.
2. Switch to **STONK / LIANG**. Both definitions agree before the test. Choose **Replay the flip**. The recommended hour begins at 10:00 UTC on December 9. Look for the share moving through 50%. Restore it or test another start and duration under the grid. The chart always shows the recommended case. The grid reports the verdict for the cursor selection separately.
3. Choose **Check a claim → Save claim → Open claim file**. The claim is an in-memory file containing only the test identity, outcome, counts and recommended exclusion. Change the reversal count by one in the dialog and check again. The file remains in this tab, with no download, upload or persistent storage. Reloading clears it. A match verifies agreement with the calculation only.
4. Select **All pairs** to see reversals, cases with no reversal and insufficient evidence. **Follow-up** shows seven pairs fixed before fetching the later window. Open **baton / FUNNY** and **LIANG / BITCAT** for a reversal and a missing-data example in the filmed run. If upstream data changes, report the current result and timestamp.

## How CoinGecko API is used

The default local adapter uses the [official keyless onchain route](https://docs.coingecko.com/docs/keyless-public-api) at GeckoTerminal v2. The [multi-pool request](https://docs.coingecko.com/reference/pools-addresses) supplies creation times. The [hourly OHLCV request](https://docs.coingecko.com/reference/pool-ohlcv-contract-address) supplies USD trading volume. One call per pool covers both windows. Responses are checked and reduced on the server. Source observations are discarded after calculation. No history, price, volume series or per-pool USD amounts are returned by the UI API.

The application exposes only fixed views. The browser can see the study design, collection status and derived comparisons. It never receives provider metadata dumps, candle records, price series or hourly amounts. The operator cannot choose a custom market through the UI. There is no data export. See [.env.example](.env.example) for non-secret settings. No configuration file is auto-loaded. The hosted replay and local keyless run use the same comparison format.

## How Solana is used

Each label in [study.json](study.json) identifies one Solana DEX pool by address. A comparison describes those two pools only. Trading in the same tokens at other venues is outside its scope. See Method for linked pool addresses. All times are UTC and window ends are exclusive. No transaction or private wallet data is required.

## What was built from December 1, 2026

The earlier comparison showed full and matched ratios. This feature adds a contiguous-interval reversal search, a ranked counterexample, a coverage gate, all-pairs browsing, a fixed later panel, a checkable summary and an anonymous server-side implementation. The standalone app and this source tree implement that feature. Selection of two pools alone is prior functionality.

## Method and limitations

- The original day starts December 8, 2026 at 13:00 UTC. The later day starts December 11 at 00:00 UTC. These examples reuse 14 pools previously selected from a trending list. The two headline cases were chosen after inspection.
- A full ratio requires a positive valid observation for each hour intersecting each lifetime. A partial launch hour contributes only to this full measure. The matched ratio uses positive observations where both pools already existed throughout each hour.
- Require complete shared coverage, at least two matches and a nonzero lead. Omit one contiguous block from both pools and retain at least half the hours. Only a strict change of sign counts. Choose shortest, then largest adverse swing, then earliest. If no cut reverses the lead, show the most adverse allowed cut. The server checks the running differences against direct sums of retained observations. Comparisons use exact scaled integers before display rounding.
- The denominator of the share chart is combined matched volume in each state. Each chart fits its two values around the tie line. Compare the labels across charts. Intervals overlap and counts are descriptive. The later panel pairs neighboring ASCII-sorted addresses without replacement. Its endpoint is the count with a one-hour reversal among eligible pairs, with all missing pairs retained. The local design timestamp and hash document the sequence without claiming an independent or third-party registration.

## Interface screenshots

These three UI illustrations use **fictional amounts and names**, marked on each image. They show layout only. The executable has no simulation mode. The study and film use the Solana cases above.

![Synthetic illustration of the share chart](images/desktop.png)

![Synthetic illustration of the interval map](images/intervals.png)

<img alt="Synthetic illustration of mobile replay" src="images/phone.png" width="320">

## Scope

Local reproduction uses IPv4 loopback. The optional hosting manifest is a deployment template. Review [API terms](https://www.coingecko.com/en/api_terms), [licensing](https://support.coingecko.com/articles/1043089972-what-are-the-differences-between-commercial-and-custom-licenses) and [attribution](https://brand.coingecko.com/resources/attribution-guide) for your use before any external deployment. The source grants no rights to provider data. No public hosting, permanent service, or production credentials are provided.
