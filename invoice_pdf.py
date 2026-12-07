"""Builds a printable PDF invoice in the Motor Mate colors (reportlab, built-in fonts)."""
from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

GRAPHITE = HexColor("#14232e")
TEXT = HexColor("#20313b")
MUTED = HexColor("#6b7c88")
TEAL = HexColor("#00796f")
TEAL_TEXT = HexColor("#008f85")
TEAL_BRIGHT = HexColor("#00b8a9")
GOLD = HexColor("#e6b566")
LINE = HexColor("#dde5e9")
ROW = HexColor("#f7f9fa")


def _money(x: float) -> str:
    return f"${x:,.2f}"


def build_invoice_pdf(inv: dict, customer: dict | None, repair: dict | None, parts: list[dict]) -> bytes:
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=letter)
    W, H = letter
    M = 54  # page margin
    c.setTitle(f"Invoice {inv['id']} - Jack's Auto Repair")
    c.setAuthor("Motor Mate")

    # ── Header band ──
    c.setFillColor(GRAPHITE)
    c.rect(0, H - 118, W, 118, stroke=0, fill=1)
    c.setFont("Helvetica-Bold", 24)
    c.setFillColor(HexColor("#ffffff"))
    c.drawString(M, H - 58, "MOTOR")
    c.setFillColor(TEAL_BRIGHT)
    c.drawString(M + c.stringWidth("MOTOR ", "Helvetica-Bold", 24), H - 58, "MATE")
    c.setFillColor(GOLD)
    c.setFont("Helvetica-Bold", 9)
    c.drawString(M, H - 78, "JACK'S AUTO REPAIR  /  MOUNT PLEASANT, MICHIGAN")
    c.setFillColor(HexColor("#ffffff"))
    c.setFont("Helvetica-Bold", 22)
    c.drawRightString(W - M, H - 58, "INVOICE")
    c.setFont("Helvetica", 11)
    c.drawRightString(W - M, H - 78, inv["id"])

    # ── Status pill ──
    paid = inv["status"] == "Paid"
    label = inv["status"].upper()
    pw = c.stringWidth(label, "Helvetica-Bold", 9) + 22
    c.setFillColor(HexColor("#e6f5ec") if paid else HexColor("#fef1d6"))
    c.roundRect(W - M - pw, H - 150, pw, 20, 10, stroke=0, fill=1)
    c.setFillColor(HexColor("#157347") if paid else HexColor("#93630b"))
    c.setFont("Helvetica-Bold", 9)
    c.drawCentredString(W - M - pw / 2, H - 143.5, label)

    # ── Three info columns ──
    def block(x, y, title, lines):
        c.setFillColor(TEAL_TEXT)
        c.setFont("Helvetica-Bold", 8.5)
        c.drawString(x, y, title)
        c.setFillColor(TEXT)
        for n, (txt, bold) in enumerate(lines):
            c.setFont("Helvetica-Bold" if bold else "Helvetica", 10)
            c.drawString(x, y - 16 - n * 14, txt)

    y0 = H - 180
    if customer:
        bill = [(f"{customer['first']} {customer['last']}", True), (customer["email"], False), (customer["phone"], False),
                (customer["street"], False), (f"{customer['city']}, MI {customer['postal']}", False)]
    else:
        bill = [("Customer on file", True)]
    block(M, y0, "BILL TO", bill)
    block(M + 190, y0, "INVOICE DETAILS", [(f"Invoice date: {inv['date_long']}", False), (f"Repair job: {inv['job']}", False),
                                           (f"Service: {inv['service_name']}", False), (f"Customer ID: {inv.get('customer', '-')}", False)])
    plate = repair["plate"] if repair else ""
    block(M + 380, y0, "VEHICLE", [(inv["vehicle"], True)] + ([(f"Plate {plate}", False)] if plate else []))

    # ── Line items ──
    y = H - 300
    c.setFillColor(ROW)
    c.roundRect(M, y - 6, W - 2 * M, 24, 6, stroke=0, fill=1)
    c.setFillColor(MUTED)
    c.setFont("Helvetica-Bold", 8.5)
    c.drawString(M + 12, y + 2, "DESCRIPTION")
    c.drawString(M + 300, y + 2, "QTY")
    c.drawRightString(W - M - 12, y + 2, "AMOUNT")
    y -= 30

    def item(desc, qty, amount, sub=""):
        nonlocal y
        if y < 240:
            c.showPage()
            y = H - 65
        c.setFillColor(TEXT)
        c.setFont("Helvetica", 10.5)
        c.drawString(M + 12, y, desc)
        c.drawString(M + 300, y, qty)
        c.drawRightString(W - M - 12, y, amount)
        if sub:
            c.setFillColor(MUTED)
            c.setFont("Helvetica", 8.5)
            c.drawString(M + 12, y - 13, sub)
            y -= 13
        y -= 14
        c.setStrokeColor(LINE)
        c.setLineWidth(0.6)
        c.line(M, y, W - M, y)
        y -= 20

    if inv.get("service_lines"):
        for line in inv["service_lines"]:
            item(line["name"][:45], str(line["qty"]), _money(line["qty"] * line["labor"]), line["note"][:75])
    else:
        item(f"Service charge - {inv['service_name']}", "1", _money(inv["service"]), "Service and labor")
    part_note = ", ".join(f"{p['name']} x{p['qty']}" for p in parts) if parts else "No parts used"
    item("Parts charge", str(sum(p["qty"] for p in parts)) if parts else "-", _money(inv["parts"]), part_note)

    # ── Totals ──
    sub = inv["service"] + inv["parts"]
    tot = sub - inv["discount"] + inv["tax"]
    x_l, x_r = W - M - 230, W - M - 12
    y -= 4
    for label_, val in [("Subtotal", _money(sub)), ("Discount", f"- {_money(inv['discount'])}"), ("Tax", _money(inv["tax"]))]:
        c.setFillColor(MUTED)
        c.setFont("Helvetica", 10)
        c.drawString(x_l, y, label_)
        c.setFillColor(TEXT)
        c.setFont("Helvetica-Bold", 10)
        c.drawRightString(x_r, y, val)
        y -= 20
    c.setStrokeColor(LINE)
    c.line(x_l, y + 8, W - M, y + 8)
    y -= 14
    c.setFillColor(TEXT)
    c.setFont("Helvetica-Bold", 11)
    c.drawString(x_l, y, "TOTAL AMOUNT")
    c.setFillColor(TEAL_TEXT)
    c.setFont("Helvetica-Bold", 18)
    c.drawRightString(x_r, y - 2, _money(tot))

    # ── Footer ──
    c.setStrokeColor(LINE)
    c.line(M, 96, W - M, 96)
    c.setFillColor(MUTED)
    c.setFont("Helvetica", 9)
    c.drawString(M, 78, "Total = Subtotal - Discount + Tax")
    c.drawString(M, 64, "Thank you for choosing Jack's Auto Repair.")
    c.setFillColor(TEAL)
    c.setFont("Helvetica-Bold", 9)
    c.drawRightString(W - M, 64, "Powered by Motor Mate")

    c.showPage()
    c.save()
    return buf.getvalue()
