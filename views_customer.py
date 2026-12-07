"""Customer-facing pages (Figma: 'Customer — …' frames)."""
from datetime import date, datetime, time, timedelta
from html import escape as esc
from pathlib import Path

import re
import hashlib
import secrets
import time as clock

import streamlit as st

import data
import nav
import theme
from data import db, total
from theme import action_table, card, divider, kv, money, pill, section_head, stat, stat_link, table

HERO = str(Path(__file__).parent / "assets" / "hero.jpg")


def _set(**state) -> None:
    """Callback: set session values (used by clickable cards and filter shortcuts)."""
    for k, v in state.items():
        st.session_state[k] = v


def _go_set(page: str, sel: dict | None = None, **state) -> None:
    st.session_state.page = page
    st.session_state.sel.update(sel or {})
    _set(**state)


def _filter_select(label: str, options: list, key: str, fmt=None):
    """A filter dropdown whose first option means 'everything'."""
    if st.session_state.get(key) not in options:
        st.session_state[key] = options[0]
    return st.selectbox(label, options, key=key, format_func=fmt or str)


def _active_services():
    return [s for s in db()["services"] if s["active"]]


# ───────────────────────────── Home ─────────────────────────────
def home():
    nav.customer_header("home")
    with st.container(key="hero"):
        left, right = st.columns([1.75, 1], gap="large")
        with left:
            st.markdown(
                '<div class="hero-eyebrow">JACK\'S AUTO REPAIR &nbsp;/&nbsp; POWERED BY MOTOR MATE</div>'
                '<div class="hero-h">Service at Jack’s.<span>From booking to pickup.</span></div>'
                '<div class="hero-p">Discover services, request an appointment, and follow every repair.</div>',
                unsafe_allow_html=True,
            )
            b1, b2, _ = st.columns([1, 1, 0.9])
            if st.session_state.user:
                b1.button("Book your service", key="hero_book", on_click=nav.go, args=("book",), use_container_width=True)
                b2.button("Go to My Garage", key="hero_explore", on_click=nav.go, args=("dashboard",), use_container_width=True)
            else:
                b1.button("Book your service", key="hero_book", on_click=nav.go_after_login,
                          args=("book", "Sign in to book your service. New here? Create a free account first."), use_container_width=True)
                b2.button("Explore all services", key="hero_explore", on_click=nav.go, args=("browse",), use_container_width=True)
        with right:
            st.markdown(f'<img src="data:image/jpeg;base64,{theme.img_b64(HERO)}" alt="Garage">', unsafe_allow_html=True)

    h1, h2 = st.columns([2, 1])
    h1.markdown('<div class="mm-eyebrow" style="margin-top:34px">OUR SERVICES</div><div class="mm-h2">Services and starting prices</div>', unsafe_allow_html=True)
    cols = st.columns(4)
    for i, (c, s) in enumerate(zip(cols, _active_services()[:4]), 1):
        c.markdown(
            f'<div class="svc-card"><div class="n">{esc(s["name"])}</div>'
            f'<div class="d">{esc(s.get("blurb", s["desc"].rstrip(".")))}</div><div class="p">{money(s["price"])}</div></div>',
            unsafe_allow_html=True,
        )
        c.button("View details →", key=f"home_svc_{s['id']}", on_click=nav.go, args=("service",), kwargs={"service": s["id"]})

    st.markdown('<div class="mm-eyebrow" style="margin-top:30px">HOW IT WORKS</div><div class="mm-h2">Your service visit</div>', unsafe_allow_html=True)
    steps = [("01", "Request a visit", "Pick your vehicle, a service and a time that suits you."),
             ("02", "The shop confirms", "Jack reviews the request and confirms the scheduled time."),
             ("03", "Follow the repair", "See each stage, notes and required parts as work moves along."),
             ("04", "Get a digital invoice", "Itemized service, parts, discount and tax, ready to print.")]
    for c, (n, t, d) in zip(st.columns(4), steps):
        c.markdown(f'<div class="how-tile"><span class="num">{n}</span><div class="t">{t}</div><div class="d">{d}</div></div>', unsafe_allow_html=True)
    st.markdown('<div class="mm-footer"><span><b>Jack\'s Auto Repair</b> &nbsp;·&nbsp; Mount Pleasant, Michigan</span>'
                '<span>Powered by <b>Motor Mate</b></span></div>', unsafe_allow_html=True)


# ───────────────────────────── Services ─────────────────────────────
def browse():
    nav.customer_header("browse")
    section_head("OUR SERVICES", "Explore our available services", "Explore maintenance and repair options with clear standard pricing.")
    c1, c2 = st.columns([4, 1])
    q = c1.text_input("Search service", placeholder="Search active services…", key="service_search")
    c2.markdown(f'<div style="text-align:right;margin-top:36px">{pill("SHOWING ACTIVE SERVICES", "teal")}</div>', unsafe_allow_html=True)
    items = [s for s in _active_services() if q.lower() in s["name"].lower() or q.lower() in s["desc"].lower()]
    if not items:
        st.info("No services match your search.")
        if q:
            st.button("Clear search", on_click=st.session_state.update, kwargs={"service_search": ""})
    for row in range(0, len(items), 2):
        cols = st.columns(2, gap="medium")
        for col, s in zip(cols, items[row:row + 2]):
            with col, card(f"svc_{s['id']}"):
                a, b = st.columns([2.2, 1], vertical_alignment="bottom")
                a.markdown(
                    f'{pill("Active")}<div class="mm-h2" style="font-size:26px;margin-top:14px">{esc(s["name"])}</div>'
                    f'<div class="mm-muted" style="margin:6px 0 10px">{esc(s.get("blurb", s["desc"].rstrip(".")))}.</div>'
                    f'<div style="color:{theme.TEAL_TEXT};font-weight:700;font-size:20px">STANDARD PRICE &nbsp; {money(s["price"])}</div>',
                    unsafe_allow_html=True,
                )
                b.button("View service", key=f"view_{s['id']}", on_click=nav.go, args=("service",), kwargs={"service": s["id"]}, use_container_width=True)


def service_details():
    nav.customer_header("browse")
    sid = st.session_state.sel.get("service", "SVC-002")
    s = next((x for x in db()["services"] if x["id"] == sid), db()["services"][0])
    section_head("SERVICE OVERVIEW", esc(s["name"]), f"See what's included in {esc(s['name'].lower())} before requesting your visit.")
    nav.back("browse", "Back to services")
    left, right = st.columns([1.93, 1], gap="medium")
    with left, card("svc_detail"):
        st.markdown(
            f'{pill("ACTIVE SERVICE" if s["active"] else "INACTIVE", "green" if s["active"] else "gray")}'
            f'<div class="mm-title" style="font-size:36px;margin:18px 0 4px">{esc(s["name"])}</div>'
            f'<div class="mm-sub" style="font-size:21px;margin:0">{money(s["price"])} standard price · final cost confirmed on your invoice</div>',
            unsafe_allow_html=True,
        )
        divider()
        st.markdown(
            f'<div class="mm-label" style="margin-top:12px">SERVICE DESCRIPTION</div><div style="margin:4px 0 16px;font-size:21px">{esc(s["desc"])}</div>'
            f'<div class="mm-label">ACTIVE STATUS</div><div style="margin-top:6px">{pill("Active" if s["active"] else "Inactive")}</div><div style="height:24px"></div>',
            unsafe_allow_html=True,
        )
        st.button("Request this service", disabled=not s["active"], key="req_svc", on_click=nav.go, args=("book",), kwargs={"book_service": s["name"]})
    with right:
        with card("svc_price"):
            st.markdown(
                f'<div class="mm-label">STANDARD PRICE</div><div style="font-size:48px;font-weight:700;margin:14px 0 2px;letter-spacing:-0.02em">{money(s["price"])}</div>'
                '<div class="mm-muted" style="font-size:19px">Final charges are reflected in the invoice.</div>',
                unsafe_allow_html=True,
            )
            divider()
            st.markdown(f'<div style="color:{theme.TEAL_TEXT};font-weight:700;font-size:19px">Service information</div>'
                        '<div class="mm-muted" style="font-size:19px">Your final price may vary based on vehicle needs.</div>', unsafe_allow_html=True)
        with card("svc_how"):
            st.markdown('<div class="mm-h3" style="margin-bottom:4px">How booking works</div>', unsafe_allow_html=True)
            for n, t in enumerate(["Select a registered vehicle", "Request a preferred appointment time",
                                   "Admin confirms a scheduled time", "Track repair status and invoice"], 1):
                st.markdown(f'<div style="font-size:19px;padding:10px 0">{n}. {t}</div>', unsafe_allow_html=True)


# ───────────────────────────── Accounts ─────────────────────────────
def create_account():
    nav.customer_header("signup")
    section_head("JOIN MOTOR MATE", "Create your Motor Mate account", "Register to manage your vehicles, service requests and repair updates.")
    left, right = st.columns([1.73, 1], gap="medium")
    with left, card("signup_form"):
        st.caption("Fields marked with an asterisk (*) are required.")
        a, b = st.columns(2)
        first = a.text_input(theme.required("First name"), key="su_first", placeholder="Alex", max_chars=40)
        last = b.text_input(theme.required("Last name"), key="su_last", placeholder="Johnson", max_chars=40)
        user = a.text_input(theme.required("Username"), key="su_user", placeholder="alexjohnson", max_chars=30)
        email = b.text_input(theme.required("Email"), key="su_email", placeholder="alex.johnson@example.com", max_chars=80)
        phone = a.text_input("Phone", key="su_phone", placeholder="(555) 010-2410", max_chars=15)
        street = b.text_input("Street address", key="su_street", placeholder="125 Oak Street", max_chars=100)
        city = a.text_input("City", key="su_city", placeholder="Mount Pleasant", max_chars=40)
        postal = b.text_input("Postal code", key="su_postal", placeholder="48858", max_chars=10)
        pw = a.text_input(theme.required("Password"), type="password", key="su_pw", placeholder="At least 8 characters")
        pw2 = b.text_input(theme.required("Confirm password"), type="password", key="su_pw2")
        st.markdown('<div style="height:6px"></div>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1, 1, 1.4])
        b2.button("Cancel", key="cancel_signup", on_click=nav.go, args=("home",), use_container_width=True)
        if b1.button("Create account", key="su_submit", use_container_width=True):
            first, last, user, email = first.strip(), last.strip(), user.strip(), email.strip()
            if not all([first, last, user, email, pw]):
                st.error("Please fill in first name, last name, username, email and password.")
            elif not user.strip() or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
                st.error("Enter a username and valid email address.")
            elif phone.strip() and len(re.sub(r"\D", "", phone)) != 10:
                st.error("Phone: enter a 10-digit number, e.g. (555) 010-2410.")
            elif postal.strip() and not re.fullmatch(r"\d{5}(-\d{4})?", postal.strip()):
                st.error("Postal code: 5 digits, e.g. 48858.")
            elif not re.fullmatch(r"[A-Za-z0-9._-]{3,30}", user):
                st.error("Username: 3–30 letters, numbers, dots, dashes or underscores.")
            elif data.password_problems(pw, pw2, user):
                theme.errors(data.password_problems(pw, pw2, user))
            elif any(c["username"].lower() == user.lower() for c in db()["customers"]) or user.lower() == data.ADMIN["username"]:
                st.error("That username is already taken.")
            else:
                cid = f"CUS-{max(int(c['id'][4:]) for c in db()['customers']) + 1:04d}"
                db()["customers"].append({"id": cid, "username": user, "first": first, "last": last, "email": email, "phone": phone,
                                          "street": street, "city": city, "postal": postal, "password": data.password_hash(pw), "loyalty": False,
                                          "since": None, "reset_requested": False})
                data.commit()
                st.session_state.user = cid
                st.session_state.page = st.session_state.get("next") or "dashboard"
                st.session_state.next = st.session_state.next_reason = None
                st.session_state.flash = f"Welcome to Motor Mate, {first}!"
                st.rerun()
    with right:
        with card("signup_info"):
            st.markdown('<div class="mm-h2" style="font-size:28px;margin-bottom:14px">Your garage, organized.</div>', unsafe_allow_html=True)
            for n, t in enumerate(["Register your own vehicles", "Request service appointments",
                                   "View repair progress and required parts", "Access your invoices and loyalty program"], 1):
                st.markdown(f'<div style="display:flex;gap:14px;align-items:center;font-size:19px;padding:8px 0">'
                            f'<span style="background:{theme.PILL_BG};color:{theme.TEAL_TEXT};font-weight:700;border-radius:999px;padding:2px 14px;font-size:18px">{n}</span>{t}</div>',
                            unsafe_allow_html=True)
        with card("signup_have"):
            st.markdown('<div class="mm-h3">Already have an account?</div><div class="mm-muted" style="margin:6px 0 16px">Sign in to see your current repairs, appointments and invoices.</div>', unsafe_allow_html=True)
            st.button("Go to Sign In", key="su_goto", on_click=nav.go, args=("signin",))


def sign_in():
    nav.customer_header("signin")
    section_head("ACCOUNT ACCESS", "Welcome back to Motor Mate", "Sign in to review appointments, repairs and invoices.")
    if st.session_state.get("next"):
        reason = st.session_state.get("next_reason") or "Sign in to continue. You'll go straight back to the page you wanted."
        st.markdown(f'<div class="mm-alert" style="margin-bottom:14px">{esc(reason)}</div>', unsafe_allow_html=True)
    nav.back("home", "Back to home")
    with card("signin"):
        st.markdown('<div class="mm-h2" style="font-size:26px;margin:4px 0 8px">Sign in to your account</div>', unsafe_allow_html=True)
        with st.form("login_form", border=False):
            st.caption("Fields marked with an asterisk (*) are required.")
            user = st.text_input(theme.required("Username"), key="si_user", placeholder="alexjohnson")
            pw = st.text_input(theme.required("Password"), type="password", key="si_pw", placeholder="Your password")
            submitted = st.form_submit_button("Sign in")
        if submitted:
            _try_sign_in(user, pw)
        divider()
        st.markdown('<div class="mm-muted" style="margin:10px 0 6px">New to Motor Mate?</div>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1, 1, 1.2])
        b1.button("Create account", key="si_create", on_click=nav.go, args=("signup",), use_container_width=True)
        b2.button("Forgot password?", key="ghost_forgot", on_click=nav.go, args=("reset",), use_container_width=True)


def password_reset():
    """One page for every password task: change it (signed in), request a code, or reset with a code."""
    nav.customer_header("reset")
    me = data.current_customer() if st.session_state.user else None
    back = "profile" if me else "signin"
    if me:
        section_head("ACCOUNT SECURITY", "Change your password", "Enter your current password, then choose a new one.")
        modes = ["Change password"]
    else:
        section_head("ACCOUNT ACCESS", "Reset your password",
                     "Forgot your password? Request a recovery code from Jack's Auto Repair, then use it here to choose a new password.")
        modes = ["1. Request a recovery code", "2. I have a recovery code"]
    left, right = st.columns([1.5, 1], gap="medium")
    with left, card("reset_form"):
        mode = modes[0] if me else st.radio("What do you need?", modes, horizontal=True, key="rs_mode")
        with st.form("reset_password", clear_on_submit=False, border=False):
            st.caption("Fields marked with an asterisk (*) are required.")
            username = me["username"] if me else st.text_input(theme.required("Username"), placeholder="alexjohnson", key="rs_user")
            current = code = new = confirm = ""
            if mode == "Change password":
                current = st.text_input(theme.required("Current password"), type="password", key="rs_current")
            if mode != modes[0] or me:
                if not me:
                    code = st.text_input(theme.required("Recovery code from Jack"), type="password", key="rs_code")
                new = st.text_input(theme.required("New password"), type="password", key="rs_new",
                                    help="At least 8 characters, with a letter and a number.")
                confirm = st.text_input(theme.required("Confirm new password"), type="password", key="rs_confirm")
            b1, b2, _ = st.columns([1.2, 1, 1])
            label = "Request code" if mode == modes[0] and not me else "Save new password"
            submitted = b1.form_submit_button(label, use_container_width=True)
            cancelled = b2.form_submit_button("Cancel", use_container_width=True, key="cancel_reset")
        if cancelled:
            nav.go(back)
            st.rerun()
        if submitted:
            _submit_reset(me, mode, modes, username, current, code, new, confirm)
    with right, card("reset_help"):
        st.markdown('<div class="mm-h3">How it works</div>', unsafe_allow_html=True)
        steps = (["Enter your current password", "Choose a new password", "Sign in again with the new password"] if me else
                 ["Request a code with your username", "Call or visit Jack's to confirm it's you", "Jack gives you a one-time code (valid 30 minutes)",
                  "Enter the code here and choose a new password"])
        for n, t in enumerate(steps, 1):
            st.markdown(f'<div style="font-size:19px;padding:6px 0">{n}. {t}</div>', unsafe_allow_html=True)


def _submit_reset(me, mode, modes, username, current, code, new, confirm):
    username = (username or "").strip()
    if not username:
        theme.errors(["Enter your username."])
        return
    customer = me or next((c for c in db()["customers"] if c["username"].casefold() == username.casefold()), None)
    if mode == modes[0] and not me:                      # request a code
        if customer:
            customer.update(reset_requested=True, reset_date=data.today_long())
            data.commit()
        nav.go("signin")
        st.session_state.flash = "Request received. Contact Jack's Auto Repair to confirm your identity and get your code."
        st.rerun()
    problems = []
    if me and not data.password_matches(current, me["password"]):
        problems.append("Your current password is incorrect.")
    if not me and not _valid_recovery(customer, _code_digest(code)):
        problems.append("This recovery code is invalid or has expired. Request a new one.")
    problems += data.password_problems(new, confirm, username)
    if customer and data.password_matches(new, customer["password"]):
        problems.append("Choose a password different from your current one.")
    if problems:
        theme.errors(problems)
        return
    data.replace_password(customer, new)
    data.commit()
    nav.sign_out()
    nav.go("signin")
    st.session_state.flash = "Password updated. Sign in with your new password."
    st.rerun()


def _code_digest(code):
    return hashlib.sha256(code.strip().encode()).hexdigest()


def _valid_recovery(customer, digest):
    return bool(customer and digest and customer.get("reset_until", 0) > clock.time()
                and secrets.compare_digest(customer.get("reset_hash", ""), digest))


def _try_sign_in(user: str, pw: str) -> None:
    """Authenticate once, then route by the account's role."""
    if not user.strip() or not pw:
        st.error("Enter your username and password.")
        return
    account = data.authenticate(user, pw)
    if account is None:
        st.error("Incorrect username or password. Forgot it? Use Forgot password? below.")
        return
    _complete_sign_in(*account)


def _complete_sign_in(role, rec):
    ss = st.session_state
    ss.sel = {}
    if role == "admin":
        ss.is_admin, ss.user, ss.page = True, None, "o_dash"
        ss.flash = "Signed in to the Owner Portal."
    else:
        ss.is_admin, ss.user, ss.page = False, rec["id"], ss.get("next") or "dashboard"
        ss.flash = f"Welcome back, {rec['first']}."
    ss.next = ss.next_reason = None
    st.rerun()


# ───────────────────────────── Dashboard ─────────────────────────────
def _greeting() -> str:
    h = datetime.now().hour
    return "Good morning" if h < 12 else "Good afternoon" if h < 18 else "Good evening"


def _my_appts(cid):
    return [a for a in db()["appointments"] if a["customer"] == cid]


def _my_repairs(cid):
    return [r for r in db()["repairs"] if r["customer"] == cid]


def _my_invoices(cid):
    return [i for i in db()["invoices"] if i["customer"] == cid]


def _attention(me, appts, repairs, invs) -> list[tuple]:
    """Things the customer should know or do now: (what, details, status, page, selection)."""
    items = []
    now = data.shop_now()
    for r in repairs:
        if r["status"] == "Ready for Pickup":
            items.append((f"Your {r['vehicle']} is ready", f"{r['service']} · pick it up during shop hours", "Ready for Pickup", "tracking", {"repair": r["id"]}))
    for i in invs:
        if i["status"] == "Unpaid":
            items.append((f"Invoice {i['id']} is due", f"{money(total(i))} · {i['service_name']} · issued {i['date']}", "Unpaid", "invoice_detail", {"invoice": i["id"]}))
    for a in appts:
        when = data.slot(a, a["status"] == "Confirmed")
        if a["status"] == "Cancelled" and a.get("owner_message") and (now - when).days <= 14:
            items.append((f"Request {a['id']} was declined", a["owner_message"], "Cancelled", "appt_detail", {"appt": a["id"]}))
        elif a["status"] == "Pending":
            items.append((f"{a['id']} awaiting confirmation", f"{a['service']} · you asked for {a['req']}", "Pending", "appt_detail", {"appt": a["id"]}))
    for r in repairs:
        if r["status"] == "Awaiting Parts":
            items.append((f"{r['id']} is waiting for parts", f"{r['service']} · estimated ready {r['est_long']}", "Awaiting Parts", "tracking", {"repair": r["id"]}))
    return items


def dashboard():
    """The signed-in customer's home: their own vehicles, visits, repairs and bills."""
    nav.customer_header("dashboard")
    me = data.current_customer()
    cid = me["id"]
    vehicles, appts, repairs, invs = data.vehicles_of(cid), _my_appts(cid), _my_repairs(cid), _my_invoices(cid)
    active_jobs = [r for r in repairs if not data.archived(r)]
    now = data.shop_now()
    upcoming = sorted([a for a in appts if a["status"] == "Confirmed" and data.slot(a, True) >= now], key=lambda a: data.slot(a, True))
    unpaid = [i for i in invs if i["status"] == "Unpaid"]
    st.markdown(f'<div class="mm-eyebrow" style="margin-top:6px">MY GARAGE</div><div class="mm-title">{_greeting()}, {esc(me["first"])}.</div>'
                '<div class="mm-sub">Here\'s what\'s happening with your vehicles, visits and bills.</div>', unsafe_allow_html=True)
    cols = st.columns(4)
    with cols[0]:
        if upcoming:
            nxt = data.slot(upcoming[0], True)
            stat_link("c_next", nxt.strftime("%b %d"), "Next visit", f"{data.fmt_clock(nxt.time())} · {upcoming[0]['service']}", nav.go, ("appt_detail",), {"appt": upcoming[0]["id"]})
        else:
            waiting = sorted([a for a in appts if a["status"] == "Pending"], key=lambda a: data.slot(a))
            if waiting:
                stat_link("c_next", data.slot(waiting[0]).strftime("%b %d"), "Next visit", "Not confirmed yet",
                          nav.go, ("appt_detail",), {"appt": waiting[0]["id"]})
            else:
                stat_link("c_next", "—", "Next visit", "Nothing booked yet", nav.go, ("book",), hint="Book")
    with cols[1]:
        stat_link("c_jobs", f"{len(active_jobs)}", "In the shop", (", ".join(sorted({r["status"] for r in active_jobs})) or "None right now"), nav.go, ("tracking",))
    with cols[2]:
        stat_link("c_due", money(sum(total(i) for i in unpaid)), "Amount due", f"{len(unpaid)} unpaid invoice{'s' if len(unpaid) != 1 else ''}",
                  _go_set, ("invoices",), {"c_inv_filter": "Unpaid" if unpaid else "All invoices"})
    with cols[3]:
        stat_link("c_veh", f"{len(vehicles)}", "Vehicles", "registered to you", nav.go, ("vehicles",))

    items = _attention(me, appts, repairs, invs)
    with card("dash_attn"):
        st.markdown('<div class="mm-h2">Needs your attention</div>', unsafe_allow_html=True)
        if items:
            st.markdown('<div class="mm-rowhint">Select an item to open it.</div>', unsafe_allow_html=True)
            action_table("attn", ["WHAT", "DETAILS", "STATUS"], [[esc(t), esc(d), s_] for t, d, s_, _, _ in items], [1.5, 2, 0.9], "Open",
                         [(nav.go, (pg,), sel) for _, _, _, pg, sel in items])
        else:
            st.markdown('<div class="mm-muted">You\'re all set. Nothing needs your attention right now.</div>', unsafe_allow_html=True)

    a, b = st.columns([1.5, 1], gap="medium")
    with a, card("dash_rep"):
        st.markdown('<div class="mm-h2">Repairs in the shop</div>', unsafe_allow_html=True)
        if active_jobs:
            action_table("dashjobs", ["JOB", "SERVICE", "READY", "STATUS"],
                         [[r["id"], esc(r["service"]), esc(r["est"]), r["status"]] for r in active_jobs], [1.1, 1.4, 0.9, 1.3], "Follow repair",
                         [(nav.go, ("tracking",), {"repair": r["id"]}) for r in active_jobs])
        else:
            st.markdown('<div class="mm-muted">No vehicles in the shop. Finished repairs are in your repair history.</div>', unsafe_allow_html=True)
    with b, card("dash_up"):
        st.markdown('<div class="mm-h2">Upcoming visits</div>', unsafe_allow_html=True)
        if upcoming:
            action_table("dashup", ["WHEN", "SERVICE"],
                         [[data.slot(x, True).strftime("%b %d · ") + data.fmt_clock(data.slot(x, True).time()), esc(x["service"])] for x in upcoming[:4]],
                         [1.2, 1.2], "Open appointment", [(nav.go, ("appt_detail",), {"appt": x["id"]}) for x in upcoming[:4]])
        else:
            st.markdown('<div class="mm-muted">No confirmed visits coming up.</div>', unsafe_allow_html=True)
            st.button("Book a service", key="d_book", on_click=nav.go, args=("book",), icon=":material/event_available:")

    c, d = st.columns([1.3, 1], gap="medium")
    with c, card("dash_veh"):
        st.markdown('<div class="mm-h2">My vehicles</div>', unsafe_allow_html=True)
        if vehicles:
            last = {}
            for r in repairs:
                v_ = next((a["vehicle"] for a in appts if a["id"] == r["appt"]), None)
                if v_ and r["status"] == "Completed":
                    last[v_] = max(last.get(v_, ""), r["completed"], key=lambda x: data._pday(x) or date.min)
            action_table("dashveh", ["VEHICLE", "PLATE", "LAST SERVICE"],
                         [[esc(data.vehicle_label(v)), esc(v["plate"]), esc(last.get(v["id"]) or "—")] for v in vehicles], [1.6, 0.9, 1], "Edit",
                         [(_edit_vehicle_from_home, (v,), {}) for v in vehicles])
        else:
            st.markdown('<div class="mm-muted">No vehicles yet.</div>', unsafe_allow_html=True)
            st.button("Add a vehicle", key="d_addveh", on_click=nav.go, args=("vehicles",))
    with d, card("dash_loy"):
        st.markdown('<div class="mm-h2">Loyalty & billing</div>', unsafe_allow_html=True)
        st.markdown(pill("Loyalty member" if me["loyalty"] else "Not enrolled", "green" if me["loyalty"] else "gray")
                    + (f'<span class="mm-muted" style="margin-left:10px">since {_nice_date(me["since"])}</span>' if me["loyalty"] else ""), unsafe_allow_html=True)
        if invs:
            action_table("dashinv", ["INVOICE", "TOTAL", "PAYMENT"], [[i["id"], money(total(i)), i["status"]] for i in invs[:3]], [1, 1, 1], "View",
                         [(nav.go, ("invoice_detail",), {"invoice": i["id"]}) for i in invs[:3]])
        else:
            st.markdown('<div class="mm-muted" style="margin-top:8px">No invoices yet.</div>', unsafe_allow_html=True)


def _edit_vehicle_from_home(v: dict) -> None:
    _edit_vehicle(v)
    st.session_state.sel["vehicle_return"] = "dashboard"
    st.session_state.page = "vehicles"


def _nice_date(iso: str | None) -> str:
    return datetime.strptime(iso, "%Y-%m-%d").strftime("%b %d, %Y") if iso else "—"


# ───────────────────────────── Vehicles ─────────────────────────────
def _edit_vehicle(v: dict) -> None:
    ss = st.session_state
    ss.sel["vehicle"] = v["id"]
    ss.veh_make, ss.veh_model, ss.veh_year, ss.veh_plate, ss.veh_vin, ss.veh_color = v["make"], v["model"], v["year"], v["plate"], v["vin"], v["color"]


def _new_vehicle() -> None:
    st.session_state.sel.pop("vehicle", None)
    for k in ("veh_make", "veh_model", "veh_year", "veh_plate", "veh_vin", "veh_color"):
        st.session_state[k] = ""


def _cancel_vehicle(destination: str) -> None:
    for k in ("veh_make", "veh_model", "veh_year", "veh_plate", "veh_vin", "veh_color"):
        st.session_state.pop(k, None)
    nav.go(destination, vehicle=None, vehicle_return=None)


def vehicles():
    nav.customer_header("vehicles")
    me = data.current_customer()
    section_head("MY GARAGE", "Manage registered vehicles", "Keep your vehicle details up to date for a smoother service visit.")
    mine = data.vehicles_of(me["id"])
    left, right = st.columns([1, 1.05], gap="medium")
    with left, card("veh_list"):
        h1, h2 = st.columns([1.6, 1], vertical_alignment="center")
        h1.markdown(f'<div class="mm-h2">My vehicles</div><div class="mm-rowhint">{len(mine)} registered · select a row to edit it</div>', unsafe_allow_html=True)
        h2.button("+ Add vehicle", key="veh_add", on_click=_new_vehicle, use_container_width=True)
        if mine:
            action_table("myveh", ["VEHICLE", "PLATE", "COLOR"],
                         [[esc(data.vehicle_label(v)), esc(v["plate"]), esc(v["color"]) or "—"] for v in mine], [1.8, 1, 0.8], "Edit",
                         [(_edit_vehicle, (v,), {}) for v in mine],
                         selected=next((esc(data.vehicle_label(v)) for v in mine if v["id"] == st.session_state.sel.get("vehicle")), None))
        else:
            st.markdown('<div class="mm-muted">No vehicles yet. Add your first one on the right.</div>', unsafe_allow_html=True)
    with right, card("veh_form"):
        editing = st.session_state.sel.get("vehicle")
        st.markdown(f'<div class="mm-h2">{"Edit vehicle" if editing else "Add a vehicle"}</div>', unsafe_allow_html=True)
        a, b = st.columns(2)
        make = a.text_input(theme.required("Make"), key="veh_make", placeholder="Toyota", max_chars=30)
        model = b.text_input(theme.required("Model"), key="veh_model", placeholder="Camry SE", max_chars=30)
        year = a.text_input(theme.required("Model year"), key="veh_year", placeholder="2020")
        plate = b.text_input(theme.required("License plate"), key="veh_plate", placeholder="ABC-1234")
        vin = st.text_input("VIN (17 characters)", key="veh_vin", placeholder="1HGBH41JXMN109186", max_chars=17)
        color = st.text_input("Color", key="veh_color", placeholder="Silver", max_chars=20)
        destination = st.session_state.sel.get("vehicle_return") or "dashboard"
        b1, b2, _ = st.columns([1, 1, 1])
        b2.button("Cancel", key="cancel_vehicle", on_click=_cancel_vehicle, args=(destination,), use_container_width=True)
        if b1.button("Save vehicle", key="veh_save", use_container_width=True):
            make, model, year, plate, vin = make.strip(), model.strip(), year.strip(), plate.strip().upper(), vin.strip().upper()
            problems = []
            if not (make and model and year and plate):
                problems.append("Make, model, year and license plate are required.")
            if year and (not year.isascii() or not year.isdigit() or not 1980 <= int(year) <= date.today().year + 1):
                problems.append(f"Enter a model year between 1980 and {date.today().year + 1}.")
            if plate and not re.fullmatch(r"[A-Z0-9][A-Z0-9 -]{1,9}", plate):
                problems.append("License plate: 2–10 letters, numbers, spaces or dashes.")
            if vin and not re.fullmatch(r"[A-HJ-NPR-Z0-9]{17}", vin):
                problems.append("VIN: exactly 17 letters and numbers (no I, O or Q).")
            if any(v["id"] != editing and (v["plate"].casefold() == plate.casefold() or (vin and vin == v["vin"])) for v in db()["vehicles"]):
                problems.append("That plate or VIN is already registered.")
            if problems:
                theme.errors(problems)
            else:
                rec = next((v for v in db()["vehicles"] if v["id"] == editing), None) if editing else None
                if rec:
                    rec.update(make=make, model=model, year=year, plate=plate, vin=vin or rec["vin"], color=color)
                else:
                    db()["vehicles"].append({"id": data.next_id("VEH", db()["vehicles"], start=36), "owner": me["id"], "make": make, "model": model,
                                             "year": year, "plate": plate, "vin": vin, "color": color})
                data.commit()
                st.session_state.sel.pop("vehicle", None)
                nav.go(destination, vehicle_return=None)
                st.session_state.flash = "Vehicle saved."
                st.rerun()


# ───────────────────────────── Booking ─────────────────────────────
def _cancel_booking() -> None:
    for k in ("bk_vehicle", "bk_service", "bk_date", "bk_time", "bk_notes"):
        st.session_state.pop(k, None)
    nav.go("dashboard")


def book():
    nav.customer_header("book")
    me = data.current_customer() if st.session_state.user else None
    section_head("BOOK AN APPOINTMENT", "Book your preferred appointment", "Choose a vehicle, a service and an open time. The garage will confirm your schedule.")
    if not me:
        st.info("Please sign in to request an appointment.")
        st.button("Go to Sign In", on_click=nav.go, args=("signin",))
        return
    mine = data.vehicles_of(me["id"])
    names = [s["name"] for s in _active_services()]
    default_svc = st.session_state.sel.pop("book_service", None)
    if default_svc in names:
        st.session_state.bk_service = default_svc
    left, right = st.columns([1.5, 1], gap="medium")
    with left, card("book_form"):
        st.markdown('<div class="mm-h2" style="font-size:24px">Appointment request</div>', unsafe_allow_html=True)
        st.caption("Fields marked with an asterisk (*) are required.")
        if not mine:
            st.warning("Register a vehicle first so we know what we're working on.")
            st.button("Add a vehicle", on_click=nav.go, args=("vehicles",), kwargs={"vehicle_return": "book", "vehicle": None, "book_service": default_svc})
            st.button("Cancel", key="cancel_book_nov", on_click=_cancel_booking)
            return
        if not names:
            st.info("The shop currently has no services available for booking.")
            return
        by_id = {v["id"]: v for v in mine}
        vid = st.selectbox(theme.required("Registered vehicle"), list(by_id), index=None, placeholder="Choose your vehicle",
                           format_func=lambda k: f"{data.vehicle_label(by_id[k])} / {by_id[k]['plate']}", key="bk_vehicle")
        svc = st.selectbox(theme.required("Service requested"), names, index=None, placeholder="Choose a service", key="bk_service",
                           format_func=lambda n: f"{n} · from {money(next(x['price'] for x in _active_services() if x['name'] == n))}")
        today = data.shop_now().date()
        a, b = st.columns(2)
        d = a.date_input(theme.required("Preferred date"), value=None, min_value=today,
                         max_value=today + timedelta(days=data.config.MAX_DAYS_AHEAD), key="bk_date", format="MM/DD/YYYY")
        slots = data.open_slots(d)
        t = b.selectbox(theme.required("Preferred time"), slots, index=None, format_func=data.fmt_clock, key="bk_time",
                        placeholder="Choose a date first" if not d else "Choose an open time" if slots else "No open times that day",
                        disabled=not slots)
        st.markdown(f'<div class="mm-hint">Shop hours: {data.hours_text()}</div>', unsafe_allow_html=True)
        if d and not slots:
            st.warning("There are no open times on this date (closed, fully booked or too soon). Choose another date.")
        notes = st.text_area("Notes for the shop (optional)", placeholder="Brake squeal during low-speed stopping",
                             key="bk_notes", max_chars=data.config.NOTES_MAX_CHARS, height=90)
        st.markdown('<div class="mm-alert">The shop owner confirms the final date and time.</div>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1.3, 1, 0.8])
        b2.button("Cancel", key="cancel_book", on_click=_cancel_booking, use_container_width=True)
        if b1.button("Submit request", key="bk_submit", use_container_width=True):
            problems = data.booking_errors(vid, svc, d, t, notes)
            if vid and vid not in by_id:
                problems.append("Choose one of your own registered vehicles.")
            if svc and svc not in names:
                problems.append("That service is no longer offered.")
            if problems:
                theme.errors(problems)
            else:
                req = f"{d:%b %d} • {t:%I:%M %p}"
                aid = data.next_id("APT", db()["appointments"], start=1046)
                db()["appointments"].insert(0, {"id": aid, "customer": me["id"], "vehicle": vid, "service": svc, "req": req,
                                                "req_long": f"{d:%B %d, %Y} • {t:%I:%M %p}", "sched": None, "scheduled_at": None,
                                                "status": "Pending", "notes": notes.strip(), "owner_message": "",
                                                "created": data.shop_now().strftime("%B %d, %Y • %I:%M %p"), "decided_by": None})
                data.commit()
                for k in ("bk_vehicle", "bk_service", "bk_date", "bk_time", "bk_notes"):
                    st.session_state.pop(k, None)
                st.session_state.sel["appt"] = aid
                st.session_state.page = "appt_detail"
                st.session_state.flash = f"Appointment {aid} requested."
                st.rerun()
    with right:
        veh = by_id.get(vid)
        price = next((x["price"] for x in db()["services"] if x["name"] == svc), None)
        with card("book_summary"):
            st.markdown(f'<div class="mm-h2">Your request</div><div class="mm-h2" style="font-size:24px;margin-top:10px">{esc(data.vehicle_label(veh)) if veh else "No vehicle chosen"}</div>'
                        f'<div style="font-size:21px;margin:4px 0 8px">{esc(svc) if svc else "No service chosen"}</div>', unsafe_allow_html=True)
            divider()
            kv([("Preferred time", f"{d:%b %d}, {data.fmt_clock(t)}" if d and t else "Not chosen"), ("Scheduled time", "Not confirmed"),
                ("Status", "Pending"), ("Starting price", money(price) if price else "—")])
        with card("book_next"):
            st.markdown('<div class="mm-h2">What happens next?</div>', unsafe_allow_html=True)
            for n, t_ in enumerate(["You submit a preferred time", "Jack reviews the request", "Jack confirms a time (or suggests another day)", "You follow the repair in My Garage"], 1):
                st.markdown(f'<div style="font-size:19px;padding:6px 0">{n}. {t_}</div>', unsafe_allow_html=True)


# ───────────────────────────── Appointments ─────────────────────────────
APPT_FILTERS = ["All statuses", "Pending", "Confirmed", "Completed", "Cancelled"]


def my_appointments():
    nav.customer_header("appts")
    me = data.current_customer()
    section_head("MY APPOINTMENTS", "My service appointments", "Review your upcoming visits and past service appointments.")
    appts = _my_appts(me["id"])
    vehicles = {v["id"]: v for v in data.vehicles_of(me["id"])}
    with card("appt_hist"):
        h1, h2 = st.columns([2, 1], vertical_alignment="center")
        h1.markdown('<div class="mm-h2" style="font-size:26px">Appointment history</div>'
                    '<div class="mm-rowhint">Select an appointment to see its details.</div>', unsafe_allow_html=True)
        h2.button("Book a new appointment", key="ap_new", on_click=nav.go, args=("book",), use_container_width=True)
        f1, f2, _ = st.columns([1, 1.3, 0.7])
        with f1:
            status = _filter_select("Status", APPT_FILTERS, "c_appt_status")
        with f2:
            veh = _filter_select("Vehicle", ["All vehicles", *vehicles], "c_appt_vehicle",
                                 lambda k: k if k not in vehicles else f"{data.vehicle_label(vehicles[k])} · {vehicles[k]['plate']}")
        shown = [a for a in appts if (status == APPT_FILTERS[0] or a["status"] == status) and (veh == "All vehicles" or a["vehicle"] == veh)]
        if shown:
            rows = []
            for a in shown:
                v = vehicles.get(a["vehicle"])
                rows.append([a["id"], f'{esc(v["make"])} {esc(v["model"].split()[0])} • {esc(v["plate"])}' if v else "", a["req"],
                             (a["sched"] or "—").replace(f", {date.today().year}", ""), a["status"]])
            action_table("myappts", ["APPOINTMENT ID", "VEHICLE", "REQUESTED TIME", "SCHEDULED TIME", "STATUS"], rows, [1, 1.4, 1.2, 1.2, 0.9], "View",
                         [(nav.go, ("appt_detail",), {"appt": a["id"]}) for a in shown])
        elif appts:
            st.markdown('<div class="mm-muted">No appointments match these filters.</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="mm-muted">You haven\'t booked anything yet. Your appointments will appear here.</div>', unsafe_allow_html=True)


def appointment_details():
    nav.customer_header("appts")
    me = data.current_customer()
    appts = _my_appts(me["id"])
    aid = st.session_state.sel.get("appt")
    a = next((x for x in appts if x["id"] == aid), appts[0] if appts else None)
    if not a:
        st.info("No appointment selected.")
        return
    v = next((v for v in db()["vehicles"] if v["id"] == a["vehicle"]), None)
    section_head("APPOINTMENT DETAILS", f"Appointment {a['id']}", "Review your preferred time and the garage's confirmed schedule.")
    left, right = st.columns([1.93, 1], gap="medium")
    with left, card("ad_main"):
        h1, h2 = st.columns([2, 1])
        h1.markdown(f'<div class="mm-h2" style="font-size:26px">{esc(a["service"])}</div>', unsafe_allow_html=True)
        h2.markdown(f'<div style="text-align:right">{pill(a["status"])}</div>', unsafe_allow_html=True)
        divider()
        kv([("Appointment ID", f"<b>{a['id']}</b>"), ("Registered vehicle", f"{esc(data.vehicle_label(v))} • {esc(v['plate'])}" if v else "—"),
            ("Requested date and time", a["req_long"]), ("Scheduled date and time", a["sched"] or ("Not confirmed yet" if a["status"] == "Pending" else "—")),
            ("Created date", a["created"]), ("Customer notes", esc(a["notes"]) or "—")], layout="rows")
        st.markdown('<div style="height:30px"></div>', unsafe_allow_html=True)
        st.button("Back to appointments", key="ad_back", on_click=nav.go, args=("appts",))
    with right:
        with card("ad_status"):
            messages = {"Pending": "The shop is reviewing your request.", "Confirmed": "Your service time is confirmed.",
                        "Completed": "This visit is complete.", "Cancelled": "This appointment was cancelled."}
            st.markdown(f'<div class="mm-label-teal">STATUS</div>{pill(a["status"])}<div class="sb-msg">{messages.get(a["status"], a["status"])}</div>', unsafe_allow_html=True)
            if a.get("owner_message"):
                st.markdown(f'<div class="mm-label" style="margin-top:14px">MESSAGE FROM THE SHOP</div><div style="font-size:20px">{esc(a["owner_message"])}</div>', unsafe_allow_html=True)
        with card("ad_vehicle"):
            jobs = [r for r in db()["repairs"] if r["appt"] == a["id"] and not data.archived(r)]
            st.markdown(f'<div class="mm-label-teal">VEHICLE</div><div class="mm-h2" style="font-size:22px">{esc(v["make"] + " " + v["model"] + " • " + v["year"]) if v else "—"}</div>', unsafe_allow_html=True)
            divider()
            if jobs:
                st.button("Track this repair", on_click=nav.go, args=("tracking",), kwargs={"repair": jobs[0]["id"]})
            elif a["status"] == "Completed":
                st.button("View repair history", on_click=nav.go, args=("history",))
            elif a["status"] == "Cancelled":
                st.button("Request another appointment", on_click=nav.go, args=("book",))
            else:
                st.caption("Tracking becomes available when Jack opens the repair job.")



# ───────────────────────────── Repair tracking ─────────────────────────────
def repair_tracking():
    nav.customer_header("tracking")
    me = data.current_customer()
    repairs = [r for r in _my_repairs(me["id"]) if not data.archived(r)]
    section_head("REPAIR UPDATES", "Follow your repair", "See your repair's status, inspection notes and the parts it needs.")
    if not repairs:
        st.info("You have no active repairs. Completed repairs are in your repair history.")
        st.button("Repair history", key="ghost_tr_hist0", on_click=nav.go, args=("history",))
        return
    rid = st.session_state.sel.get("repair")
    r = next((x for x in repairs if x["id"] == rid), repairs[0])
    if len(repairs) > 1:
        ids = [x["id"] for x in repairs]
        pick = st.selectbox("Repair job", ids, index=ids.index(r["id"]), key="tr_pick",
                            format_func=lambda i: f"{i} · {next(x['service'] for x in repairs if x['id'] == i)}")
        r = next(x for x in repairs if x["id"] == pick)
    with card("tr_head"):
        h1, h2 = st.columns([3, 1.1], vertical_alignment="center")
        h1.markdown(f'<div class="mm-label-teal">REPAIR STATUS</div><div class="mm-h2" style="font-size:26px">{esc(r["vehicle"])} &nbsp;·&nbsp; {esc(r["plate"])}</div>'
                    f'<div class="mm-muted" style="font-size:20px;margin-top:6px">Job {r["id"]} &nbsp;·&nbsp; {esc(r["service"])} &nbsp;·&nbsp; Estimated ready {esc(r["est_long"])}</div>',
                    unsafe_allow_html=True)
        h2.markdown(f'<div style="text-align:right">{theme.status_badge(r["status"])}</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="sb-msg">{theme.STATUS_MESSAGE.get(r["status"], "")}</div>', unsafe_allow_html=True)
    with card("tr_notes"):
        st.markdown(f'<div class="mm-h2" style="font-size:25px">Inspection notes</div>'
                    f'<div style="font-size:21px;margin:8px 0 18px">{esc(r["notes"])}</div>', unsafe_allow_html=True)
        divider()
        kv([("Date received", esc(r["received"])), ("Estimated ready", esc(r["est_long"]))])
    with card("tr_parts"):
        parts = data.parts_of(r["id"])
        waiting = sum(p["status"] != "Received" for p in parts)
        st.markdown(f'<div class="mm-h2" style="font-size:25px">Parts for this repair</div>'
                    f'<div class="mm-muted">{len(parts)} part(s) · {waiting} still on the way</div>', unsafe_allow_html=True)
        theme.parts_table(parts)
    b1, b2, _ = st.columns([1, 1, 2])
    b1.button("Back to My Garage", key="back_tr", on_click=nav.go, args=("dashboard",), use_container_width=True)
    b2.button("Repair history", key="ghost_tr_hist", on_click=nav.go, args=("history",), use_container_width=True)


def repair_history():
    nav.customer_header("tracking")
    section_head("MY GARAGE", "Repair history", "Completed repairs with the shop's completion notes. Select one to see its parts and invoice.")
    nav.back("dashboard", "Back to My Garage")
    me = st.session_state.user
    jobs = [r for r in _my_repairs(me) if data.archived(r)]
    if not jobs:
        st.info("No completed repairs yet.")
        return
    with card("hist_list"):
        labels = sorted({r["vehicle"] for r in jobs})
        veh = _filter_select("Vehicle", ["All vehicles", *labels], "c_hist_vehicle")
        shown = [r for r in jobs if veh == "All vehicles" or r["vehicle"] == veh]
        sel = st.session_state.sel.get("hist_job")
        action_table("myhist", ["JOB", "VEHICLE", "SERVICE", "COMPLETED", "COMPLETION NOTE"],
                     [[r["id"], esc(r["vehicle"]), esc(r["service"]), esc(r["completed"]), esc(r.get("archive_note") or "Service completed.")] for r in shown],
                     [0.8, 1.2, 1, 0.9, 2.2], "Show details of", [(_go_set, ("history", {"hist_job": r["id"]}), {}) for r in shown], selected=sel)
    job = next((r for r in jobs if r["id"] == sel), None)
    if job:
        with card("hist_detail"):
            invoice = next((i for i in _my_invoices(me) if i["job"] == job["id"]), None)
            h1, h2 = st.columns([2, 1], vertical_alignment="center")
            h1.markdown(f'<div class="mm-h2">{job["id"]} · {esc(job["service"])}</div><div class="mm-muted">{esc(job["vehicle"])} · completed {esc(job["completed"])}</div>',
                        unsafe_allow_html=True)
            if invoice:
                h2.button(f"Open invoice {invoice['id']}", key="hist_inv", on_click=nav.go, args=("invoice_detail",), kwargs={"invoice": invoice["id"]},
                          use_container_width=True)
            st.markdown(f'<div class="mm-label" style="margin-top:8px">COMPLETION NOTE</div><div style="font-size:20px">{esc(job.get("archive_note") or "—")}</div>',
                        unsafe_allow_html=True)
            theme.parts_table(data.parts_of(job["id"]))


# ───────────────────────────── Invoices ─────────────────────────────
INV_FILTERS = ["All invoices", "Unpaid", "Paid"]


def my_invoices():
    nav.customer_header("invoices")
    me = data.current_customer()
    invs = _my_invoices(me["id"])
    unpaid = [i for i in invs if i["status"] == "Unpaid"]
    section_head("BILLING", "Invoices & payment status", "Review your service invoices, charges and payment status.")
    flt = st.session_state.get("c_inv_filter", INV_FILTERS[0])
    cols = st.columns(3)
    with cols[0]:
        if invs:
            stat_link("c_inv_latest", money(total(invs[0])), "Latest invoice total", f"{invs[0]['id']} · {invs[0]['status']}",
                      nav.go, ("invoice_detail",), {"invoice": invs[0]["id"]}, hint="Open")
        else:
            stat("$0.00", "Latest invoice total")
    with cols[1]:
        stat_link("c_inv_unpaid", f"{len(unpaid):02d}", "Unpaid invoices", money(sum(total(i) for i in unpaid)) + " due",
                  _set, (), {"c_inv_filter": "Unpaid"}, hint="Show", selected=flt == "Unpaid")
    with cols[2]:
        stat_link("c_inv_all", f"{len(invs):02d}", "Invoices issued", "All billing history",
                  _set, (), {"c_inv_filter": INV_FILTERS[0]}, hint="Show all", selected=flt == INV_FILTERS[0])
    with card("inv_hist"):
        h1, h2 = st.columns([2, 1], vertical_alignment="bottom")
        h1.markdown('<div class="mm-h2">Billing history</div><div class="mm-rowhint">Select an invoice to see its charges and download the PDF.</div>',
                    unsafe_allow_html=True)
        with h2:
            flt = _filter_select("Payment status", INV_FILTERS, "c_inv_filter")
        shown = [i for i in invs if flt == INV_FILTERS[0] or i["status"] == flt]
        if shown:
            action_table("myinv", ["INVOICE ID", "REPAIR JOB", "INVOICE DATE", "TOTAL", "PAYMENT STATUS"],
                         [[i["id"], f'{i["job"]} • {esc(i["service_name"])}', i["date"], money(total(i)), i["status"]] for i in shown],
                         [1, 1.8, 1.1, 0.9, 1], "View", [(nav.go, ("invoice_detail",), {"invoice": i["id"]}) for i in shown])
        elif invs:
            st.markdown(f'<div class="mm-muted">No {flt.lower()} invoices.</div>', unsafe_allow_html=True)
        else:
            st.markdown('<div class="mm-muted">No invoices yet. They appear here once a repair is billed.</div>', unsafe_allow_html=True)


def invoice_details():
    nav.customer_header("invoices")
    me = data.current_customer()
    invs = _my_invoices(me["id"])
    iid = st.session_state.sel.get("invoice")
    i = next((x for x in invs if x["id"] == iid), invs[0] if invs else None)
    if not i:
        st.info("No invoice selected.")
        return
    section_head("INVOICE DETAILS", f"Invoice {i['id']}", "Review itemized service charges, parts, discounts and totals.")
    left, right = st.columns([1.9, 1], gap="medium")
    with left, card("invd"):
        st.markdown(f'<div class="mm-label-teal">MOTOR MATE &nbsp;/&nbsp; JACK\'S AUTO REPAIR</div>', unsafe_allow_html=True)
        h1, h2 = st.columns([2, 1])
        h1.markdown(f'<div class="mm-h2" style="font-size:26px">Invoice {i["id"]}</div>', unsafe_allow_html=True)
        h2.markdown(f'<div style="text-align:right">{pill(i["status"].upper(), theme.STATUS_KIND.get(i["status"]))}</div>', unsafe_allow_html=True)
        divider()
        sub = i["service"] + i["parts"]
        kv([("Invoice ID", f"<b>{i['id']}</b>"), ("Repair job", f"<b>{i['job']}</b>"), ("Invoice date", f"<b>{i['date_long']}</b>"),
            ("Service charge", f"<b>{money(i['service'])}</b>"), ("Parts charge", f"<b>{money(i['parts'])}</b>"), ("Subtotal amount", f"<b>{money(sub)}</b>")])
        divider()
        kv([("Discount amount", f"<b>−{money(i['discount'])}</b>"), ("Tax amount", f"<b>{money(i['tax'])}</b>")])
        divider()
        st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:6px 0 14px"><span style="font-weight:700;font-size:20px">TOTAL AMOUNT</span>'
                    f'<span style="color:{theme.TEAL_TEXT};font-weight:700;font-size:23px">{money(total(i))}</span></div>', unsafe_allow_html=True)
        theme.invoice_lines(i)
        st.download_button("Download invoice (PDF)", data.invoice_pdf_bytes(i), file_name=f"Motor-Mate-{i['id']}.pdf",
                           mime="application/pdf", key="inv_dl", icon=":material/download:")
    with right, card("invd_job"):
        st.markdown(f'<div class="mm-label-teal">LINKED REPAIR JOB</div><div class="mm-h2" style="font-size:25px">{i["job"]}</div>'
                    f'<div style="font-size:20px;margin-top:8px">Service: {esc(i["service_name"])}</div><div style="font-size:20px;margin-top:6px">Vehicle: {esc(i["vehicle"])}</div>', unsafe_allow_html=True)
        divider()
        st.markdown('<div class="mm-label" style="margin:10px 0 40px;text-transform:none;font-size:18px">Total = Subtotal − Discount + Tax</div>', unsafe_allow_html=True)
    st.button("Back to invoices", key="invd_back", on_click=nav.go, args=("invoices",))


# ───────────────────────────── Loyalty / Profile ─────────────────────────────
def loyalty():
    nav.customer_header("loyalty")
    me = data.current_customer() if st.session_state.user else None
    if not me:
        section_head("LOYALTY PROGRAM", "Rewards for returning customers", "How Jack's Auto Repair looks after the people who keep coming back.")
        _loyalty_public()
        return
    section_head("MY LOYALTY PROGRAM", "Your loyalty program status", "See your current loyalty program information and account benefits.")
    with st.container(key="loyalty_hero"):
        st.markdown(f'<div class="hero-eyebrow">MOTOR MATE LOYALTY PROGRAM</div><div class="hero-h" style="font-size:38px;margin:26px 0 8px">{"Welcome to the club." if me["loyalty"] else "Join the club."}</div>'
                    f'<div class="hero-badge">{"ENROLLED" if me["loyalty"] else "NOT ENROLLED"}</div>'
                    f'<div style="color:#fff;margin:18px 0 14px;font-size:21px">{"Enrolled since " + datetime.strptime(me["since"], "%Y-%m-%d").strftime("%B %d, %Y") if me["loyalty"] else "Ask the garage to enroll you in the loyalty program."}</div>'
                    f'<div style="color:{theme.GOLD};font-size:18px">Loyalty Program managed by Jack\'s Auto Repair</div>', unsafe_allow_html=True)
    st.button("View discounts on my invoices", on_click=nav.go, args=("invoices",))
    a, b = st.columns(2, gap="medium")
    with a, card("loy_enroll"):
        st.markdown('<div class="mm-h2" style="font-size:24px">Loyalty program enrollment</div>', unsafe_allow_html=True)
        kv([("Customer", f'<b>{esc(me["first"])} {esc(me["last"])}</b>'), ("Enrollment status", pill("Enrolled" if me["loyalty"] else "Not enrolled")), ("Enrolled since", f'<b>{_nice_date(me["since"])}</b>')], layout="rows")
    with b, card("loy_how"):
        st.markdown('<div class="mm-h2" style="font-size:24px">How loyalty program works</div>', unsafe_allow_html=True)
        for n, t in enumerate(["Admin reviews customer account", "The garage updates your enrollment", "View your loyalty benefits in your account", "Applicable discount is reflected on invoice"], 1):
            st.markdown(f'<div style="font-size:19px;padding:8px 0">{n}. {t}</div>', unsafe_allow_html=True)


def _loyalty_public():
    """What a visitor sees: the program explained, with one clear way in."""
    with st.container(key="loyalty_hero"):
        st.markdown('<div class="hero-eyebrow">MOTOR MATE LOYALTY PROGRAM</div>'
                    '<div class="hero-h" style="font-size:38px;margin:26px 0 8px">Come back often. Get looked after.</div>'
                    '<div style="color:#fff;margin:10px 0 14px;font-size:21px">Repeat customers of Jack\'s Auto Repair are enrolled by the shop and '
                    'receive priority scheduling, with any applicable discount shown on the invoice.</div>'
                    f'<div style="color:{theme.GOLD};font-size:18px">Loyalty Program managed by Jack\'s Auto Repair</div>', unsafe_allow_html=True)
    a, b = st.columns(2, gap="medium")
    with a, card("loy_pub_how"):
        st.markdown('<div class="mm-h2" style="font-size:24px">How loyalty program works</div>', unsafe_allow_html=True)
        for n, t in enumerate(["Create your Motor Mate account", "Book and complete your services", "The garage reviews your history and enrolls you", "Applicable discount is reflected on invoice"], 1):
            st.markdown(f'<div style="font-size:19px;padding:8px 0">{n}. {t}</div>', unsafe_allow_html=True)
    with b, card("loy_pub_join"):
        st.markdown('<div class="mm-h2" style="font-size:24px">Already a customer?</div>'
                    '<div class="mm-muted" style="margin:6px 0 16px">Create an account to see your enrollment status, or sign in if you have one.</div>', unsafe_allow_html=True)
        st.button("Create account", key="loy_join", on_click=nav.go, args=("signup",))
        st.button("Sign in to view my status", on_click=nav.go_after_login, args=("loyalty", "Sign in to view your loyalty program."))


def _cancel_profile() -> None:
    for k in ("pf_first", "pf_last", "pf_email", "pf_phone", "pf_street", "pf_city", "pf_postal"):
        st.session_state.pop(k, None)
    nav.go("dashboard")


def profile():
    nav.customer_header("profile")
    me = data.current_customer()
    section_head("ACCOUNT SETTINGS", "Profile & account settings", "Update your contact details and request account assistance.")
    left, right = st.columns([1.9, 1], gap="medium")
    with left, card("prof_form"):
        st.markdown('<div class="mm-h2" style="font-size:25px">Contact details</div>', unsafe_allow_html=True)
        a, b = st.columns(2)
        first = a.text_input(theme.required("First name"), me["first"], key="pf_first", max_chars=40)
        last = b.text_input(theme.required("Last name"), me["last"], key="pf_last", max_chars=40)
        a.text_input("Username", me["username"], key="pf_user", disabled=True)
        email = b.text_input(theme.required("Email"), me["email"], key="pf_email", max_chars=80)
        phone = a.text_input("Phone", me["phone"], key="pf_phone", max_chars=15)
        street = b.text_input("Street address", me["street"], key="pf_street", max_chars=100)
        city = a.text_input("City", me["city"], key="pf_city", max_chars=40)
        postal = b.text_input("Postal code", me["postal"], key="pf_postal", max_chars=10)
        st.markdown('<div style="height:12px"></div>', unsafe_allow_html=True)
        b1, b2, _ = st.columns([1.3, 1, 1])
        b2.button("Cancel", key="cancel_profile", on_click=_cancel_profile, use_container_width=True)
        if b1.button("Save changes", key="pf_save", use_container_width=True):
            problems = []
            if not first.strip() or not last.strip():
                problems.append("First and last name are required.")
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
                problems.append("Enter a valid email address.")
            if phone.strip() and len(re.sub(r"\D", "", phone)) != 10:
                problems.append("Phone: enter a 10-digit number, e.g. (555) 010-2410.")
            if postal.strip() and not re.fullmatch(r"\d{5}(-\d{4})?", postal.strip()):
                problems.append("Postal code: 5 digits, e.g. 48858.")
            if problems:
                theme.errors(problems)
                return
            me.update(first=first, last=last, email=email, phone=phone, street=street, city=city, postal=postal)
            data.commit()
            st.session_state.flash = "Profile updated."
            st.rerun()
    with right:
        with card("prof_info"):
            st.markdown('<div class="mm-h2" style="font-size:25px">Account information</div>', unsafe_allow_html=True)
            kv([("Customer ID", f'<b>{me["id"]}</b>'), ("Loyalty Program", f'<b>{"Active" if me["loyalty"] else "Not enrolled"}</b>'),
                ("Enrolled since", f'<b>{_nice_date(me["since"])}</b>'), ("Username", f'<b>{esc(me["username"])}</b>')], layout="rows")
            st.button("Change password", key="ghost_pf_pw", on_click=nav.go, args=("reset",), icon=":material/lock:")
