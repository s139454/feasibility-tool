"""
report.py - Automated preliminary feasibility report (PDF) using reportlab + matplotlib.
"""
from __future__ import annotations

import io
import re
from datetime import date

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

INK = "#1f2a44"
ACCENT = "#2b6cb0"
NEG = "#c0392b"


def _fig_to_img(fig, width_cm=16):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=160, bbox_inches="tight")
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    ratio = img.imageHeight / img.imageWidth
    img.drawWidth = width_cm * cm
    img.drawHeight = width_cm * cm * ratio
    return img


def _bad(x):
    return x is None or (isinstance(x, float) and x != x)


def _omr(x):
    return "n/a" if _bad(x) else f"{x:,.0f}"


def _pct(x):
    return "n/a" if _bad(x) else f"{x*100:.1f}%"


def _yrs(x):
    return "not reached" if _bad(x) else f"{x:.1f}"


def _table(data, col_widths=None, header=True):
    t = Table(data, colWidths=col_widths, hAlign="LEFT")
    style = [("FONTSIZE", (0, 0), (-1, -1), 8.5),
             ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#c8cdd6")),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
             ("ALIGN", (1, 0), (-1, -1), "RIGHT")]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(INK)),
                  ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
    t.setStyle(TableStyle(style))
    return t


def _md_to_rl(text: str) -> str:
    text = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"(?<!\*)\*(?!\*)(.+?)\*", r"<i>\1</i>", text)
    text = re.sub(r"_(.+?)_", r"<i>\1</i>", text)
    text = re.sub(r"^#+\s*", "", text, flags=re.M)
    return text


def build_report(res, tornado, scen_df, loc_df, mc, interpretation: str,
                 national_df, locations_df) -> bytes:
    k, p, cf = res.kpi, res.inputs["project"], res.cashflow
    unit = p.get("unit", "unit")
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm,
                            topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title="Preliminary Feasibility Assessment")
    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Heading1"], textColor=colors.HexColor(INK), fontSize=16)
    h2 = ParagraphStyle("h2", parent=ss["Heading2"], textColor=colors.HexColor(ACCENT), fontSize=12,
                        spaceBefore=10)
    body = ParagraphStyle("b", parent=ss["BodyText"], fontSize=9, leading=12)
    small = ParagraphStyle("s", parent=body, fontSize=7.5, leading=9.5, textColor=colors.HexColor("#555"))
    el = []

    el += [Paragraph("Preliminary Techno-Economic Feasibility Assessment", h1),
           Paragraph(f"<b>{p.get('name','')}</b> &mdash; {p.get('product','')} &mdash; "
                     f"{res.location['location']} ({res.location['zone_type']})", body),
           Paragraph(f"Generated {date.today().isoformat()} by the AI-Enabled Oman Feasibility Tool. "
                     "Screening-level (Class 4/5) estimate; not a substitute for a detailed feasibility study.",
                     small), Spacer(1, 8)]

    # 1. Project specification
    el.append(Paragraph("1. Project specification", h2))
    spec = [["Parameter", "Value"],
            ["Nameplate capacity", f"{p['capacity_per_year']:,.0f} {unit}/yr"],
            ["Operating hours / utilisation", f"{p.get('operating_hours', 0):,.0f} h/yr / {p['utilization']*100:.0f}%"],
            ["Project life / construction", f"{p['lifetime_years']} yr / {p.get('construction_years',1)} yr"],
            ["Location", res.location["location"]],
            ["Tax holiday applied", f"{k['tax_holiday_years']} yr (CIT {k['tax_rate']*100:.0f}% thereafter)"],
            ["Financing", f"{res.inputs['finance']['debt_fraction']*100:.0f}% debt at "
                          f"{res.inputs['finance']['interest_rate']*100:.1f}%, {res.inputs['finance']['loan_term_years']} yr"],
            ["Discount rate", _pct(k["discount_rate"])]]
    el.append(_table(spec, [7 * cm, 9.4 * cm]))

    # 2. KPIs
    el.append(Paragraph("2. Economic performance indicators (OMR)", h2))
    kp = [["Indicator", "Value"],
          ["Total capital investment (TCI)", _omr(k["TCI"])],
          ["Fixed capital investment (FCI)", _omr(k["FCI"])],
          ["Working capital", _omr(k["working_capital"])],
          ["Annual revenue (steady state)", _omr(k["annual_revenue_ss"])],
          ["Annual variable operating cost", _omr(k["annual_variable_cost_ss"])],
          ["Annual fixed operating cost", _omr(k["annual_fixed_cost_ss"])],
          ["Average annual net profit", _omr(k["net_profit_avg"])],
          [f"Unit production cost (OMR/{unit})", f"{k['unit_production_cost']:,.2f}"],
          [f"Minimum selling price, NPV=0 (OMR/{unit})", "n/a" if k["MSP"] is None else f"{k['MSP']:,.2f}"],
          [f"Selling price used (OMR/{unit})", f"{k['selling_price']:,.2f}"],
          ["Net present value (NPV)", _omr(k["NPV"])],
          ["Internal rate of return (project / equity)", f"{_pct(k['IRR'])} / {_pct(k['equity_IRR'])}"],
          ["Return on investment (ROI)", _pct(k["ROI"])],
          ["Simple / discounted payback (yr from start-up)",
           f"{_yrs(k['payback_simple'])} / {_yrs(k['payback_discounted'])}"],
          ["Break-even production", f"{k['break_even_production']:,.0f} {unit}/yr "
                                    f"({k['break_even_capacity_pct']:.0f}% of capacity)"]]
    el.append(_table(kp, [9 * cm, 7.4 * cm]))

    # Cash flow chart
    fig, ax = plt.subplots(figsize=(8, 3.2))
    cols = [NEG if v < 0 else ACCENT for v in cf["project_cf"]]
    ax.bar(cf["year"], cf["project_cf"] / 1e6, color=cols, label="Annual project cash flow")
    ax.plot(cf["year"], cf["cumulative_project_cf"] / 1e6, color=INK, marker="o", ms=3, label="Cumulative")
    ax.plot(cf["year"], cf["cumulative_discounted_cf"] / 1e6, color="#e67e22", ls="--", label="Cumulative discounted")
    ax.axhline(0, color="#999", lw=0.8)
    ax.set_xlabel("Year"); ax.set_ylabel("OMR million"); ax.legend(fontsize=7, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    el += [Spacer(1, 6), _fig_to_img(fig)]

    # 3. CAPEX / OPEX breakdown
    el.append(Paragraph("3. Capital and operating cost breakdown", h2))
    cap = res.capex
    rows = [["CAPEX item", "OMR"], ["Delivered purchased equipment (PEC)", _omr(cap["pec"])]]
    rows += [[n.replace("_", " ").capitalize(), _omr(v)] for n, v in cap["direct_items"].items()]
    rows += [[n.replace("_", " ").capitalize(), _omr(v)] for n, v in cap["indirect_items"].items()]
    rows += [["Customs duty on equipment", _omr(cap["customs_on_equipment"])],
             ["Non-recoverable VAT", _omr(cap["non_recoverable_vat"])],
             ["Start-up costs", _omr(cap["startup_costs"])],
             ["Fixed capital investment", _omr(cap["fci"])]]
    fx = res.opex_ss["fixed_breakdown"]
    vu = res.opex_ss["variable_breakdown_per_unit"]
    orows = [["OPEX item", "Value"]]
    orows += [[f"{n} (per {unit})", f"{v:,.2f}"] for n, v in vu["raw_items"].items()]
    for n in ["electricity", "water", "natural_gas", "logistics", "packaging", "other_variable"]:
        orows.append([f"{n.replace('_',' ').capitalize()} (per {unit})", f"{vu[n]:,.2f}"])
    for n in ["labour", "maintenance", "insurance", "plant_overhead", "land_rent", "other_fixed"]:
        orows.append([f"{n.replace('_',' ').capitalize()} (per yr)", _omr(fx[n])])
    t = Table([[_table(rows, [5.2 * cm, 2.6 * cm]), _table(orows, [5.6 * cm, 2.6 * cm])]],
              colWidths=[8.1 * cm, 8.4 * cm])
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    el.append(t)

    el.append(PageBreak())
    # 4. Sensitivity
    el.append(Paragraph("4. Sensitivity analysis (NPV, ±20% one-at-a-time)", h2))
    tor = tornado.iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 3.4))
    lo_col, hi_col = tor.columns[1], tor.columns[2]
    base = tor["base"].iloc[0] / 1e6
    ax.barh(tor["parameter"], tor[lo_col] / 1e6 - base, left=base, color=NEG, label="-20%")
    ax.barh(tor["parameter"], tor[hi_col] / 1e6 - base, left=base, color=ACCENT, label="+20%")
    ax.axvline(base, color=INK, lw=1)
    ax.set_xlabel("NPV, OMR million"); ax.legend(fontsize=7, frameon=False)
    ax.tick_params(labelsize=7); ax.spines[["top", "right"]].set_visible(False)
    el.append(_fig_to_img(fig))

    # 5. Scenarios
    el.append(Paragraph("5. Scenario analysis", h2))
    srows = [["Scenario", "TCI", "NPV", "IRR", "Payback (yr)", "Assumptions"]]
    for _, s in scen_df.iterrows():
        srows.append([s["scenario"], _omr(s["TCI"]), _omr(s["NPV"]), _pct(s["IRR"]),
                      _yrs(s["payback_simple"]), Paragraph(s["assumptions"], small)])
    el.append(_table(srows, [2.3 * cm, 2.4 * cm, 2.4 * cm, 1.6 * cm, 2 * cm, 5.7 * cm]))

    # 6. Locations
    el.append(Paragraph("6. Location comparison", h2))
    lrows = [["Location", "Tax holiday", "TCI", "NPV", "IRR", "MSP"]]
    for _, l in loc_df.iterrows():
        lrows.append([l["location"], f"{l['tax_holiday_years']:.0f} yr", _omr(l["TCI"]), _omr(l["NPV"]),
                      _pct(l["IRR"]), "n/a" if _bad(l["MSP"]) else f"{l['MSP']:,.2f}"])
    el.append(_table(lrows, [5.4 * cm, 2 * cm, 2.4 * cm, 2.6 * cm, 1.8 * cm, 2.2 * cm]))
    fig, ax = plt.subplots(figsize=(8, 2.8))
    ax.bar(loc_df["location"], loc_df["NPV"] / 1e6, color=[ACCENT if v > 0 else NEG for v in loc_df["NPV"]])
    ax.set_ylabel("NPV, OMR million"); ax.tick_params(axis="x", labelsize=6.5, rotation=15)
    ax.axhline(0, color="#999", lw=0.8); ax.spines[["top", "right"]].set_visible(False)
    el.append(_fig_to_img(fig, 15))

    # 7. Risk
    if mc:
        el.append(Paragraph("7. Probabilistic risk (Monte Carlo)", h2))
        el.append(Paragraph(
            f"{len(mc['npv_samples'])} simulations with triangular distributions on "
            + ", ".join(f"{a} [{b[0]}, {b[1]}, {b[2]}]" for a, b in mc["ranges"].items())
            + f". Probability NPV &gt; 0: <b>{mc['P_NPV_positive']*100:.0f}%</b>; "
              f"P10 {_omr(mc['P10'])}, P50 {_omr(mc['P50'])}, P90 {_omr(mc['P90'])} OMR.", body))

    # 8. Interpretation
    el.append(Paragraph("8. Interpretation and recommendation", h2))
    for para in interpretation.split("\n"):
        if para.strip():
            el.append(Paragraph(_md_to_rl(para.strip().lstrip("-• ")), body))
    el.append(Paragraph("AI-generated text interprets results computed by the deterministic engine; "
                        "it was not used to calculate any figure and should be verified.", small))

    # 9. Assumptions & sources
    el.append(PageBreak())
    el.append(Paragraph("9. Key assumptions, limitations and data sources", h2))
    for a in res.assumptions:
        el.append(Paragraph("&bull; " + a, body))
    el.append(Spacer(1, 6))
    loc_row = locations_df[locations_df["location"] == res.location["location"]].iloc[0]
    el.append(Paragraph(f"<b>Location data ({loc_row['location']}):</b> land rent - {loc_row['source_land_rent']}; "
                        f"incentives - {loc_row['source_incentives']}. Notes: {loc_row['notes']}", small))
    srows = [["Parameter", "Value", "Source", "Status"]]
    for _, r in national_df.iterrows():
        srows.append([Paragraph(r["description"], small), Paragraph(f"{r['value']} {r['unit']}", small),
                      Paragraph(f"{r['source']} ({r['source_date']})", small),
                      Paragraph(str(r["status"]).replace("_", " "), small)])
    el.append(_table(srows, [4.2 * cm, 2.6 * cm, 7.6 * cm, 2.0 * cm]))

    def _footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(colors.HexColor("#777"))
        canvas.drawString(1.8 * cm, 1 * cm, "Preliminary feasibility screen - Oman industrial projects")
        canvas.drawRightString(A4[0] - 1.8 * cm, 1 * cm, f"Page {doc_.page}")
        canvas.restoreState()

    doc.build(el, onFirstPage=_footer, onLaterPages=_footer)
    return buf.getvalue()
