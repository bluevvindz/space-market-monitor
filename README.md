# Space site (space.secondorderdata.com)

Every orbital launch since 1957, and the satellites overhead right now. Runs and updates itself:
a GitHub Actions pipeline refreshes the data twice a day, checks it, and rebuilds the site.

- `orbit/`: ingest (GCAT, CelesTrak, a live ISS fix), compute, publish gate (`orbit/checks.py`), export to the `data` branch.
- `site/`: static page; `site/src/lib/claims.js` guards every data-dependent sentence.
- `.github/workflows/`: `pipeline.yml` (twice a day, started by `heartbeat.yml`), `site.yml` (build + Pages), `ci.yml`.

Data: launches from GCAT (J. McDowell, planet4589.org/space/gcat), CC BY 4.0. Satellites and orbits from
CelesTrak (celestrak.org), fetched at most once per 2-hour update as its usage policy asks; raw CelesTrak
files stay in a private cache, only derived figures and the compact element sets the globe needs are published.

Checks before anything publishes: completeness (no table shrinks), GCAT layout and size, past-year launch
counts stable, GCAT vs COSPAR numbering per year, active-satellite count plausible and not jumping, element
sets fresh, our SGP4 ISS position vs an independent live fix (wheretheiss.at), the browser's fast orbit model
vs SGP4, and the claim guards. A failed check keeps the last good data live and opens a `pipeline-alert` issue.

Run locally: `pip install -r requirements.txt && python -m orbit run --offline --force`, then
`cd site && npm ci && ORBIT_DATA_DIR=../data node scripts/build.mjs`.
