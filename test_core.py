"""Run with: python test_core.py"""
import os
import tempfile

os.environ["CARFINDER_DB"] = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ.pop("AUTODEV_API_KEY", None)

import app as appmod  # noqa: E402
import scoring  # noqa: E402

C = scoring.default_criteria()

CRV = """The CR-V Touring is the top trim level, equipped with convenient features such as cruise control. I purchased this vehicle used in January 2025. [Vehicle Information] -Model: 2016 Honda CR-V Touring (FWD) -Mileage: 97,643 miles (expected to be around 98,500s at sale) -Available: December 18-22, 2026 [Maintenance & History] -Clean title"""
COROLLA_LE = """LOW Miles 2020 Toyota Corrola LE 4 door, 4 cylinder, Automatic. Clean Title Vehicle with only 99,000 Miles."""
COROLLA_SE = """$14000 2020 Toyota Corolla SE with 105455 miles. Exterior: White. VIN: JTDS4RCE9LJ012820. Clean title. Text me at"""


def test_vin():
    assert scoring.vin_check("1M8GDM9AXKP042788")["check_digit_ok"]          # published example VIN
    assert not scoring.vin_check("1M8GDM9A1KP042788")["check_digit_ok"]      # tampered
    assert not scoring.vin_check("1M8GDM9AXKP04278I")["format_ok"]           # contains I
    assert scoring.vin_check("1M8GDM9AXKP042788", 2019)["model_year_from_vin"] == 2019


def test_parse_crv():
    l = scoring.parse_listing_text(CRV)
    assert (l["year"], l["make"], l["model"], l["miles"]) == (2016, "Honda", "CR-V", 97643), l
    assert l["clean_title"] is True and "price" not in l


def test_parse_corollas():
    a = scoring.parse_listing_text(COROLLA_LE)
    assert (a["year"], a["make"], a["model"], a["miles"]) == (2020, "Toyota", "Corolla", 99000), a
    b = scoring.parse_listing_text(COROLLA_SE)
    assert b["price"] == 14000 and b["miles"] == 105455 and b["vin"] == "JTDS4RCE9LJ012820", b


def test_evaluate_expected_verdicts():
    crv = scoring.parse_listing_text(CRV)
    crv["price"] = 14700
    e = scoring.evaluate(crv, C)
    assert e["matches"], e  # fits on paper
    assert any("No VIN" in f["msg"] for f in e["flags"])
    se = scoring.parse_listing_text(COROLLA_SE)
    e = scoring.evaluate(se, C)
    fails = {c["key"] for c in e["checks"] if c["status"] == "fail"}
    assert fails == {"body", "miles"}, fails  # sedan + 105k miles; 2020 is within the 2021-or-older rule
    assert any("Text-only" in f["msg"] for f in e["flags"])
    home = scoring.parse_listing_text(COROLLA_SE + " dealer from home")
    assert any(f["level"] == "danger" for f in scoring.evaluate(home, C)["flags"])


def test_api():
    c = appmod.app.test_client()
    r = c.post("/api/search", json={}).get_json()
    assert r["source"] == "demo" and r["count"] == 12
    top = r["listings"][0]
    assert top["eval"]["matches"]
    matches = [x for x in r["listings"] if x["eval"]["matches"]]
    assert all(x["make"] in ("Nissan", "Mazda", "Honda", "Toyota", "Subaru") for x in matches)
    bad = [x for x in r["listings"] if not x["eval"]["matches"]]
    assert any(x["model"] == "Corolla" for x in bad) and any(x["model"] == "RAV4" for x in bad)
    assert r["listings"][:len(matches)] == matches  # matches sort first
    assert c.post("/api/search", json={"criteria": {"zip": "abc"}}).status_code == 400

    a = c.post("/api/analyze", json={"text": CRV, "overrides": {"price": 14700, "seller_type": "private"}}).get_json()
    assert a["listing"]["price"] == 14700 and a["listing"]["eval"]["matches"]
    assert c.post("/api/analyze", json={"text": "x"}).status_code == 400

    q = c.post("/api/questions", json={"listing": a["listing"]}).get_json()["text"]
    assert "VIN" in q and "pre-purchase" in q

    v = c.post("/api/vin", json={"vin": "1M8GDM9AXKP042788"}).get_json()
    assert v["check_digit_ok"]

    sid = c.post("/api/shortlist", json={"listing": top, "note": "call Monday"}).get_json()["id"]
    assert c.get("/api/shortlist").get_json()[0]["note"] == "call Monday"
    c.patch(f"/api/shortlist/{sid}", json={"note": "visited"})
    assert c.get("/api/shortlist").get_json()[0]["note"] == "visited"
    c.delete(f"/api/shortlist/{sid}")
    assert c.get("/api/shortlist").get_json() == []

    assert c.post("/api/settings", json={"autodev_key": "bad key!"}).status_code == 400
    assert c.post("/api/settings", json={"autodev_key": "abcd1234efgh"}).get_json()["provider"] == "autodev"
    assert c.post("/api/settings", json={"autodev_key": ""}).get_json()["provider"] == "demo"
    assert c.get("/api/config").get_json()["provider"] == "demo"


class _Resp:
    def __init__(self, status, payload):
        self.status_code, self._p, self.text = status, payload, str(payload)

    def json(self):
        return self._p


SAMPLE = {"data": [{
    "@id": "x1", "vin": "JTMWFREVXGJ094409",
    "vehicle": {"vin": "JTMWFREVXGJ094409", "year": 2016, "make": "Toyota", "model": "RAV4", "trim": "XLE"},
    "retailListing": {"vdp": "https://dealer.example/vdp/1", "price": 14680, "miles": 90210, "used": True,
                      "dealer": "Leith Toyota", "city": "Raleigh", "state": "NC", "zip": "27616"},
    "history": {"accidents": True, "accidentCount": "1", "oneOwner": False, "usageType": "Rental"},
}]}


def test_hide():
    c = appmod.app.test_client()
    before = c.post("/api/search", json={}).get_json()["listings"]
    top = before[0]
    hid = c.post("/api/hidden", json={"listing": top}).get_json()["id"]
    assert hid
    assert c.get("/api/hidden").get_json()[0]["key"]
    after = c.post("/api/search", json={}).get_json()["listings"]
    assert all(x["id"] != top["id"] for x in after)       # hidden: gone from new searches
    assert len(after) == len(before) - 1
    assert c.delete(f"/api/hidden/{hid}").get_json()["ok"]
    assert c.get("/api/hidden").get_json() == []
    assert any(x["id"] == top["id"] for x in c.post("/api/search", json={}).get_json()["listings"])  # back after unhide


def test_sedan_body():
    se = scoring.parse_listing_text(COROLLA_SE)
    se["miles"] = 80000
    e = scoring.evaluate(se, {**C, "body": "Sedan"})
    assert e["matches"], e
    assert any(c["status"] == "pass" and "4-door" in c["msg"] for c in e["checks"])
    e = scoring.evaluate(scoring.parse_listing_text(CRV), {**C, "body": "Sedan"})
    assert not e["matches"]
    assert any(c["status"] == "fail" and "4-door" in c["msg"] for c in e["checks"])
    assert appmod.clean_criteria({"body": "Sedan"})["body"] == "Sedan"
    assert appmod.clean_criteria({"body": "banana"})["body"] == "SUV"


def test_body_types():
    t = scoring.parse_listing_text("2018 Toyota Tacoma Off-Road, 40,000 miles, $12,000, clean title")
    t["price"] = 12000
    e = scoring.evaluate(t, {**C, "body": "Truck"})
    assert e["matches"], e
    assert any(c["status"] == "pass" and c["key"] == "body" for c in e["checks"])
    e = scoring.evaluate(t, {**C, "body": "Coupe"})
    assert not e["matches"]
    assert any(c["status"] == "fail" and c["key"] == "body" for c in e["checks"])
    assert appmod.clean_criteria({"body": "Truck"})["body"] == "Truck"
    assert appmod.clean_criteria({"body": "banana"})["body"] == "SUV"


def test_keyword_search():
    c = appmod.app.test_client()
    r = c.post("/api/search", json={"criteria": {"keyword": "corolla"}}).get_json()
    assert r["source"] == "demo" and r["count"] >= 1
    assert all("orolla" in x["model"] for x in r["listings"])
    r = c.post("/api/search", json={"criteria": {"keyword": "tacoma"}}).get_json()
    assert r["count"] == 0
    r = c.post("/api/search", json={"criteria": {"keyword": "honda"}}).get_json()
    assert r["count"] >= 1 and all(x["make"] == "Honda" for x in r["listings"])
    assert appmod.clean_criteria({"keyword": "  RAV4 "})["keyword"] == "rav4"


def test_carfax_and_usage():
    c = appmod.app.test_client()
    r = c.post("/api/carfax", json={"vin": "JTDS4RCE9LJ012820", "listing": {"clean_title": False}}).get_json()
    assert r["salvage"] and any("salvage" in p.lower() for p in r["problems"])
    r = c.post("/api/carfax", json={"vin": "1M8GDM9AXKP042788", "listing": {}}).get_json()
    assert not r["salvage"] and r["check_digit_ok"]
    u = c.get("/api/usage").get_json()
    assert u["limit"] == 1000 and isinstance(u["used"], int)


def test_history_report():
    c = appmod.app.test_client()
    r = c.post("/api/history", json={"vin": "JTDS4RCE9LJ012820",
                                    "listing": {"clean_title": False, "make": "Toyota", "model": "Corolla", "year": 2020}}).get_json()
    assert r["title"]["salvage"] and r["vehicle"]["year"] == 2020
    assert "No record found" in r["title"]["nmvtis"]
    r = c.post("/api/history", json={"vin": "1M8GDM9AXKP042788", "listing": {}}).get_json()
    assert not r["title"]["salvage"] and not r["assessment"]["buyer_risk_summary"].startswith("Buyer risk summary: this vehicle has a salvage")


def test_autodev_provider():
    import providers
    calls = []

    def fake_get(url, params=None, headers=None, timeout=None):
        calls.append((url, dict(params), dict(headers)))
        return _Resp(200, SAMPLE if params["vehicle.make"] == "Toyota" else {"data": []})

    providers.requests.get, providers.time.sleep = fake_get, lambda s: None
    rows, n = providers.search_autodev("KEY12345", C)
    assert n == 5 and len(calls) == 5 and len(rows) == 1                 # one call per brand, short pages stop paging
    url, p, h = calls[0]
    assert url == "https://api.auto.dev/listings" and h["Authorization"] == "Bearer KEY12345"
    assert p["zip"] == "27511" and p["distance"] == 25 and p["limit"] == 20
    assert p["retailListing.price"] == "0-15000" and p["retailListing.miles"] == "0-100000"
    assert p["vehicle.year"] == "1990-2021" and p["vehicle.model"].startswith("RAV4")
    r = rows[0]
    assert (r["make"], r["price"], r["miles"], r["seller_name"], r["seller_type"]) == ("Toyota", 14680, 90210, "Leith Toyota", "dealer")
    e = scoring.evaluate(r, C)
    msgs = " ".join(f["msg"] for f in e["flags"])
    assert e["matches"] and "accident" in msgs and "Rental" in msgs

    providers.requests.get = lambda *a, **k: _Resp(401, {})
    try:
        providers.search_autodev("bad", C)
        assert False, "expected ProviderError"
    except providers.ProviderError as ex:
        assert "rejected" in str(ex)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
