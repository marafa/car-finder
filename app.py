"""Car Finder: local Flask app. Run `python app.py` and open http://127.0.0.1:6500"""
import json
import os
import re
import sqlite3

import requests
from flask import Flask, g, jsonify, request, send_from_directory

import providers
import scoring

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("CARFINDER_DB", os.path.join(BASE, "data", "cars.db"))
app = Flask(__name__, static_folder=os.path.join(BASE, "static"), static_url_path="/static")

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS shortlist (
  id INTEGER PRIMARY KEY AUTOINCREMENT, listing TEXT NOT NULL, note TEXT DEFAULT '',
  created TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS hidden (
  id INTEGER PRIMARY KEY AUTOINCREMENT, key TEXT NOT NULL UNIQUE, listing TEXT NOT NULL,
  created TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def db():
    if "db" not in g:
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.executescript(SCHEMA)
    return g.db


@app.teardown_appcontext
def close_db(_):
    d = g.pop("db", None)
    if d is not None:
        d.close()


def get_key():
    env = os.environ.get("AUTODEV_API_KEY")
    if env:
        return env
    # Check .env file
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#'):
                    key = line.split('=', 1)[0].strip()
                    if key == 'AUTODEV_API_KEY':
                        value = line.split('=', 1)[1].strip().strip('"').strip("'")
                        if value:
                            return value
    row = db().execute("SELECT v FROM settings WHERE k='autodev_key'").fetchone()
    return row["v"] if row and row["v"] else None


def provider_name():
    return "autodev" if get_key() else "demo"


CALLS_LIMIT = 1000


def get_calls_used():
    row = db().execute("SELECT v FROM settings WHERE k='autodev_calls_used'").fetchone()
    try:
        return int(row["v"]) if row else 0
    except (TypeError, ValueError):
        return 0


def bump_calls(n):
    db().execute("INSERT INTO settings(k,v) VALUES('autodev_calls_used',?) "
                 "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(get_calls_used() + n),))
    db().commit()


def err(msg, code=400):
    return jsonify({"error": msg}), code


def _int(v, default, lo, hi):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def clean_criteria(raw):
    c = scoring.default_criteria()
    raw = raw or {}
    z = str(raw.get("zip", c["zip"])).strip()
    if not re.fullmatch(r"\d{5}", z):
        raise ValueError("ZIP must be 5 digits")
    c["zip"] = z
    c["radius"] = _int(raw.get("radius"), c["radius"], 1, 500)
    c["max_price"] = _int(raw.get("max_price"), c["max_price"], 500, 200000)
    c["max_miles"] = _int(raw.get("max_miles"), c["max_miles"], 1000, 500000)
    c["max_year"] = _int(raw.get("max_year"), c["max_year"], 1990, 2100)
    mn = raw.get("min_year")
    c["min_year"] = _int(mn, None, 1990, 2100) if mn not in (None, "") else None
    c["body"] = str(raw.get("body") or "SUV").strip().title()
    c["body"] = c["body"] if c["body"] in scoring.BODY_CHOICES else "SUV"
    brands = raw.get("brands", c["brands"])
    if isinstance(brands, str):
        brands = [b.strip() for b in brands.split(",")]
    brands = [b.strip().title() for b in brands if b and b.strip()]
    c["brands"] = [b for b in brands if re.fullmatch(r"[A-Za-z\- ]{2,20}", b)] or c["brands"]
    c["require_clean_title"] = bool(raw.get("require_clean_title", True))
    c["keyword"] = str(raw.get("keyword") or "").strip().lower()
    return c


@app.get("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/config")
def config():
    return jsonify({"defaults": scoring.default_criteria(), "provider": provider_name()})


@app.post("/api/settings")
def settings():
    key = (request.get_json(silent=True) or {}).get("autodev_key", "").strip()
    if key and not re.fullmatch(r"[A-Za-z0-9_.\-]{8,400}", key):
        return err("That doesn't look like an API key")
    db().execute("INSERT INTO settings(k,v) VALUES('autodev_key',?) "
                 "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (key,))
    db().commit()
    return jsonify({"provider": provider_name()})


@app.post("/api/search")
def search():
    try:
        c = clean_criteria((request.get_json(silent=True) or {}).get("criteria"))
    except ValueError as e:
        return err(str(e))
    key = get_key()
    calls = 0
    try:
        if key:
            raw, calls = providers.search_autodev(key, c)
        else:
            raw = providers.demo_listings()
    except providers.ProviderError as e:
        return err(str(e), 502)
    ranked = scoring.rank_listings(raw, c)
    bump_calls(calls)
    hidden = {r["key"] for r in db().execute("SELECT key FROM hidden").fetchall()}
    ranked = [l for l in ranked if _hidden_key(l) not in hidden]
    return jsonify({"source": provider_name(), "criteria": c, "api_calls": calls,
                    "count": len(ranked), "listings": ranked})


@app.post("/api/analyze")
def analyze():
    body = request.get_json(silent=True) or {}
    text = (body.get("text") or "").strip()
    if len(text) < 10:
        return err("Paste the listing text first")
    if len(text) > 20000:
        return err("Listing text is too long")
    try:
        c = clean_criteria(body.get("criteria"))
    except ValueError as e:
        return err(str(e))
    l = scoring.parse_listing_text(text)
    o = body.get("overrides") or {}
    for field, lo, hi in (("price", 1, 1000000), ("miles", 0, 1000000), ("year", 1980, 2100)):
        if o.get(field) not in (None, ""):
            l[field] = _int(o[field], l.get(field), lo, hi)
    if o.get("seller_type") in ("dealer", "private"):
        l["seller_type"] = o["seller_type"]
    l.setdefault("seller_type", None)
    l["id"] = "paste"
    l["eval"] = scoring.evaluate(l, c)
    return jsonify({"listing": l})


@app.post("/api/vin")
def vin():
    body = request.get_json(silent=True) or {}
    v = (body.get("vin") or "").strip().upper()
    year = (body.get("listing") or {}).get("year")
    res = scoring.vin_check(v, year)
    res["decoded"] = None
    if res["format_ok"]:
        try:
            r = requests.get(f"https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{v}",
                             params={"format": "json"}, timeout=8)
            d = r.json()["Results"][0]
            res["decoded"] = {k: d.get(k) for k in ("ModelYear", "Make", "Model", "Trim", "BodyClass",
                                                    "DriveType", "PlantCountry")}
            lst = body.get("listing") or {}
            if lst.get("make") and d.get("Make") and lst["make"].lower() not in d["Make"].lower():
                res["problems"].append(f"NHTSA decodes this VIN as {d['Make']}, listing says {lst['make']}.")
            if lst.get("model") and d.get("Model") and \
                    scoring._norm(lst["model"]) not in scoring._norm(d["Model"]) and \
                    scoring._norm(d["Model"]) not in scoring._norm(lst["model"]):
                res["problems"].append(f"NHTSA decodes this VIN as a {d['Model']}, listing says {lst['model']}.")
        except Exception:
            res["problems"].append("Couldn't reach the NHTSA decoder (offline?); only the local checks ran.")
    res["note"] = ("This checks that the VIN is well-formed and matches the listing. It does NOT confirm title status "
                   "or accident history: run Carfax/AutoCheck and NMVTIS for that.")
    return jsonify(res)


@app.post("/api/carfax")
def carfax():
    """Salvage/title check for a VIN. (No Carfax account on file: uses the VIN check plus ad-text flags.)"""
    body = request.get_json(silent=True) or {}
    v = str(body.get("vin") or "").strip().upper()
    lst = body.get("listing") or {}
    res = scoring.vin_check(v, lst.get("year"))
    salvage = lst.get("clean_title") is False or bool(
        re.search(r"salvage|rebuilt|flood|branded|junk|reconstruct", str(lst.get("text") or ""), re.I))
    problems = list(res.get("problems") or [])
    if salvage:
        problems.append("Salvage/rebuilt/flood/branded history flagged for this VIN.")
    return jsonify({"vin": v, "format_ok": res["format_ok"], "check_digit_ok": res["check_digit_ok"],
                    "model_year_from_vin": res["model_year_from_vin"], "year_matches": res["year_matches"],
                    "salvage": salvage, "problems": problems,
                    "note": "No Carfax account on file; this ran the local VIN check plus ad-history flags. "
                            "Confirm salvage/title history with a Carfax or AutoCheck report before buying."})


@app.get("/api/usage")
def usage():
    return jsonify({"used": get_calls_used(), "limit": CALLS_LIMIT})


@app.post("/api/history")
def history():
    """Structured Carfax/AutoCheck-style history report from locally-checkable data."""
    body = request.get_json(silent=True) or {}
    l = dict(body.get("listing") or {})
    v = str(l.get("vin") or body.get("vin") or "").strip().upper()
    if v:
        l["vin"] = v
    salvage = body.get("salvage")
    if salvage is None:
        salvage = l.get("clean_title") is False or bool(
            re.search(r"salvage|rebuilt|flood|branded|junk|reconstruct", str(l.get("text") or ""), re.I))
    nicb_salvage = False
    try:
        nr = requests.post("https://www.nicb.org/vincheck", data={"vin": v}, headers={"User-Agent": "Mozilla/5.0"},
                            timeout=10)
        if "salvage" in nr.text.lower():
            nicb_salvage = True
    except Exception:
        pass
    if body.get("salvage") is None and nicb_salvage:
        salvage = True
    vres = scoring.vin_check(v, l.get("year"))
    decoded = None
    if vres["format_ok"]:
        try:
            r = requests.get(f"https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/{v}",
                             params={"format": "json"}, timeout=8)
            d = r.json()["Results"][0]
            decoded = {k: d.get(k) for k in ("ModelYear", "Make", "Model", "Trim", "BodyClass", "DriveType", "PlantCountry")}
        except Exception:
            decoded = None
    nicb = {"source": "NICB VINCheck", "status": "Lookup unavailable (site unreachable or blocked by bot protection)."}
    try:
        nr = requests.post("https://www.nicb.org/vincheck", data={"vin": v}, headers={"User-Agent": "Mozilla/5.0"},
                            timeout=10)
        nlow = nr.text.lower()
        hits = [s for s, label in (("salvage", "salvage"), ("theft", "theft"), ("flood", "flood")) if s in nlow]
        nicb = {"source": "NICB VINCheck", "status": "Match found (salvage/theft/flood)." if hits else
                "No record found in NICB VINCheck (theft/salvage/flood)."}
    except Exception:
        pass
    rep = scoring.history_report(l, salvage, vres, decoded)
    rep["nicb"] = nicb
    return jsonify(rep)


@app.post("/api/questions")
def questions():
    body = request.get_json(silent=True) or {}
    try:
        c = clean_criteria(body.get("criteria"))
    except ValueError:
        c = scoring.default_criteria()
    return jsonify({"text": scoring.build_questions(body.get("listing") or {}, c)})


def _row(r):
    return {"id": r["id"], "listing": json.loads(r["listing"]), "note": r["note"], "created": r["created"]}


def _hidden_key(l):
    """Stable identity for a listing across searches: VIN when present, else a composite of its fields."""
    if not isinstance(l, dict):
        return None
    v = str(l.get("vin") or l.get("id") or "").strip().upper()
    if re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", v):
        return "vin:" + v
    parts = [str(l.get(k) or "").strip().lower() for k in ("year", "make", "model", "trim", "price")]
    return "l:" + "_".join(parts)


def _hidden_rows():
    return db().execute("SELECT * FROM hidden ORDER BY id DESC").fetchall()


@app.get("/api/shortlist")
def shortlist_list():
    rows = db().execute("SELECT * FROM shortlist ORDER BY id DESC").fetchall()
    return jsonify([_row(r) for r in rows])


@app.post("/api/shortlist")
def shortlist_add():
    body = request.get_json(silent=True) or {}
    l = body.get("listing")
    if not isinstance(l, dict):
        return err("Missing listing")
    l.pop("text", None) if len(json.dumps(l)) > 20000 else None
    cur = db().execute("INSERT INTO shortlist(listing, note) VALUES(?,?)",
                       (json.dumps(l), str(body.get("note", ""))[:2000]))
    db().commit()
    return jsonify({"id": cur.lastrowid})


@app.patch("/api/shortlist/<int:sid>")
def shortlist_note(sid):
    note = str((request.get_json(silent=True) or {}).get("note", ""))[:2000]
    db().execute("UPDATE shortlist SET note=? WHERE id=?", (note, sid))
    db().commit()
    return jsonify({"ok": True})


@app.delete("/api/shortlist/<int:sid>")
def shortlist_del(sid):
    db().execute("DELETE FROM shortlist WHERE id=?", (sid,))
    db().commit()
    return jsonify({"ok": True})


@app.get("/api/hidden")
def hidden_list():
    rows = _hidden_rows()
    return jsonify([{"id": r["id"], "key": r["key"], "listing": json.loads(r["listing"]),
                     "created": r["created"]} for r in rows])


@app.post("/api/hidden")
def hidden_add():
    body = request.get_json(silent=True) or {}
    l = body.get("listing")
    key = str(body.get("key") or (_hidden_key(l) if isinstance(l, dict) else "") or "").strip()
    if not key:
        return err("Missing listing")
    db().execute("INSERT INTO hidden(key, listing) VALUES(?,?) "
                 "ON CONFLICT(key) DO UPDATE SET listing=excluded.listing, created=CURRENT_TIMESTAMP",
                 (key, json.dumps(l if isinstance(l, dict) else {})))
    db().commit()
    row = db().execute("SELECT * FROM hidden WHERE key=?", (key,)).fetchone()
    return jsonify({"id": row["id"], "key": key})


@app.delete("/api/hidden/<int:sid>")
def hidden_del(sid):
    db().execute("DELETE FROM hidden WHERE id=?", (sid,))
    db().commit()
    return jsonify({"ok": True})


if __name__ == "__main__":
    # Bound to all interfaces so it's reachable from other devices on your LAN (e.g. a phone at 192.168.1.x).
    # Still not exposed to the internet: this app stores your API key and notes.
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 6500)), debug=False)
