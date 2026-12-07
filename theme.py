"""Motor Mate visual theme + reusable UI components (matches the Figma design)."""
import base64
import re
from contextlib import contextmanager
from pathlib import Path
from html import escape as esc

import streamlit as st

GRAPHITE = "#14232e"
TEXT = "#20313b"
MUTED = "#6b7c88"
TEAL = "#00796f"
TEAL_BRIGHT = "#00b8a9"
TEAL_TEXT = "#008f85"
GOLD = "#e6b566"
BG = "#f7f9fa"
PILL_BG = "#e7f4f3"

PILL_STYLES = {
    "teal": ("#e7f4f3", "#008f85"),
    "green": ("#e6f5ec", "#157347"),
    "amber": ("#fef1d6", "#93630b"),
    "gray": ("#eef2f4", "#51636f"),
}

STATUS_KIND = {
    "Active": "green", "Registered": "green", "Enrolled": "green", "Paid": "green",
    "Confirmed": "green", "Completed": "green", "Received": "green", "True": "green",
    "Pending": "amber", "Unpaid": "amber", "Requested": "amber", "Awaiting Parts": "amber",
    "Ready for Pickup": "green", "Not received": "gray",
    "In Progress": "teal", "Inactive": "gray", "Not enrolled": "gray", "Ordered": "teal", "Cancelled": "gray", "False": "gray",
}

def required(label):
    """Keep the required marker inside the widget's own accessible label."""
    return label + r" :red[\*]"


BASE_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
div[class*="st-key-atrow_"][class*="_selected"] {{ background:#d8f4ed !important; box-shadow:inset 4px 0 0 #00796f; }}  /* inset: cells stay aligned */
/* One typeface everywhere. The theme font in .streamlit/config.toml sets Inter for Streamlit's own text;
   this covers the app's HTML and form controls, leaving the Material icon font alone. */
html, body, .stApp, .stApp :is(p, li, label, td, th, h1, h2, h3, h4, h5, h6, button, input, textarea, select, [role="combobox"],
  [role="option"], [data-testid="stMarkdownContainer"]) {{
  font-family: 'Inter', 'Segoe UI', sans-serif !important;
}}
.stApp {{ background: {BG}; color: {TEXT}; }}
header[data-testid="stHeader"], footer, #MainMenu, [data-testid="stToolbar"],
[data-testid="stDecoration"], [data-testid="stSidebarNav"] {{ display: none !important; }}
.block-container {{ max-width: 1280px !important; padding: 0 56px 56px 56px !important; }}
h1, h2, h3, h4 {{ color: {TEXT}; letter-spacing: -0.01em; }}
[data-testid="stVerticalBlock"] {{ gap: 0.75rem; }}
p {{ margin: 0; }}

/* ---------- text helpers ---------- */
.mm-eyebrow {{ color:{TEAL_TEXT}; font-size:18px; font-weight:700; letter-spacing:.04em; text-transform:uppercase; margin:28px 0 4px; }}
.mm-title {{ font-size:38px; font-weight:700; color:{TEXT}; line-height:1.15; margin:0; letter-spacing:-0.02em; }}
.mm-sub {{ font-size:21px; color:{MUTED}; margin:6px 0 20px; }}
.mm-h2 {{ font-size:26px; font-weight:700; color:{TEXT}; margin:0 0 4px; }}
.mm-h3 {{ font-size:22px; font-weight:700; color:{TEXT}; margin:0 0 4px; }}
.mm-label {{ font-size:18px; font-weight:700; color:{MUTED}; text-transform:uppercase; letter-spacing:.03em; }}
.mm-label-teal {{ font-size:18px; font-weight:700; color:{TEAL_TEXT}; text-transform:uppercase; letter-spacing:.03em; margin-bottom:6px; }}
.mm-muted {{ color:{MUTED}; font-size:20px; }}
.mm-note {{ color:{MUTED}; font-size:19px; margin-top:6px; }}
.mm-divider {{ height:1px; background:#e8eef1; margin:12px 0; }}

/* ---------- cards ---------- */
[class*="st-key-card"] {{
  background:#fff; border-radius:16px; padding:22px 26px; box-shadow:0 1px 2px rgba(20,35,46,.03);
}}
[class*="st-key-card"] > div {{ gap:.6rem; }}
.mm-stat {{ background:#fff; border-radius:16px; padding:20px 22px; box-shadow:0 1px 2px rgba(20,35,46,.03); min-height:96px; }}
.mm-stat .n {{ font-size:34px; font-weight:700; color:{TEXT}; line-height:1.1; }}
.mm-stat .l {{ font-size:21px; font-weight:600; color:{TEXT}; }}
.mm-stat .s {{ font-size:18px; color:{MUTED}; margin-top:3px; }}

[class*="st-key-inner"] {{ background:{BG}; border-radius:12px; padding:16px 20px; }}
[class*="st-key-athead_"] {{ background:{BG}; border-radius:8px; padding:2px 12px; margin-top:6px; }}
[class*="st-key-atrow_"] {{ border-bottom:1px solid #e8eef1; padding:4px 12px; position:relative; gap:0 !important; transition:background .12s; }}
/* whole row is the button: an invisible button is stretched over the row */
[class*="st-key-atrow_"]:hover {{ background:#dff1ed; box-shadow:inset 4px 0 0 {TEAL_BRIGHT}; }}
[class*="st-key-atrow_"]:hover .at-td {{ color:#0b2530; }}
[class*="st-key-atrow_"]:has(button:focus-visible) {{ background:#dff1ed; }}
div[class*="st-key-atmore_"] {{ display:flex; justify-content:center; padding-top:8px; }}
[class*="st-key-atrow_"]:hover .at-go {{ color:{TEAL}; transform:translateX(3px); }}
div[data-testid="stElementContainer"][class*="st-key-atbtn_"] {{ position:absolute !important; inset:0; z-index:2; margin:0 !important; width:auto !important; }}
div[class*="st-key-atbtn_"] .stButton, div[class*="st-key-atbtn_"] .stButton > button {{ width:100% !important; height:100% !important; min-height:0 !important; }}
div[class*="st-key-atbtn_"] .stButton > button {{ opacity:0 !important; cursor:pointer; background:transparent !important; border:0 !important; }}
div[class*="st-key-atbtn_"] .stButton > button:focus-visible {{ opacity:1 !important; border:3px solid {TEAL_BRIGHT} !important; }}
div[class*="st-key-atbtn_"] .stButton > button:focus-visible p {{ opacity:0; }}
.at-go {{ font-size:26px; line-height:1; color:#9fb0b7; text-align:right; transition:transform .12s, color .12s; }}
.at-sel {{ font-size:15px; font-weight:800; color:{TEAL}; text-align:right; text-transform:uppercase; letter-spacing:.04em; }}
.mm-rowhint {{ color:{MUTED}; font-size:17px; margin:2px 0 4px; }}
[class*="st-key-athead_"] [data-testid="stHorizontalBlock"], [class*="st-key-atrow_"] [data-testid="stHorizontalBlock"] {{ gap:12px; }}
.at-th {{ color:{MUTED}; font-size:17px; font-weight:700; text-transform:uppercase; letter-spacing:.04em; padding:6px 0; }}
.at-td {{ font-size:19px; color:{TEXT}; padding:6px 0; }}
.at-td.b {{ font-weight:700; }}
.at-td.nw {{ white-space:nowrap; }}
div[class*="st-key-atbody_"] {{ gap:0 !important; }}
[class*="st-key-athead_"] [data-testid="stMarkdownContainer"], [class*="st-key-atrow_"] [data-testid="stMarkdownContainer"],
[class*="st-key-athead_"] .stMarkdown, [class*="st-key-atrow_"] .stMarkdown {{ margin:0 !important; }}
[class*="st-key-athead_"] {{ padding:6px 12px !important; }}
[class*="st-key-athead_"] [data-testid="stColumn"], [class*="st-key-atrow_"] [data-testid="stColumn"] {{ justify-content:center; }}

/* equal-height cards side by side; the last card in a column takes up the slack */
[data-testid="stHorizontalBlock"]:has([class*="st-key-card"]) {{ align-items:stretch; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"]:has([class*="st-key-card"]) {{ height:100%; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:last-child:has(> [class*="st-key-card"]) {{ flex:1 1 auto; }}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:last-child > [class*="st-key-card"] {{ height:100%; }}
.mm-stat {{ height:100%; box-sizing:border-box; }}

.sb-badge {{ display:inline-block; font-size:19px; font-weight:700; padding:6px 14px; border-radius:999px; white-space:nowrap; }}

/* clickable stat cards: the button is stretched invisibly over the whole tile */
[class*="st-key-statlink_"] {{ position:relative; gap:0 !important; padding-bottom:14px; }}
[class*="st-key-statlink_"] .mm-stat {{ position:relative; border:1.5px solid transparent; transition:border-color .15s, box-shadow .15s; }}
[class*="st-key-statlink_"] .mm-stat.on {{ border-color:{TEAL}; background:#f2faf9; }}
[class*="st-key-statlink_"]:hover .mm-stat {{ border-color:{TEAL_BRIGHT}; box-shadow:0 4px 14px rgba(20,35,46,.08); }}
[class*="st-key-statlink_"] .mm-stat .s {{ overflow-wrap:break-word; }}  /* wrap instead of cutting off with … */
/* clickable stat cards in one row share the tallest card's height */
[data-testid="stColumn"]:has([class*="st-key-statlink_"]) > [data-testid="stVerticalBlock"],
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-statlink_"]), [class*="st-key-statlink_"],
[class*="st-key-statlink_"] [data-testid="stElementContainer"]:has(.mm-stat), [class*="st-key-statlink_"] [data-testid="stMarkdown"]:has(.mm-stat),
[class*="st-key-statlink_"] [data-testid="stMarkdown"]:has(.mm-stat) > div, [class*="st-key-statlink_"] [data-testid="stMarkdownContainer"]:has(.mm-stat) {{ height:100%; }}
[class*="st-key-statlink_"] [data-testid="stMarkdownContainer"]:has(.mm-stat) {{ margin-bottom:0 !important; }}  /* no clipped bottom padding */
[class*="st-key-statlink_"] .mm-stat {{ min-height:128px; }}
[class*="st-key-statlink_"] .mm-stat .go {{ position:absolute; top:20px; right:22px; font-size:18px; font-weight:700; color:{TEAL}; opacity:0; transition:opacity .15s; }}
[class*="st-key-statlink_"]:hover .mm-stat .go {{ opacity:1; }}
[class*="st-key-statlink_"] [data-testid="stElementContainer"]:has(.stButton) {{ position:absolute; inset:0 0 14px 0; z-index:2; margin:0; }}
[class*="st-key-statlink_"] .stButton, [class*="st-key-statlink_"] .stButton > button {{ width:100%; height:100%; }}
div[class*="st-key-statbtn_"] button {{ opacity:0 !important; cursor:pointer; }}
div[class*="st-key-statbtn_"] button:focus-visible {{ opacity:1 !important; background:transparent !important; border:2px solid {TEAL_BRIGHT} !important; }}

/* filter chip shown above a filtered list, with a text-link "Show all" */
div[class*="st-key-clear_"] {{ display:flex; justify-content:flex-end; }}
div[class*="st-key-clear_"] button {{ background:transparent !important; padding:0 !important; min-height:28px; width:auto !important; }}
div[class*="st-key-clear_"] button p {{ color:{TEAL} !important; font-size:19px; }}
div[class*="st-key-clear_"] button:hover p {{ text-decoration:underline; }}
.mm-filter {{ display:inline-flex; align-items:center; gap:8px; background:{PILL_BG}; color:{TEAL_TEXT}; font-size:18px; font-weight:700; padding:5px 12px; border-radius:999px; }}

.mm-errors {{ background:#fdecea; border-left:4px solid #c62828; color:#8e1b1b; border-radius:10px; padding:14px 18px; font-size:19px; margin:6px 0; }}
.mm-errors b {{ display:block; margin-bottom:4px; }}
.mm-errors ul {{ margin:0; padding-left:20px; }}
.mm-hint {{ color:{MUTED}; font-size:18px; margin-top:-4px; }}
.sb-msg {{ font-size:20px; color:{TEXT}; margin-top:10px; }}
.job-row {{ display:flex; justify-content:space-between; align-items:center; gap:12px; padding:12px 0; border-bottom:1px solid #e8eef1; }}
.job-row .t {{ font-size:21px; font-weight:700; }}
.job-row .s {{ font-size:18px; color:{MUTED}; }}
/* secondary (outlined) buttons: Cancel / Back */
div[class*="st-key-cancel_"] button, div[class*="st-key-back_"] button, div[class*="st-key-ghost_"] button {{
  background:#fff !important; border:1.5px solid #9fb0b7 !important; }}
div[class*="st-key-cancel_"] button p, div[class*="st-key-back_"] button p, div[class*="st-key-ghost_"] button p {{ color:{TEXT} !important; }}
div[class*="st-key-cancel_"] button span, div[class*="st-key-back_"] button span, div[class*="st-key-ghost_"] button span {{ color:{TEXT} !important; }}
div[class*="st-key-cancel_"] button:hover, div[class*="st-key-back_"] button:hover, div[class*="st-key-ghost_"] button:hover {{ background:#f2f6f7 !important; border-color:{TEAL} !important; }}
[data-testid="stExpander"] summary p {{ font-size:22px; font-weight:700; }}
[data-testid="stExpander"] details {{ border:1.5px solid #dbe4e7; border-radius:12px; background:#fff; }}

/* UI-preview bar */
.st-key-previewbar {{ background:{GRAPHITE}; border-radius:0 0 12px 12px; padding:8px 16px; margin-bottom:6px; }}
.st-key-previewbar [data-testid="stHorizontalBlock"] {{ gap:14px; }}
.pv-tag {{ background:{GOLD}; color:{GRAPHITE}; font-size:16px; font-weight:800; letter-spacing:.05em; padding:4px 10px; border-radius:6px; margin-right:12px; }}
.pv-txt {{ color:#d6e0e6; font-size:18px; }}
.pv-count {{ color:#d6e0e6; font-size:17px; text-align:right; }}
.st-key-previewbar [data-testid="stSelectbox"] [role="group"] {{ background:#ffffff !important; }}

/* ---------- pills ---------- */
.mm-pill {{ display:inline-block; white-space:nowrap; padding:3px 12px; border-radius:999px; font-size:18px; font-weight:700; }}

/* ---------- tables ---------- */
table.mm-table {{ width:100%; border-collapse:collapse; font-size:19px; color:{TEXT}; }}
table.mm-table thead th {{ background:{BG}; color:{MUTED}; font-size:17px; font-weight:700; text-transform:uppercase; letter-spacing:.04em; text-align:left; padding:9px 12px; }}
table.mm-table thead th:first-child {{ border-radius:8px 0 0 8px; }}
table.mm-table thead th:last-child {{ border-radius:0 8px 8px 0; }}
table.mm-table th, table.mm-table td {{ border:0; }}
table.mm-table td {{ padding:14px 12px; border-bottom:1px solid #e8eef1; }}
table.mm-table {{ margin:6px 0 4px; }}
table.mm-table td.b {{ font-weight:700; }}

/* ---------- key/value rows ---------- */
.mm-kv {{ display:flex; justify-content:space-between; gap:16px; padding:11px 0; font-size:20px; }}
.mm-kv .k {{ color:{MUTED}; font-size:19px; font-weight:500; }}
.mm-kv .v {{ color:{TEXT}; font-weight:600; text-align:left; }}
.mm-kv.rows .k {{ flex:0 0 38%; font-weight:600; }}
.mm-kv.rows .v {{ flex:1; font-weight:500; }}

/* ---------- buttons ---------- */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{
  background:{TEAL}; color:#fff; border:0; border-radius:8px; min-height:40px; padding:0 16px;
  font-weight:700; font-size:20px; box-shadow:none;
}}
.stButton > button:hover, .stFormSubmitButton > button:hover {{ background:#006158; color:#fff; border:0; }}
.stButton > button:focus:not(:active) {{ color:#fff; border:0; }}
.stButton > button p, .stFormSubmitButton > button p, .stDownloadButton > button p {{ color:#fff !important; font-weight:700; }}
.stDownloadButton > button:hover {{ background:#006158; color:#fff; border:0; }}

/* ---------- inputs ---------- */
[data-testid="stWidgetLabel"] p {{ font-size:19px; font-weight:700; color:{TEXT}; }}
/* Target the control, leaving its native label and help text outside the border.
   Every field (text, number, text area, dropdown, date, time) gets the same border, radius, height and focus ring.
   Streamlit 1.5x+ draws dropdowns as [role=group] and dates as stDateInputField; the baseweb selectors cover older releases. */
:is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
    [data-testid="stTextAreaRootElement"], [data-baseweb="textarea"], [data-baseweb="select"] > div:first-child,
    [data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"],
    [data-testid="stDateInputField"], [data-testid="stDateInput"] [data-baseweb="input"],
    [data-testid="stTimeInput"] [role="group"], [data-testid="stTimeInput"] [data-baseweb="input"]) {{
  border:1.5px solid #70848c !important; border-radius:8px !important;
  background-color:#fff !important; box-sizing:border-box;
}}
:is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
    [data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"],
    [data-testid="stDateInputField"], [data-testid="stTimeInput"] [role="group"]) {{ min-height:48px; }}
:is([data-testid="stTextInputRootElement"], [data-testid="stNumberInputContainer"],
    [data-testid="stTextAreaRootElement"], [data-baseweb="textarea"], [data-baseweb="select"] > div:first-child,
    [data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"],
    [data-testid="stDateInputField"], [data-testid="stDateInput"] [data-baseweb="input"],
    [data-testid="stTimeInput"] [role="group"], [data-testid="stTimeInput"] [data-baseweb="input"]):focus-within {{
  border-color:#00796f !important; outline:2px solid #00796f; outline-offset:2px;
}}
:is([data-testid="stTextInputRootElement"], [data-baseweb="textarea"], [data-testid="stNumberInputContainer"],
    [data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"],
    [data-testid="stDateInputField"]):has(:disabled, [aria-disabled="true"]) {{
  background-color:#edf1f2 !important; border-color:#b7c4c8 !important;
}}
/* one text size inside every field, placeholders included */
.stApp :is(input, textarea, [role="combobox"], [data-testid="stDateInputField"] span) {{ font-size:20px !important; }}
.stApp {{ font-size:21px; }}
[data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p, [data-testid="stCaptionContainer"] p {{ font-size:18px !important; }}
[data-testid="stButtonGroup"] button p {{ font-size:18px !important; }}
[role="tab"] p, [data-testid="stTab"] p {{ font-size:19px !important; font-weight:600; }}
[role="tab"], [data-testid="stTab"] {{ padding:10px 8px !important; }}
[class*="st-key-tblview_"] [data-testid="stExpander"] summary p {{ font-size:16px !important; font-weight:600; color:#5b6b76; }}
[class*="st-key-tblview_"] [data-testid="stExpander"] details {{ border:1px solid #e3eaed; }}
.stButton > button p, .stFormSubmitButton > button p, .stDownloadButton > button p {{ font-size:18px !important; }}
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button {{ min-height:48px !important; }}  /* same height as fields */
[data-testid="stSelectbox"] [role="group"], [data-testid="stMultiSelect"] [role="group"] {{ padding-left:4px !important; }}  /* text starts 13px in, like text boxes */
[class*="st-key-side_"] button p {{ font-size:18px !important; }}
[class*="st-key-nav_"] button p {{ font-size:19px !important; }}
[role="combobox"], [role="option"], [data-testid="stDateInputField"] span {{ font-size:20px !important; }}
[data-testid="stAlert"] p {{ font-size:18px !important; }}
[data-testid="stToast"] p {{ font-size:16px !important; line-height:1.4; }}
[data-testid="stMetricValue"] {{ font-size:38px !important; }}
[data-testid="stForm"] {{ border:0; padding:0; background:transparent; }}
div[data-testid="stElementContainer"]:has(style) {{ display:none; }}
[class*="st-key-card"] .stButton, [class*="st-key-card"] .stDownloadButton {{ margin-top:6px; }}

.mm-alert {{ background:{PILL_BG}; color:{TEAL_TEXT}; font-weight:700; font-size:19px; padding:16px; border-radius:10px; }}

/* ---------- brand ---------- */
.mm-logo {{ font-size:26px; font-weight:800; color:{GRAPHITE}; letter-spacing:-0.01em; line-height:1; }}
.mm-logo span {{ color:{TEAL_TEXT}; }}

button:focus-visible, input:focus-visible, [role="combobox"]:focus-visible {{ outline:3px solid #248a80 !important; outline-offset:2px; }}
.mm-table-wrap {{ overflow-x:auto; }}
@media(max-width:640px) {{
    [class*="st-key-athead_"] {{ display:none; }}
    .at-td::before {{ content:attr(data-label); display:block; color:{MUTED}; font-size:14px; font-weight:600; }}
    [class*="st-key-atrow_"] {{ padding:12px; border:1px solid #dce6e5; border-radius:12px; margin-bottom:8px; }}
}}
</style>
"""

CUSTOMER_CSS = f"""
<style>
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"], [data-testid="collapsedControl"] {{ display:none !important; }}
.st-key-topbar {{
  background:#fff; box-shadow:0 0 0 100vmax #fff, 0 1px 0 100vmax #fff; clip-path:inset(0 -100vmax);
  border-bottom:1px solid #e5ebee; padding:6px 0; margin-bottom:0; position:relative;
}}
.st-key-topbar::after {{ content:""; position:absolute; left:-100vmax; right:-100vmax; bottom:-1px; height:1px; background:#e5ebee; }}
.st-key-topbar [data-testid="stHorizontalBlock"] {{ align-items:center; gap:0; }}
[class*="st-key-nav_"] button {{
  background:transparent !important; color:{TEXT} !important; font-weight:500; font-size:19px; min-height:34px; padding:0 4px; width:100%;
}}
[class*="st-key-nav_"] button p {{ color:{TEXT} !important; font-weight:500 !important; font-size:19px; }}
[class*="st-key-nav_"]:not(.st-key-nav_cta) button:hover p {{ color:{TEAL_TEXT} !important; }}
.st-key-nav_cta button:hover {{ background:#006158 !important; }}
.st-key-brand_logo button {{ background:transparent !important; border:0 !important; box-shadow:none !important; padding:0 !important; min-height:44px; justify-content:flex-start; }}
.st-key-brand_logo button p {{ color:{GRAPHITE} !important; font-size:26px !important; font-weight:800 !important; letter-spacing:-0.01em; }}
.st-key-brand_logo button p strong {{ color:{TEAL_TEXT} !important; font-weight:800 !important; }}
.st-key-brand_logo button:hover {{ background:transparent !important; }}
.st-key-nav_cta button {{ background:{TEAL} !important; min-height:36px; }}
.st-key-nav_cta button p {{ color:#fff !important; font-weight:700 !important; text-transform:uppercase; }}
.st-key-hero {{ background:{GRAPHITE}; border-radius:24px; padding:28px 36px 30px; margin-top:28px; }}
.st-key-hero [data-testid="stHorizontalBlock"] {{ align-items:center; }}
.st-key-hero img {{ border-radius:20px; width:100%; }}
.hero-eyebrow {{ color:{GOLD}; font-size:18px; font-weight:700; letter-spacing:.03em; }}
.hero-h {{ font-size:48px; font-weight:800; color:#fff; line-height:1.1; margin:14px 0 0; letter-spacing:-0.02em; }}
.hero-h span {{ color:{TEAL_BRIGHT}; display:block; }}
.hero-p {{ color:#fff; font-size:21px; margin:14px 0 22px; }}
.hero-badge {{ display:inline-block; background:{PILL_BG}; color:#157347; font-size:18px; font-weight:700; padding:4px 14px; border-radius:999px; }}
.st-key-loyalty_hero {{ background:{GRAPHITE}; border-radius:24px; padding:30px 36px; margin-top:8px; }}
.st-key-hero_explore button {{ background:transparent !important; border:1.5px solid {TEAL_BRIGHT} !important; }}
.st-key-hero_explore button:hover {{ background:rgba(0,184,169,.12) !important; }}
[class*="st-key-home_svc_"] {{ margin-top:-46px; padding-left:20px; position:relative; z-index:1; }}
[class*="st-key-home_svc_"] button {{ background:transparent !important; padding:0 !important; min-height:24px; }}
[class*="st-key-home_svc_"] button p {{ color:{TEAL} !important; font-size:19px; }}
[class*="st-key-home_svc_"] button:hover p {{ text-decoration:underline; }}
.how-tile {{ background:#fff; border-radius:16px; padding:18px 20px; min-height:132px; box-shadow:0 1px 2px rgba(20,35,46,.03); }}
.how-tile .num {{ display:inline-block; background:{PILL_BG}; color:{TEAL_TEXT}; font-size:18px; font-weight:700; padding:3px 11px; border-radius:999px; }}
.how-tile .t {{ font-size:21px; font-weight:700; margin:12px 0 4px; }}
.how-tile .d {{ font-size:19px; color:{MUTED}; line-height:1.5; }}
.mm-footer {{ display:flex; justify-content:space-between; flex-wrap:wrap; gap:8px; margin-top:40px; padding-top:18px; border-top:1px solid #e5ebee; font-size:19px; color:{MUTED}; }}
.svc-card {{ background:#fff; border-radius:16px; padding:14px 20px 44px; min-height:214px; margin-bottom:8px; box-shadow:0 1px 2px rgba(20,35,46,.03);
  box-sizing:border-box; display:flex; flex-direction:column; }}  /* equal height; price and link line up across cards */
.svc-card .badge {{ display:inline-block; background:{PILL_BG}; color:{TEAL_TEXT}; font-size:17px; font-weight:700; padding:3px 10px; border-radius:999px; letter-spacing:.03em; }}
.svc-card .n {{ font-size:22px; font-weight:700; margin:12px 0 4px; }}
.svc-card .d {{ font-size:19px; color:{MUTED}; }}
.svc-card .p {{ font-size:18px; color:{TEAL_TEXT}; font-weight:700; margin-top:auto; padding-top:18px; }}

@media(max-width: 760px) {{
    .block-container {{ padding:0 16px 40px !important; }}
    .st-key-topbar [data-testid="stHorizontalBlock"] {{ display:grid !important; grid-template-columns:repeat(3,minmax(0,1fr)); gap:4px; }}
    .st-key-topbar [data-testid="stColumn"] {{ width:100% !important; min-width:0 !important; }}
    .st-key-topbar [data-testid="stColumn"]:first-child {{ grid-column:1/-1; }}
    .st-key-hero {{ padding:20px; margin-top:16px; }}
    .hero-h {{ font-size:38px; }}
    .st-key-hero img {{ max-height:190px; object-fit:cover; }}
}}
</style>
"""

OWNER_CSS = f"""
<style>
.block-container {{ max-width:none !important; padding:0 40px 56px 40px !important; }}
[data-testid="stSidebar"] {{ background:{GRAPHITE}; width:256px !important; min-width:256px !important; }}
[data-testid="stSidebar"] > div:first-child {{ width:256px; }}
[data-testid="stSidebarHeader"], [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"] {{ display:none !important; }}
[data-testid="stSidebarUserContent"] {{ padding:24px 13px 0 13px !important; }}
.side-brand {{ font-size:26px; font-weight:800; color:#fff; line-height:1; padding:0 12px; white-space:nowrap; }}
.side-brand span {{ color:{TEAL_BRIGHT}; }}
.side-sub {{ white-space:nowrap; color:{GOLD}; font-size:13px; font-weight:700; letter-spacing:0; padding:6px 12px 22px; text-transform:uppercase; }}
.side-foot {{ color:{GOLD}; font-size:16px; font-weight:700; padding:14px 12px 0; margin-top:24px; border-top:1px solid #223744; text-transform:uppercase; }}
[class*="st-key-side_"] button {{ background:transparent !important; justify-content:flex-start !important; width:100%; min-height:34px; padding:0 14px; border-radius:8px; }}
[class*="st-key-side_"] button > div, [class*="st-key-side_"] button p {{ width:100%; text-align:left !important; justify-content:flex-start !important; }}
[class*="st-key-side_"] button p {{ color:#fff !important; font-weight:500 !important; font-size:18px; white-space:nowrap; }}
[class*="st-key-side_"] button:hover {{ background:rgba(255,255,255,.05) !important; }}
.st-key-topbar_owner {{ background:#fff; box-shadow:0 0 0 100vmax #fff; clip-path:inset(0 -100vmax); padding:14px 0 12px; position:relative; margin-bottom:0; }}
.st-key-topbar_owner::after {{ content:""; position:absolute; left:-100vmax; right:-100vmax; bottom:-1px; height:1px; background:#e5ebee; }}
.owner-top {{ display:flex; justify-content:space-between; align-items:center; font-size:21px; font-weight:700; color:{TEXT}; min-height:30px; }}
.owner-pill {{ background:{PILL_BG}; color:{TEAL_TEXT}; font-size:17px; font-weight:700; padding:3px 12px; border-radius:999px; }}

.st-key-compact_owner_nav {{ display:none; }}
@media(max-width: 900px) {{
    .st-key-compact_owner_nav {{ display:block; }}
    [data-testid="stSidebar"] {{ display:none !important; }}
    .block-container {{ padding: 0 16px 40px !important; }}
}}
</style>
"""


# Signed-in customers: a wide navigation sidebar on the left (full height, like the owner portal, but larger).
CUSTOMER_SIDEBAR_CSS = f"""
<style>
section[data-testid="stSidebar"] {{ display:block !important; background:{GRAPHITE}; width:310px !important; min-width:310px !important; }}
section[data-testid="stSidebar"] > div:first-child {{ width:310px; }}
[data-testid="stSidebarHeader"], [data-testid="stSidebarCollapseButton"], [data-testid="stSidebarCollapsedControl"] {{ display:none !important; }}
[data-testid="stSidebarUserContent"] {{ padding:30px 16px 24px 16px !important; }}
.block-container {{ max-width:1360px !important; padding:24px 48px 56px 48px !important; }}
.st-key-crail {{ gap:4px !important; }}
.crail-brand {{ font-size:30px; font-weight:800; color:#fff; padding:0 14px; line-height:1; white-space:nowrap; }}
.crail-brand span {{ color:{TEAL_BRIGHT}; }}
.crail-sub {{ color:{GOLD}; font-size:14px; font-weight:700; letter-spacing:.05em; text-transform:uppercase; padding:8px 14px 20px; }}
.crail-user {{ display:flex; gap:14px; align-items:center; background:#1d3040; border-radius:14px; padding:14px 16px; margin:0 0 16px; }}
.crail-user .av {{ flex:0 0 48px; height:48px; border-radius:50%; background:{TEAL}; color:#fff; font-weight:800; font-size:19px;
  display:flex; align-items:center; justify-content:center; }}
.crail-user .n {{ color:#fff; font-size:20px; font-weight:700; line-height:1.2; }}
.crail-user .m {{ color:#a9bac3; font-size:15px; margin-top:3px; line-height:1.35; }}
.crail-sep {{ height:1px; background:#2a4050; margin:12px 6px; }}
[class*="st-key-cnav_"] button {{ background:transparent !important; justify-content:flex-start !important; min-height:52px !important;
  padding:0 16px !important; border-radius:12px !important; border:0 !important; }}
[class*="st-key-cnav_"] button > div {{ justify-content:flex-start !important; width:100%; gap:12px; }}
[class*="st-key-cnav_"] button p {{ color:#fff !important; font-weight:500 !important; font-size:20px !important; white-space:nowrap; text-align:left; }}
[class*="st-key-cnav_"] button span {{ color:#c8d5dc !important; font-size:24px !important; }}
[class*="st-key-cnav_"] button:hover {{ background:rgba(255,255,255,.08) !important; }}
.st-key-cnav_book button {{ background:{TEAL} !important; margin:4px 0 10px; }}
.st-key-cnav_book button p, .st-key-cnav_book button span {{ color:#fff !important; font-weight:700 !important; }}
.st-key-cnav_book button:hover {{ background:#006158 !important; }}
.crail-badge {{ display:none; }}
.st-key-compact_cust_nav {{ display:none; }}
@media(max-width: 900px) {{
    section[data-testid="stSidebar"] {{ display:none !important; }}
    .st-key-compact_cust_nav {{ display:block; margin-bottom:8px; }}
    .block-container {{ padding:16px 16px 40px !important; }}
}}
</style>
"""


def inject(owner: bool = False, signed_customer: bool = False) -> None:
    st.markdown(BASE_CSS + (OWNER_CSS if owner else CUSTOMER_CSS) + (CUSTOMER_SIDEBAR_CSS if signed_customer else ""), unsafe_allow_html=True)


@contextmanager
def card(key: str):
    with st.container(key=f"card_{key}"):
        yield


def pill(text: str, kind: str | None = None) -> str:
    kind = kind or STATUS_KIND.get(text, "teal")
    bg, fg = PILL_STYLES[kind]
    return f'<span class="mm-pill" style="background:{bg};color:{fg}">{text}</span>'


def section_head(eyebrow: str, title: str, sub: str = "") -> None:
    st.markdown(
        f'<div class="mm-eyebrow">{eyebrow}</div><div class="mm-title">{title}</div>'
        + (f'<div class="mm-sub">{sub}</div>' if sub else ""),
        unsafe_allow_html=True,
    )


def stat(num: str, label: str, sub: str = "") -> None:
    st.markdown(
        f'<div style="padding-bottom:14px"><div class="mm-stat"><div class="n">{num}</div><div class="l">{label}</div>'
        + (f'<div class="s">{sub}</div>' if sub else "")
        + "</div></div>",
        unsafe_allow_html=True,
    )


PILL_HEADERS = ("STATUS", "PAYMENT", "ENROLLED", "LOYALTY")


def stat_link(key: str, num: str, label: str, sub: str = "", on_click=None, args: tuple = (), kwargs: dict | None = None,
              hint: str = "View", selected: bool = False) -> None:
    """A stat card that is one big button: the whole tile is clickable."""
    with st.container(key=f"statlink_{key}"):
        st.markdown(
            f'<div class="mm-stat{" on" if selected else ""}"><div class="n">{num}</div><div class="l">{label}</div>'
            + (f'<div class="s">{sub}</div>' if sub else "")
            + f'<div class="go">{hint} →</div></div>',
            unsafe_allow_html=True,
        )
        st.button(f"{label}: {num}", key=f"statbtn_{key}", on_click=on_click, args=args, kwargs=kwargs or {}, use_container_width=True)


def table(headers: list[str], rows: list[list], bold_first: bool = True) -> None:
    """Figma-style table; status-like columns render their values as colored pills."""
    head = "".join(f"<th>{h}</th>" for h in headers)
    pill_idx = {i for i, h in enumerate(headers) if any(k in h.upper() for k in PILL_HEADERS)}
    body = ""
    for r in rows:
        cells = ""
        for i, c in enumerate(r):
            cls = "b" if (i == 0 and bold_first) else ""
            if i in pill_idx and str(c) in STATUS_KIND:
                c = pill(str(c))
            cells += f'<td class="{cls}">{c}</td>'
        body += f"<tr>{cells}</tr>"
    st.markdown(f'<div class="mm-table-wrap"><table class="mm-table"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>', unsafe_allow_html=True)


def _more_rows(key: str, step: int) -> None:
    st.session_state[key] = st.session_state.get(key, step) + step


def _wrap_friendly(v):
    """Table cell text that wraps cleanly: codes like ABC-1234 or APT-1048 stay on one line,
    and an email address breaks before the @ instead of mid-word."""
    s = str(v)
    if "<" in s:                      # already HTML (pills, bold): leave as is
        return v
    s = re.sub(r"\b([A-Z0-9]{2,5}-[A-Z0-9]{2,5})\b", r'<span style="white-space:nowrap">\1</span>', s)
    return re.sub(r"(\S)@(\S)", r"\1<wbr>@\2", s)


def action_table(tkey: str, headers: list[str], rows: list[list], widths: list[float], action: str, actions: list[tuple], selected=None,
                 page: int = 15) -> None:
    """Table whose rows are clickable: clicking anywhere on a row runs actions[i] = (callback, args, kwargs).

    `action` names what a click does (View, Open, Edit…). It is read out by screen readers.
    The row whose first cell equals `selected` is highlighted.
    """
    pill_idx = {i for i, h in enumerate(headers) if any(k in h.upper() for k in PILL_HEADERS)}
    cols_w = widths + [0.35]
    with st.container(key=f"athead_{tkey}"):
        cols = st.columns(cols_w, gap="small", vertical_alignment="center")
        for c, h in zip(cols, headers + [""]):
            c.markdown(f'<div class="at-th">{h}</div>', unsafe_allow_html=True)
    show_key = f"atshow_{tkey}"
    limit = max(st.session_state.get(show_key, page), page)
    sel_index = next((i for i, r in enumerate(rows) if r[0] == selected), -1)
    if sel_index >= limit:
        limit = sel_index + 1
    with st.container(key=f"atbody_{tkey}"):
        for i, r in enumerate(rows[:limit]):
            on = r[0] == selected
            with st.container(key=f"atrow_{tkey}_{i}{'_selected' if on else ''}"):
                cols = st.columns(cols_w, gap="small", vertical_alignment="center")
                for j, (c, v) in enumerate(zip(cols, r)):
                    v = pill(str(v)) if j in pill_idx and str(v) in STATUS_KIND else _wrap_friendly(v)
                    short = len(re.sub("<[^>]+>", "", str(v))) <= 10
                    c.markdown(f'<div class="at-td{" b" if j == 0 else ""}{" nw" if j == 0 and short else ""}" data-label="{esc(headers[j])}">{v}</div>',
                               unsafe_allow_html=True)
                cols[-1].markdown('<div class="at-sel">✓</div>' if on else '<div class="at-go" aria-hidden="true">›</div>', unsafe_allow_html=True)
                fn, args, kwargs = actions[i]
                label = re.sub("<[^>]+>", "", str(r[0]))
                st.button(f"{action} {label}", key=f"atbtn_{tkey}_{i}", on_click=fn, args=args, kwargs=kwargs, use_container_width=True)
    if len(rows) > limit:
        with st.container(key=f"atmore_{tkey}"):
            st.button(f"Show more ({len(rows) - limit} more)", key=f"ghost_more_{tkey}", on_click=_more_rows, args=(show_key, page),
                      icon=":material/expand_more:")


_LEGACY_STAGE = {"Requested": "Pending", "Inspection": "Pending", "Scheduled": "Pending", "Checked In": "Pending"}
BADGE = {"Pending": ("#eef2f4", "#3d5260"), "In Progress": (TEAL, "#ffffff"), "Awaiting Parts": ("#fef1d6", "#93630b"),
         "Ready for Pickup": ("#e6f5ec", "#157347"), "Completed": ("#e6f5ec", "#157347")}
STATUS_MESSAGE = {
    "Pending": "Your repair job is open. Work starts when your vehicle is checked in.",
    "In Progress": "A technician is working on your vehicle now.",
    "Awaiting Parts": "Work is paused until the parts for your repair arrive.",
    "Ready for Pickup": "Your vehicle is ready. Come by during shop hours to pick it up.",
    "Completed": "This repair is complete and has moved to your repair history.",
}


def status_badge(status: str) -> str:
    """The one status label shown for a repair job (no progress bars)."""
    status = _LEGACY_STAGE.get(status, status)
    bg, fg = BADGE.get(status, (TEAL, "#ffffff"))
    return f'<span class="sb-badge" style="background:{bg};color:{fg}">Status: {status}</span>'


def errors(messages: list[str]) -> None:
    """All validation problems in one red box."""
    items = "".join(f"<li>{esc(m)}</li>" for m in messages)
    st.markdown(f'<div class="mm-errors" role="alert"><b>Please fix the following:</b><ul>{items}</ul></div>', unsafe_allow_html=True)


def parts_table(parts):
    if not parts:
        st.caption("No parts are needed for this repair.")
        return
    table(["PART", "QTY", "UNIT PRICE", "STATUS", "REQUESTED", "RECEIVED"],
          [[esc(p["name"]), p["qty"], money(p.get("price", 0.0)), p["status"], esc(p["requested"]), esc(p["received"])] for p in parts])


def history(jobs):
    if not jobs:
        st.info("No completed repairs yet.")
        return
    table(["JOB", "VEHICLE", "SERVICE", "STATUS", "COMPLETED", "COMPLETION NOTE"],
          [[r["id"], esc(r["vehicle"]), esc(r["service"]), "Completed", esc(r["completed"]),
            esc(r.get("archive_note") or "Service completed.")] for r in jobs])


def kv(rows: list[tuple[str, str]], layout: str = "split") -> None:
    cls = "mm-kv rows" if layout == "rows" else "mm-kv"
    html = "".join(f'<div class="{cls}"><span class="k">{k}</span><span class="v">{v}</span></div>' for k, v in rows)
    st.markdown(html, unsafe_allow_html=True)


def divider() -> None:
    st.markdown('<div class="mm-divider"></div>', unsafe_allow_html=True)


def img_b64(path: str) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode()


def money(x: float) -> str:
    return f"${x:,.2f}"

def invoice_lines(invoice):
    if lines := invoice.get("service_lines"):
        table(["SERVICE", "QTY", "UNIT LABOR", "AMOUNT", "NOTE"],
              [[esc(line["name"]), line["qty"], money(line["labor"]), money(line["qty"] * line["labor"]), esc(line["note"])]
               for line in lines])
