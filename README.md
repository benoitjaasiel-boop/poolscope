# PoolScope · Can one hour change the volume leader?

A Solana desk editor has two ways to compare trading volume. Which comparison belongs in the headline? And would a single busy hour change the winner? PoolScope measures both effects, shows every tested omission and stops when a shared observation is missing.

[Long Tail · Analytics, Data & Media](https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data/) · [Powered by CoinGecko API](https://www.coingecko.com/en/api) · [Powered by GeckoTerminal](https://www.geckoterminal.com/)

## Run from a clean checkout

Use Python 3.10+ with HTTPS support, an internet connection and a modern browser. The local server and offline tests use the standard library. Run these commands in the repository root.

```sh
python -B -m unittest test_study test_release
python -B server.py
```

Open [the local app](http://127.0.0.1:8765/). No sign-in, wallet, database, API key, package install or browser extension is needed for this local run. Keep that terminal open. Ctrl+C stops the process. In a second terminal, after all 14 pools have loaded, run the optional consistency check.

```sh
python -B check.py --film
```

The film check prints one verdict for each of three scenes. It hashes the two computed example results (including the interval grids) and the seven follow-up summaries. It ignores fetch times and transport. Exit 0 means those derived outputs match the filmed study. Exit 2 means the study is incomplete. Exit 3 flags a difference. Use `python -B check.py` to inspect a run without comparing it to the film. The hashes check repeatability only. They do not authenticate the underlying provider.

### First visit and readiness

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

Only an authorized operator should use [the Render configuration](render.yaml). Hosting requires the analyst adapter and a server-side secret. An unset or malformed configuration stops startup. No process reads a .env file. No key is needed for local keyless review. Keep one instance and one process. Use /healthz for liveness. Check both readiness paths and compare the output with the film before inviting reviewers. [Free instance sleep](https://render.com/docs/free) can add a hosting delay.

The WSGI Analyst worker rechecks the same fixed historical windows after five hours. It switches the whole study only once the replacement has all histories and both featured tests. During a refresh or recoverable failure the page labels the previous check and its original UTC time. A failure never extends the six-hour validity period. Expired results are removed. An access denial stops collection. A failed recheck receives a bounded retry frequency with backoff. No credentials or source candles are written to disk. There is no scheduled keyless collection.

## Follow the 89-second walkthrough

1. Choose **RUMORS / LIANG → Check the numbers**. Compare the full window with the 15 common full hours. One pool opened partway through the day. Removing the strongest allowed block still leaves the same leader in the filmed run.
2. Switch to **STONK / LIANG**. Both definitions agree before the test. Choose **Replay the flip**. The recommended hour begins at 10:00 UTC on December 9. Look for the share moving through 50%. Restore it or test another start and duration under the grid. The chart always shows the recommended case. The grid reports the verdict for the cursor selection separately.
3. Choose **Check a claim → Save claim** and reopen the JSON with **Open claim file**. In a copy, increase `comparison.reversals` by one and try again. The browser compares all claim fields with a fresh read of the server’s calculated result. File contents stay in the browser. This check cannot establish authorship, authenticate a provider or prove the view has never changed.
4. Select **All pairs** to see reversals, cases with no reversal and insufficient evidence. **Follow-up** shows seven pairs fixed before fetching the later window. Open **baton / FUNNY** and **LIANG / BITCAT** for a reversal and a missing-data example in the filmed run. If upstream data changes, report the current result and timestamp.

## How CoinGecko API is used

The default local adapter uses the [official keyless onchain route](https://docs.coingecko.com/docs/keyless-public-api) at GeckoTerminal v2. The [multi-pool request](https://docs.coingecko.com/reference/pools-addresses) supplies creation times. The [hourly OHLCV request](https://docs.coingecko.com/reference/pool-ohlcv-contract-address) supplies USD trading volume. One call per pool covers both windows. Responses are checked and reduced on the server. Source observations are discarded after calculation. No history, price, volume series or per-pool USD amounts are returned by the UI API.

Only fixed GET views exist. The browser reads status, the study index and one precomputed comparison by ID. Refreshing or changing the URL cannot request another market or window from the provider. New claim files contain analytical outcomes, test counts and the recommended interval. Prices, volumes, percentages, ratios and the interval grid are excluded. Earlier local v1 claims can still be compared in the browser without uploading them. No arbitrary query service, downloadable candles, hour-level CSV or raw evidence file is included.

See [.env.example](.env.example) for environment names. No configuration file is auto-loaded. The optional `POOLSCOPE_SOURCE=analyst` route uses the CoinGecko Pro Onchain base and a server-only `COINGECKO_PRO_API_KEY` request header. Use it only with applicable permission. The Analyst adapter has been tested with stubs only. The keyless branch is the path used for the recorded study. Never put a credential in a URL, client, log, issue or commit.

For an optional server-only entitlement check, run `python -B check.py --analyst` in a properly configured environment. This invokes the official [API Usage endpoint](https://docs.coingecko.com/reference/api-usage) once, independently of the UI. Without a key the command makes no request. A recognized Analyst plan and apparent call capacity do not establish licensing rights, actual endpoint coverage or successful reproduction. There is no automatic fallback between adapters. The [hackathon access terms](https://superteam.fun/earn/listing/long-tail-analytics-data-and-media-with-coingecko-data/) limit promotional access to the project through December 31, 2026.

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
