"""Shop-owner (admin) pages (Figma: 'Shop Owner — …' frames)."""
import csv
import hashlib
import secrets
import time as clock
from datetime import date, datetime
from html import escape as esc
from io import StringIO

import streamlit as st
from config import PREVIEW_MODE

import data
import nav
import theme
from data import db, total
from theme import action_table, card, divider, kv, money, pill, section_head, stat_link, table


def _name(a: dict) -> str:
    c = data.customer_by_id(a["customer"])
    return f"{c['first']} {c['last']}" if c else "—"


def _car(a: dict) -> str:
    v = data.vehicle_by_id(a["vehicle"])
    return f"{v['make']} {v['model'].split()[0]}" if v else "—"


def _loyal(customer_id: str) -> bool:
    return bool((data.customer_by_id(customer_id) or {}).get("loyalty"))


def _open(page: str, **state) -> None:
    """Go to `page` with its filters preset (used by the clickable stat cards)."""
    st.session_state.page = page
    for k, v in state.items():
        st.session_state[k] = v


def _filter_select(label: str, options: list, key: str, fmt=None, container=st):
    """Filter dropdown; the first option means 'everything'. Invalid or empty values fall back to it."""
    if st.session_state.get(key) not in options:
        st.session_state[key] = options[0]
    return container.selectbox(label, options, key=key, format_func=fmt or str)


def _select(**sel) -> None:
    st.session_state.sel.update(sel)


def _active_jobs():
    return [r for r in db()["repairs"] if not data.archived(r)]


def _buttons(ratio=(1.2, 1, 1.6)):
    """Two buttons side by side: the primary action, then Cancel."""
    a, b, _ = st.columns(list(ratio))
    return a, b


# ───────────────────────────── Dashboard ─────────────────────────────
def dashboard():
    nav.owner_header("o_dash")
    appts = db()["appointments"]
    pending = [a for a in appts if a["status"] == "Pending"]
    active = _active_jobs()
    unpaid = [i for i in db()["invoices"] if i["status"] == "Unpaid"]
    section_head("OPERATIONS OVERVIEW", "Garage Operations Dashboard", "Stay on top of appointments, repair progress, invoicing and shop activity.")
    cols = st.columns(4)
    with cols[0]: stat_link("d_appts", str(len(appts)), "Appointments", "All requests", _open, ("o_queue",), {"q_status": "All", "q_search": ""})
    with cols[1]: stat_link("d_pend", str(len(pending)), "Pending", "Need a decision", _open, ("o_queue",), {"q_status": "Pending", "q_search": ""}, hint="Review")
    with cols[2]: stat_link("d_jobs", str(len(active)), "Active repair jobs", "In the shop now", _open, ("o_jobs",), {"j_view": "Active jobs", "j_filter": None})
    with cols[3]: stat_link("d_inv", money(sum(total(i) for i in unpaid)), "Unpaid invoices", f"{len(unpaid)} waiting for payment", _open, ("o_invreg",), {"r_filter": "Unpaid", "r_customer": "All customers", "r_month": "All months"})
    resets = [c for c in db()["customers"] if c.get("reset_requested")]
    if resets:
        with card("o_resets_mini"):
            st.markdown(f'<div class="mm-h2" style="font-size:24px">Password resets waiting</div>'
                        '<div class="mm-rowhint">Select a customer to verify them and issue a code.</div>', unsafe_allow_html=True)
            action_table("dashres", ["CUSTOMER", "USERNAME", "REQUESTED"],
                         [[f'{esc(c["first"])} {esc(c["last"])}', esc(c["username"]), esc(c.get("reset_date", "—"))] for c in resets], [1.2, 1, 1],
                         "Verify", [(nav.go, ("o_resets",), {"reset_cust": c["id"]}) for c in resets])
    with card("o_queue_mini"):
        h1, h2 = st.columns([3, 1])
        h1.markdown('<div class="mm-h2" style="font-size:26px">Requests waiting for you</div>', unsafe_allow_html=True)
        h2.markdown(f'<div style="text-align:right">{pill(f"{len(pending)} PENDING", "amber")}</div>', unsafe_allow_html=True)
        if pending:
            pending.sort(key=lambda a: (not _loyal(a["customer"]), data.slot(a)))
            action_table("dashq", ["APPOINTMENT", "CUSTOMER", "VEHICLE", "SERVICE", "REQUESTED"],
                         [[a["id"], esc(_name(a)), esc(_car(a)), esc(a["service"]), a["req"]] for a in pending], [1, 1.2, 1.1, 1.2, 1.2], "Review",
                         [(nav.go, ("o_confirm",), {"o_appt": a["id"]}) for a in pending])
        else:
            st.markdown('<div class="mm-muted">No requests waiting. New bookings appear here.</div>', unsafe_allow_html=True)
    a, b = st.columns([1.2, 1], gap="medium")
    with a, card("o_status"):
        st.markdown('<div class="mm-h2" style="margin-bottom:8px">Repair jobs by status</div>', unsafe_allow_html=True)
        tiles = st.columns(2) + st.columns(2)
        for col, s_ in zip(tiles, data.ACTIVE_STATUSES):
            with col:
                stat_link(f"d_st_{s_.replace(' ', '')}", str(sum(r["status"] == s_ for r in active)), s_, "", _open, ("o_jobs",),
                          {"j_view": "Active jobs", "j_filter": s_}, hint="View")
    with b, card("o_upcoming"):
        st.markdown('<div class="mm-h2" style="margin-bottom:6px">Upcoming confirmed visits</div>', unsafe_allow_html=True)
        now = data.shop_now()
        upcoming = sorted([x for x in appts if x["status"] == "Confirmed" and x.get("scheduled_at") and data.slot(x, True) >= now],
                          key=lambda x: data.slot(x, True))[:4]
        if upcoming:
            action_table("dashup", ["WHEN", "CUSTOMER", "SERVICE"],
                         [[x["sched"].replace(f", {date.today().year}", ""), esc(_name(x)), esc(x["service"])] for x in upcoming], [1.3, 1, 1], "Open",
                         [(nav.go, ("o_confirm",), {"o_appt": x["id"]}) for x in upcoming])
        else:
            st.markdown('<div class="mm-muted">No confirmed visits coming up.</div>', unsafe_allow_html=True)


# ───────────────────────────── Appointments ─────────────────────────────
Q_STATUSES = ["Pending", "Confirmed", "Completed", "Cancelled", "All"]


def _clear_queue_filters() -> None:
    st.session_state.q_search = ""
    st.session_state.q_date = None
    st.session_state.q_status = "Pending"


def appointment_queue():
    nav.owner_header("o_queue")
    appts = db()["appointments"]
    section_head("APPOINTMENT REQUESTS", "Appointment Queue", "Review customer requests and confirm or decline service times.")
    counts = {s_: (len(appts) if s_ == "All" else sum(a["status"] == s_ for a in appts)) for s_ in Q_STATUSES}
    if st.session_state.get("q_status") not in Q_STATUSES:
        st.session_state.q_status = "Pending"
    with card("q_filters"):
        status = st.segmented_control("Status", Q_STATUSES, key="q_status", format_func=lambda s_: f"{s_} ({counts[s_]})")
        status = status or "All"
        a, b, c = st.columns([1.6, 1.1, 0.6], vertical_alignment="bottom")
        q = a.text_input("Search by appointment ID, customer or vehicle", placeholder="APT-1047, Alex Johnson or Civic", key="q_search")
        dates = sorted({data.slot(x).date() for x in appts if status == "All" or x["status"] == status})
        if st.session_state.get("q_date") not in dates:
            st.session_state.q_date = None
        day = b.selectbox("Requested date", dates, placeholder="All dates", format_func=lambda d: d.strftime("%a, %b %d, %Y"), key="q_date")
        c.button("Clear filters", key="back_qclear", on_click=_clear_queue_filters, use_container_width=True)
    q = q.strip().lower()
    rows = [x for x in appts if (status == "All" or x["status"] == status)
            and (day is None or data.slot(x).date() == day)
            and (not q or q in x["id"].lower() or q in _name(x).lower() or q in _car(x).lower())]
    rows.sort(key=lambda x: (x["status"] != "Pending", not _loyal(x["customer"]), data.slot(x)))
    with card("q_list"):
        title = {"Pending": "Needs your review", "All": "All appointments"}.get(status, f"{status} appointments")
        st.markdown(f'<div class="mm-h2" style="font-size:26px">{title}</div>', unsafe_allow_html=True)
        if rows:
            show_sched = status != "Pending"
            heads = ["ID", "CUSTOMER", "VEHICLE", "SERVICE", "REQUESTED"] + (["SCHEDULED"] if show_sched else []) + ["STATUS"]
            widths = [0.8, 1.2, 1, 1.1, 1.3] + ([1.3] if show_sched else []) + [0.9]
            body = []
            for x in rows:
                sched = data.slot(x, True).strftime("%b %d • ") + data.fmt_clock(data.slot(x, True).time()) if x.get("scheduled_at") else "—"
                body.append([x["id"], ("★ " if _loyal(x["customer"]) else "") + esc(_name(x)), esc(_car(x)), esc(x["service"]),
                             data.slot(x).strftime("%b %d • ") + data.fmt_clock(data.slot(x).time())] + ([sched] if show_sched else []) + [x["status"]])
            action_table("queue", heads, body, widths, "Review" if status == "Pending" else "Open",
                         [(nav.go, ("o_confirm",), {"o_appt": x["id"]}) for x in rows])
            st.caption("★ Loyalty member. Pending requests from loyalty members are listed first.")
        else:
            st.markdown('<div class="mm-muted">No appointments match these filters.</div>', unsafe_allow_html=True)


def confirm_appointment():
    nav.owner_header("o_queue")
    appts = db()["appointments"]
    aid = st.session_state.sel.get("o_appt", appts[0]["id"])
    a = next((x for x in appts if x["id"] == aid), appts[0])
    aid = a["id"]
    v = data.vehicle_by_id(a["vehicle"])
    section_head("APPOINTMENT SCHEDULING", f"Review appointment {aid}", "Check the request, then confirm a time or decline it with a message.")
    nav.back("o_queue", "Back to appointment queue")
    left, right = st.columns([1.5, 1], gap="medium")
    with left, card("c_sub"):
        h1, h2 = st.columns([3, 1])
        h1.markdown(f'<div class="mm-label-teal">CUSTOMER REQUEST</div><div class="mm-h2" style="font-size:26px">{esc(_name(a))} &nbsp;•&nbsp; {esc(_car(a))}</div>', unsafe_allow_html=True)
        h2.markdown(f'<div style="text-align:right">{pill(a["status"])}</div>', unsafe_allow_html=True)
        divider()
        kv([("Requested service", esc(a["service"])), ("Vehicle", f"{esc(data.vehicle_label(v))} / {esc(v['plate'])}" if v else "—"),
            ("Requested date & time", a["req_long"]), ("Scheduled date & time", a["sched"] or "Not scheduled"),
            ("Loyalty member", "Yes" if _loyal(a["customer"]) else "No"), ("Customer notes", esc(a["notes"]) or "—"),
            ("Created", a["created"]), ("Message to customer", esc(a.get("owner_message") or "—"))], layout="rows")
    with right, card("c_sched"):
        st.markdown('<div class="mm-label-teal">YOUR DECISION</div>', unsafe_allow_html=True)
        linked = next((r for r in db()["repairs"] if r["appt"] == aid), None)
        if a["status"] in ("Completed", "Cancelled"):
            st.info(f"This appointment is {a['status'].lower()}. No decision is needed.")
            return
        if linked:
            st.caption(f"Repair job {linked['id']} is open for this visit. You can still move the scheduled time.")
            st.button("Open repair job", key="ghost_c_job", on_click=nav.go, args=("o_repair",), kwargs={"o_repair": linked["id"]})
        choices = ["Confirm a time"] if linked else ["Confirm a time", "Decline request"]
        decision = st.radio("Decision", choices, horizontal=True, key=f"c_dec_{aid}")
        confirm = decision == "Confirm a time"
        base = data.slot(a, scheduled=True)
        d = t = None
        if confirm:
            d = st.date_input(theme.required("Scheduled date"), value=max(base.date(), data.shop_now().date()), min_value=data.shop_now().date(),
                              key=f"c_date_{aid}", format="MM/DD/YYYY")
            slots = data.open_slots(d, exclude=aid, owner=True)
            pre = base.time() if base.date() == d and base.time() in slots else None
            t = st.selectbox(theme.required("Scheduled time"), slots, index=slots.index(pre) if pre else None, key=f"c_time_{aid}_{d}",
                             format_func=data.fmt_clock, placeholder="Choose an open time" if slots else "No open times that day", disabled=not slots)
            st.markdown(f'<div class="mm-hint">Only times inside shop hours with a free bay are listed ({data.config.SERVICE_BAYS} bays).</div>', unsafe_allow_html=True)
        msg = st.text_area("Message to the customer" + ("" if confirm else " :red[\\*]"), key=f"c_msg_{aid}", max_chars=255, height=80,
                           placeholder="Optional, e.g. Please arrive 10 minutes early." if confirm else "Tell the customer why, and suggest another time.")
        b1, b2 = _buttons((1.5, 1, 0.05))
        b2.button("Cancel", key="cancel_confirm", on_click=nav.go, args=("o_queue",), use_container_width=True)
        if b1.button("Submit decision", key="c_confirm", use_container_width=True):
            if confirm:
                problems = data.booking_errors(a["vehicle"], a["service"], d, t, exclude=aid, owner=True)
            else:
                problems = [] if len(msg.strip()) >= 10 else ["Add a message of at least 10 characters so the customer knows why it was declined."]
            if problems:
                theme.errors(problems)
                return
            a["decided_by"], a["owner_message"] = data.ADMIN["id"], msg.strip()
            if confirm:
                when = datetime.combine(d, t)
                a.update(status="Confirmed", scheduled_at=when.isoformat(), sched=when.strftime("%b %d, %Y • %I:%M %p"))
                if linked and linked["status"] == "Pending":
                    linked.update(est=when.strftime("%b %d"), est_long=data.fmt_day(d))
                elif not linked:
                    data.start_repair(a)
                st.session_state.flash = f"{aid} confirmed for {when:%b %d} at {data.fmt_clock(t)}."
            else:
                a.update(status="Cancelled", sched=None, scheduled_at=None)
                st.session_state.flash = f"{aid} declined. The customer will see your message."
            data.commit()
            nav.go("o_queue")
            st.rerun()


# ───────────────────────────── Repair jobs ─────────────────────────────
def repair_jobs():
    nav.owner_header("o_jobs")
    section_head("REPAIR MANAGEMENT", "Repair Jobs & Parts", "Active jobs from check-in to pickup. Completed jobs move to History with their completion note.")
    active, history = _active_jobs(), [r for r in db()["repairs"] if data.archived(r)]
    if st.session_state.get("j_view") not in ("Active jobs", "History"):
        st.session_state.j_view = "Active jobs"
    view = st.segmented_control("View", ["Active jobs", "History"], key="j_view", label_visibility="collapsed",
                                format_func=lambda v: f"{v} ({len(active) if v == 'Active jobs' else len(history)})") or "Active jobs"
    if view == "History":
        with card("j_hist"):
            h1, h2 = st.columns([2, 1], vertical_alignment="bottom")
            h1.markdown('<div class="mm-h2">Completed repairs</div><div class="mm-rowhint">Select a job to see its note, parts and invoice.</div>',
                        unsafe_allow_html=True)
            names = sorted({_name(r) for r in history})
            who = _filter_select("Customer", ["All customers", *names], "j_hist_customer", container=h2)
            shown = [r for r in history if who == "All customers" or _name(r) == who]
            sel = st.session_state.sel.get("hist_job")
            if shown:
                action_table("jhist", ["JOB", "CUSTOMER", "VEHICLE", "SERVICE", "COMPLETED", "COMPLETION NOTE"],
                             [[r["id"], esc(_name(r)), esc(r["vehicle"].split(" ", 1)[-1]), esc(r["service"]), esc(r["completed"]),
                               esc(r.get("archive_note") or "—")] for r in shown],
                             [0.8, 1, 1.1, 1, 0.9, 2], "Show details of", [(_select, (), {"hist_job": r["id"]}) for r in shown], selected=sel)
            else:
                st.markdown('<div class="mm-muted">No completed repairs yet.</div>', unsafe_allow_html=True)
        job = next((r for r in history if r["id"] == st.session_state.sel.get("hist_job")), None)
        if job:
            with card("j_hist_detail"):
                invoice = next((i for i in db()["invoices"] if i["job"] == job["id"]), None)
                h1, h2 = st.columns([2, 1], vertical_alignment="center")
                h1.markdown(f'<div class="mm-h2">{job["id"]} · {esc(job["service"])}</div>'
                            f'<div class="mm-muted">{esc(_name(job))} · {esc(job["vehicle"])} · completed {esc(job["completed"])}</div>', unsafe_allow_html=True)
                if invoice:
                    h2.button(f"Open invoice {invoice['id']}", key="jh_inv", on_click=_open, args=("o_invreg",), kwargs={"open_invoice": invoice["id"]},
                              use_container_width=True)
                else:
                    h2.button("Create invoice", key="jh_bill", on_click=nav.go, args=("o_geninv",), kwargs={"bill_job": job["id"]}, use_container_width=True)
                st.markdown(f'<div class="mm-label" style="margin-top:8px">COMPLETION NOTE</div><div style="font-size:20px">{esc(job.get("archive_note") or "—")}</div>',
                            unsafe_allow_html=True)
                theme.parts_table(data.parts_of(job["id"]))
        return
    counts = {s_: sum(r["status"] == s_ for r in active) for s_ in data.ACTIVE_STATUSES}
    if st.session_state.get("j_filter") not in data.ACTIVE_STATUSES:
        st.session_state.j_filter = None
    flt = st.segmented_control("Filter by status", data.ACTIVE_STATUSES, key="j_filter", format_func=lambda s_: f"{s_} ({counts[s_]})")
    rows = [r for r in active if not flt or r["status"] == flt]
    with card("j_list"):
        st.markdown(f'<div class="mm-h2">{flt or "All active"} jobs</div>', unsafe_allow_html=True)
        if not rows:
            st.markdown('<div class="mm-muted">No jobs with this status. Confirmed appointments open a job automatically.</div>', unsafe_allow_html=True)
            return
        action_table("jobs", ["JOB", "CUSTOMER", "VEHICLE", "SERVICE", "STATUS", "PARTS", "EST. READY"],
                     [[r["id"], esc(_name(r)), esc(r["vehicle"].split(" ", 1)[-1]), esc(r["service"]), r["status"], _parts_summary(r["id"]), esc(r["est"])] for r in rows],
                     [0.8, 1.1, 1.3, 1.2, 1.3, 1, 0.8], "Open", [(nav.go, ("o_repair",), {"o_repair": r["id"]}) for r in rows])


def _parts_summary(job_id: str) -> str:
    parts = data.parts_of(job_id)
    if not parts:
        return "—"
    waiting = sum(p["status"] != "Received" for p in parts)
    return f"{len(parts)} · {waiting} waiting" if waiting else f"{len(parts)} · all in"


def repair_details():
    nav.owner_header("o_jobs")
    nav.back("o_jobs", "Back to repair jobs")
    reps = _active_jobs()
    if not reps:
        st.info("No active repair jobs.")
        return
    rid = st.session_state.sel.get("o_repair")
    r = next((x for x in reps if x["id"] == rid), reps[0])
    rid = r["id"]
    if st.session_state.pop("refresh_repair_status", False):
        st.session_state.pop(f"rd_status_{rid}", None)
    parts = data.parts_of(rid)
    waiting = [p for p in parts if p["status"] != "Received"]
    section_head("REPAIR DETAILS", f"Repair job {rid} · {esc(r['service'])}", "Update progress, notes and the parts this job needs, all in one place.")
    left, right = st.columns([1.55, 1], gap="medium")
    with left, card("rd_form"):
        st.markdown('<div class="mm-label-teal">UPDATE THIS JOB</div>', unsafe_allow_html=True)
        services = {s["name"]: s for s in db()["services"]}
        options = sorted({n for n, s in services.items() if s["active"]} | ({r["service"]} if r["service"] in services else set()))
        if st.session_state.get(f"rd_service_{rid}") not in options:
            st.session_state[f"rd_service_{rid}"] = r["service"] if r["service"] in options else None
        name = st.selectbox(theme.required("Service for this job"), options, key=f"rd_service_{rid}", placeholder="Choose the service",
                            format_func=lambda n: f"{n} · {money(services[n]['price'])}")
        lines = [dict(service_id=services[name]["id"], name=name, qty=1, labor=services[name]["price"], note="")] if name else []
        a, b = st.columns(2)
        status = a.selectbox(theme.required("Repair status"), data.REPAIR_STATUSES, index=data.REPAIR_STATUSES.index(r["status"]), key=f"rd_status_{rid}")
        try:
            est_default = datetime.strptime(r["est_long"], "%b %d, %Y").date()
        except ValueError:
            est_default = data.shop_now().date()
        est = b.date_input(theme.required("Estimated ready date"), value=est_default, key=f"rd_est_{rid}", format="MM/DD/YYYY")
        notes = st.text_area(theme.required("Inspection notes (the customer sees these)"), r["notes"], key=f"rd_notes_{rid}", max_chars=500, height=90)
        closing_note = ""
        if status == "Completed":
            closing_note = st.text_area(theme.required("Completion note (shown in History)"), key=f"closing_{rid}", max_chars=300, height=80,
                                        placeholder="Replaced front pads and flushed brake fluid. Test drive OK.")
        b1, b2 = _buttons()
        b2.button("Cancel", key="cancel_repair", on_click=_cancel_repair, args=(rid,), use_container_width=True)
        if b1.button("Save changes", key="rd_save", use_container_width=True):
            problems = []
            if not lines:
                problems.append("Choose the service for this job.")
            if not notes.strip():
                problems.append("Inspection notes can't be empty.")
            if status == "Awaiting Parts" and not waiting:
                problems.append("Add the parts you are waiting for before choosing Awaiting Parts.")
            if status in data.BILLABLE_STATUSES and waiting:
                problems.append(f"{len(waiting)} part(s) haven't been received yet. Mark them Received before choosing {status}.")
            if status == "Completed" and len(closing_note.strip()) < 10:
                problems.append("Write a completion note of at least 10 characters for the repair history.")
            try:
                received_day = datetime.strptime(r["received"], "%b %d, %Y").date()
            except ValueError:
                received_day = None
            if received_day and est < received_day:
                problems.append("The estimated ready date can't be before the date the vehicle was received.")
            if problems:
                theme.errors(problems)
                return
            r.update(service=name, service_lines=lines, status=status, notes=notes.strip(), est_long=data.fmt_day(est), est=est.strftime("%b %d"))
            if status != "Pending" and r["received"] == "Awaiting check-in":
                r["received"] = data.fmt_day(data.shop_now().date())
            if status == "Completed":
                r.update(completed=data.fmt_day(data.shop_now().date()), archive_note=closing_note.strip(), appt_status="Completed")
                for appointment in db()["appointments"]:
                    if appointment["id"] == r["appt"]:
                        appointment["status"] = "Completed"
            data.commit()
            if status == "Completed":
                st.session_state.flash = f"{rid} completed and moved to History."
                existing = next((i for i in db()["invoices"] if i["job"] == rid), None)
                if existing:
                    st.session_state.open_invoice = existing["id"]
                    nav.go("o_invreg")
                else:
                    nav.go("o_geninv", bill_job=rid)
            else:
                st.session_state.flash = f"{rid} saved."
            st.rerun()
    with right:
        with card("rd_preview"):
            st.markdown(f'<div class="mm-label-teal">WHAT THE CUSTOMER SEES</div>{theme.status_badge(r["status"])}'
                        f'<div class="sb-msg">{theme.STATUS_MESSAGE.get(r["status"], "")}</div>', unsafe_allow_html=True)
        with card("rd_ref"):
            c = data.customer_by_id(r["customer"]) or {}
            kv([("Customer", esc(f"{c.get('first', '')} {c.get('last', '')}")), ("Phone", esc(c.get("phone", "—"))),
                ("Vehicle", esc(r["vehicle"])), ("Plate", esc(r["plate"])), ("Appointment", r["appt"]), ("Received", esc(r["received"]))], layout="rows")
    parts_editor(r)


def _cancel_repair(rid: str) -> None:
    for k in list(st.session_state.keys()):
        if isinstance(k, str) and k.endswith(rid) and k.startswith(("rd_", "closing_")):
            del st.session_state[k]
    nav.go("o_jobs")


# ───────────────────────────── Parts (one section inside each repair job) ─────────────────────────────
NEW_PART = "+ Add a part to this job"
OTHER_PART = "Other part (type the name)"


def _sync_job(job: dict) -> None:
    """Keep the job status in line with its parts."""
    outstanding = any(p["status"] != "Received" for p in data.parts_of(job["id"]))
    if outstanding and job["status"] in ("Pending", "In Progress", "Ready for Pickup"):
        job["status"] = "Awaiting Parts"
    elif not outstanding and job["status"] == "Awaiting Parts":
        job["status"] = "In Progress"


def _part_key(jid: str) -> str:
    return f"part_pick_{jid}_{st.session_state.get(f'pp_n_{jid}', 0)}"


def _close_part(jid: str) -> None:
    """Reset the part picker (a fresh widget key clears the dropdown)."""
    st.session_state[f"pp_n_{jid}"] = st.session_state.get(f"pp_n_{jid}", 0) + 1


def parts_editor(job):
    jid = job["id"]
    parts = data.parts_of(jid)
    waiting = sum(p["status"] != "Received" for p in parts)
    label = f"Parts required for this job · {len(parts)} part(s) · {waiting} not received"
    with st.expander(label, expanded=True, icon=":material/build:"):
        theme.parts_table(parts)
        if parts:
            st.markdown(f'<div class="mm-hint">Parts total for the invoice: <b>{money(data.parts_charge(jid))}</b></div>', unsafe_allow_html=True)
        options = {p["id"]: p for p in parts}
        selected = st.selectbox("Review a part or add a new one", [NEW_PART, *options], index=None,
                                placeholder="Choose a part to update its status, or add a new part",
                                format_func=lambda k: f"{options[k]['name']} · {options[k]['status']}" if k in options else k, key=_part_key(jid))
        if not selected:
            return
        part = options.get(selected, {})
        key = f"{jid}_{selected}"
        with st.container(key=f"inner_part_{jid}"):
            st.markdown(f'<div class="mm-h3">{"Add a part" if not part else "Update " + esc(part["name"])}</div>', unsafe_allow_html=True)
            c1, c2, c3 = st.columns([2, 0.8, 1.1])
            if part:
                name = part["name"]
                c1.text_input("Part", name, disabled=True, key=f"name_{key}")
            else:
                taken = {p["name"] for p in parts}
                catalog = [n for n in data.PARTS_CATALOG if n not in taken] + [OTHER_PART]
                choice = c1.selectbox(theme.required("Part"), catalog, index=None, placeholder="Choose from the parts list", key=f"cat_{key}",
                                      format_func=lambda n: n if n == OTHER_PART else f"{n} · {money(data.PARTS_CATALOG[n])}")
                name = choice
                if choice == OTHER_PART:
                    name = st.text_input(theme.required("Part name"), key=f"other_{key}", max_chars=60)
            qty = c2.number_input(theme.required("Quantity"), min_value=1, max_value=20, value=part.get("qty", 1), key=f"qty_{key}")
            status = c3.selectbox(theme.required("Part status"), data.PART_STATUSES, index=data.PART_STATUSES.index(part.get("status", "Requested")), key=f"status_{key}")
            price = part.get("price", data.PARTS_CATALOG.get(name or "", 0.0))
            if not part and name and name not in data.PARTS_CATALOG:
                price = st.number_input(theme.required("Unit price ($)"), min_value=0.0, max_value=5000.0, step=1.0, key=f"price_{key}")
            b1, b2 = _buttons()
            b2.button("Cancel", key=f"cancel_part_{jid}", on_click=_close_part, args=(jid,), use_container_width=True)
            if b1.button("Add part" if not part else "Save part", key=f"part_save_{jid}", use_container_width=True):
                problems = []
                clean = (name or "").strip()
                if not clean:
                    problems.append("Choose a part from the list or type its name.")
                elif not part and any(p["name"].casefold() == clean.casefold() for p in parts):
                    problems.append("That part is already on this job. Choose it from the list to update it.")
                if not part and clean and name not in data.PARTS_CATALOG and not price:
                    problems.append("Enter a unit price for this part.")
                if problems:
                    theme.errors(problems)
                    return
                if not part:
                    part = {"id": data.next_id("PART", db()["parts"], start=50), "job": jid, "requested": data.fmt_day(data.shop_now().date()),
                            "name": clean, "price": float(price)}
                    db()["parts"].append(part)
                received = part.get("received")
                if status == "Received" and received in (None, "Not received"):
                    received = data.fmt_day(data.shop_now().date())
                part.update(qty=qty, status=status, received=received if status == "Received" else "Not received")
                before = job["status"]
                _sync_job(job)
                data.commit()
                st.session_state.flash = "Part saved." + (f" Job status changed to {job['status']}." if job["status"] != before else "")
                st.session_state.refresh_repair_status = True
                _close_part(jid)
                st.rerun()


# ───────────────────────────── Services & pricing ─────────────────────────────
def _close_service() -> None:
    st.session_state.sel.pop("svc_edit", None)


def service_management():
    nav.owner_header("o_services")
    svcs = db()["services"]
    sel = st.session_state.sel.get("svc_edit")
    section_head("SERVICE MANAGEMENT", "Service & Pricing Management", "Update the services you offer, standard prices and availability.")
    with card("s_list"):
        h1, h2, h3 = st.columns([2.2, 1, 1], vertical_alignment="bottom")
        h1.markdown('<div class="mm-h2" style="font-size:26px">Service records</div>'
                    '<div class="mm-rowhint">Select a row to edit it, or add a new service.</div>', unsafe_allow_html=True)
        show = _filter_select("Show", ["All services", "Active", "Inactive"], "s_filter", container=h2)
        h3.button("+ Add service", key="s_add", on_click=_select, kwargs={"svc_edit": "NEW"}, use_container_width=True)
        rows = [x for x in svcs if show == "All services" or (x["active"] == (show == "Active"))]
        action_table("svcs", ["SERVICE ID", "SERVICE NAME", "STANDARD PRICE", "ACTIVE STATUS"],
                     [[x["id"], esc(x["name"]), money(x["price"]), "Active" if x["active"] else "Inactive"] for x in rows], [0.9, 1.6, 1.1, 1], "Edit",
                     [(_select, (), {"svc_edit": x["id"]}) for x in rows], selected=sel)
    if not sel:
        return
    is_new = sel == "NEW"
    rec = None if is_new else next((s for s in svcs if s["id"] == sel), None)
    if not is_new and rec is None:
        _close_service()
        return
    with card("s_edit"):
        title = "Add a new service" if is_new else f"Edit {rec['name']} · {rec['id']}"
        st.markdown(f'<div class="mm-h2" style="font-size:25px">{esc(title)}</div>', unsafe_allow_html=True)
        kid = "new" if is_new else rec["id"]
        a, b, c = st.columns([1.5, 1.3, 1.2])
        name = a.text_input(theme.required("Service name"), "" if is_new else rec["name"], key=f"s_name_{kid}", max_chars=40)
        price = b.number_input(theme.required("Standard price ($)"), min_value=0.0, max_value=10000.0, value=0.0 if is_new else float(rec["price"]),
                               step=1.0, format="%.2f", key=f"s_price_{kid}")
        active = c.selectbox(theme.required("Active status"), ["Active", "Inactive"], index=0 if is_new or rec["active"] else 1, key=f"s_active_{kid}")
        desc = st.text_area(theme.required("Description (shown to customers)"), "" if is_new else rec["desc"], key=f"s_desc_{kid}", max_chars=200, height=80)
        b1, b2 = _buttons()
        b2.button("Cancel", key="cancel_service", on_click=_close_service, use_container_width=True)
        if b1.button("Save service", key="s_save", use_container_width=True):
            problems = []
            if len(name.strip()) < 3:
                problems.append("Service name needs at least 3 characters.")
            elif any(s is not rec and s["name"].casefold() == name.strip().casefold() for s in svcs):
                problems.append("Another service already has that name.")
            if price <= 0:
                problems.append("Standard price must be more than $0.")
            if len(desc.strip()) < 10:
                problems.append("Add a description of at least 10 characters.")
            if problems:
                theme.errors(problems)
                return
            fields = dict(name=name.strip(), price=price, active=active == "Active", desc=desc.strip(), blurb=desc.strip().rstrip("."))
            if is_new:
                svcs.append({"id": data.next_id("SVC", svcs, width=3, start=0), **fields})
            else:
                rec.update(fields)
            _close_service()
            data.commit()
            st.session_state.flash = f"Service {name.strip()} saved."
            st.rerun()


# ───────────────────────────── Invoices ─────────────────────────────
def _billable():
    billed = {i["job"] for i in db()["invoices"]}
    return [r for r in db()["repairs"] if r["status"] in data.BILLABLE_STATUSES and r["id"] not in billed]


def generate_invoice():
    nav.owner_header("o_invreg")
    reps = _billable()
    section_head("BILLING", "Generate Invoice", "Create an itemized invoice for a finished repair job.")
    if not reps:
        st.info("No jobs are ready to bill. A job can be billed once it is Ready for Pickup or Completed.")
        b1, b2 = _buttons()
        b1.button("Review repair jobs", key="g_jobs", on_click=nav.go, args=("o_jobs",), use_container_width=True)
        b2.button("Back", key="back_g_none", on_click=nav.go, args=("o_invreg",), use_container_width=True)
        return
    left, right = st.columns([1.55, 1], gap="medium")
    next_inv = data.next_id("INV", db()["invoices"], start=1008)
    with left, card("g_form"):
        st.markdown(f'<div class="mm-h2" style="font-size:25px">Invoice {next_inv}</div>', unsafe_allow_html=True)
        jobs = {r["id"]: r for r in reps}
        preferred = st.session_state.sel.pop("bill_job", None)
        if preferred in jobs:
            st.session_state.g_job = preferred
        if st.session_state.get("g_job") not in jobs:
            st.session_state.g_job = list(jobs)[0]
        job = st.selectbox(theme.required("Repair job to bill"), list(jobs), key="g_job",
                           format_func=lambda k: f"{k} · {jobs[k]['service']} · {_name(jobs[k])}")
        r = jobs[job]
        lines = r.get("service_lines") or [{"name": r["service"], "qty": 1, "labor": next((s["price"] for s in db()["services"] if s["name"] == r["service"]), 0.0), "note": ""}]
        service = round(sum(line["qty"] * line["labor"] for line in lines), 2)
        theme.invoice_lines({"service_lines": lines})
        a, b = st.columns(2)
        a.metric("Service charges", money(service))
        parts = b.number_input("Parts charge ($)", min_value=0.0, max_value=50000.0, value=data.parts_charge(job), step=1.0, format="%.2f", key=f"g_parts_{job}")
        discount = a.number_input("Discount ($)", min_value=0.0, max_value=50000.0, value=0.0, step=1.0, format="%.2f", key=f"g_disc_{job}")
        tax = b.number_input("Tax ($)", min_value=0.0, max_value=50000.0, value=0.0, step=1.0, format="%.2f", key=f"g_tax_{job}")
        if _loyal(r["customer"]):
            st.markdown('<div class="mm-hint">This customer is a loyalty member. Add their discount above.</div>', unsafe_allow_html=True)
        pay = st.radio(theme.required("Payment status"), ["Unpaid", "Paid"], horizontal=True, key="g_pay")
        b1, b2 = _buttons()
        b2.button("Cancel", key="cancel_invoice", on_click=nav.go, args=("o_invreg",), use_container_width=True)
        if b1.button("Generate invoice", key="g_submit", use_container_width=True):
            problems = []
            if service + parts <= 0:
                problems.append("The invoice subtotal must be more than $0.")
            if discount > round(service + parts, 2):
                problems.append("The discount can't be more than the subtotal.")
            if problems:
                theme.errors(problems)
                return
            today = data.shop_now().date()
            db()["invoices"].insert(0, {"id": next_inv, "job": job, "service_name": r["service"], "vehicle": r["vehicle"], "date": data.fmt_day(today),
                                        "date_long": data.today_long(), "service_lines": lines, "part_lines": [p.copy() for p in data.parts_of(job)],
                                        "service": service, "parts": parts, "discount": discount, "tax": tax, "status": pay, "customer": r["customer"]})
            data.commit()
            st.session_state.open_invoice = next_inv
            st.session_state.flash = f"Invoice {next_inv} generated."
            st.session_state.page = "o_invreg"
            st.rerun()
    inv = {"service": service, "parts": parts, "discount": discount, "tax": tax}
    with right:
        with card("g_break"):
            st.markdown('<div class="mm-label-teal">BILLING BREAKDOWN</div>', unsafe_allow_html=True)
            kv([("Service charge", f"<b>{money(service)}</b>"), ("Parts charge", f"<b>{money(parts)}</b>"), ("Subtotal", f"<b>{money(service + parts)}</b>"),
                ("Discount", f"<b>−{money(discount)}</b>"), ("Tax", f"<b>{money(tax)}</b>")])
            divider()
            st.markdown(f'<div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0 4px"><span style="font-weight:700;font-size:18px">TOTAL AMOUNT</span>'
                        f'<span style="color:{theme.TEAL_TEXT};font-weight:700;font-size:30px">{money(total(inv))}</span></div>', unsafe_allow_html=True)
        with card("g_parts"):
            st.markdown('<div class="mm-label-teal">PARTS ON THIS JOB</div>', unsafe_allow_html=True)
            theme.parts_table(data.parts_of(job))


@st.dialog("Invoice details")
def _invoice_dialog(i: dict) -> None:
    st.markdown(f'<div class="mm-h2">{i["id"]} · {esc(_name(i))}</div><div class="mm-muted">{i["job"]} • {esc(i["service_name"])} • {esc(i["vehicle"])}</div>', unsafe_allow_html=True)
    kv([("Service charge", money(i["service"])), ("Parts charge", money(i["parts"])), ("Discount", f"−{money(i['discount'])}"), ("Tax", money(i["tax"])), ("Total", f"<b>{money(total(i))}</b>")])
    st.download_button("Download invoice (PDF)", data.invoice_pdf_bytes(i), file_name=f"Motor-Mate-{i['id']}.pdf",
                       mime="application/pdf", key=f"dlg_pdf_{i['id']}", icon=":material/download:")
    new = st.radio(theme.required("Payment status"), ["Unpaid", "Paid"], index=["Unpaid", "Paid"].index(i["status"]), horizontal=True)
    b1, b2 = st.columns(2)
    if b2.button("Close", key="cancel_dlg", use_container_width=True):
        st.rerun()
    if b1.button("Save status", key="dlg_save", use_container_width=True):
        i["status"] = new
        data.commit()
        st.session_state.flash = f"{i['id']} marked {new.lower()}."
        st.rerun()


PAY_FILTERS = ["All", "Unpaid", "Paid"]


def invoice_register():
    nav.owner_header("o_invreg")
    invs = db()["invoices"]
    section_head("BILLING RECORDS", "Invoice Register", "Review issued invoices, totals and payment status. Select an invoice to open it.")
    unpaid = [i for i in invs if i["status"] == "Unpaid"]
    if st.session_state.get("r_filter") not in PAY_FILTERS:
        st.session_state.r_filter = "All"
    rf = st.session_state.r_filter
    cols = st.columns(3)
    with cols[0]: stat_link("r_all", money(sum(total(i) for i in invs)), "Total invoiced", f"{len(invs)} invoices", _open, ("o_invreg",), {"r_filter": "All"}, hint="All", selected=rf == "All")
    with cols[1]: stat_link("r_unpaid", money(sum(total(i) for i in unpaid)), "Unpaid", f"{len(unpaid)} invoices", _open, ("o_invreg",), {"r_filter": "Unpaid"}, hint="Filter", selected=rf == "Unpaid")
    with cols[2]: stat_link("r_paid", money(sum(total(i) for i in invs if i["status"] == "Paid")), "Paid", f"{len(invs) - len(unpaid)} invoices", _open, ("o_invreg",), {"r_filter": "Paid"}, hint="Filter", selected=rf == "Paid")
    with card("r_list"):
        h1, h2 = st.columns([3, 1], vertical_alignment="center")
        h1.markdown('<div class="mm-h2" style="font-size:26px">Invoices</div>', unsafe_allow_html=True)
        h2.button("+ New invoice", key="r_new", on_click=nav.go, args=("o_geninv",), use_container_width=True, disabled=not _billable(),
                  help=None if _billable() else "No finished jobs are waiting to be billed.")
        f1, f2, f3 = st.columns(3)
        rf = _filter_select("Payment status", PAY_FILTERS, "r_filter", container=f1, fmt=lambda x: "All payment statuses" if x == "All" else x)
        who = _filter_select("Customer", ["All customers", *sorted({_name(i) for i in invs})], "r_customer", container=f2)
        months = sorted({datetime.strptime(i["date"], "%b %d, %Y").strftime("%Y-%m") for i in invs}, reverse=True)
        month = _filter_select("Month", ["All months", *months], "r_month", container=f3,
                               fmt=lambda m: m if m == "All months" else datetime.strptime(m, "%Y-%m").strftime("%B %Y"))
        shown = [i for i in invs if (rf == "All" or i["status"] == rf) and (who == "All customers" or _name(i) == who)
                 and (month == "All months" or datetime.strptime(i["date"], "%b %d, %Y").strftime("%Y-%m") == month)]
        if shown:
            action_table("invreg", ["INVOICE", "CUSTOMER", "JOB", "DATE", "TOTAL", "PAYMENT"],
                         [[i["id"], esc(_name(i)), i["job"], i["date"], money(total(i)), i["status"]] for i in shown],
                         [0.9, 1.2, 0.9, 1.1, 0.9, 0.9], "Open", [(st.session_state.update, (), {"open_invoice": i["id"]}) for i in shown])
        else:
            st.markdown('<div class="mm-muted">No invoices match these filters.</div>', unsafe_allow_html=True)
        opened = st.session_state.pop("open_invoice", None)
        if opened:
            _invoice_dialog(next(i for i in invs if i["id"] == opened))


# ───────────────────────────── Loyalty / Accounts ─────────────────────────────
def _close_loyalty() -> None:
    st.session_state.sel.pop("loy_cust", None)


def loyalty_management():
    nav.owner_header("o_loyalty")
    custs = db()["customers"]
    sel = st.session_state.sel.get("loy_cust")
    section_head("LOYALTY PROGRAM", "Loyalty Program Management", "Review and update customer loyalty program status.")
    with card("l_list"):
        h1, h2 = st.columns([2, 1], vertical_alignment="bottom")
        h1.markdown('<div class="mm-h2" style="font-size:26px">Loyalty program customers</div>'
                    '<div class="mm-rowhint">Select a customer to change their enrollment.</div>', unsafe_allow_html=True)
        show = _filter_select("Show", ["All customers", "Enrolled", "Not enrolled"], "l_filter", container=h2)
        done = lambda cid: sum(r["customer"] == cid and r["status"] == "Completed" for r in db()["repairs"])
        rows = [c for c in custs if show == "All customers" or c["loyalty"] == (show == "Enrolled")]
        action_table("loy", ["CUSTOMER ID", "CUSTOMER NAME", "COMPLETED VISITS", "ENROLLMENT STATUS", "ENROLLED SINCE"],
                     [[c["id"], f'{esc(c["first"])} {esc(c["last"])}', done(c["id"]), "Enrolled" if c["loyalty"] else "Not enrolled", _since(c)] for c in rows],
                     [1, 1.4, 1, 1.2, 1.1], "Edit", [(_select, (), {"loy_cust": c["id"]}) for c in rows], selected=sel)
    cust = next((c for c in custs if c["id"] == sel), None)
    if not cust:
        return
    with card("l_form"):
        st.markdown(f'<div class="mm-h2" style="font-size:26px">Update loyalty status · {esc(cust["first"])} {esc(cust["last"])} ({cust["id"]})</div>', unsafe_allow_html=True)
        b, c = st.columns(2)
        enrolled = b.selectbox(theme.required("Enrollment status"), ["Enrolled", "Not enrolled"], index=int(not cust["loyalty"]), key=f"l_status_{cust['id']}")
        since = c.date_input(theme.required("Enrolled since") if enrolled == "Enrolled" else "Enrolled since", disabled=enrolled != "Enrolled",
                             value=date.fromisoformat(cust["since"]) if cust["since"] else data.shop_now().date(), max_value=data.shop_now().date(),
                             key=f"l_since_{cust['id']}", format="MM/DD/YYYY")
        b1, b2 = _buttons()
        b2.button("Cancel", key="cancel_loyalty", on_click=_close_loyalty, use_container_width=True)
        if b1.button("Save enrollment", key="l_save", use_container_width=True):
            cust["loyalty"] = enrolled == "Enrolled"
            cust["since"] = since.isoformat() if cust["loyalty"] else None
            data.commit()
            _close_loyalty()
            st.session_state.flash = f"{cust['first']} {cust['last']}: {enrolled.lower()}."
            st.rerun()
        st.markdown('<div class="mm-note">Loyalty discounts are entered on the customer\'s invoices.</div>', unsafe_allow_html=True)


def _since(c: dict) -> str:
    return date.fromisoformat(c["since"]).strftime("%b %d, %Y") if c["since"] else "—"


def _customer_detail(c: dict) -> None:
    appts = [a for a in db()["appointments"] if a["customer"] == c["id"]]
    jobs = [r for r in db()["repairs"] if r["customer"] == c["id"]]
    invs = [i for i in db()["invoices"] if i["customer"] == c["id"]]
    with card("a_detail"):
        h1, h2 = st.columns([3, 1], vertical_alignment="center")
        h1.markdown(f'<div class="mm-h2">{esc(c["first"])} {esc(c["last"])} · {c["id"]}</div>'
                    f'<div class="mm-muted">{esc(c["email"])} · {esc(c["phone"] or "no phone")} · {esc(c["street"])} {esc(c["city"])}</div>', unsafe_allow_html=True)
        h2.button("Close", key="cancel_acct", on_click=lambda: st.session_state.sel.pop("acct", None), use_container_width=True)
        a, b, c3 = st.columns(3)
        with a:
            stat_link("acct_appts", str(len(appts)), "Appointments", f"{sum(x['status'] == 'Pending' for x in appts)} pending", _open, ("o_queue",),
                      {"q_status": "All", "q_search": f"{c['first']} {c['last']}"})
        with b:
            stat_link("acct_jobs", str(sum(not data.archived(r) for r in jobs)), "Active repairs", f"{sum(data.archived(r) for r in jobs)} completed",
                      _open, ("o_jobs",), {"j_view": "History" if jobs and all(data.archived(r) for r in jobs) else "Active jobs", "j_filter": None,
                                           "j_hist_customer": f"{c['first']} {c['last']}"})
        with c3:
            stat_link("acct_inv", money(sum(total(i) for i in invs if i["status"] == "Unpaid")), "Unpaid balance", f"{len(invs)} invoices",
                      _open, ("o_invreg",), {"r_filter": "All", "r_customer": f"{c['first']} {c['last']}", "r_month": "All months"})
        if c.get("reset_requested"):
            st.button(f"{c['first']} asked for a password reset · review", key="ghost_acct_reset", on_click=nav.go, args=("o_resets",),
                      kwargs={"reset_cust": c["id"]}, icon=":material/lock_reset:")
        st.markdown('<div class="mm-label">VEHICLES</div>', unsafe_allow_html=True)
        table(["VEHICLE", "PLATE", "VIN", "COLOR"],
              [[esc(data.vehicle_label(v)), esc(v["plate"]), esc(v["vin"] or "—"), esc(v["color"] or "—")] for v in data.vehicles_of(c["id"])])


def customer_accounts():
    nav.owner_header("o_accounts")
    custs = db()["customers"]
    section_head("CUSTOMER MANAGEMENT", "Customer Accounts", "Customer records and password-reset requests.")
    with card("a_list"):
        f1, f2 = st.columns([2, 1])
        q = f1.text_input("Search customers", placeholder="Name, username or email", key="a_search").strip().lower()
        loy = _filter_select("Loyalty", ["All customers", "Enrolled", "Not enrolled"], "a_loyalty", container=f2)
        rows = [c for c in custs if (not q or q in f"{c['first']} {c['last']} {c['username']} {c['email']}".lower())
                and (loy == "All customers" or c["loyalty"] == (loy == "Enrolled"))]
        sel = st.session_state.sel.get("acct")
        st.markdown('<div class="mm-rowhint">Select a customer to see their vehicles, visits and invoices.</div>', unsafe_allow_html=True)
        if rows:
            action_table("accts", ["CUSTOMER ID", "USERNAME", "CUSTOMER NAME", "EMAIL", "PHONE", "LOYALTY"],
                         [[c["id"], esc(c["username"]), f'{esc(c["first"])} {esc(c["last"])}', esc(c["email"]), esc(c["phone"]),
                           "Enrolled" if c["loyalty"] else "Not enrolled"] for c in rows],
                         [0.9, 1, 1.1, 1.6, 1.1, 0.9], "Show details of", [(_select, (), {"acct": c["id"]}) for c in rows], selected=sel)
        else:
            st.markdown('<div class="mm-muted">No customers match.</div>', unsafe_allow_html=True)
    cust = next((c for c in custs if c["id"] == st.session_state.sel.get("acct")), None)
    if cust:
        _customer_detail(cust)
    pend = [c for c in custs if c["reset_requested"]]
    if pend:
        with card("a_reset_note"):
            h1, h2 = st.columns([3, 1], vertical_alignment="center")
            h1.markdown(f'<div class="mm-h3">{len(pend)} password-reset request{"s" if len(pend) > 1 else ""} waiting</div>'
                        '<div class="mm-rowhint">Verify the customer, then issue a one-time code on the Password Resets page.</div>', unsafe_allow_html=True)
            h2.button("Review requests", key="a_to_resets", on_click=nav.go, args=("o_resets",), use_container_width=True, icon=":material/lock_reset:")


# ───────────────────────────── Password resets ─────────────────────────────
def _active_codes():
    now = clock.time()
    return [c for c in db()["customers"] if c.get("reset_hash") and c.get("reset_until", 0) > now]


def _issue_code(cid: str) -> None:
    c = data.customer_by_id(cid)
    code = secrets.token_urlsafe(9)
    c.update(reset_hash=hashlib.sha256(code.encode()).hexdigest(), reset_until=clock.time() + 1800,
             reset_requested=False, reset_handled_by=data.ADMIN["id"])
    data.commit()
    st.session_state.issued_code = (cid, code, (data.shop_now() + __import__("datetime").timedelta(minutes=30)).strftime("%I:%M %p").lstrip("0"))
    st.session_state.sel.pop("reset_cust", None)


def _dismiss_request(cid: str) -> None:
    c = data.customer_by_id(cid)
    c["reset_requested"] = False
    data.commit()
    st.session_state.sel.pop("reset_cust", None)
    st.session_state.flash = f"Request from {c['first']} {c['last']} dismissed."


def _revoke_code(cid: str) -> None:
    c = data.customer_by_id(cid)
    c.pop("reset_hash", None)
    c.pop("reset_until", None)
    data.commit()
    st.session_state.flash = f"Code for {c['first']} {c['last']} cancelled."


def password_resets():
    nav.owner_header("o_resets")
    custs = db()["customers"]
    waiting = [c for c in custs if c.get("reset_requested")]
    active = _active_codes()
    section_head("ACCOUNT SECURITY", "Password Resets",
                 "Customers who forgot their password ask for a code. Confirm it's really them, then give them a one-time code (valid 30 minutes).")
    issued = st.session_state.pop("issued_code", None)
    if issued:
        c = data.customer_by_id(issued[0])
        with card("r_issued"):
            st.markdown(f'<div class="mm-label-teal">CODE READY FOR {esc(c["first"]).upper()} {esc(c["last"]).upper()}</div>'
                        f'<div class="mm-h2">Read this code to {esc(c["first"])} or hand it over in person</div>'
                        f'<div class="mm-rowhint">It works once and expires at {issued[2]}. It won\'t be shown again.</div>', unsafe_allow_html=True)
            st.code(issued[1], language=None)
            st.markdown(f'<div class="mm-muted">{esc(c["first"])} enters it at <b>Sign in → Forgot password? → I have a recovery code</b>, '
                        'then chooses a new password.</div>', unsafe_allow_html=True)
    cols = st.columns(2)
    with cols[0]:
        theme.stat(str(len(waiting)), "Waiting for you", "requests to verify")
    with cols[1]:
        theme.stat(str(len(active)), "Active codes", "issued, not used yet")
    sel = st.session_state.sel.get("reset_cust")
    with card("r_waiting"):
        _title_row("Requests waiting", "Select a request to verify the customer and issue a code.")
        if waiting:
            action_table("resets", ["CUSTOMER", "USERNAME", "PHONE", "REQUESTED"],
                         [[c["id"], esc(c["username"]), esc(c["phone"] or "—"), esc(c.get("reset_date", "—"))] for c in waiting],
                         [1, 1.2, 1.2, 1.2], "Verify", [(_select, (), {"reset_cust": c["id"]}) for c in waiting], selected=sel)
        else:
            st.markdown('<div class="mm-muted">No requests waiting. New requests appear here and on the Overview page.</div>', unsafe_allow_html=True)
    c = next((x for x in waiting if x["id"] == sel), None)
    if c:
        with card("r_verify"):
            st.markdown(f'<div class="mm-h2">Verify {esc(c["first"])} {esc(c["last"])} ({c["id"]})</div>', unsafe_allow_html=True)
            theme.kv([("Username", esc(c["username"])), ("Phone on file", esc(c["phone"] or "—")), ("Email on file", esc(c["email"])),
                      ("Address on file", esc(f'{c["street"]} {c["city"]} {c["postal"]}'.strip() or "—")),
                      ("Vehicles", esc(", ".join(f'{v["make"]} {v["model"]} ({v["plate"]})' for v in data.vehicles_of(c["id"])) or "—"))], layout="rows")
            ok = st.checkbox(f"I confirmed this is {c['first']} (called the phone on file, or checked ID in person).", key=f"r_ok_{c['id']}")
            b1, b2, b3 = st.columns([1.3, 1.1, 1])
            b1.button("Issue one-time code", key="r_issue", on_click=_issue_code, args=(c["id"],), disabled=not ok or PREVIEW_MODE,
                      use_container_width=True, icon=":material/key:")
            b2.button("Dismiss request", key="ghost_r_dismiss", on_click=_dismiss_request, args=(c["id"],), use_container_width=True)
            b3.button("Cancel", key="cancel_r", on_click=lambda: st.session_state.sel.pop("reset_cust", None), use_container_width=True)
            if not ok:
                st.caption("Tick the box after you've confirmed who you're talking to.")
    if active:
        with card("r_active"):
            _title_row("Active codes", "Select one to cancel it (for example, if it was given to the wrong person).")
            now = clock.time()
            action_table("rcodes", ["CUSTOMER", "USERNAME", "EXPIRES IN"],
                         [[c["id"], esc(c["username"]), f'{int((c["reset_until"] - now) // 60)} min'] for c in active], [1, 1.2, 1],
                         "Cancel code for", [(_revoke_code, (c["id"],), {}) for c in active])


def _title_row(title: str, hint: str) -> None:
    st.markdown(f'<div class="mm-h2" style="font-size:26px">{title}</div><div class="mm-rowhint">{hint}</div>', unsafe_allow_html=True)


# ───────────────────────────── Reports ─────────────────────────────
def reports():
    import analytics
    analytics.reports()
