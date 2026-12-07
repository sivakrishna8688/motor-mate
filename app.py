"""Motor Mate — Garage Service Management System (Streamlit UI).

Run:  streamlit run app.py
One login form for both roles:  customer alexjohnson / motormate1   ·   shop owner admin / garage123
"""
import streamlit as st

import data
from config import PREVIEW_MODE
import theme
import views_customer as vc
import views_owner as vo

st.set_page_config(page_title="Motor Mate — Jack's Auto Repair", page_icon="🔧", layout="wide", initial_sidebar_state="expanded")
data.init()

CUSTOMER_PAGES = {
    "history": vc.repair_history, "reset": vc.password_reset, "home": vc.home, "browse": vc.browse, "service": vc.service_details, "signup": vc.create_account, "signin": vc.sign_in,
    "dashboard": vc.dashboard, "vehicles": vc.vehicles, "book": vc.book, "appts": vc.my_appointments,
    "appt_detail": vc.appointment_details, "tracking": vc.repair_tracking, "invoices": vc.my_invoices,
    "invoice_detail": vc.invoice_details, "loyalty": vc.loyalty, "profile": vc.profile,
}
OWNER_PAGES = {
    "o_dash": vo.dashboard, "o_queue": vo.appointment_queue, "o_confirm": vo.confirm_appointment, "o_jobs": vo.repair_jobs,
    "o_repair": vo.repair_details, "o_services": vo.service_management,
    "o_geninv": vo.generate_invoice, "o_invreg": vo.invoice_register, "o_loyalty": vo.loyalty_management,
    "o_accounts": vo.customer_accounts, "o_resets": vo.password_resets, "o_reports": vo.reports,
}
AUTH_PAGES = {"history", "dashboard", "vehicles", "book", "appts", "appt_detail", "tracking", "invoices", "invoice_detail", "profile"}

# Role-based routing: each role only ever sees its own workspace.
ss = st.session_state
page = ss.page
if PREVIEW_MODE:
    import nav
    msg = ss.get("flash") or ""
    if msg and not msg.startswith(("Welcome", "Signed in", "You have been")) and ss.get("pv_last"):
        ss.page = ss.pv_last          # a save button was pressed: stay on the same screen
    nav.preview_bar()
    page = ss.page
if ss.is_admin and page not in OWNER_PAGES:
    ss.page = page = "o_dash"                  # owner never lands on customer pages
elif page in OWNER_PAGES and not ss.is_admin:
    ss.page = page = "dashboard" if ss.user else "signin"
elif page in AUTH_PAGES and not ss.user:
    ss.next, ss.page = page, "signin"           # come back here after signing in
    page = "signin"
elif page == "finish_code":
    ss.page = page = "reset"                    # older link: codes are now entered on the reset page
elif page in ("signin", "signup", "home") and ss.user:
    ss.page = page = "dashboard"               # signed-in customers: their account is their home page

if page in OWNER_PAGES:
    OWNER_PAGES[page]()
elif ss.user:
    # Signed-in customer: account navigation in a wide sidebar on the left.
    import nav
    with st.sidebar:
        nav.customer_rail(page)
    CUSTOMER_PAGES.get(page, vc.dashboard)()
else:
    CUSTOMER_PAGES.get(page, vc.home)()

if PREVIEW_MODE:
    ss.pv_last = ss.page
