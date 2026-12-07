"""Owner analytics dashboards (Reports page): revenue, appointments, repairs & parts, customers.

Every number is computed from the live records in data.db(). Filters at the top (period, service,
customer type) apply to every tab. KPI cards and table rows are clickable and open the matching page.
"""
import csv
from datetime import date, datetime, timedelta
from html import escape as esc
from io import StringIO

import altair as alt
import pandas as pd
import streamlit as st

import data
import nav
import theme
from data import db, total
from theme import action_table, card, money, section_head, stat_link

# Colors: single series use the brand teal; two-series charts use the validated categorical pair
# (slot 1 blue, slot 2 orange, checked for color-blind separation). Every multi-series chart has a legend.
TEAL = theme.TEAL
SERIES = ["#2a78d6", "#eb6834"]
INK, MUTED, GRID = "#20313b", "#5b6b76", "#e6ecef"
PERIODS = {"Last 30 days": 30, "Last 90 days": 90, "Last 6 months": 182, "This year": "ytd", "All time": None}


# ───────────────────────────── helpers ─────────────────────────────
def _open(page: str, sel: dict | None = None, **state) -> None:
    st.session_state.page = page
    if sel:
        st.session_state.sel.update(sel)
    for k, v in state.items():
        st.session_state[k] = v


def _style(chart: alt.Chart, height: int = 280) -> alt.Chart:
    return (chart.properties(height=height)
            .configure(font="Inter, Segoe UI, sans-serif", background="#ffffff")
            .configure_view(stroke=None)
            .configure_axis(labelFontSize=15, titleFontSize=15, labelColor=MUTED, titleColor=MUTED, gridColor=GRID,
                            domainColor=GRID, tickColor=GRID, titleFontWeight=600)
            .configure_legend(labelFontSize=15, titleFontSize=15, labelColor=INK, titleColor=MUTED, orient="top")
            .configure_title(fontSize=18, color=INK, anchor="start"))


def _show(chart: alt.Chart, height: int = 280) -> None:
    st.altair_chart(_style(chart, height), use_container_width=True, theme=None)


def _title(text: str, sub: str = "") -> None:
    st.markdown(f'<div class="mm-h2" style="font-size:24px">{text}</div>' + (f'<div class="mm-rowhint">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


_TV = [0]          # numbers the "Show as table" boxes within one page run


def _table_view(df: pd.DataFrame, label: str = "Show as table") -> None:
    _TV[0] += 1
    with st.container(key=f"tblview_{_TV[0]}"), st.expander(label):
        st.dataframe(df, hide_index=True, use_container_width=True)


def _bars(df: pd.DataFrame, x: str, y: str, x_title: str, y_title: str, money_axis: bool = False, horizontal: bool = False,
          sort=None) -> alt.Chart:
    fmt = "$,.0f" if money_axis else ",.1~f"
    tip = [alt.Tooltip(x, title=x_title), alt.Tooltip(y, title=y_title, format="$,.2f" if money_axis else ",.1f")]
    if horizontal:
        return alt.Chart(df).mark_bar(color=TEAL, cornerRadiusEnd=4, height={"band": 0.7}).encode(
            y=alt.Y(f"{x}:N", title=None, sort=sort or "-x", axis=alt.Axis(labelLimit=220)),
            x=alt.X(f"{y}:Q", title=y_title, axis=alt.Axis(format=fmt, tickCount=5)), tooltip=tip)
    return alt.Chart(df).mark_bar(color=TEAL, cornerRadiusEnd=4, width={"band": 0.65}).encode(
        x=alt.X(f"{x}:N", title=x_title, sort=sort, axis=alt.Axis(labelAngle=0)),
        y=alt.Y(f"{y}:Q", title=y_title, axis=alt.Axis(format=fmt, tickCount=5)), tooltip=tip)


def _grouped(df: pd.DataFrame, x: str, x_title: str, series: list[str], y_title: str, sort=None) -> alt.Chart:
    long = df.melt(id_vars=[x], value_vars=series, var_name="Series", value_name="Value")
    return alt.Chart(long).mark_bar(cornerRadiusEnd=4, stroke="#ffffff", strokeWidth=2).encode(
        x=alt.X(f"{x}:N", title=x_title, sort=sort, axis=alt.Axis(labelAngle=0, labelOverlap=True)),
        xOffset=alt.XOffset("Series:N", sort=series),
        y=alt.Y("Value:Q", title=y_title, axis=alt.Axis(format="$,.0f", tickCount=5)),
        color=alt.Color("Series:N", sort=series, scale=alt.Scale(domain=series, range=SERIES), legend=alt.Legend(title=None)),
        tooltip=[alt.Tooltip(f"{x}:N", title=x_title), alt.Tooltip("Series:N"), alt.Tooltip("Value:Q", format="$,.2f")])


# ───────────────────────────── data frames ─────────────────────────────
def _frames():
    custs = {c["id"]: c for c in db()["customers"]}
    name = lambda cid: f"{custs[cid]['first']} {custs[cid]['last']}" if cid in custs else cid
    loyal = lambda cid: bool(custs.get(cid, {}).get("loyalty"))
    inv = pd.DataFrame([{
        "Invoice": i["id"], "Job": i["job"], "CustomerId": i["customer"], "Customer": name(i["customer"]), "Loyalty": loyal(i["customer"]),
        "Date": datetime.strptime(i["date"], "%b %d, %Y").date(), "Service": i["service_name"].split(",")[0],
        "Labor": i["service"], "Parts": i["parts"], "Discount": i["discount"], "Tax": i["tax"], "Total": total(i), "Status": i["status"],
    } for i in db()["invoices"]])
    appts = pd.DataFrame([{
        "Appointment": a["id"], "CustomerId": a["customer"], "Loyalty": loyal(a["customer"]), "Service": a["service"], "Status": a["status"],
        "When": data.slot(a, a["status"] in ("Confirmed", "Completed")),
        "Created": datetime.strptime(a["created"], "%B %d, %Y • %I:%M %p"),
    } for a in db()["appointments"]])
    jobs = pd.DataFrame([{
        "Job": r["id"], "CustomerId": r["customer"], "Loyalty": loyal(r["customer"]), "Service": r["service"].split(",")[0], "Status": r["status"],
        "Received": data._pday(r["received"]), "Completed": data._pday(r["completed"]),
    } for r in db()["repairs"]])
    parts = pd.DataFrame([{
        "Part": p["name"], "Job": p["job"], "Qty": p["qty"], "Spend": p["qty"] * p.get("price", 0.0), "Status": p["status"],
        "Requested": data._pday(p["requested"]),
    } for p in db()["parts"]])
    return inv, appts, jobs, parts, name


def _since(period: str) -> date | None:
    today = data.shop_now().date()
    v = PERIODS[period]
    if v is None:
        return None
    if v == "ytd":
        return date(today.year, 1, 1)
    return today - timedelta(days=v)


def _filter_select(label, options, key, container, fmt=None):
    if st.session_state.get(key) not in options:
        st.session_state[key] = "Last 6 months" if key == "an_period" else options[0]
    return container.selectbox(label, options, key=key, format_func=fmt or str)


# ───────────────────────────── page ─────────────────────────────
def reports():
    nav.owner_header("o_reports")
    _TV[0] = 0
    section_head("ANALYTICS", "Business Analytics", "Revenue, appointments, repairs, parts and customers. Click a card or a row to open the records behind it.")
    inv, appts, jobs, parts, name = _frames()
    services = [s["name"] for s in db()["services"]]

    with card("an_filters"):
        f1, f2, f3 = st.columns(3)
        period = _filter_select("Period", list(PERIODS), "an_period", f1)
        svc = _filter_select("Service", ["All services", *services], "an_service", f2)
        who = _filter_select("Customers", ["All customers", "Loyalty members", "Other customers"], "an_who", f3)
    since = _since(period)

    def keep(df: pd.DataFrame, date_col: str | None) -> pd.DataFrame:
        if df.empty:
            return df
        m = pd.Series(True, index=df.index)
        if since and date_col:
            m &= df[date_col].apply(lambda d: d is not None and pd.notna(d) and (d.date() if isinstance(d, datetime) else d) >= since)
        if svc != "All services" and "Service" in df:
            m &= df["Service"] == svc
        if who != "All customers" and "Loyalty" in df:
            m &= df["Loyalty"] == (who == "Loyalty members")
        return df[m]

    inv_f, appt_f = keep(inv, "Date"), keep(appts, "When")
    done_f = keep(jobs[jobs["Status"] == "Completed"], "Completed")
    active_f = keep(jobs[jobs["Status"] != "Completed"], None)
    parts_f = parts[parts["Job"].isin(keep(jobs, "Received")["Job"])] if not parts.empty else parts

    tabs = st.tabs(["Overview", "Revenue", "Appointments", "Repairs & parts", "Customers", "Monthly report"])
    with tabs[0]:
        _overview(inv_f, appt_f, done_f, active_f, period)
    with tabs[1]:
        _revenue(inv_f, inv)
    with tabs[2]:
        _appointments(appt_f)
    with tabs[3]:
        _repairs(done_f, active_f, parts_f, jobs)
    with tabs[4]:
        _customers(inv_f, appt_f, name)
    with tabs[5]:
        _monthly(inv_f)


def _turnaround(done: pd.DataFrame) -> pd.Series:
    d = done.dropna(subset=["Received", "Completed"])
    return (pd.to_datetime(d["Completed"]) - pd.to_datetime(d["Received"])).dt.days


def _overview(inv, appts, done, active, period):
    billed, paid = inv["Total"].sum() if not inv.empty else 0, inv.loc[inv["Status"] == "Paid", "Total"].sum() if not inv.empty else 0
    unpaid = billed - paid
    finished = appts[appts["Status"].isin(["Completed", "Cancelled"])] if not appts.empty else appts
    cancel_rate = (finished["Status"] == "Cancelled").mean() * 100 if len(finished) else 0
    ta = _turnaround(done)
    r1 = st.columns(4)
    with r1[0]: stat_link("an_billed", money(billed), "Revenue billed", f"{len(inv)} invoices · {period.lower()}", _open, ("o_invreg",), {"r_filter": "All", "r_customer": "All customers", "r_month": "All months"})
    with r1[1]: stat_link("an_paid", money(paid), "Collected", f"{paid / billed * 100:.0f}% of billed" if billed else "—", _open, ("o_invreg",), {"r_filter": "Paid", "r_customer": "All customers", "r_month": "All months"})
    with r1[2]: stat_link("an_unpaid", money(unpaid), "Outstanding", f"{(inv['Status'] == 'Unpaid').sum() if not inv.empty else 0} unpaid invoices", _open, ("o_invreg",), {"r_filter": "Unpaid", "r_customer": "All customers", "r_month": "All months"})
    with r1[3]: stat_link("an_avg", money(inv["Total"].mean() if not inv.empty else 0), "Average invoice", "per completed job", _open, ("o_invreg",), {"r_filter": "All"})
    r2 = st.columns(4)
    with r2[0]: stat_link("an_appts", str(len(appts)), "Appointments", "requested in this period", _open, ("o_queue",), {"q_status": "All", "q_search": ""})
    with r2[1]: stat_link("an_cancel", f"{cancel_rate:.0f}%", "Cancellation rate", "of finished appointments", _open, ("o_queue",), {"q_status": "Cancelled", "q_search": ""})
    with r2[2]: stat_link("an_done", str(len(done)), "Repairs completed", f"avg {ta.mean():.1f} days in the shop" if len(ta) else "—", _open, ("o_jobs",), {"j_view": "History"})
    with r2[3]: stat_link("an_active", str(len(active)), "Active repair jobs", f"{(active['Status'] == 'Awaiting Parts').sum() if not active.empty else 0} awaiting parts", _open, ("o_jobs",), {"j_view": "Active jobs", "j_filter": None})
    a, b = st.columns([1.6, 1], gap="medium")
    with a, card("an_ov_rev"):
        _title("Revenue by month", "Billed vs collected (paid) per invoice month.")
        if inv.empty:
            st.info("No invoices in this period.")
        else:
            m = inv.assign(Month=pd.to_datetime(inv["Date"]).dt.strftime("%Y-%m"))
            g = m.groupby("Month").agg(Billed=("Total", "sum"), Collected=("Total", lambda s: s[m.loc[s.index, "Status"] == "Paid"].sum())).reset_index()
            g["Month"] = pd.to_datetime(g["Month"]).dt.strftime("%b '%y")
            _show(_grouped(g, "Month", "Month", ["Billed", "Collected"], "Amount", sort=list(g["Month"])))
            _table_view(g.round(2))
    with b, card("an_ov_jobs"):
        _title("Active jobs by status", "Select a status to see those jobs.")
        counts = [(s_, int((active["Status"] == s_).sum()) if not active.empty else 0) for s_ in data.ACTIVE_STATUSES]
        action_table("an_jobstat", ["STATUS", "JOBS"], [[s_, n] for s_, n in counts], [1.6, 0.5], "Show jobs:",
                     [(_open, ("o_jobs",), {"j_view": "Active jobs", "j_filter": s_}) for s_, _ in counts])


def _revenue(inv, inv_all):
    if inv.empty:
        st.info("No invoices match these filters.")
        return
    a, b = st.columns(2, gap="medium")
    with a, card("an_rev_svc"):
        _title("Revenue by service", "Total billed per service.")
        g = inv.groupby("Service", as_index=False)["Total"].sum().sort_values("Total", ascending=False)
        _show(_bars(g, "Service", "Total", "Service", "Revenue", money_axis=True, horizontal=True), 240)
        _table_view(g.round(2))
    with b, card("an_rev_mix"):
        _title("Labor vs parts by month", "Where the money comes from.")
        m = inv.assign(Month=pd.to_datetime(inv["Date"]).dt.strftime("%Y-%m")).groupby("Month", as_index=False)[["Labor", "Parts"]].sum()
        m["Month"] = pd.to_datetime(m["Month"]).dt.strftime("%b '%y")
        _show(_grouped(m, "Month", "Month", ["Labor", "Parts"], "Amount", sort=list(m["Month"])), 240)
        _table_view(m.round(2))
    c, d = st.columns(2, gap="medium")
    with c, card("an_rev_loy"):
        _title("Loyalty members vs other customers", "Revenue, average invoice and discounts given.")
        g = inv.assign(Group=inv["Loyalty"].map({True: "Loyalty members", False: "Other customers"})).groupby("Group").agg(
            Revenue=("Total", "sum"), Invoices=("Invoice", "count"), Average=("Total", "mean"), Discounts=("Discount", "sum")).reset_index()
        _show(_bars(g, "Group", "Revenue", "Customer group", "Revenue", money_axis=True, horizontal=True), 150)
        st.markdown("".join(f'<div class="mm-kv"><span class="k">{esc(r.Group)}</span><span class="v">{r.Invoices} invoices · avg {money(r.Average)} · '
                            f'{money(r.Discounts)} discounts</span></div>' for r in g.itertuples()), unsafe_allow_html=True)
    with d, card("an_rev_aging"):
        _title("Unpaid invoices by age", "Select a row to open the unpaid invoices.")
        today = data.shop_now().date()
        unpaid = inv_all[inv_all["Status"] == "Unpaid"]
        buckets = [("0–30 days", 0, 30), ("31–60 days", 31, 60), ("61–90 days", 61, 90), ("Over 90 days", 91, 10 ** 6)]
        rows = []
        for label, lo, hi in buckets:
            sel = unpaid[unpaid["Date"].apply(lambda x: lo <= (today - x).days <= hi)]
            rows.append([label, len(sel), money(sel["Total"].sum())])
        action_table("an_aging", ["AGE", "INVOICES", "AMOUNT"], rows, [1.2, 0.8, 1], "Show unpaid invoices aged",
                     [(_open, ("o_invreg",), {"r_filter": "Unpaid", "r_customer": "All customers", "r_month": "All months"}) for _ in rows])


def _appointments(appts):
    if appts.empty:
        st.info("No appointments match these filters.")
        return
    a, b = st.columns([1.5, 1], gap="medium")
    with a, card("an_ap_week"):
        _title("Appointments per week", "Every request in the period, by the week of the visit.")
        w = appts.assign(Week=pd.to_datetime(appts["When"]).dt.to_period("W").dt.start_time).groupby("Week", as_index=False)["Appointment"].count()
        w = w.rename(columns={"Appointment": "Appointments"})
        line = alt.Chart(w).mark_line(color=TEAL, strokeWidth=2).encode(
            x=alt.X("Week:T", title="Week of", axis=alt.Axis(format="%b %d", tickCount=8)),
            y=alt.Y("Appointments:Q", title="Appointments", axis=alt.Axis(tickMinStep=1)))
        pts = alt.Chart(w).mark_point(color=TEAL, filled=True, size=70, stroke="#ffffff", strokeWidth=2).encode(
            x="Week:T", y="Appointments:Q", tooltip=[alt.Tooltip("Week:T", title="Week of", format="%b %d, %Y"), "Appointments:Q"])
        _show(line + pts)
        _table_view(w.assign(Week=w["Week"].dt.strftime("%b %d, %Y")))
    with b, card("an_ap_status"):
        _title("By status", "Select a status to open the queue.")
        rows = [[s_, int((appts["Status"] == s_).sum())] for s_ in ["Pending", "Confirmed", "Completed", "Cancelled"]]
        action_table("an_apstat", ["STATUS", "COUNT"], rows, [1.4, 0.8], "Open queue:",
                     [(_open, ("o_queue",), {"q_status": r[0], "q_search": ""}) for r in rows])
        lead = (appts["When"] - appts["Created"]).dt.total_seconds() / 86400
        st.markdown(f'<div class="mm-kv"><span class="k">Average booking lead time</span><span class="v">{lead.mean():.1f} days</span></div>',
                    unsafe_allow_html=True)
    c, d = st.columns(2, gap="medium")
    order = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    with c, card("an_ap_day"):
        _title("Busiest days", "Appointments by weekday.")
        g = appts.assign(Day=appts["When"].dt.strftime("%a")).groupby("Day", as_index=False)["Appointment"].count().rename(columns={"Appointment": "Appointments"})
        _show(_bars(g, "Day", "Appointments", "Weekday", "Appointments", sort=order), 240)
    with d, card("an_ap_hour"):
        _title("Busiest hours", "Appointments by start hour.")
        g = appts.assign(Hour=appts["When"].dt.hour).groupby("Hour", as_index=False)["Appointment"].count().rename(columns={"Appointment": "Appointments"})
        g["Hour"] = g["Hour"].apply(lambda h: datetime(2000, 1, 1, h).strftime("%I %p").lstrip("0"))
        _show(_bars(g, "Hour", "Appointments", "Start time", "Appointments", sort=list(g["Hour"])), 240)
    with card("an_ap_svc"):
        _title("Requests by service")
        g = appts.groupby("Service", as_index=False)["Appointment"].count().rename(columns={"Appointment": "Appointments"})
        _show(_bars(g, "Service", "Appointments", "Service", "Appointments", horizontal=True), 200)


def _repairs(done, active, parts, jobs_all):
    a, b = st.columns(2, gap="medium")
    with a, card("an_rp_ta"):
        _title("Average days in the shop", "From vehicle received to job completed, by service.")
        d = done.dropna(subset=["Received", "Completed"])
        if d.empty:
            st.info("No completed repairs in this period.")
        else:
            d = d.assign(Days=_turnaround(d))
            g = d.groupby("Service", as_index=False)["Days"].mean().round(1)
            _show(_bars(g, "Service", "Days", "Service", "Average days", horizontal=True), 220)
            _table_view(g)
    with b, card("an_rp_done"):
        _title("Repairs completed per month")
        if done.empty:
            st.info("No completed repairs in this period.")
        else:
            g = done.assign(Month=pd.to_datetime(done["Completed"]).dt.strftime("%Y-%m")).groupby("Month", as_index=False)["Job"].count()
            g = g.rename(columns={"Job": "Repairs"})
            g["Month"] = pd.to_datetime(g["Month"]).dt.strftime("%b '%y")
            _show(_bars(g, "Month", "Repairs", "Month", "Repairs completed", sort=list(g["Month"])), 220)
    c, d = st.columns([1.4, 1], gap="medium")
    with c, card("an_rp_parts"):
        _title("Top parts by spend", "Parts used on repairs in this period.")
        if parts.empty:
            st.info("No parts in this period.")
        else:
            g = parts.groupby("Part", as_index=False).agg(Spend=("Spend", "sum"), Qty=("Qty", "sum")).sort_values("Spend", ascending=False).head(8)
            _show(_bars(g, "Part", "Spend", "Part", "Spend", money_axis=True, horizontal=True), 260)
            _table_view(g.round(2))
    with d, card("an_rp_wait"):
        _title("Parts not received yet", "Select a job to update its parts.")
        waiting = parts_all = [p for p in db()["parts"] if p["status"] != "Received"]
        if not waiting:
            st.markdown('<div class="mm-muted">Every part has arrived.</div>', unsafe_allow_html=True)
        else:
            action_table("an_wait", ["JOB", "PART", "STATUS"], [[p["job"], esc(p["name"]), p["status"]] for p in parts_all],
                         [1.1, 1.8, 1], "Open job", [(nav.go, ("o_repair",), {"o_repair": p["job"]}) for p in parts_all])


def _customers(inv, appts, name):
    if inv.empty:
        st.info("No invoices match these filters.")
        return
    visits = inv.groupby("CustomerId").agg(Visits=("Invoice", "count"), Revenue=("Total", "sum"), Last=("Date", "max")).reset_index()
    repeat = (visits["Visits"] >= 2).mean() * 100
    r = st.columns(3)
    with r[0]: stat_link("an_c_cust", str(len(visits)), "Customers served", "with an invoice in this period", _open, ("o_accounts",), {"a_loyalty": "All customers", "a_search": ""})
    with r[1]: stat_link("an_c_repeat", f"{repeat:.0f}%", "Repeat customers", "two or more visits", _open, ("o_loyalty",), {"l_filter": "All customers"})
    with r[2]: stat_link("an_c_loyal", f"{inv['Loyalty'].mean() * 100:.0f}%", "Revenue from loyalty members", "share of billed revenue", _open, ("o_loyalty",), {"l_filter": "Enrolled"})
    with card("an_c_top"):
        _title("Top customers", "By revenue in this period. Select a customer to open their account.")
        top = visits.sort_values("Revenue", ascending=False).head(10)
        custs = {c["id"]: c for c in db()["customers"]}
        action_table("an_top", ["CUSTOMER", "VISITS", "REVENUE", "LAST VISIT", "LOYALTY"],
                     [[esc(name(t.CustomerId)), t.Visits, money(t.Revenue), t.Last.strftime("%b %d, %Y"),
                       "Enrolled" if custs.get(t.CustomerId, {}).get("loyalty") else "Not enrolled"] for t in top.itertuples()],
                     [1.4, 0.7, 1, 1, 1], "Open account of",
                     [(_open, ("o_accounts", {"acct": t.CustomerId}), {"a_loyalty": "All customers", "a_search": ""}) for t in top.itertuples()])


def _monthly(inv):
    with card("an_month"):
        _title("Monthly billing report", "Select a month to see its invoices.")
        if inv.empty:
            st.info("No invoices match these filters.")
            return
        m = inv.assign(Month=pd.to_datetime(inv["Date"]).dt.strftime("%Y-%m"))
        g = m.groupby("Month").agg(Invoices=("Invoice", "count"), Billed=("Total", "sum"),
                                   Paid=("Total", lambda s: s[m.loc[s.index, "Status"] == "Paid"].sum()), Discounts=("Discount", "sum")).reset_index()
        g = g.sort_values("Month", ascending=False)
        action_table("an_monthly", ["MONTH", "INVOICES", "BILLED", "PAID", "OUTSTANDING", "DISCOUNTS"],
                     [[datetime.strptime(r.Month, "%Y-%m").strftime("%B %Y"), r.Invoices, money(r.Billed), money(r.Paid), money(r.Billed - r.Paid),
                       money(r.Discounts)] for r in g.itertuples()], [1.2, 0.8, 1, 1, 1, 1], "Show invoices for",
                     [(_open, ("o_invreg",), {"r_month": r.Month, "r_filter": "All", "r_customer": "All customers"}) for r in g.itertuples()])
        out = StringIO()
        w = csv.writer(out)
        w.writerow(["Month", "Invoices", "Billed (USD)", "Paid (USD)", "Outstanding (USD)", "Discounts (USD)"])
        for r in g.sort_values("Month").itertuples():
            w.writerow([r.Month, r.Invoices, f"{r.Billed:.2f}", f"{r.Paid:.2f}", f"{r.Billed - r.Paid:.2f}", f"{r.Discounts:.2f}"])
        b1, b2, _ = st.columns([1, 1, 1])
        b1.download_button("Download monthly report (CSV)", out.getvalue(), file_name="motor_mate_monthly.csv", mime="text/csv",
                           key="an_dl_month", icon=":material/download:", use_container_width=True)
        b2.download_button("Download invoices (CSV)", inv.drop(columns=["CustomerId"]).to_csv(index=False), file_name="motor_mate_invoices.csv",
                           mime="text/csv", key="an_dl_inv", icon=":material/download:", use_container_width=True)
