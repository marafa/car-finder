"""Listing sources: Auto.dev API (live, free tier, no credit card) and a clearly-labelled demo set.

Auto.dev field and parameter names below come from its published OpenAPI spec
(https://www.auto.dev/openapi.json): GET https://api.auto.dev/listings with a Bearer token.
Free plan: 1,000 calls/month, 5 requests/second, 20 listings per page.
"""
import time

import requests

import scoring

API_URL = "https://api.auto.dev/listings"
PAGE_SIZE = 20          # free-plan cap per page
PAGES_PER_BRAND = 2     # => at most 5 brands x 2 pages = 10 API calls per search


class ProviderError(Exception):
    pass


def normalize_autodev(r):
    v = r.get("vehicle") or {}
    rl = r.get("retailListing") or {}
    return {
        "id": str(r.get("@id") or r.get("vin") or v.get("vin") or ""),
        "source": "autodev",
        "year": v.get("year"),
        "make": v.get("make"),
        "model": v.get("model"),
        "trim": v.get("trim"),
        "body": None,                      # not in the response; body type is decided from the model name
        "price": rl.get("price"),
        "miles": rl.get("miles"),
        "vin": r.get("vin") or v.get("vin"),
        "seller_name": rl.get("dealer"),
        "seller_type": "dealer",           # Auto.dev lists dealer inventory
        "city": rl.get("city"),
        "state": rl.get("state"),
        "zip": rl.get("zip"),
        "distance": None,
        "url": rl.get("vdp"),
        "carfax_url": rl.get("carfaxUrl"),
        "clean_title": None,               # not provided: verify through the VIN
        "history": r.get("history") or None,
        "text": "",
    }


def search_autodev(api_key, c):
    """Query each brand separately (so every brand is represented). Returns (listings, api_calls_used)."""
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    out, seen, calls = [], set(), 0
    for make in c["brands"]:
        params = {
            "vehicle.make": make,
            "zip": c["zip"],
            "distance": c["radius"],
            "retailListing.price": f"0-{c['max_price']}",
            "retailListing.miles": f"0-{c['max_miles']}",
            "retailListing.used": "true",
            "vehicle.year": f"{c['min_year'] or 1990}-{c['max_year']}",
            "sort": "price.asc",
            "limit": PAGE_SIZE,
        }
        if c.get("body") == "SUV" and scoring.SUV_MODELS.get(make):
            params["vehicle.model"] = ",".join(scoring.SUV_MODELS[make])
        elif c.get("body") == "Sedan" and scoring.SUV_MODELS.get(make):
            sedans = [m for m in scoring.OTHER_MODELS.get(make, []) if m not in scoring.AMBIGUOUS]
            if sedans:
                params["vehicle.model"] = ",".join(sedans)
        for page in range(1, PAGES_PER_BRAND + 1):
            params["page"] = page
            try:
                r = requests.get(API_URL, params=params, headers=headers, timeout=25)
            except requests.RequestException as e:
                raise ProviderError(f"Could not reach Auto.dev: {e}")
            calls += 1
            if r.status_code == 401:
                raise ProviderError("Auto.dev rejected the API key (401). Re-copy it from your Auto.dev dashboard.")
            if r.status_code == 429:
                raise ProviderError("Auto.dev rate or monthly limit reached (429). The free plan allows 1,000 calls/month.")
            if r.status_code >= 400:
                raise ProviderError(f"Auto.dev error {r.status_code}: {r.text[:200]}")
            try:
                rows = r.json().get("data") or []
            except ValueError:
                raise ProviderError("Auto.dev returned something that isn't JSON.")
            for raw in rows:
                n = normalize_autodev(raw)
                key = n["vin"] or n["id"]
                if key and key in seen:
                    continue
                seen.add(key)
                out.append(n)
            if len(rows) < PAGE_SIZE:
                break
            time.sleep(0.25)               # stay under the free plan's 5 requests/second
        time.sleep(0.25)
    return out, calls


def _demo(i, year, make, model, trim, price, miles, name, city, clean, body="SUV", stype="independent"):
    return {"id": f"demo-{i}", "source": "demo", "year": year, "make": make, "model": model, "trim": trim,
            "body": body, "price": price, "miles": miles, "vin": None, "seller_name": name, "seller_type": stype,
            "city": city, "state": "NC", "zip": None, "distance": None, "url": None, "clean_title": clean, "text": ""}


def demo_listings():
    """Sample listings modelled on ones seen in earlier searches. NOT live inventory."""
    return [
        _demo(1, 2017, "Nissan", "Rogue", "S FWD", 10794, 99555, "Carolina Motor Company", "Cary", True),
        _demo(2, 2017, "Nissan", "Rogue", "SL FWD", 13694, 76209, "Sample dealer", "Cary", None),
        _demo(3, 2018, "Nissan", "Rogue", "SV FWD", 14997, 85854, "Sample dealer", "Cary", None),
        _demo(4, 2019, "Nissan", "Rogue", "SL AWD", 13444, 97305, "Sample dealer", "Cary", None),
        _demo(5, 2020, "Nissan", "Rogue", "SV", 14495, 95280, "Cary Auto Sales", "Cary", None),
        _demo(6, 2016, "Mazda", "CX-5", "Grand Touring FWD", 14499, 88942, "Sample dealer", "Cary", None),
        _demo(7, 2018, "Mazda", "CX-5", "Sport", 13700, 70488, "Sample dealer", "Raleigh", None),
        _demo(8, 2018, "Mazda", "CX-5", "Touring", 12985, 99930, "Sample dealer", "Raleigh", None),
        _demo(9, 2016, "Toyota", "RAV4", "XLE FWD", 14680, 140177, "Leith Toyota", "Raleigh", True),
        _demo(10, 2018, "Subaru", "Forester", "2.5i Limited", 13999, 123000, "Johnson Subaru of Cary", "Cary", None),
        _demo(11, 2020, "Toyota", "Corolla", "SE", 14000, 105455, "Home seller", "Cary", True, "Sedan", "home dealer"),
        _demo(12, 2017, "Honda", "CR-V", "EX-L", 14589, None, "Sample dealer", "Cary", None),
    ]
