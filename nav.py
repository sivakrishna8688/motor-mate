"""Navigation chrome: customer top bar and owner sidebar + top bar."""
import streamlit as st

import theme

GARAGE_PAGES = {"dashboard", "vehicles", "appts", "appt_detail", "tracking", "invoices", "invoice_detail", "profile"}
SERVICE_PAGES = {"browse", "service"}


def go(page: str, **sel) -> None:
    st.session_state.page = page
    st.session_state.sel.update(sel)


def go_after_login(page: str, reason: str) -> None:
    """Send a signed-out visitor to sign in, then straight on to `page`."""
    st.session_state.next = page
    st.session_state.next_reason = reason
    st.session_state.page = "signin"


def sign_out() -> None:
    st.session_state.user = None
    st.session_state.is_admin = False
    st.session_state.sel = {}
    st.session_state.next = None
    st.session_state.page = "home"
    st.session_state.flash = "You have been signed out."


def customer_header(active: str) -> None:
    signed = bool(st.session_state.user)
    theme.inject(owner=False, signed_customer=signed)
    if signed:
        _compact_customer_nav()
        flash()
        return
    group = "home" if active == "home" else "browse" if active in SERVICE_PAGES else "book" if active == "book" \
        else "dashboard" if active in GARAGE_PAGES else "loyalty" if active == "loyalty" else "signin" if active == "signin" else ""
    st.markdown(
        f"<style>.st-key-nav_{group} button p {{ color:{theme.TEAL_TEXT} !important; font-weight:700 !important; }}</style>",
        unsafe_allow_html=True,
    )
    with st.container(key="topbar"):
        if True:
            # Public visitors: only pages they can actually use, one way to sign in, one way to join.
            cols = st.columns([3, 0.8, 1, 1.5, 1, 1.2])
            cols[0].button("MOTOR **MATE**", key="brand_logo", on_click=go, args=("home",), help="Back to home")
            cols[1].button("Home", key="nav_home", on_click=go, args=("home",), use_container_width=True)
            cols[2].button("Services", key="nav_browse", on_click=go, args=("browse",), use_container_width=True)
            cols[3].button("Loyalty Program", key="nav_loyalty", on_click=go, args=("loyalty",), use_container_width=True)
            cols[4].button("Sign In", key="nav_signin", on_click=go, args=("signin",), use_container_width=True)
            if active != "signup":
                cols[5].button("JOIN NOW", key="nav_cta", on_click=go, args=("signup",), use_container_width=True)
    flash()


# Signed-in customer navigation, shown as a panel on the right of every page.
CUSTOMER_RAIL = [
    ("My Garage", "dashboard", ":material/home:"), ("Book a service", "book", ":material/event_available:"),
    ("Appointments", "appts", ":material/calendar_month:"), ("Repair status", "tracking", ":material/build:"),
    ("Repair history", "history", ":material/history:"), ("Vehicles", "vehicles", ":material/directions_car:"),
    ("Invoices", "invoices", ":material/receipt_long:"), ("Loyalty program", "loyalty", ":material/loyalty:"),
    ("Services & prices", "browse", ":material/sell:"), ("Profile & security", "profile", ":material/person:"),
]
RAIL_GROUP = {"home": "dashboard", "appt_detail": "appts", "invoice_detail": "invoices", "service": "browse", "reset": "profile"}


def customer_rail(page: str) -> None:
    import data
    me = data.current_customer()
    if not me:
        return
    group = RAIL_GROUP.get(page, page)
    pending = sum(a["customer"] == me["id"] and a["status"] == "Pending" for a in data.db()["appointments"])
    unpaid = sum(i["customer"] == me["id"] and i["status"] == "Unpaid" for i in data.db()["invoices"])
    ready = sum(r["customer"] == me["id"] and r["status"] == "Ready for Pickup" for r in data.db()["repairs"])
    badge = {"appts": pending, "invoices": unpaid, "tracking": ready}
    sb = 'section[data-testid="stSidebar"]'
    st.markdown(f"<style>{sb} .st-key-cnav_{group} button {{ background:#24394a !important; box-shadow:inset 4px 0 0 {theme.TEAL_BRIGHT}; }}"
                f"{sb} .st-key-cnav_{group} button p, {sb} .st-key-cnav_{group} button span {{ color:{theme.TEAL_BRIGHT} !important; font-weight:700 !important; }}</style>",
                unsafe_allow_html=True)
    with st.container(key="crail"):
        initials = (me["first"][:1] + me["last"][:1]).upper()
        st.markdown('<div class="crail-brand">MOTOR <span>MATE</span></div><div class="crail-sub">Jack\'s Auto Repair</div>'
                    f'<div class="crail-user"><div class="av" aria-hidden="true">{theme.esc(initials)}</div><div>'
                    f'<div class="n">{theme.esc(me["first"])} {theme.esc(me["last"])}</div>'
                    f'<div class="m">{"Loyalty member" if me["loyalty"] else "Customer"}<br>@{theme.esc(me["username"])}</div></div></div>',
                    unsafe_allow_html=True)
        for label, pg, icon in CUSTOMER_RAIL:
            n = badge.get(pg, 0)
            st.button(f"{label}  ({n})" if n else label, key=f"cnav_{pg}", on_click=go, args=(pg,), icon=icon, use_container_width=True)
        st.markdown('<div class="crail-sep"></div>', unsafe_allow_html=True)
        st.button("Sign out", key="cnav_signout", on_click=sign_out, icon=":material/logout:", use_container_width=True)


def _compact_customer_nav() -> None:
    """On phones the sidebar is hidden; this dropdown takes its place."""
    pages = {label: pg for label, pg, _ in CUSTOMER_RAIL}

    def open_page():
        choice = st.session_state.pop("compact_cust_page", None)
        if choice == "Sign out":
            sign_out()
        elif choice in pages:
            go(pages[choice])
    with st.container(key="compact_cust_nav"):
        st.selectbox("Menu", list(pages) + ["Sign out"], index=None, key="compact_cust_page", placeholder="Menu: choose a page", on_change=open_page)


def flash() -> None:
    from config import PREVIEW_MODE
    msg = st.session_state.get("flash")
    if msg:
        if PREVIEW_MODE and not msg.startswith(("Welcome", "Signed in", "You have been")):
            st.toast("UI preview: this button works in the full app. Nothing is saved here.", icon=":material/visibility:")
        else:
            st.toast(msg, icon=":material/check_circle:")
        st.session_state.flash = None


# Every screen, grouped the way the Figma file is: (label, page, role)
PREVIEW_SCREENS = [
    ("Public · Home", "home", None), ("Public · Browse services", "browse", None), ("Public · Service details", "service", None),
    ("Public · Create account", "signup", None), ("Public · Sign in", "signin", None), ("Public · Reset password", "reset", None),
    ("Customer · Dashboard", "dashboard", "customer"), ("Customer · Manage vehicles", "vehicles", "customer"),
    ("Customer · Book appointment", "book", "customer"), ("Customer · My appointments", "appts", "customer"),
    ("Customer · Appointment details", "appt_detail", "customer"), ("Customer · Repair tracking & parts", "tracking", "customer"), ("Customer · Repair history", "history", "customer"),
    ("Customer · My invoices", "invoices", "customer"), ("Customer · Invoice details", "invoice_detail", "customer"),
    ("Customer · Loyalty program", "loyalty", "customer"), ("Customer · Profile & security", "profile", "customer"),
    ("Owner · Dashboard", "o_dash", "owner"), ("Owner · Appointment queue", "o_queue", "owner"),
    ("Owner · Confirm appointment", "o_confirm", "owner"), ("Owner · Repair jobs", "o_jobs", "owner"),
    ("Owner · Repair details & parts", "o_repair", "owner"),
    ("Owner · Service & pricing", "o_services", "owner"), ("Owner · Generate invoice", "o_geninv", "owner"),
    ("Owner · Invoice register", "o_invreg", "owner"), ("Owner · Loyalty management", "o_loyalty", "owner"),
    ("Owner · Customer accounts", "o_accounts", "owner"), ("Owner · Password resets", "o_resets", "owner"), ("Owner · Business analytics", "o_reports", "owner"),
]


def _preview_jump() -> None:
    label = st.session_state.preview_pick
    _, page, role = next(x for x in PREVIEW_SCREENS if x[0] == label)
    ss = st.session_state
    ss.page = page
    ss.user = "CUS-0072" if role == "customer" else None
    ss.is_admin = role == "owner"
    ss.next = None


def preview_bar() -> None:
    """Slim bar at the very top of the page in UI-preview mode."""
    ss = st.session_state
    current = next((x[0] for x in PREVIEW_SCREENS if x[1] == ss.page), PREVIEW_SCREENS[0][0])
    ss.preview_pick = current
    idx = [x[0] for x in PREVIEW_SCREENS].index(current) + 1
    with st.container(key="previewbar"):
        a, b, c = st.columns([2.2, 2, 1.3], vertical_alignment="center")
        a.markdown('<span class="pv-tag">UI PREVIEW</span><span class="pv-txt">Display only. Nothing is saved.</span>', unsafe_allow_html=True)
        b.selectbox("Jump to screen", [x[0] for x in PREVIEW_SCREENS], key="preview_pick", on_change=_preview_jump, label_visibility="collapsed")
        c.markdown(f'<div class="pv-count">Screen {idx} of {len(PREVIEW_SCREENS)}</div>', unsafe_allow_html=True)


def _side_go(page: str, reset: dict) -> None:
    st.session_state.page = page
    for key in ("loy_cust", "svc_edit"):
        st.session_state.sel.pop(key, None)
    for k, v in reset.items():
        st.session_state[k] = v


OWNER_NAV = [
    ("Overview", "o_dash"), ("Appointments", "o_queue"), ("Repair Jobs & Parts", "o_jobs"),
    ("Services & Pricing", "o_services"), ("Invoices", "o_invreg"), ("Loyalty Program", "o_loyalty"),
    ("Customer Accounts", "o_accounts"), ("Password Resets", "o_resets"), ("Analytics", "o_reports"),
]
OWNER_GROUP = {"o_confirm": "o_queue", "o_repair": "o_jobs", "o_geninv": "o_invreg"}


def owner_header(active: str) -> None:
    theme.inject(owner=True)
    group = OWNER_GROUP.get(active, active)
    st.markdown(
        f"<style>.st-key-side_{group} button {{ background:#223744 !important; }}"
        f".st-key-side_{group} button p {{ color:{theme.TEAL_BRIGHT} !important; font-weight:700 !important; }}</style>",
        unsafe_allow_html=True,
    )
    with st.sidebar:
        st.markdown('<div class="side-brand">MOTOR <span>MATE</span></div><div class="side-sub">Garage owner workspace</div>', unsafe_allow_html=True)
        resets = {"o_jobs": {"j_filter": None, "j_view": "Active jobs"}, "o_invreg": {"r_filter": "All", "r_customer": "All customers", "r_month": "All months"}, "o_queue": {"q_status": "Pending"}}
        import data
        waiting = sum(1 for c in data.db()["customers"] if c.get("reset_requested"))
        for label, pg in OWNER_NAV:
            if pg == "o_resets" and waiting:
                label = f"{label}  ({waiting})"
            st.button(label, key=f"side_{pg}", on_click=_side_go, args=(pg, resets.get(pg, {})), use_container_width=True)
        st.markdown('<div class="side-foot"></div>', unsafe_allow_html=True)
        st.button("Sign out", key="side_signout", on_click=sign_out, use_container_width=True)
    with st.container(key="topbar_owner"):
        st.markdown(
            "<div class='owner-top'><span>Jack's Auto Repair — Owner Portal</span>"
            "<span><span class='mm-muted' style='font-weight:500;font-size:19px;margin-right:10px'>Signed in as admin</span>"
            "<span class='owner-pill'>ADMIN</span></span></div>",
            unsafe_allow_html=True,
        )
    with st.container(key="compact_owner_nav"):
        pages = dict(OWNER_NAV)
        def open_mobile_page():
            choice = st.session_state.pop("compact_page", None)
            if choice == "Sign out":
                sign_out()
            elif choice in pages:
                _side_go(pages[choice], resets.get(pages[choice], {}))
        st.selectbox("Owner navigation", list(pages) + ["Sign out"], index=None, key="compact_page",
                     placeholder="Choose a page", on_change=open_mobile_page)
    flash()


def back(page, label="Back"):
    st.button(label, key=f"back_{page}", on_click=go, args=(page,), icon=":material/arrow_back:")
