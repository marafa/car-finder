# Car Finder

A local web app that searches for used SUVs against your criteria, ranks them by your brand
preference, flags risks, and lets you check pasted ads and keep a shortlist.

## Run it

```bash
cd car-finder
python3 -m venv .venv && source .venv/bin/activate     # optional
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:6500 (or the machine's LAN IP, e.g. http://192.168.1.x:6500, from other devices on your network). It only listens on your own network.

## Run with Docker

```bash
docker build -t car-finder .
docker run -d -p 6500:6500 --name car-finder -e AUTODEV_API_KEY=<your-auto-dev-key> car-finder
```

`restart-docker.sh` passes `AUTODEV_API_KEY` through to the container, so `AUTODEV_API_KEY=<your-key> ./restart-docker.sh` starts it with live data. The key can also be set as an env var when running the app directly (`AUTODEV_API_KEY=... python app.py`) or saved via the UI (stored in the local SQLite settings), or saved in a separate `.env` file (format: `AUTODEV_API_KEY=your_key_here`).

## Getting live listings

Scraping Cars.com / CarGurus / Facebook is blocked or against their terms, so the app has three modes:

| Mode | What you need | What it does |
|---|---|---|
| **Live search** | A free [Auto.dev](https://www.auto.dev/pricing) API key, no credit card (paste it in the UI under "Live data", or set `AUTODEV_API_KEY`) | Searches nearby dealer inventory, one query per brand |
| **Check a listing** | Nothing | Paste any ad (Facebook Marketplace, Craigslist, a dealer page) and it parses and scores it |
| **Demo** | Nothing | Sample listings so you can try the UI. Clearly bannered; not real inventory |

Auto.dev's Free plan allows 1,000 API calls/month, 5 requests/second and 20 listings per page. A search makes up to
10 calls (5 brands x 2 pages), so you get roughly 100 searches a month; the UI shows how many calls each search used.
It lists dealer inventory only, so use **Check a listing** for private-party ads.

Auto.dev does not return a title status or body type, so the app decides SUV vs not from the model name and
marks title as "unverified": check it with the VIN. It does return some history data (accident count, one-owner,
usage type), which feeds the red flags. The request and field names come from Auto.dev's published OpenAPI spec, but
this has not yet been run against the live service from the build environment. If a field comes back empty, adjust
`normalize_autodev` in `providers.py`. Results are always re-filtered against your criteria locally.

## Defaults (editable in the UI)

ZIP 27511 · 25 mi · body type: Any / SUV / Sedan (4-door) / Truck / Coupe / Hatchback / Van · max $15,000 · under 100,000 miles · model year 2021 or older (computed as this year − 5)
· clean title required · brand order Toyota > Honda > Mazda > Nissan > Subaru · optional keyword (e.g. "RAV4", "truck").

## What it checks

- **Pass/fail per criterion**: brand, body type, year, price, mileage, title.
- **Match score (0-100)**: brand rank 40, mileage 25, price 20, year 15; penalties for failures and red flags.
- **Red flags**: no VIN, bad VIN check digit or year mismatch, "dealer from home" / text-only / cash-only wording,
  salvage/flood/lien language, "low miles" claims that aren't, price far below similar listings, price or
  mileage right at your limit.
- **Check VIN**: validates format and check digit locally, then decodes via the free NHTSA vPIC service and compares
  make/model/year with the ad. **This does not prove a clean title.** Run Carfax/AutoCheck and NMVTIS for that.
- **Check Carfax**: per-listing salvage/title check via the VIN plus ad-history flags (no Carfax account on file; the
  Auto.dev free plan doesn't include one). The card's **Check Carfax** button runs it — no Auto.dev call consumed.
- **History report**: generates the structured Carfax/AutoCheck-style report (vehicle identification, title/brand
  history, incidents, recalls, buyer risk) from locally-checkable data via `POST /api/history` and the card's
  **History report** button. Sources not connected here are reported as "No record found in <source>" rather than
  guessed at; a live LLM could later fill sections from the full prompt you provided.
- **Auto.dev usage**: the app tracks calls used (`/api/usage`, shown in the UI as "x / 1000 used") so you don't burn
  the free 1,000/month on searches alone.
- **Seller questions**: a ready-to-send message tailored to the listing (missing VIN, private vs dealer, etc.).
- **Shortlist**: saved with notes in a local SQLite file (`data/cars.db`).
- **Hide**: each listing card has a **Hide** button. Hidden listings are stored locally and dropped from all
  future searches (any criteria) until removed.

"Clean title" in an ad is the seller's claim. The app labels it unverified until you check the VIN yourself.

## Tests

```bash
python test_core.py
```
