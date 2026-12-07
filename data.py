import hashlib
import os
import re
import secrets
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st

import config

SCHEMA_FILE = Path(__file__).parent / "database" / "motor_mate_schema.sql"

ADMIN = {"id": "ADM-001", "username": "admin", "password": "garage123", "role": "admin"}

# Repair job statuses, in workflow order. Only "Completed" jobs move to History.
REPAIR_STATUSES = ["Pending", "In Progress", "Awaiting Parts", "Ready for Pickup", "Completed"]
ACTIVE_STATUSES = REPAIR_STATUSES[:-1]
BILLABLE_STATUSES = ("Ready for Pickup", "Completed")
_LEGACY_REPAIR = {"Scheduled": "Pending", "Checked In": "Pending", "Requested": "Pending", "Inspection": "Pending"}

PART_STATUSES = ["Requested", "Ordered", "Received"]
PARTS_CATALOG = {            # part name -> unit price (USD); used by the parts dropdown and invoices
    "Brake Pads (front set)": 85.00, "Brake Pads (rear set)": 75.00, "Brake Rotor": 68.00, "Brake Fluid (1 qt)": 12.50,
    "Oil Filter": 12.00, "Synthetic Oil (5 qt)": 38.00, "Air Filter": 22.00, "Cabin Air Filter": 24.00,
    "Spark Plug": 9.50, "Ignition Coil": 64.00, "Oxygen Sensor": 79.00, "All-Season Tire": 145.00,
    "Wiper Blades (pair)": 28.00, "Battery 12V": 159.00,
}


# ───────────────────────────── date helpers ─────────────────────────────
def shop_now() -> datetime:
    return datetime.now(ZoneInfo("America/Detroit")).replace(tzinfo=None)


def today_long() -> str:
    return shop_now().strftime("%B %d, %Y")


def fmt_day(d: date) -> str:
    return d.strftime("%b %d, %Y")


def fmt_clock(t: time) -> str:
    return t.strftime("%I:%M %p").lstrip("0")


def _open_day(start: date, step: int) -> date:
    """`start`, or the nearest open shop day in the direction of `step`."""
    d = start
    while config.SHOP_HOURS.get(d.weekday()) is None:
        d += timedelta(days=step)
    return d


# ───────────────────────────── sample data ─────────────────────────────
_SEED_DESC = {
    "Oil Change": "Drain and replace engine oil, new oil filter and a quick fluid check.",
    "Brake Repair": "Inspection and repair of pads, rotors and brake fluid for safe, quiet stopping.",
    "Engine Diagnostics": "Read fault codes, test sensors and explain what the check-engine light means.",
    "Tire Services": "Rotation, balancing, pressure check and tire replacement when needed.",
}

def build_seed(history: bool = True) -> dict:
    """Sample records with dates relative to today, so the demo never looks stale."""
    today = shop_now().date()

    def day(offset: int) -> date:
        return _open_day(today + timedelta(days=offset), 1 if offset >= 0 else -1)

    def appt(aid, cust, veh, svc, d, hh, mm, status, notes="", sched=True, message=""):
        t = time(hh, mm)
        created = datetime.combine(d - timedelta(days=3), time(9, 15))
        rec = {"id": aid, "customer": cust, "vehicle": veh, "service": svc,
               "req": f"{d:%b %d} • {t:%I:%M %p}", "req_long": f"{d:%B %d, %Y} • {t:%I:%M %p}",
               "sched": None, "scheduled_at": None, "status": status, "notes": notes,
               "created": created.strftime("%B %d, %Y • %I:%M %p"), "decided_by": None, "owner_message": message}
        if status in ("Confirmed", "Completed") and sched:
            rec.update(sched=f"{d:%b %d, %Y} • {t:%I:%M %p}", scheduled_at=datetime.combine(d, t).isoformat(), decided_by="ADM-001")
        if status == "Cancelled":
            rec["decided_by"] = "ADM-001"
        return rec

    def job(rid, aid, cust, veh_label, plate, svc, sid, price, status, received, est, notes, completed=None, note=""):
        return {"id": rid, "appt": aid, "customer": cust, "service": svc, "status": status,
                "service_lines": [{"service_id": sid, "name": svc, "qty": 1, "labor": price, "note": ""}],
                "vehicle": veh_label, "plate": plate, "notes": notes,
                "received": fmt_day(received) if received else "Awaiting check-in",
                "est": est.strftime("%b %d"), "est_long": fmt_day(est),
                "completed": fmt_day(completed) if completed else "Not yet completed",
                "appt_status": "Completed" if status == "Completed" else "Confirmed", "archive_note": note}

    def part(pid, rid, name, qty, status, requested, received=None):
        return {"id": pid, "job": rid, "name": name, "qty": qty, "price": PARTS_CATALOG[name], "status": status,
                "requested": fmt_day(requested), "received": fmt_day(received) if received else "Not received"}

    def invoice(iid, rid, cust, svc, veh, d, service, parts, tax, status, part_lines, discount=0.0):
        return {"id": iid, "job": rid, "customer": cust, "service_name": svc, "vehicle": veh,
                "date": fmt_day(d), "date_long": f"{d:%B %d, %Y}", "service": service, "parts": parts,
                "discount": discount, "tax": tax, "status": status, "part_lines": part_lines,
                "service_lines": [{"name": svc, "qty": 1, "labor": service, "note": ""}]}

    d_m2, d_m1, d_m3 = day(-2), day(-1), day(-3)
    d_h1, d_h2, d_h3 = day(-30), day(-42), day(-12)
    seed = {
        "admins": [{"id": ADMIN["id"], "username": ADMIN["username"], "password": ADMIN["password"], "first": "Jack", "last": "Owner",
                    "phone": "(989) 555-0100", "email": "jack@example.com"}],
        "customers": [
            {"id": "CUS-0072", "username": "alexjohnson", "first": "Alex", "last": "Johnson", "email": "alex.johnson@example.com",
             "phone": "(555) 010-2410", "street": "125 Oak Street", "city": "Mount Pleasant", "postal": "48858",
             "password": "motormate1", "loyalty": True, "since": (today - timedelta(days=310)).isoformat(), "reset_requested": False},
            {"id": "CUS-0074", "username": "miachen", "first": "Mia", "last": "Chen", "email": "mia.c@example.com",
             "phone": "(555) 010-3321", "street": "88 Main Street", "city": "Mount Pleasant", "postal": "48858",
             "password": "motormate1", "loyalty": True, "since": (today - timedelta(days=250)).isoformat(), "reset_requested": False},
            {"id": "CUS-0079", "username": "noahdavis", "first": "Noah", "last": "Davis", "email": "noah.d@example.com",
             "phone": "(555) 010-4477", "street": "42 Elm Avenue", "city": "Mount Pleasant", "postal": "48858",
             "password": "motormate1", "loyalty": False, "since": None, "reset_requested": False},
            {"id": "CUS-0081", "username": "oliviamartin", "first": "Olivia", "last": "Martin", "email": "olivia.m@example.com",
             "phone": "(555) 010-5589", "street": "7 Pine Road", "city": "Mount Pleasant", "postal": "48858",
             "password": "motormate1", "loyalty": False, "since": None, "reset_requested": True, "reset_date": today_long()},
        ],
        "vehicles": [
            {"id": "VEH-0037", "owner": "CUS-0072", "make": "Toyota", "model": "Camry SE", "year": "2020", "plate": "ABC-1234", "vin": "4T1B11HK5LU106482", "color": "Silver"},
            {"id": "VEH-0038", "owner": "CUS-0072", "make": "Honda", "model": "Civic EX", "year": "2018", "plate": "LMN-9081", "vin": "2HGFC2F69JH504170", "color": "Black"},
            {"id": "VEH-0039", "owner": "CUS-0074", "make": "Honda", "model": "CR-V LX", "year": "2021", "plate": "JKL-5520", "vin": "7FARW1H35ME012345", "color": "Blue"},
            {"id": "VEH-0040", "owner": "CUS-0079", "make": "Ford", "model": "Escape SE", "year": "2019", "plate": "QRS-4410", "vin": "1FMCU9GD8KUA23456", "color": "White"},
            {"id": "VEH-0041", "owner": "CUS-0081", "make": "Subaru", "model": "Outback", "year": "2021", "plate": "TUV-2290", "vin": "4S4BTANC2M3123456", "color": "Green"},
        ],
        "services": [
            {"id": "SVC-001", "name": "Oil Change", "blurb": "Routine oil and filter replacement", "price": 49.0, "active": True,
             "desc": _SEED_DESC["Oil Change"]},
            {"id": "SVC-002", "name": "Brake Repair", "blurb": "Brake inspection and replacement", "price": 120.0, "active": True,
             "desc": _SEED_DESC["Brake Repair"]},
            {"id": "SVC-003", "name": "Engine Diagnostics", "blurb": "Engine fault analysis", "price": 89.0, "active": True,
             "desc": _SEED_DESC["Engine Diagnostics"]},
            {"id": "SVC-004", "name": "Tire Services", "blurb": "Rotation and tire maintenance", "price": 65.0, "active": True,
             "desc": _SEED_DESC["Tire Services"]},
        ],
        "appointments": [
            appt("APT-1048", "CUS-0072", "VEH-0038", "Oil Change", day(3), 10, 30, "Pending", "Due for its regular oil change."),
            appt("APT-1047", "CUS-0079", "VEH-0040", "Tire Services", day(5), 9, 0, "Pending", "Front left tire loses pressure."),
            appt("APT-1046", "CUS-0074", "VEH-0039", "Oil Change", day(1), 13, 0, "Confirmed"),
            appt("APT-1041", "CUS-0072", "VEH-0037", "Brake Repair", d_m2, 10, 30, "Confirmed", "Brake squeal during low-speed stopping."),
            appt("APT-1040", "CUS-0079", "VEH-0040", "Engine Diagnostics", d_m1, 9, 0, "Confirmed", "Check engine light on."),
            appt("APT-1035", "CUS-0081", "VEH-0041", "Tire Services", d_m3, 11, 0, "Confirmed", "Slow leak in the rear tire."),
            appt("APT-1033", "CUS-0074", "VEH-0039", "Engine Diagnostics", day(-6), 15, 0, "Cancelled", "",
                 message="Our diagnostics bay is booked that afternoon. Please choose another day."),
            appt("APT-1036", "CUS-0072", "VEH-0037", "Tire Services", d_h3, 9, 30, "Completed"),
            appt("APT-1038", "CUS-0072", "VEH-0038", "Oil Change", d_h1, 11, 0, "Completed"),
            appt("APT-1030", "CUS-0079", "VEH-0040", "Engine Diagnostics", d_h2, 14, 0, "Completed"),
        ],
        "repairs": [
            job("REP-1025", "APT-1046", "CUS-0074", "2021 Honda CR-V LX", "JKL-5520", "Oil Change", "SVC-001", 49.0, "Pending",
                None, day(1), "Booked for tomorrow."),
            job("REP-1024", "APT-1041", "CUS-0072", "2020 Toyota Camry SE", "ABC-1234", "Brake Repair", "SVC-002", 120.0, "In Progress",
                d_m2, day(1), "Front brake pads have significant wear. Replacing pads and flushing brake fluid."),
            job("REP-1023", "APT-1040", "CUS-0079", "2019 Ford Escape SE", "QRS-4410", "Engine Diagnostics", "SVC-003", 89.0, "Ready for Pickup",
                d_m1, today, "Loose gas cap triggered the check-engine light. Cap replaced and code cleared."),
            job("REP-1019", "APT-1035", "CUS-0081", "2021 Subaru Outback", "TUV-2290", "Tire Services", "SVC-004", 65.0, "Awaiting Parts",
                d_m3, day(2), "Rear tire has a sidewall puncture. Replacement tire ordered."),
            job("REP-1018", "APT-1036", "CUS-0072", "2020 Toyota Camry SE", "ABC-1234", "Tire Services", "SVC-004", 65.0, "Completed",
                d_h3, d_h3, "Tires rotated and balanced.", completed=d_h3, note="Rotated and balanced all four tires. Pressures set to spec."),
            job("REP-1021", "APT-1038", "CUS-0072", "2018 Honda Civic EX", "LMN-9081", "Oil Change", "SVC-001", 49.0, "Completed",
                d_h1, d_h1, "Oil and filter replaced.", completed=d_h1, note="Synthetic oil and new filter. Next change due in 5,000 miles."),
            job("REP-1011", "APT-1030", "CUS-0079", "2019 Ford Escape SE", "QRS-4410", "Engine Diagnostics", "SVC-003", 89.0, "Completed",
                d_h2, d_h2, "Misfire on cylinder 2.", completed=d_h2, note="Replaced one spark plug after a cylinder 2 misfire. Test drive OK."),
        ],
        "parts": [
            part("PART-0053", "REP-1024", "Brake Pads (front set)", 1, "Ordered", d_m2),
            part("PART-0054", "REP-1024", "Brake Fluid (1 qt)", 2, "Received", d_m2, d_m1),
            part("PART-0055", "REP-1019", "All-Season Tire", 1, "Requested", d_m3),
            part("PART-0051", "REP-1021", "Oil Filter", 1, "Received", d_h1, d_h1),
            part("PART-0052", "REP-1021", "Synthetic Oil (5 qt)", 1, "Received", d_h1, d_h1),
            part("PART-0050", "REP-1011", "Spark Plug", 1, "Received", d_h2, d_h2),
        ],
        "invoices": [],
    }
    lines = lambda rid: [p.copy() for p in seed["parts"] if p["job"] == rid]
    seed["invoices"] = [
        invoice("INV-1007", "REP-1018", "CUS-0072", "Tire Services", "2020 Toyota Camry SE", d_h3, 65.0, 0.0, 3.90, "Unpaid", lines("REP-1018"), discount=6.50),
        invoice("INV-1004", "REP-1021", "CUS-0072", "Oil Change", "2018 Honda Civic EX", d_h1, 49.0, 50.0, 5.94, "Paid", lines("REP-1021"), discount=4.90),
        invoice("INV-1001", "REP-1011", "CUS-0079", "Engine Diagnostics", "2019 Ford Escape SE", d_h2, 89.0, 9.50, 5.91, "Paid", lines("REP-1011")),
    ]
    if history:
        _add_history(seed, today, day, appt, job, part, invoice)
    return seed


def _is_history(rec_id: str) -> bool:
    """Sample-history IDs: CUS/VEH 0101–0199, APT/REP/PART/INV 0501–0999."""
    prefix, num = rec_id.split("-")
    return (101 <= int(num) <= 199) if prefix in ("CUS", "VEH") else (501 <= int(num) <= 999)
_HISTORY_PEOPLE = [("CUS-0101", "Liam", "Brooks", True), ("CUS-0102", "Emma", "Wilson", False), ("CUS-0103", "Ethan", "Clark", True),
                   ("CUS-0104", "Ava", "Lopez", False), ("CUS-0105", "Lucas", "Wright", False), ("CUS-0106", "Sophia", "Hill", True),
                   ("CUS-0107", "Mason", "Green", False), ("CUS-0108", "Isabella", "Adams", False), ("CUS-0109", "James", "Baker", True),
                   ("CUS-0110", "Harper", "Nelson", False), ("CUS-0111", "Benjamin", "Carter", True), ("CUS-0112", "Ella", "Mitchell", False)]
_HISTORY_CARS = [("Chevrolet", "Malibu LT"), ("Ford", "F-150 XLT"), ("Toyota", "RAV4 LE"), ("Honda", "Accord EX"), ("Jeep", "Cherokee"),
                 ("Nissan", "Altima SV"), ("Hyundai", "Elantra SE"), ("Ram", "1500 Big Horn"), ("Subaru", "Forester"), ("Kia", "Sorento"),
                 ("GMC", "Sierra 1500"), ("Mazda", "CX-5 Touring")]
_NOTES = {
    "Oil Change": ["Synthetic oil and new filter. Fluids topped up.", "Oil and filter replaced. Next change in 5,000 miles."],
    "Brake Repair": ["Replaced pads and resurfaced rotors. Test drive OK.", "New pads and rotors, brake fluid flushed. Stopping is quiet."],
    "Tire Services": ["Rotated and balanced all four tires.", "Replaced worn tires, balanced and aligned pressure to spec."],
    "Engine Diagnostics": ["Cleared misfire code after replacing a faulty coil.", "Found a failing oxygen sensor and replaced it. Light is off."],
}


def _add_history(seed, today, day, appt, job, part, invoice) -> None:
    """About six months of finished visits for 12 more customers, so the analytics pages have real trends.
    Uses its own ID ranges (CUS-01xx, APT-05xx…) so it never collides with live records."""
    import random
    rng = random.Random(698)
    svc = {s["name"]: s for s in seed["services"]}
    people = []
    for n, (cid, first, last, loyal) in enumerate(_HISTORY_PEOPLE):
        make, model = _HISTORY_CARS[n]
        vid = f"VEH-{101 + n:04d}"
        seed["customers"].append({"id": cid, "username": f"{first}{last}".lower(), "first": first, "last": last,
                                  "email": f"{first.lower()}.{last.lower()}@example.com", "phone": f"(555) 020-{3100 + n * 37:04d}",
                                  "street": f"{200 + n * 11} Maple Street", "city": "Mount Pleasant", "postal": "48858", "password": "motormate1",
                                  "loyalty": loyal, "since": (today - timedelta(days=220 + n * 9)).isoformat() if loyal else None, "reset_requested": False})
        seed["vehicles"].append({"id": vid, "owner": cid, "make": make, "model": model, "year": str(2012 + n % 11),
                                 "plate": f"MM{n:02d}-{rng.randint(100, 999)}", "vin": "", "color": rng.choice(["White", "Black", "Gray", "Blue", "Red", "Silver"])})
        people.append((cid, vid, f"{2012 + n % 11} {make} {model}", seed["vehicles"][-1]["plate"], loyal))
    counters = {"APT": 500, "REP": 500, "INV": 500, "PART": 500}

    def nid(prefix):
        counters[prefix] += 1
        return f"{prefix}-{counters[prefix]:04d}"

    services = ["Oil Change", "Tire Services", "Brake Repair", "Engine Diagnostics"]
    parts_for = {
        "Oil Change": lambda: [("Oil Filter", 1), ("Synthetic Oil (5 qt)", 1)] + ([("Air Filter", 1)] if rng.random() < .25 else []),
        "Brake Repair": lambda: [(rng.choice(["Brake Pads (front set)", "Brake Pads (rear set)"]), 1)]
                                + ([("Brake Rotor", 2)] if rng.random() < .5 else []) + ([("Brake Fluid (1 qt)", 1)] if rng.random() < .6 else []),
        "Tire Services": lambda: [("All-Season Tire", rng.choice([1, 2, 4]))] if rng.random() < .4 else [],
        "Engine Diagnostics": lambda: rng.choice([[], [("Spark Plug", 4)], [("Ignition Coil", 1)], [("Oxygen Sensor", 1)], [("Battery 12V", 1)]]),
    }
    turnaround = {"Oil Change": (0, 0), "Tire Services": (0, 1), "Engine Diagnostics": (0, 2), "Brake Repair": (1, 3)}
    for offset in range(-182, -1):
        d = today + timedelta(days=offset)
        hours = config.SHOP_HOURS.get(d.weekday())
        if hours is None:
            continue
        busy = 1.25 if d.month in (10, 11) else 1.0          # more visits before winter
        for _ in range(rng.choices([0, 1, 2, 3], [22 / busy, 40, 28 * busy, 10 * busy])[0]):
            cid, vid, label, plate, loyal = rng.choice(people)
            name = rng.choices(services, [40, 25, 20, 15])[0]
            hh = rng.randint(hours[0], hours[1] - 1)
            mm = rng.choice([0, 30])
            aid = nid("APT")
            if rng.random() < .08:
                seed["appointments"].append(appt(aid, cid, vid, name, d, hh, mm, "Cancelled", "",
                                                 message="That time is no longer available. Please book another day."))
                continue
            seed["appointments"].append(appt(aid, cid, vid, name, d, hh, mm, "Completed", rng.choice(["", "", "Please check the noise too."])))
            lo, hi = turnaround[name]
            items = parts_for[name]()
            done = _open_day(d + timedelta(days=rng.randint(lo, hi) + (1 if items and name == "Brake Repair" else 0)), 1)
            if done >= today:
                done = _open_day(today - timedelta(days=1), -1)
            rid = nid("REP")
            price = svc[name]["price"]
            seed["repairs"].append(job(rid, aid, cid, label, plate, name, svc[name]["id"], price, "Completed", d, done,
                                       "Work completed as requested.", completed=done, note=rng.choice(_NOTES[name])))
            plist = []
            for pname, qty in items:
                seed["parts"].append(part(nid("PART"), rid, pname, qty, "Received", d, done))
                plist.append(seed["parts"][-1].copy())
            parts_total = round(sum(p["qty"] * p["price"] for p in plist), 2)
            discount = round((price + parts_total) * .10, 2) if loyal else 0.0
            tax = round(parts_total * .06, 2)
            age = (today - done).days
            unpaid = (age <= 21 and rng.random() < .45) or (age > 21 and rng.random() < .05)
            seed["invoices"].append(invoice(nid("INV"), rid, cid, name, label, done, price, parts_total, tax,
                                            "Unpaid" if unpaid else "Paid", plist, discount=discount))


def build_history() -> dict:
    """Only the sample-history records (for adding to a database that already has data)."""
    full = build_seed(history=True)
    out = {"services": full["services"], "admins": []}
    for k in ("customers", "vehicles", "appointments", "repairs", "parts", "invoices"):
        out[k] = [r for r in full[k] if _is_history(r["id"])]
    return out


# ───────────────────────────── passwords & sign-in ─────────────────────────────
def password_hash(password):
    """The value stored in the password_hash column. Passwords are stored as plain text (by request);
    the column keeps its ERD name."""
    return password


def _is_legacy_hash(stored) -> bool:
    """Passwords saved by earlier releases: salt:PBKDF2-SHA256 digest."""
    return bool(re.fullmatch(r"[0-9a-f]{32}:[0-9a-f]{64}", stored or ""))


def password_matches(password, stored):
    if _is_legacy_hash(stored):
        salt, expected = stored.split(":", 1)
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 300000)
        return secrets.compare_digest(expected, digest.hex())
    return secrets.compare_digest(password.encode(), (stored or "").encode())


def password_problems(password, confirm, username=""):
    """Rules for every new password (sign-up, reset and change)."""
    errors = []
    if len(password) < 8:
        errors.append("Use at least 8 characters.")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        errors.append("Include at least one letter and one number.")
    if username and username.casefold() in password.casefold():
        errors.append("Don't include your username in the password.")
    if password != confirm:
        errors.append("The two passwords don't match.")
    return errors


def replace_password(customer, password):
    customer.update(password=password_hash(password), reset_requested=False)
    customer.pop("reset_hash", None)
    customer.pop("reset_until", None)


def authenticate(username: str, password: str):
    """Single login for every account. Returns (role, record) or None."""
    u = username.strip().lower()
    admin = next((a for a in db().get("admins", []) if a["username"].lower() == u), None)
    if admin and password_matches(password, admin["password"]):
        _store_plain(admin, password)
        return "admin", {**ADMIN, "id": admin["id"], "username": admin["username"]}
    c = next((c for c in db()["customers"] if c["username"].lower() == u and password_matches(password, c["password"])), None)
    if c:
        _store_plain(c, password)
    return ("customer", c) if c else None


def _store_plain(record, password):
    """An account still holding a hashed password from an earlier release gets it saved as plain text at sign-in."""
    if _is_legacy_hash(record["password"]):
        record["password"] = password_hash(password)
        commit()


# ───────────────────────────── storage (MySQL) ─────────────────────────────
# Each page run loads the tables into plain Python records (db()), and the pages work on those records.
# data.commit() compares the records with what was loaded and writes only the rows that changed,
# in one transaction, in foreign-key order. A row that someone else changed in the meantime is not
# overwritten: the save is cancelled and the user is asked to try again.

class SaveConflict(Exception):
    pass


def _money(x) -> Decimal:
    return Decimal(str(round(float(x or 0), 2))).quantize(Decimal("0.01"))


def _pday(s):
    """'Nov 24, 2026' / 'November 24, 2026' / '2026-11-24' -> date, anything else -> None."""
    for f in ("%b %d, %Y", "%B %d, %Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, f).date()
        except (TypeError, ValueError):
            pass
    return None


def _pdt(s):
    try:
        return datetime.strptime(s, "%B %d, %Y • %I:%M %p")
    except (TypeError, ValueError):
        return None


# ── IDs: the database stores INT keys (ERD); the app shows them as codes like CUS-0072 ──
_PFX = {"ADMIN": ("ADM", 3), "CUSTOMER": ("CUS", 4), "VEHICLE": ("VEH", 4), "SERVICE": ("SVC", 3),
        "APPOINTMENT": ("APT", 4), "REPAIR_JOB": ("REP", 4), "REQUIRED_PART": ("PART", 4), "INVOICE": ("INV", 4)}


def _num(code):
    """'CUS-0072' -> 72 (None stays None)."""
    return int(str(code).rsplit("-", 1)[-1]) if code else None


def _code(table: str, n):
    """72 -> 'CUS-0072'."""
    if n is None:
        return None
    prefix, width = _PFX[table]
    return f"{prefix}-{int(n):0{width}d}"


def _midnight(d):
    return datetime.combine(d, time(0)) if d else None


# Short texts for the home-page service cards (presentation only; the database keeps the full description).
_CARD_TEXT = {"Oil Change": "Routine oil and filter replacement", "Brake Repair": "Brake inspection and replacement",
              "Engine Diagnostics": "Engine fault analysis", "Tire Services": "Rotation and tire maintenance"}

# table -> (primary-key columns, all columns in insert order). Parents first, so inserts respect foreign keys.
TABLES = {
    "ADMIN": (["admin_id"], ["admin_id", "username", "password_hash", "first_name", "last_name", "phone", "email"]),
    "CUSTOMER": (["customer_id"], ["customer_id", "username", "password_hash", "first_name", "last_name", "phone", "email", "street_address",
                                   "city", "postal_code", "is_member", "member_since", "reset_requested", "reset_request_date",
                                   "reset_handled_by", "reset_code_hash", "reset_expires_at"]),
    "VEHICLE": (["vehicle_id"], ["vehicle_id", "customer_id", "make", "model", "model_year", "license_plate", "vin", "color"]),
    "SERVICE": (["service_id"], ["service_id", "service_name", "service_description", "standard_price", "is_active"]),
    "APPOINTMENT": (["appointment_id"], ["appointment_id", "vehicle_id", "service_id", "requested_datetime", "scheduled_datetime",
                                         "appointment_status", "decided_by_admin_id", "created_date", "customer_notes", "owner_message"]),
    "REPAIR_JOB": (["job_id"], ["job_id", "appointment_id", "service_id", "repair_status", "inspection_notes", "date_received",
                                "estimated_completion", "date_completed", "completion_note"]),
    "REQUIRED_PART": (["part_id"], ["part_id", "job_id", "part_name", "quantity", "unit_price", "part_status", "date_requested", "date_received"]),
    "INVOICE": (["invoice_id"], ["invoice_id", "job_id", "service_charge", "parts_charge", "invoice_date", "subtotal_amount",
                                 "discount_amount", "tax_amount", "total_amount", "payment_status"]),
}


def _rows(d: dict) -> dict:
    """App records -> {table: {primary key: row tuple}} in the exact column order of TABLES."""
    svc_id = {s["name"]: _num(s["id"]) for s in d["services"]}
    r = {t: {} for t in TABLES}

    def put(table, row):
        pk, cols = TABLES[table]
        r[table][tuple(row[cols.index(c)] for c in pk)] = tuple(row)

    for a in d.get("admins", []):
        put("ADMIN", [_num(a["id"]), a["username"], a["password"], a.get("first", "Shop"), a.get("last", "Owner"),
                      a.get("phone", ""), a.get("email", "")])
    for c in d["customers"]:
        until = c.get("reset_until")
        asked = c.get("reset_requested") or c.get("reset_hash")
        put("CUSTOMER", [_num(c["id"]), c["username"], c["password"], c["first"], c["last"], c.get("phone") or "", c["email"],
                         c.get("street") or "", c.get("city") or "", c.get("postal") or "", int(bool(c["loyalty"])),
                         date.fromisoformat(c["since"]) if c.get("since") else None, int(bool(c.get("reset_requested"))),
                         _midnight(_pday(c.get("reset_date"))) if asked else None, _num(c.get("reset_handled_by")),
                         c.get("reset_hash"), datetime.fromtimestamp(until).replace(microsecond=0) if until else None])
    for v in d["vehicles"]:
        put("VEHICLE", [_num(v["id"]), _num(v["owner"]), v["make"], v["model"], int(v["year"]), v["plate"], v.get("vin") or None, v.get("color") or ""])
    for s_ in d["services"]:
        put("SERVICE", [_num(s_["id"]), s_["name"], s_["desc"], _money(s_["price"]), int(bool(s_["active"]))])
    for a in d["appointments"]:
        put("APPOINTMENT", [_num(a["id"]), _num(a["vehicle"]), svc_id.get(a["service"]), _pdt(a["req_long"]),
                            datetime.fromisoformat(a["scheduled_at"]).replace(microsecond=0) if a.get("scheduled_at") else None,
                            a["status"], _num(a.get("decided_by")), _pdt(a["created"]), (a.get("notes") or "")[:255],
                            (a.get("owner_message") or "")[:255]])
    for j in d["repairs"]:
        lines = j.get("service_lines") or []
        sid = _num(lines[0]["service_id"]) if lines and lines[0].get("service_id") else svc_id.get(j["service"])
        put("REPAIR_JOB", [_num(j["id"]), _num(j["appt"]), sid, j["status"], j.get("notes") or "", _midnight(_pday(j.get("received"))),
                           _pday(j.get("est_long")), _midnight(_pday(j.get("completed"))), j.get("archive_note") or ""])
    for p in d["parts"]:
        put("REQUIRED_PART", [_num(p["id"]), _num(p["job"]), p["name"], int(p["qty"]), _money(p.get("price", 0)), p["status"],
                              _pday(p["requested"]), _pday(p.get("received"))])
    for i in d["invoices"]:
        service, parts, discount, tax = _money(i["service"]), _money(i["parts"]), _money(i["discount"]), _money(i["tax"])
        subtotal = service + parts
        put("INVOICE", [_num(i["id"]), _num(i["job"]), service, parts, _midnight(_pday(i["date"])), subtotal, discount, tax,
                        subtotal - discount + tax, i["status"]])
    return r


def _records(rows: dict) -> dict:
    """{table: [row dicts]} from MySQL -> the app's records (the reverse of _rows)."""
    svc = {s["service_id"]: s for s in rows["SERVICE"]}
    veh = {v["vehicle_id"]: v for v in rows["VEHICLE"]}
    appt = {a["appointment_id"]: a for a in rows["APPOINTMENT"]}
    job_appt = {j["job_id"]: appt[j["appointment_id"]] for j in rows["REPAIR_JOB"]}
    day = lambda d_: d_.strftime("%b %d, %Y")
    owner = lambda a: _code("CUSTOMER", veh[a["vehicle_id"]]["customer_id"]) if a["vehicle_id"] in veh else None
    label = lambda v: f"{v['model_year']} {v['make']} {v['model']}" if v else "Vehicle on file"
    def one_line(service_id, labor=None):
        """A repair job has one service (ERD); the pages show it as a single service line."""
        s_ = svc[service_id]
        return [{"service_id": _code("SERVICE", service_id), "name": s_["service_name"], "qty": 1,
                 "labor": float(s_["standard_price"] if labor is None else labor), "note": ""}]
    job_parts = {}
    for p in sorted(rows["REQUIRED_PART"], key=lambda x: x["part_id"]):
        job_parts.setdefault(p["job_id"], []).append(p)

    d = {"admins": [{"id": _code("ADMIN", a["admin_id"]), "username": a["username"], "password": a["password_hash"], "first": a["first_name"],
                     "last": a["last_name"], "phone": a["phone"], "email": a["email"]} for a in rows["ADMIN"]],
         "customers": [], "vehicles": [], "services": [], "appointments": [], "repairs": [], "parts": [], "invoices": []}
    for c in sorted(rows["CUSTOMER"], key=lambda x: x["customer_id"]):
        rec = {"id": _code("CUSTOMER", c["customer_id"]), "username": c["username"], "first": c["first_name"], "last": c["last_name"],
               "email": c["email"], "phone": c["phone"], "street": c["street_address"], "city": c["city"], "postal": c["postal_code"],
               "password": c["password_hash"], "loyalty": bool(c["is_member"]),
               "since": c["member_since"].isoformat() if c["member_since"] else None, "reset_requested": bool(c["reset_requested"])}
        if c["reset_request_date"]:
            rec["reset_date"] = c["reset_request_date"].strftime("%B %d, %Y")
        if c["reset_code_hash"]:
            rec["reset_hash"] = c["reset_code_hash"]
        if c["reset_expires_at"]:
            rec["reset_until"] = c["reset_expires_at"].timestamp()
        if c["reset_handled_by"]:
            rec["reset_handled_by"] = _code("ADMIN", c["reset_handled_by"])
        d["customers"].append(rec)
    for v in sorted(rows["VEHICLE"], key=lambda x: x["vehicle_id"]):
        d["vehicles"].append({"id": _code("VEHICLE", v["vehicle_id"]), "owner": _code("CUSTOMER", v["customer_id"]), "make": v["make"],
                              "model": v["model"], "year": str(v["model_year"]), "plate": v["license_plate"], "vin": v["vin"] or "", "color": v["color"]})
    for s_ in sorted(rows["SERVICE"], key=lambda x: x["service_id"]):
        desc = s_["service_description"]
        card = _CARD_TEXT.get(s_["service_name"]) if desc == _SEED_DESC.get(s_["service_name"]) else desc.rstrip(".")
        d["services"].append({"id": _code("SERVICE", s_["service_id"]), "name": s_["service_name"], "blurb": card, "desc": desc,
                              "price": float(s_["standard_price"]), "active": bool(s_["is_active"])})
    for a in sorted(rows["APPOINTMENT"], key=lambda x: x["appointment_id"], reverse=True):
        rq, sc = a["requested_datetime"], a["scheduled_datetime"]
        d["appointments"].append({"id": _code("APPOINTMENT", a["appointment_id"]), "customer": owner(a), "vehicle": _code("VEHICLE", a["vehicle_id"]),
                                  "service": svc[a["service_id"]]["service_name"], "req": f"{rq:%b %d} • {rq:%I:%M %p}",
                                  "req_long": f"{rq:%B %d, %Y} • {rq:%I:%M %p}",
                                  "sched": f"{sc:%b %d, %Y} • {sc:%I:%M %p}" if sc else None, "scheduled_at": sc.isoformat() if sc else None,
                                  "status": a["appointment_status"], "notes": a["customer_notes"], "owner_message": a["owner_message"],
                                  "created": a["created_date"].strftime("%B %d, %Y • %I:%M %p"),
                                  "decided_by": _code("ADMIN", a["decided_by_admin_id"])})
    job_view = {}
    for j in sorted(rows["REPAIR_JOB"], key=lambda x: x["job_id"], reverse=True):
        a = job_appt[j["job_id"]]
        v = veh.get(a["vehicle_id"])
        rec = {"id": _code("REPAIR_JOB", j["job_id"]), "appt": _code("APPOINTMENT", j["appointment_id"]), "customer": owner(a),
               "status": j["repair_status"], "service": svc[j["service_id"]]["service_name"], "service_lines": one_line(j["service_id"]), "vehicle": label(v), "plate": v["license_plate"] if v else "—", "notes": j["inspection_notes"],
               "received": day(j["date_received"]) if j["date_received"] else "Awaiting check-in",
               "est": j["estimated_completion"].strftime("%b %d"), "est_long": day(j["estimated_completion"]),
               "completed": day(j["date_completed"]) if j["date_completed"] else "Not yet completed",
               "appt_status": a["appointment_status"], "archive_note": j["completion_note"]}
        d["repairs"].append(rec)
        job_view[j["job_id"]] = rec
    for p in sorted(rows["REQUIRED_PART"], key=lambda x: x["part_id"]):
        d["parts"].append({"id": _code("REQUIRED_PART", p["part_id"]), "job": _code("REPAIR_JOB", p["job_id"]), "name": p["part_name"],
                           "qty": p["quantity"], "price": float(p["unit_price"]), "status": p["part_status"], "requested": day(p["date_requested"]),
                           "received": day(p["date_received"]) if p["date_received"] else "Not received"})
    for i in sorted(rows["INVOICE"], key=lambda x: x["invoice_id"], reverse=True):
        job = job_view[i["job_id"]]
        d["invoices"].append({
            "id": _code("INVOICE", i["invoice_id"]), "job": job["id"], "customer": job["customer"], "service_name": job["service"],
            "vehicle": job["vehicle"], "date": day(i["invoice_date"]), "date_long": i["invoice_date"].strftime("%B %d, %Y"),
            "service": float(i["service_charge"]), "parts": float(i["parts_charge"]), "discount": float(i["discount_amount"]),
            "tax": float(i["tax_amount"]), "status": i["payment_status"],
            "service_lines": [{"name": job["service"], "qty": 1, "labor": float(i["service_charge"]), "note": ""}],
            "part_lines": [{"name": p["part_name"], "qty": p["quantity"], "price": float(p["unit_price"])} for p in job_parts.get(i["job_id"], [])],
        })
    return d


_DB_DEFAULTS = {"ssl_mode": "preferred", "ssl_ca": "", "connect_timeout": 10}
_DB_ENV = {"host": "MM_DB_HOST", "port": "MM_DB_PORT", "user": "MM_DB_USER", "password": "MM_DB_PASSWORD",
           "database": "MM_DB_NAME", "ssl_mode": "MM_DB_SSL_MODE", "ssl_ca": "MM_DB_SSL_CA",
           "connect_timeout": "MM_DB_CONNECT_TIMEOUT"}


def _secrets_mysql() -> dict:
    """The [mysql] section of .streamlit/secrets.toml, or {} when there is none."""
    try:
        return dict(st.secrets.get("mysql", {}))
    except Exception:                      # no secrets.toml, or running outside Streamlit
        return {}


def mysql_settings() -> dict:
    """Connection settings, each source overriding the one before it:
    config.py MYSQL  →  [mysql] in .streamlit/secrets.toml  →  MM_DB_* environment variables."""
    m = {**_DB_DEFAULTS, **config.MYSQL, **_secrets_mysql()}
    for key, var in _DB_ENV.items():
        if os.environ.get(var) is not None:
            m[key] = os.environ[var]
    m["port"] = int(m["port"])
    m["connect_timeout"] = int(m["connect_timeout"])
    m["ssl_mode"] = str(m["ssl_mode"]).lower()
    if m["ssl_mode"] not in ("disabled", "preferred", "required", "verify_ca", "verify_identity"):
        raise ValueError(f"ssl_mode must be disabled, preferred, required, verify_ca or verify_identity, not '{m['ssl_mode']}'")
    return m


def _connect(with_db: bool = True):
    import mysql.connector
    m = mysql_settings()
    args = dict(host=m["host"], port=m["port"], user=m["user"], password=m["password"], autocommit=False, use_pure=True,
                connection_timeout=m["connect_timeout"])
    mode = m["ssl_mode"]
    if mode == "disabled":
        args["ssl_disabled"] = True
    elif mode in ("verify_ca", "verify_identity"):
        if not m["ssl_ca"]:
            raise ValueError(f"ssl_mode '{mode}' needs ssl_ca: the path to the server's CA certificate file (.pem)")
        args.update(ssl_ca=m["ssl_ca"], ssl_verify_cert=True, ssl_verify_identity=(mode == "verify_identity"))
    elif m["ssl_ca"]:
        args["ssl_ca"] = m["ssl_ca"]
    if with_db:
        args["database"] = m["database"]
    conn = mysql.connector.connect(**args)
    if mode != "disabled" and mode != "preferred":
        cur = conn.cursor()
        cur.execute("SHOW SESSION STATUS LIKE 'Ssl_cipher'")
        row = cur.fetchone()
        cur.close()
        if not row or not row[1]:
            conn.close()
            raise ConnectionError(f"ssl_mode is '{mode}' but the server did not accept an encrypted connection")
    return conn


def _schema_statements() -> list[str]:
    sql = "\n".join(line for line in SCHEMA_FILE.read_text(encoding="utf-8").splitlines() if not line.strip().startswith("--"))
    stmts = [x.strip() for x in sql.split(";") if x.strip()]
    return [x for x in stmts if not x.upper().startswith(("CREATE DATABASE", "USE "))]


_OLD_TABLES = ["invoice_part_line", "invoice_service_line", "invoice", "part", "job_service", "repair_job", "appointment",
               "service", "vehicle", "customer", "admin", "app_meta",
               "INVOICE", "REQUIRED_PART", "REPAIR_JOB_SERVICE", "REPAIR_JOB", "APPOINTMENT_SERVICE", "APPOINTMENT",
               "SERVICE", "VEHICLE", "CUSTOMER", "ADMIN"]


def _drop_previous_layout(cur, database: str) -> None:
    """Earlier releases used other table layouts (sample data only). Remove them so the ERD tables can be created."""
    cur.execute("SELECT COUNT(*) FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND ((LOWER(TABLE_NAME) = 'customer' "
                "AND COLUMN_NAME = 'loyalty_enrolled') OR LOWER(TABLE_NAME) IN ('appointment_service', 'repair_job_service'))", (database,))
    if cur.fetchone()[0]:
        cur.execute("SET FOREIGN_KEY_CHECKS = 0")
        for t in _OLD_TABLES:
            cur.execute(f"DROP TABLE IF EXISTS `{t}`")
        cur.execute("SET FOREIGN_KEY_CHECKS = 1")


@st.cache_resource(show_spinner=False)
def _prepare_database(settings_key: str) -> bool:
    """Create the tables if needed and add the sample data to an empty database (runs once per server)."""
    m = mysql_settings()
    conn = _connect(with_db=False)
    try:
        cur = conn.cursor()
        try:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{m['database']}` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci")
        except Exception:
            pass        # school/shared servers: the database already exists and the account may not create databases
        cur.execute(f"USE `{m['database']}`")
        _drop_previous_layout(cur, m["database"])
        for stmt in _schema_statements():
            cur.execute(stmt)
        cur.execute("SELECT COUNT(*) FROM CUSTOMER")
        if cur.fetchone()[0] == 0:
            _write(conn, {t: {} for t in TABLES}, _rows(build_seed(history=True)))
        else:
            _unhash_sample_passwords(cur)
        conn.commit()
    finally:
        conn.close()
    return True


def _unhash_sample_passwords(cur) -> None:
    """Earlier releases stored hashed passwords. Where a sample account still has its sample password,
    store it as plain text. Other hashed accounts switch to plain text at their next sign-in."""
    seed = build_seed(history=True)
    known = {r["username"].lower(): r["password"] for r in seed["customers"] + seed["admins"]}
    for table, key in (("ADMIN", "admin_id"), ("CUSTOMER", "customer_id")):
        cur.execute(f"SELECT `{key}`, username, password_hash FROM `{table}`")
        for rid, username, stored in cur.fetchall():
            plain = known.get(username.lower())
            if plain and _is_legacy_hash(stored) and password_matches(plain, stored):
                cur.execute(f"UPDATE `{table}` SET password_hash = %s WHERE `{key}` = %s", (plain, rid))


def _write(conn, old: dict, new: dict) -> None:
    """Apply the differences between two row snapshots (inserts/updates parents first, deletes children first)."""
    cur = conn.cursor()
    for table, (pk, cols) in TABLES.items():
        where = " AND ".join(f"`{c}`=%s" for c in pk)
        for key, row in new[table].items():
            if key not in old[table]:
                cur.execute(f"INSERT INTO `{table}` ({', '.join(f'`{c}`' for c in cols)}) VALUES ({', '.join(['%s'] * len(cols))})", row)
            elif row != old[table][key]:
                cur.execute(f"SELECT {', '.join(f'`{c}`' for c in cols)} FROM `{table}` WHERE {where} FOR UPDATE", key)
                current = cur.fetchone()
                if current is None or tuple(current) != old[table][key]:
                    raise SaveConflict(table)
                sets = [c for c in cols if c not in pk]
                cur.execute(f"UPDATE `{table}` SET {', '.join(f'`{c}`=%s' for c in sets)} WHERE {where}",
                            tuple(row[cols.index(c)] for c in sets) + key)
    for table in reversed(list(TABLES)):
        pk, _ = TABLES[table]
        for key in old[table].keys() - new[table].keys():
            cur.execute(f"DELETE FROM `{table}` WHERE {' AND '.join(f'`{c}`=%s' for c in pk)}", key)


def _load() -> dict:
    conn = _connect()
    try:
        cur = conn.cursor(dictionary=True)
        rows = {}
        for table in TABLES:
            cur.execute(f"SELECT * FROM `{table}`")
            rows[table] = cur.fetchall()
        conn.rollback()
    finally:
        conn.close()
    return _records(rows)


def _database_unavailable(err: Exception) -> None:
    try:
        m = mysql_settings()
    except Exception:
        m = {**config.MYSQL}
    st.error(f"Motor Mate can't reach the MySQL database **{m['database']}** on **{m['host']}:{m['port']}** as user **{m['user']}**.")
    if m["host"] in ("localhost", "127.0.0.1", "::1"):
        first = "Make sure the MySQL server is running (MySQL Workbench → Server Status, or the Windows *Services* app → **MySQL80**)."
    else:
        first = ("Make sure the server address and port are right, that you're on a network that can reach it (VPN, campus Wi-Fi), "
                 "and that the server's firewall allows connections from this computer's IP address.")
    st.markdown(f"**What went wrong:** `{err}`\n\n"
                f"1. {first}\n"
                "2. Check the user name, password and database name (in **.streamlit/secrets.toml**, or the `MYSQL` settings in **config.py**). "
                "If the server requires SSL, set `ssl_mode` and `ssl_ca` there too.\n"
                "3. Run `python3 test_connection.py` for a detailed check, then refresh this page. "
                "The tables are created automatically on first start.")
    st.stop()


def _normalize(records: dict) -> None:
    """Map statuses from older releases onto the current labels."""
    for r in records.get("repairs", []):
        r["status"] = _LEGACY_REPAIR.get(r["status"], r["status"])


def init() -> None:
    if config.PREVIEW_MODE:
        st.session_state.db = build_seed()
        st.session_state.db_rows = None
    else:
        try:
            m = mysql_settings()
            _prepare_database(f"{m['host']}:{m['port']}/{m['database']}/{m['user']}")
            st.session_state.db = _load()
        except SaveConflict:
            raise
        except Exception as err:          # server down, wrong password, missing driver…
            _database_unavailable(err)
        st.session_state.db_rows = _rows(st.session_state.db)
    _normalize(st.session_state.db)
    ss = st.session_state
    ss.setdefault("page", "home")
    ss.setdefault("user", None)          # customer id when signed in
    ss.setdefault("is_admin", False)
    ss.setdefault("sel", {})             # selected record ids per entity
    ss.setdefault("flash", None)
    ss.setdefault("next", None)            # page to open right after sign-in
    ss.setdefault("next_reason", None)


def db() -> dict:
    return st.session_state.db


def commit():
    """Save every change made during this page run to MySQL, in one transaction."""
    if config.PREVIEW_MODE:
        return
    import mysql.connector
    new = _rows(db())
    conn = _connect()
    try:
        conn.start_transaction()
        _write(conn, st.session_state.db_rows, new)
        conn.commit()
    except SaveConflict:
        conn.rollback()
        st.warning("Someone else saved a change to this record first. Refresh the page and submit again.")
        st.stop()
    except mysql.connector.Error as err:
        conn.rollback()
        st.error(f"The database refused this change, so nothing was saved: {err.msg if hasattr(err, 'msg') else err}")
        st.stop()
    finally:
        conn.close()
    st.session_state.db_rows = new


# ───────────────────────────── lookups ─────────────────────────────
def total(inv: dict) -> float:
    return inv["service"] + inv["parts"] - inv["discount"] + inv["tax"]


def current_customer() -> dict | None:
    uid = st.session_state.user
    return next((c for c in db()["customers"] if c["id"] == uid), None)


def customer_by_id(cid: str) -> dict | None:
    return next((c for c in db()["customers"] if c["id"] == cid), None)


def vehicle_by_id(vid: str) -> dict | None:
    return next((v for v in db()["vehicles"] if v["id"] == vid), None)


def vehicle_label(v: dict) -> str:
    return f"{v['year']} {v['make']} {v['model']}"


def vehicles_of(cid: str) -> list[dict]:
    return [v for v in db()["vehicles"] if v["owner"] == cid]


def next_id(prefix: str, items: list[dict], width: int = 4, start: int = 1000) -> str:
    nums = [int(i["id"].split("-")[1]) for i in items if i["id"].startswith(prefix)]
    return f"{prefix}-{max(nums + [start]) + 1:0{width}d}"


def parts_of(job_id: str) -> list[dict]:
    return [p for p in db()["parts"] if p["job"] == job_id]


def parts_charge(job_id: str) -> float:
    return float(round(sum(p["qty"] * p.get("price", 0.0) for p in parts_of(job_id)), 2))


def invoice_pdf_bytes(inv: dict) -> bytes:
    """PDF for one invoice, with the customer, repair job and parts it links to."""
    from invoice_pdf import build_invoice_pdf
    repair = next((r for r in db()["repairs"] if r["id"] == inv["job"]), None)
    return build_invoice_pdf(inv, customer_by_id(inv.get("customer", "")), repair, inv.get("part_lines", parts_of(inv["job"])))


def archived(job) -> bool:
    """Completed jobs live in History; every other status is an active job."""
    return job["status"] == "Completed"


# ───────────────────────────── appointment times & validation ─────────────────────────────
def slot(appointment, scheduled=False) -> datetime:
    if scheduled and appointment.get("scheduled_at"):
        return datetime.fromisoformat(appointment["scheduled_at"])
    return datetime.strptime(appointment["req_long"], "%B %d, %Y • %I:%M %p")


def shop_hours(day: date):
    return config.SHOP_HOURS.get(day.weekday())


def hours_text() -> str:
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    parts = []
    for i, n in enumerate(names):
        h = config.SHOP_HOURS.get(i)
        parts.append(f"{n} closed" if h is None else f"{n} {fmt_clock(time(h[0]))}–{fmt_clock(time(h[1]))}")
    return " · ".join(parts)


def _bookings_at(when: datetime, exclude=None) -> int:
    return sum(1 for a in db()["appointments"]
               if a["id"] != exclude and a["status"] == "Confirmed" and a.get("scheduled_at") and slot(a, True) == when)


def open_slots(day: date | None, exclude=None, owner=False) -> list[time]:
    """Start times on `day` that are inside opening hours, far enough ahead and with a free bay."""
    if not day or not shop_hours(day):
        return []
    start_h, end_h = shop_hours(day)
    earliest = shop_now() + (timedelta(minutes=0) if owner else timedelta(hours=config.MIN_HOURS_NOTICE))
    out, t = [], datetime.combine(day, time(start_h))
    while t < datetime.combine(day, time(end_h)):
        if t > earliest and _bookings_at(t, exclude) < config.SERVICE_BAYS:
            out.append(t.time())
        t += timedelta(minutes=config.SLOT_MINUTES)
    return out


def booking_errors(vehicle_id, service, day, clock, notes="", exclude=None, owner=False) -> list[str]:
    """Every problem with an appointment request, as plain messages (empty list = valid)."""
    errors = []
    if not vehicle_id:
        errors.append("Choose a registered vehicle.")
    if not service:
        errors.append("Choose a service.")
    if not day:
        errors.append("Choose a date.")
    if not clock:
        errors.append("Choose a time.")
    if len(notes or "") > config.NOTES_MAX_CHARS:
        errors.append(f"Notes can be at most {config.NOTES_MAX_CHARS} characters.")
    if not day or not clock:
        return errors
    when = datetime.combine(day, clock)
    hours = shop_hours(day)
    if hours is None:
        errors.append(f"The shop is closed on {day:%A}s. Shop hours: {hours_text()}.")
    elif not (time(hours[0]) <= clock < time(hours[1])):
        errors.append(f"Choose a time between {fmt_clock(time(hours[0]))} and {fmt_clock(time(hours[1]))} on {day:%A}s.")
    elif clock.minute % config.SLOT_MINUTES:
        errors.append(f"Times are offered every {config.SLOT_MINUTES} minutes.")
    now = shop_now()
    if when <= now:
        errors.append("Choose a date and time in the future.")
    elif not owner and when < now + timedelta(hours=config.MIN_HOURS_NOTICE):
        errors.append(f"Book at least {config.MIN_HOURS_NOTICE} hours ahead.")
    if day > now.date() + timedelta(days=config.MAX_DAYS_AHEAD):
        errors.append(f"Appointments can be booked up to {config.MAX_DAYS_AHEAD} days ahead.")
    if hours and _bookings_at(when, exclude) >= config.SERVICE_BAYS:
        errors.append("Both service bays are taken at that time. Choose another time.")
    if vehicle_id:
        for a in db()["appointments"]:
            if a["id"] != exclude and a["vehicle"] == vehicle_id and a["status"] in ("Pending", "Confirmed") \
                    and slot(a, a["status"] == "Confirmed") == when:
                errors.append(f"This vehicle already has appointment {a['id']} at that time.")
                break
        if not owner and service and any(a["id"] != exclude and a["vehicle"] == vehicle_id and a["service"] == service
                                         and a["status"] == "Pending" for a in db()["appointments"]):
            errors.append(f"There's already a pending {service} request for this vehicle.")
    return errors


def start_repair(appointment):
    """Open a repair job (for the requested service) when the owner confirms an appointment."""
    if any(r["appt"] == appointment["id"] for r in db()["repairs"]):
        return
    vehicle = vehicle_by_id(appointment["vehicle"])
    service = next((s for s in db()["services"] if s["name"] == appointment["service"]), None)
    lines = [{"service_id": service["id"], "name": service["name"], "qty": 1, "labor": service["price"], "note": ""}] if service else []
    when = slot(appointment, True)
    db()["repairs"].insert(0, {
        "id": next_id("REP", db()["repairs"]), "appt": appointment["id"], "customer": appointment["customer"],
        "service": appointment["service"], "status": "Pending", "appt_status": "Confirmed", "service_lines": lines,
        "vehicle": vehicle_label(vehicle) if vehicle else "Vehicle on file",
        "plate": vehicle["plate"] if vehicle else "—", "notes": appointment["notes"] or "Waiting for the vehicle to arrive.",
        "received": "Awaiting check-in", "completed": "Not yet completed", "est": when.strftime("%b %d"),
        "est_long": fmt_day(when.date()), "archive_note": "",
    })
