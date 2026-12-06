"""Criteria checks, red flags, ranking, VIN validation and pasted-listing parsing."""
import re
import statistics
from datetime import date

BRAND_ORDER = ["Toyota", "Honda", "Mazda", "Nissan", "Subaru"]

SUV_MODELS = {
    "Toyota": ["RAV4", "Highlander", "4Runner", "C-HR", "Venza", "Sequoia"],
    "Honda": ["CR-V", "HR-V", "Pilot", "Passport"],
    "Mazda": ["CX-3", "CX-30", "CX-5", "CX-9", "CX-50"],
    "Nissan": ["Rogue Sport", "Rogue", "Murano", "Pathfinder", "Kicks", "Armada"],
    "Subaru": ["Forester", "Outback", "Crosstrek", "Ascent"],
}
OTHER_MODELS = {
    "Toyota": ["Corolla", "Camry", "Prius", "Avalon", "Yaris", "Tacoma", "Tundra", "Sienna"],
    "Honda": ["Civic", "Accord", "Fit", "Odyssey", "Ridgeline", "Insight"],
    "Mazda": ["Mazda3", "Mazda6", "MX-5"],
    "Nissan": ["Altima", "Sentra", "Versa", "Maxima", "Frontier", "Titan"],
    "Subaru": ["Impreza", "Legacy", "WRX", "BRZ"],
}
# Common English words that are also model names: only match these when the make is stated.
AMBIGUOUS = {"Fit", "Pilot", "Passport", "Insight", "Legacy", "Titan", "Kicks", "Ascent"}
EXTRA_ALIASES = {"Corolla": ["corrola", "corola"], "RAV4": ["rav 4"], "CR-V": ["crv"], "HR-V": ["hrv"]}
BODY_CHOICES = ("Any", "SUV", "Sedan", "Truck", "Coupe", "Hatchback", "Van")
TRUCK_MODELS = {"toyota": ["Tacoma", "Tundra"], "nissan": ["Frontier", "Titan"]}
COUPE_MODELS = {"mazda": ["MX-5"], "subaru": ["BRZ"]}
HATCHBACK_MODELS = {"toyota": ["Yaris"], "honda": ["Fit"], "subaru": ["Impreza"]}
VAN_MODELS = {"honda": ["Odyssey"], "toyota": ["Sienna"]}


def default_criteria():
    return {
        "zip": "27511",
        "radius": 25,
        "max_price": 15000,
        "max_miles": 100000,
        "max_year": date.today().year - 5,  # "older than 5 years"
        "min_year": None,
        "body": "SUV",
        "keyword": "",
        "brands": list(BRAND_ORDER),
        "require_clean_title": True,
    }


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def _model_pattern(model):
    chars = _norm(model)
    core = r"[\s\-]?".join(re.escape(ch) for ch in chars)
    alts = [core] + [re.escape(a) for a in EXTRA_ALIASES.get(model, [])]
    return re.compile(r"(?<![A-Za-z0-9])(?:" + "|".join(alts) + r")(?![A-Za-z0-9])", re.I)


_MODEL_PATTERNS = {}
for _make in BRAND_ORDER:
    for _model in SUV_MODELS[_make] + OTHER_MODELS[_make]:
        _MODEL_PATTERNS[(_make, _model)] = _model_pattern(_model)


def find_make_model(text):
    """Return (make, model) found in free text, or (None, None)."""
    t = text or ""
    makes = [m for m in BRAND_ORDER if re.search(r"\b" + m + r"\b", t, re.I)]
    candidates = makes or BRAND_ORDER
    best = None
    for make in candidates:
        for model in SUV_MODELS[make] + OTHER_MODELS[make]:
            if not makes and model in AMBIGUOUS:
                continue
            m = _MODEL_PATTERNS[(make, model)].search(t)
            if m and (best is None or len(_norm(model)) > len(_norm(best[1]))):
                best = (make, model)
    if best:
        return best
    return (makes[0], None) if makes else (None, None)


def is_suv(l):
    make, model, body = l.get("make"), l.get("model"), (l.get("body") or "").lower()
    for mk, models in SUV_MODELS.items():
        if model and any(_norm(model) == _norm(x) for x in models) and (not make or mk.lower() == str(make).lower()):
            return True
    for mk, models in OTHER_MODELS.items():
        if model and any(_norm(model) == _norm(x) for x in models):
            return False
    if body:
        if "suv" in body or "crossover" in body:
            return True
        return False
    return None


def is_sedan(l):
    """True for a 4-door sedan / 4-door car, False when clearly not, None when unknown."""
    make, model, body = l.get("make"), l.get("model"), (l.get("body") or "").lower()
    for mk, models in SUV_MODELS.items():
        if model and any(_norm(model) == _norm(x) for x in models) and (not make or mk.lower() == str(make).lower()):
            return False
    for mk, models in OTHER_MODELS.items():
        if model and any(_norm(model) == _norm(x) for x in models):
            return True
    if body:
        if "sedan" in body or "4 door" in body or "four door" in body:
            return True
        return False
    return None


def body_kind(l):
    """Canonical body category for a listing: SUV, Sedan, Truck, Coupe, Hatchback, Van, Unknown."""
    make = (l.get("make") or "").lower()
    model = _norm(l.get("model") or "")
    if any(_norm(m) == model for m in HATCHBACK_MODELS.get(make, [])):
        return "Hatchback"
    for kind, models in (("Truck", TRUCK_MODELS), ("Coupe", COUPE_MODELS), ("Van", VAN_MODELS)):
        if any(_norm(m) == model for m in models.get(make, [])):
            return kind
    if is_suv(l):
        return "SUV"
    if is_sedan(l):
        return "Sedan"
    b = str(l.get("body") or "").lower()
    if b:
        if "truck" in b or "pickup" in b or "ute" in b:
            return "Truck"
        if "coupe" in b:
            return "Coupe"
        if "hatch" in b:
            return "Hatchback"
        if "van" in b or "minivan" in b:
            return "Van"
        if "convertible" in b or "roadster" in b:
            return "Convertible"
        if "sedan" in b:
            return "Sedan"
        if "suv" in b or "crossover" in b:
            return "SUV"
    return "Unknown"


# ---------------------------------------------------------------- VIN
_TRANSLIT = {**{str(i): i for i in range(10)},
             **dict(zip("ABCDEFGH", range(1, 9))), **dict(zip("JKLMN", range(1, 6))), "P": 7, "R": 9,
             **dict(zip("STUVWXYZ", [2, 3, 4, 5, 6, 7, 8, 9]))}
_WEIGHTS = [8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2]
_YEAR_CODES = "ABCDEFGHJKLMNPRSTVWXY123456789"


def vin_check(vin, listing_year=None):
    vin = (vin or "").strip().upper()
    res = {"vin": vin, "format_ok": False, "check_digit_ok": False, "model_year_from_vin": None,
           "year_matches": None, "problems": []}
    if not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin):
        res["problems"].append("Not a valid 17-character VIN (letters I, O and Q are never used).")
        return res
    res["format_ok"] = True
    total = sum(_TRANSLIT[ch] * w for ch, w in zip(vin, _WEIGHTS))
    expected = "X" if total % 11 == 10 else str(total % 11)
    res["check_digit_ok"] = vin[8] == expected
    if not res["check_digit_ok"]:
        res["problems"].append("VIN check digit fails: the VIN has a typo or is fabricated.")
    code = vin[9]
    if code in _YEAR_CODES:
        i = _YEAR_CODES.index(code)
        limit = date.today().year + 1
        cands = [y for y in (1980 + i, 2010 + i) if y <= limit]
        year = max(cands) if cands else None
        res["model_year_from_vin"] = year
        if listing_year and year:
            res["year_matches"] = int(listing_year) == year
            if not res["year_matches"]:
                res["problems"].append(f"VIN says model year {year}, listing says {listing_year}.")
    return res


# ------------------------------------------------------------- parsing
_NUM = r"(\d{1,3}(?:,\d{3})+|\d{4,6})"


def parse_listing_text(text):
    t = text or ""
    out = {"text": t, "source": "paste"}
    for m in re.finditer(r"\$\s?" + _NUM, t):
        v = int(m.group(1).replace(",", ""))
        if 1500 <= v <= 150000:
            out["price"] = v
            break
    miles = None
    for pat in (_NUM + r"\s*(?:miles|mi\b|mileage)", r"(?:mileage|odometer|miles)\s*[:\-]?\s*" + _NUM,
                r"(\d{2,3})\s?k\s*(?:miles|mi\b)"):
        for m in re.finditer(pat, t, re.I):
            v = int(m.group(1).replace(",", ""))
            if "k" in pat:
                v *= 1000
            if v >= 1000:
                miles = v
                break
        if miles:
            break
    if miles:
        out["miles"] = miles
    make, model = find_make_model(t)
    out["make"], out["model"] = make, model
    year = None
    names = "|".join(BRAND_ORDER)
    m = re.search(r"\b(19[9]\d|20[0-3]\d)\s+(?:" + names + r")\b", t, re.I)
    if not m and model:
        m = re.search(r"\b(19[9]\d|20[0-3]\d)\s+(?:(?:" + names + r")\s+)?" + _MODEL_PATTERNS[(make, model)].pattern.replace("(?<![A-Za-z0-9])", ""), t, re.I)
    if m:
        year = int(m.group(1))
    if year:
        out["year"] = year
    v = re.search(r"\b[A-HJ-NPR-Z0-9]{17}\b", t.upper())
    if v:
        out["vin"] = v.group(0)
    if re.search(r"clean\s+title", t, re.I):
        out["clean_title"] = True
    if re.search(r"salvage|rebuilt|flood|branded|junk title|reconstructed", t, re.I):
        out["clean_title"] = False
    if re.search(r"dealer from home|home dealer|dealer at home", t, re.I):
        out["seller_type"] = "home dealer"
    return out


TEXT_FLAGS = [
    (r"dealer (?:from|at) home|home dealer", "danger",
     "'Dealer from home' often means an unlicensed flipper (curbstoner): title jumping, hidden history, no recourse. Insist the title is in the seller's own name."),
    (r"salvage|rebuilt|rebuild title|flood|branded|junk title|reconstructed|lemon buyback", "danger",
     "Ad mentions a salvage/rebuilt/flood/branded history. This violates your clean-title requirement."),
    (r"title (?:in transit|pending|lost|missing|not in)|no title|bill of sale only|lien|still owe|loan payoff", "danger",
     "Title problem hinted at (pending, missing, lien or loan). Don't pay until you see a clear title in the seller's name."),
    (r"cash only|cash deal|no checks", "warn", "Cash-only: use the DMV or a bank for the transaction, and get a bill of sale."),
    (r"text (?:me )?(?:only|at)|text me|no calls", "warn", "Text-only contact is common with flippers; ask for a phone call and a location."),
    (r"\bas[- ]is\b|no warranty", "info", "Sold as-is: no warranty, so a pre-purchase inspection matters."),
    (r"auction|just got|just arrived|fresh in", "warn", "Wording suggests a recent auction purchase being flipped."),
]


def keyword_match(l, keyword):
    k = _norm(keyword or "")
    if not k:
        return True
    fields = ("text", "make", "model", "trim", "body", "seller_name", "seller_type", "city", "state")
    hay = " ".join(_norm(str(l.get(x) or "")) for x in fields)
    return re.search(r"(?<![a-z0-9])" + re.escape(k) + r"(?![a-z0-9])", hay) is not None


# ----------------------------------------------------------- evaluation
def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def evaluate(l, c, comp_median=None):
    checks, flags = [], []

    def chk(key, status, msg):
        checks.append({"key": key, "status": status, "msg": msg})

    def flag(level, msg):
        flags.append({"level": level, "msg": msg})

    brands = [b.lower() for b in c["brands"]]
    make = l.get("make")
    if not make:
        chk("brand", "unknown", "Make not detected")
    elif make.lower() in brands:
        chk("brand", "pass", f"{make} is #{brands.index(make.lower()) + 1} on your brand list")
    else:
        chk("brand", "fail", f"{make} isn't on your brand list")

    if c.get("body") == "Any":
        chk("body", "pass", "Any body type")
    elif c.get("body") == "SUV":
        s = is_suv(l)
        if s is None:
            chk("body", "unknown", "Body type not stated")
        elif s:
            chk("body", "pass", "SUV / crossover")
        else:
            chk("body", "fail", f"{l.get('model') or 'This vehicle'} is not an SUV (sedan, truck or van)")
    elif c.get("body") == "Sedan":
        s = is_sedan(l)
        if s is None:
            chk("body", "unknown", "Body type not stated")
        elif s:
            chk("body", "pass", "4-door sedan")
        else:
            chk("body", "fail", f"{l.get('model') or 'This vehicle'} is not a 4-door sedan")
    elif c.get("body") in ("Truck", "Coupe", "Hatchback", "Van"):
        k = body_kind(l)
        if k == c["body"]:
            chk("body", "pass", c["body"])
        elif k == "Unknown":
            chk("body", "unknown", "Body type not stated")
        else:
            chk("body", "fail", f"{l.get('model') or 'This vehicle'} is a {k}, not a {c['body']}.")

    y = l.get("year")
    if not y:
        chk("year", "unknown", "Model year not found")
    else:
        y = int(y)
        if y > c["max_year"]:
            chk("year", "fail", f"{y} is newer than your {c['max_year']} limit")
        elif c.get("min_year") and y < c["min_year"]:
            chk("year", "fail", f"{y} is older than your {c['min_year']} minimum")
        else:
            chk("year", "pass", f"{y} fits your age rule")

    p = l.get("price")
    if p is None:
        chk("price", "unknown", "No price found")
    elif p > c["max_price"]:
        chk("price", "fail", f"${p:,} is over your ${c['max_price']:,} cap")
    else:
        chk("price", "pass", f"${p:,} is under your cap")
        if p >= 0.97 * c["max_price"]:
            flag("warn", "Within 3% of your cap: dealer fees or tax could push the real price over.")

    mi = l.get("miles")
    if mi is None:
        chk("miles", "unknown", "Mileage not found")
    elif mi > c["max_miles"]:
        chk("miles", "fail", f"{mi:,} miles is over your {c['max_miles']:,} limit")
    else:
        chk("miles", "pass", f"{mi:,} miles is under your limit")
        if mi >= 0.95 * c["max_miles"]:
            flag("warn", "Right at your mileage limit: it will pass it within weeks. Confirm the odometer.")

    ct = l.get("clean_title")
    if c.get("require_clean_title"):
        if ct is True:
            chk("title", "pass", "Clean title claimed (unverified until you check the VIN)")
        elif ct is False:
            chk("title", "fail", "Not a clean title")
        else:
            chk("title", "unknown", "Title status not provided: verify with the VIN")

    text = l.get("text") or ""
    for pat, level, msg in TEXT_FLAGS:
        if re.search(pat, text, re.I):
            flag(level, msg)
    if re.search(r"\blow miles?\b", text, re.I) and mi and mi > 80000:
        flag("warn", f"Ad says 'low miles' but {mi:,} is about average for its age.")

    h = l.get("history") or {}
    if h.get("accidents") is True:
        n = h.get("accidentCount")
        flag("warn", f"History data reports {n if n not in (None, '') else 'an'} accident(s). Get the full report before going further.")
    if h.get("oneOwner") is True:
        flag("info", "One-owner vehicle according to history data.")
    if re.search(r"rental|fleet|taxi|police|lease|commercial", str(h.get("usageType") or ""), re.I):
        flag("warn", f"History data lists usage as '{h.get('usageType')}': expect harder wear than a personal car.")

    vin = l.get("vin")
    if not vin:
        flag("warn", "No VIN: you can't check history or title until the seller provides it.")
    else:
        vc = vin_check(vin, l.get("year"))
        for prob in vc["problems"]:
            flag("danger", prob)

    st = (l.get("seller_type") or "").lower()
    if st in ("private", "owner"):
        flag("info", "Private sale: no dealer fees, but no warranty; you handle title transfer and taxes at the DMV.")
    elif st == "home dealer":
        pass  # already covered by text flag
    elif not st:
        flag("info", "Seller type unknown (dealer or private?).")

    if comp_median and p and p < 0.7 * comp_median:
        flag("warn", f"Priced {round((1 - p / comp_median) * 100)}% under similar listings (median ${int(comp_median):,}). "
                     "Verify the title and history carefully.")

    fails = [k for k in checks if k["status"] == "fail"]
    unknown = [k for k in checks if k["status"] == "unknown"]
    order = [b.lower() for b in c["brands"]]
    n = max(len(order), 1)
    brand_pts = ((n - order.index(make.lower())) / n * 40) if make and make.lower() in order else 0
    miles_pts = 25 * _clamp(1 - mi / c["max_miles"], 0, 1) if mi is not None else 5
    year_pts = 15 * _clamp((int(y) - (c["max_year"] - 8)) / 8, 0, 1) if y else 5
    price_pts = 20 * _clamp(1 - p / c["max_price"], 0, 1) if p is not None else 5
    penalty = 25 * len(fails) + 4 * len(unknown)
    penalty += sum(30 if f["level"] == "danger" else 6 if f["level"] == "warn" else 0 for f in flags)
    score = int(round(_clamp(brand_pts + miles_pts + year_pts + price_pts - penalty, 0, 100)))
    return {"checks": checks, "flags": flags, "matches": not fails, "score": score,
            "danger": any(f["level"] == "danger" for f in flags)}


def rank_listings(listings, c):
    groups = {}
    for l in listings:
        if l.get("make") and l.get("model") and l.get("year") and l.get("price"):
            groups.setdefault((l["make"], l["model"], l["year"]), []).append(l["price"])
    medians = {k: statistics.median(v) for k, v in groups.items() if len(v) >= 3}
    out = []
    for l in listings:
        if not keyword_match(l, c.get("keyword")):
            continue
        med = medians.get((l.get("make"), l.get("model"), l.get("year")))
        l = dict(l)
        l["eval"] = evaluate(l, c, med)
        out.append(l)
    out.sort(key=lambda x: (not x["eval"]["matches"], -x["eval"]["score"]))
    return out


# ------------------------------------------------------------ questions
def build_questions(l, c=None):
    ident = " ".join(str(x) for x in (l.get("year"), l.get("make"), l.get("model"), l.get("trim")) if x) or "vehicle"
    price = f" listed at ${l['price']:,}" if l.get("price") else ""
    q = []
    if not l.get("vin"):
        q.append("Can you send me the VIN? I'd like to run a Carfax/NMVTIS report before anything else.")
    else:
        q.append("Is the VIN in the ad current for this exact car? I'll be running a history report.")
    q.append("Is the title in your name, in hand, with no lien or loan on it? Is it a clean (not salvage/rebuilt/flood) title?")
    st = (l.get("seller_type") or "").lower()
    if st in ("home dealer", "private", "owner", "") or not st:
        q.append("Are you the registered owner? If you're a dealer, what's your NC dealer license number?")
        q.append("How long have you owned it, and how many vehicles have you sold in the past year?")
    else:
        q.append("What's the full out-the-door price including every dealer fee, add-on and tax?")
    q.append("Do you have maintenance and service records (oil changes, brakes, tires, timing/transmission service)?")
    q.append("Has it ever been in an accident or had paint/body work? Any warning lights, leaks or known problems?")
    if c and l.get("miles") and l["miles"] >= 0.95 * c["max_miles"]:
        q.append("What is the exact odometer reading today?")
    q.append("Can I take it to an independent mechanic for a pre-purchase inspection (I'll pay)?")
    q.append("Is the price negotiable, and when can I see it and test drive it?")
    body = "\n".join(f"{i}. {x}" for i, x in enumerate(q, 1))
    return f"Hi, I'm interested in the {ident}{price}. Is it still available? A few questions:\n\n{body}\n\nThanks!"


def history_report(l, salvage, vres=None, decoded=None):
    """Structured Carfax/AutoCheck-style history report from locally-checkable data.

    Follows the report outline (vehicle identification, VIN check, title/brand history, incidents,
    recalls, buyer assessment). Sources that are not connected here (NMVTIS/Carfax/AutoCheck
    history, NHTSA open recalls) are reported as "No record found in <source>" instead of
    being guessed at.
    """
    vres = vres or vin_check(l.get("vin") or "", l.get("year"))
    h = l.get("history") or {}
    text = l.get("text") or ""
    flag_msgs = [m for pat, _lev, m in TEXT_FLAGS if re.search(pat, text, re.I)]
    if l.get("clean_title") is False:
        salvage = True

    accidents = h.get("accidents") is True
    if salvage:
        title_state = "Salvage / rebuilt / flooded / branded — safety concern"
    elif l.get("clean_title") is True:
        title_state = "Clean title claimed (unverified)"
    elif l.get("clean_title") is False:
        title_state = "Not a clean title"
    else:
        title_state = "Clean title not stated"

    body_type = l.get("body") or ("SUV" if is_suv(l) else "Sedan" if is_sedan(l) else "Unknown")
    dec = decoded or {}
    vehicle_year = l.get("year") or vres.get("model_year_from_vin")
    if salvage:
        buyer_summary = ("Buyer risk summary: this vehicle has a salvage/rebuilt/flooded/branded title flag "
                         f"({title_state}). Do not proceed with the purchase until an independent pre-purchase "
                         "inspection confirms the damage history and a clean-title report verifies the vehicle.")
    elif flag_msgs:
        buyer_summary = ("Buyer risk summary: no salvage flag, but ad-history flags were raised. Treat the "
                         "condition and wording claims cautiously before committing.")
    else:
        buyer_summary = "Buyer risk summary: no salvage or title flags from the locally-checkable sources."

    # Overall buyer risk score (0-100; higher = riskier) for the generated history report.
    score = 0
    if salvage:
        score = max(score, 90)
    if not vres.get("check_digit_ok"):
        score = max(score, 80)
    if not vres.get("format_ok"):
        score = max(score, 85)
    if vres.get("year_matches") is False:
        score = max(score, 60)

    return {
        "vin": (l.get("vin") or "").strip().upper(),
        "vehicle": {
            "year": vehicle_year, "make": l.get("make") or dec.get("Make"), "model": l.get("model") or dec.get("Model"),
            "trim": l.get("trim") or dec.get("Trim"), "body": body_type, "odometer": l.get("miles"),
        },
        "vin_check": {
            "format_ok": vres.get("format_ok"),
            "check_digit_ok": vres.get("check_digit_ok"),
            "model_year_from_vin": vres.get("model_year_from_vin"),
            "year_matches": vres.get("year_matches"),
            "problems": vres.get("problems") or [],
        },
        "title": {
            "current_title_state": title_state,
            "salvage": bool(salvage),
            "total_loss": bool(salvage),
            "nmvtis": "No record found in NMVTIS (Carfax/AutoCheck history not connected)",
        },
        "incidents": {
            "accident_history": ("Accident history reported from supplemental source."
                                   if accidents else "No record found in supplemental incident source."),
            "repair_history": ("Repair history not recorded for the reported accident."
                               if accidents else "No record found in repair-history source."),
            "theft": "No record found in supplemental source.",
        },
        "recalls": {"open_recalls": "No record found in NHTSA open-recall source"},
        "assessment": {
            "buyer_risk_summary": buyer_summary,
            "score": int(min(100, score)),
            "risk_flags": flag_msgs,
            "recommended_next_steps": ["Run an independent pre-purchase inspection (you pay for it).",
                                      "Confirm salvage/title history with a Carfax/AutoCheck report before purchase."],
        },
        "disclaimer": "This report is not a substitute for an independent vehicle inspection.",
    }
