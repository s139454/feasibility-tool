"""
build_validation.py - Independent verification of the Python engine in Excel.

For each case study this script writes an Excel sheet that re-builds the
project-level economics from the RAW INPUTS using native spreadsheet formulas
(SUM, NPV, IRR, MAX ...). No Python result is used inside the Excel model.
A 'Comparison' sheet then lists the Python engine result next to the Excel
formula result. A second copy of each model is evaluated at the Python
minimum selling price (MSP) to confirm that Excel gives NPV ~ 0 there.

Run:  python validation/build_validation.py
Then open validation/Validation_Excel.xlsx (Excel/LibreOffice recalculates).
Scope: project (unlevered) cash flows. Tax-loss carry-forward is not modelled in
Excel; the script asserts that no taxable-year loss occurs for the cases checked.
"""
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter as L

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import engine as E  # noqa: E402
from case_studies import CASES  # noqa: E402

BLUE = Font(color="0000FF")
BOLD = Font(bold=True)
HEAD = PatternFill("solid", fgColor="DDE6F2")


def build_sheet(wb, title, inp, nat, loc_row, price_value):
    ws = wb.create_sheet(title)
    ws.column_dimensions["A"].width = 46
    ws.column_dimensions["B"].width = 16
    p, cx, o, rv, fi = inp["project"], inp["capex"], inp["opex"], inp["revenue"], inp["finance"]
    factors = dict(E.PTW_FACTORS[cx["plant_type"]])
    factors.update(cx.get("factor_overrides") or {})
    r = 1
    cells = {}

    def put(label, value, name=None, fmt=None, inp_style=False):
        nonlocal r
        ws.cell(r, 1, label)
        c = ws.cell(r, 2, value)
        if inp_style:
            c.font = BLUE
        if fmt:
            c.number_format = fmt
        if name:
            cells[name] = f"$B${r}"
        r += 1
        return f"$B${r-1}"

    def head(t):
        nonlocal r
        ws.cell(r, 1, t).font = BOLD
        ws.cell(r, 1).fill = HEAD
        r += 1

    head(f"{p['name']} @ {loc_row['location']}  (blue = raw input)")
    head("Inputs")
    put("Capacity (units/yr)", p["capacity_per_year"], "cap", inp_style=True)
    put("Utilisation", p["utilization"], "util", inp_style=True)
    put("First-year ramp", p.get("first_year_ramp", 1), "ramp", inp_style=True)
    put("Operating life (yr)", p["lifetime_years"], "life", inp_style=True)
    put("Land area (m2)", p.get("land_area_m2", 0), "land", inp_style=True)
    put("Selling price (OMR/unit)", price_value, "price", "#,##0.0000", inp_style=True)
    put("PEC delivered (OMR)", cx["pec_delivered_omr"], "pec", "#,##0", inp_style=True)
    put("Location construction factor", float(loc_row["construction_cost_factor"]), "locf", inp_style=True)
    put("Start-up fraction of FCI", cx.get("startup_cost_fraction", 0), "su", inp_style=True)
    put("Working capital (months of OPEX)", cx.get("wc_months_opex", 2), "wcm", inp_style=True)
    put("Land rent (OMR/m2/yr)", float(loc_row["land_rent_omr_m2_yr"]), "rent", inp_style=True)
    put("Electricity (OMR/kWh)", float(loc_row["electricity_omr_kwh"]), "elp", "0.0000", inp_style=True)
    put("Water (OMR/m3)", float(loc_row["water_omr_m3"]), "wap", inp_style=True)
    put("Gas (USD/MMBtu)", float(loc_row["gas_usd_mmbtu"]), "gap", inp_style=True)
    put("OMR/USD", nat["omr_usd_rate"], "fx", inp_style=True)
    put("Trucking (OMR/t.km)", nat["trucking_rate"], "truck", inp_style=True)
    put("Distance to port (km)", float(loc_row["distance_to_port_km"]), "dist", inp_style=True)
    put("Tax holiday (yr)", int(loc_row["tax_holiday_years"]), "hol", inp_style=True)
    put("CIT rate", nat["corporate_tax_rate"] / 100, "tax", inp_style=True)
    put("Discount rate", fi["discount_rate"], "disc", inp_style=True)
    put("Depreciation period (yr)", fi["depreciation_years"], "depy", inp_style=True)
    put("Salvage fraction of FCI", fi.get("salvage_fraction", 0), "salv", inp_style=True)

    head("Capital cost (Peters, Timmerhaus & West Table 6-9 factors)")
    f_cells = [put(f"factor: {k_}", v, inp_style=True) for k_, v in factors.items()]
    put("Sum of factors", f"=SUM({f_cells[0]}:{f_cells[-1]})", "sumf")
    put("FCI before start-up", f"={cells['pec']}*(1+{cells['sumf']}*{cells['locf']})", "fcib", "#,##0")
    put("Start-up costs", f"={cells['fcib']}*{cells['su']}", "sucost", "#,##0")
    put("FCI", f"={cells['fcib']}+{cells['sucost']}", "fci", "#,##0")

    head("Variable cost per unit")
    rm_cells = []
    for rm in o["raw_materials"]:
        haul = (rm.get("haul_km_by_location") or {}).get(loc_row["location"], 0)
        ws.cell(r, 3, "consumption, price, haul km")
        ws.cell(r, 4, rm["consumption_per_unit"]).font = BLUE
        ws.cell(r, 5, rm["price_omr"]).font = BLUE
        ws.cell(r, 6, haul).font = BLUE
        rm_cells.append(put(f"Raw: {rm['name']}", f"=D{r}*(E{r}+F{r}*{cells['truck']})", fmt="#,##0.0000"))
    put("Electricity", f"={o.get('electricity_kwh_per_unit', 0)}*{cells['elp']}", "el", "#,##0.0000")
    put("Water", f"={o.get('water_m3_per_unit', 0)}*{cells['wap']}", "wa", "#,##0.0000")
    put("Natural gas", f"={o.get('gas_mmbtu_per_unit', 0)}*{cells['gap']}/{cells['fx']}", "ga", "#,##0.0000")
    put("Logistics", f"={o.get('logistics_base_omr_per_unit', 0)}+{o.get('tonnes_shipped_per_unit', 1)}*{cells['dist']}*{cells['truck']}", "lg", "#,##0.0000")
    put("Packaging + other", o.get("packaging_omr_per_unit", 0) + o.get("other_variable_omr_per_unit", 0), "po", inp_style=True)
    put("Variable cost per unit (excl. admin)",
        f"=SUM({rm_cells[0]}:{rm_cells[-1]})+{cells['el']}+{cells['wa']}+{cells['ga']}+{cells['lg']}+{cells['po']}",
        "vc", "#,##0.0000")
    put("Admin & selling (fraction of revenue)", o.get("admin_selling_fraction_revenue", 0), "adm", inp_style=True)
    put("By-product credit per unit", sum(b["yield_per_unit"] * b["price_omr"] for b in rv.get("byproducts", [])),
        "byp", inp_style=True)

    head("Fixed cost per year")
    put("Labour (incl. on-cost)",
        f"=({'+'.join(str(l_['count'])+'*'+str(l_['annual_salary_omr']) for l_ in o['labour'])})*(1+{o.get('labour_oncost_fraction', 0)})",
        "lab", "#,##0")
    put("Maintenance", f"={cells['fci']}*{o.get('maintenance_fraction_fci', 0.03)}", "mt", "#,##0")
    put("Insurance", f"={cells['fci']}*{o.get('insurance_fraction_fci', 0.01)}", "ins", "#,##0")
    put("Plant overhead", f"=({cells['lab']}+{cells['mt']})*{o.get('plant_overhead_fraction', 0.5)}", "ovh", "#,##0")
    put("Land rent", f"={cells['land']}*{cells['rent']}", "rnt", "#,##0")
    put("Other fixed", o.get("other_fixed_omr_per_year", 0), "ofx", inp_style=True)
    put("Fixed cost total", f"=SUM({cells['lab']}:{cells['ofx']})", "fix", "#,##0")

    head("Steady state & capital")
    put("Production (units/yr)", f"={cells['cap']}*{cells['util']}", "q", "#,##0")
    put("Revenue", f"={cells['q']}*({cells['price']}+{cells['byp']})", "rev", "#,##0")
    put("OPEX", f"={cells['q']}*{cells['vc']}+{cells['adm']}*{cells['rev']}+{cells['fix']}", "opex", "#,##0")
    put("Working capital", f"={cells['opex']}*{cells['wcm']}/12", "wc", "#,##0")
    put("TCI", f"={cells['fci']}+{cells['wc']}", "tci", "#,##0")
    put("Depreciation per year", f"={cells['fci']}/{cells['depy']}", "dep", "#,##0")
    put("Unit production cost", f"=({cells['opex']}+{cells['dep']})/{cells['q']}", "upc", "#,##0.0000")
    put("Break-even production",
        f"=({cells['fix']}+{cells['dep']})/(({cells['price']}+{cells['byp']})*(1-{cells['adm']})-{cells['vc']})", "be", "#,##0")

    # ---------------- cash-flow table ----------------
    head("Annual project cash flow")
    nc = p["construction_years"]
    split = p["construction_split"]
    split = [s / sum(split) for s in split]
    years = nc + p["lifetime_years"]
    hdr = ["Year", "Op. year", "Utilisation", "Revenue", "OPEX", "EBITDA", "Depreciation", "EBIT",
           "Salvage gain", "Taxable?", "Tax", "CAPEX + WC", "Terminal", "Project CF", "Cumulative CF"]
    for j, h in enumerate(hdr):
        ws.cell(r, 3 + j, h).font = BOLD
    r0 = r + 1
    col = {h: L(3 + j) for j, h in enumerate(hdr)}
    for i in range(years):
        rr = r0 + i
        ws.cell(rr, 3, i)
        y = i - nc + 1
        if i < nc:
            for h in hdr[1:11]:
                ws[f"{col[h]}{rr}"] = 0
            wc_part = f"+{cells['wc']}" if i == nc - 1 else ""
            ws[f"{col['CAPEX + WC']}{rr}"] = f"={cells['fci']}*{split[i]}{wc_part}"
            ws[f"{col['Terminal']}{rr}"] = 0
        else:
            ws[f"{col['Op. year']}{rr}"] = y
            ws[f"{col['Utilisation']}{rr}"] = f"={cells['util']}*IF({col['Op. year']}{rr}=1,{cells['ramp']},1)"
            ws[f"{col['Revenue']}{rr}"] = f"={cells['cap']}*{col['Utilisation']}{rr}*({cells['price']}+{cells['byp']})"
            ws[f"{col['OPEX']}{rr}"] = (f"={cells['cap']}*{col['Utilisation']}{rr}*{cells['vc']}"
                                       f"+{cells['adm']}*{col['Revenue']}{rr}+{cells['fix']}")
            ws[f"{col['EBITDA']}{rr}"] = f"={col['Revenue']}{rr}-{col['OPEX']}{rr}"
            ws[f"{col['Depreciation']}{rr}"] = f"=IF({col['Op. year']}{rr}<={cells['depy']},{cells['dep']},0)"
            ws[f"{col['EBIT']}{rr}"] = f"={col['EBITDA']}{rr}-{col['Depreciation']}{rr}"
            last = (y == p["lifetime_years"])
            # book value at end = FCI - dep*min(life, depy)
            ws[f"{col['Salvage gain']}{rr}"] = (f"={cells['fci']}*{cells['salv']}-MAX(0,{cells['fci']}-{cells['dep']}*MIN({cells['life']},{cells['depy']}))"
                                               if last else 0)
            ws[f"{col['Taxable?']}{rr}"] = f"=IF({col['Op. year']}{rr}>{cells['hol']},1,0)"
            ws[f"{col['Tax']}{rr}"] = f"={col['Taxable?']}{rr}*MAX(0,{col['EBIT']}{rr}+{col['Salvage gain']}{rr})*{cells['tax']}"
            ws[f"{col['CAPEX + WC']}{rr}"] = 0
            ws[f"{col['Terminal']}{rr}"] = f"={cells['wc']}+{cells['fci']}*{cells['salv']}" if last else 0
        ws[f"{col['Project CF']}{rr}"] = (f"={col['EBITDA']}{rr}-{col['Tax']}{rr}-{col['CAPEX + WC']}{rr}+{col['Terminal']}{rr}")
        ws[f"{col['Cumulative CF']}{rr}"] = (f"={col['Project CF']}{rr}" if i == 0 else
                                             f"={col['Cumulative CF']}{rr-1}+{col['Project CF']}{rr}")
        for h in hdr[3:]:
            ws[f"{col[h]}{rr}"].number_format = "#,##0"
    r1 = r0 + years - 1
    cfc = col["Project CF"]
    r = r1 + 2
    head("Results (Excel native functions)")
    put("NPV  =NPV(r, CF1..CFn) + CF0", f"=NPV({cells['disc']},{cfc}{r0+1}:{cfc}{r1})+{cfc}{r0}", "npv", "#,##0")
    put("IRR  =IRR(CF0..CFn)", f"=IRR({cfc}{r0}:{cfc}{r1})", "irr", "0.000%")
    put("Simple payback (yr after start-up)",
        f"=SUMPRODUCT(--({col['Cumulative CF']}{r0}:{col['Cumulative CF']}{r1}<0))-{nc}"
        f"+(-INDEX({col['Cumulative CF']}{r0}:{col['Cumulative CF']}{r1},SUMPRODUCT(--({col['Cumulative CF']}{r0}:{col['Cumulative CF']}{r1}<0)))"
        f"/INDEX({cfc}{r0}:{cfc}{r1},SUMPRODUCT(--({col['Cumulative CF']}{r0}:{col['Cumulative CF']}{r1}<0))+1))",
        "pb", "0.00")
    for i in range(3, 18):
        ws.column_dimensions[L(i)].width = 13
    return cells


def main():
    nat_df, loc_df = E.load_database()
    nat = E.national_dict(nat_df)
    wb = Workbook()
    cmp_ws = wb.active
    cmp_ws.title = "Comparison"
    cmp_ws.append(["Case", "Indicator", "Python engine", "Excel formula", "Abs. difference", "Rel. difference"])
    for c_ in cmp_ws[1]:
        c_.font = BOLD
        c_.fill = HEAD
    for w, cl in zip([44, 34, 18, 18, 16, 14], "ABCDEF"):
        cmp_ws.column_dimensions[cl].width = w

    for idx, inp in enumerate(CASES.values(), start=1):
        res = E.run_model(inp, nat_df, loc_df)
        cf = res.cashflow
        nc = inp["project"]["construction_years"]
        taxable = cf[(cf.year >= nc) & ~cf.phase.str.contains("holiday")]
        assert (taxable["ebit"] >= 0).all(), "Loss in taxable year - Excel check would need loss carry-forward"
        loc_row = E.location_dict(loc_df, inp["project"]["location"])
        base = build_sheet(wb, f"Case{idx}_base", inp, nat, loc_row, inp["revenue"]["price_omr_per_unit"])
        msp = build_sheet(wb, f"Case{idx}_at_MSP", inp, nat, loc_row, res.kpi["MSP"])
        k = res.kpi
        rows = [("TCI (OMR)", k["TCI"], f"=Case{idx}_base!{base['tci']}"),
                ("FCI (OMR)", k["FCI"], f"=Case{idx}_base!{base['fci']}"),
                ("Working capital (OMR)", k["working_capital"], f"=Case{idx}_base!{base['wc']}"),
                ("Annual revenue, steady state (OMR)", k["annual_revenue_ss"], f"=Case{idx}_base!{base['rev']}"),
                ("Annual OPEX, steady state (OMR)", k["annual_opex_ss"], f"=Case{idx}_base!{base['opex']}"),
                ("Unit production cost (OMR/unit)", k["unit_production_cost"], f"=Case{idx}_base!{base['upc']}"),
                ("Break-even production (units/yr)", k["break_even_production"], f"=Case{idx}_base!{base['be']}"),
                ("NPV (OMR)", k["NPV"], f"=Case{idx}_base!{base['npv']}"),
                ("IRR", k["IRR"], f"=Case{idx}_base!{base['irr']}"),
                ("Simple payback (yr)", k["payback_simple"], f"=Case{idx}_base!{base['pb']}"),
                ("NPV at Python MSP (should be ~0)", 0.0, f"=Case{idx}_at_MSP!{msp['npv']}")]
        for label, py, xl in rows:
            rr = cmp_ws.max_row + 1
            cmp_ws.append([inp["project"]["name"], label, py, xl, f"=ABS(C{rr}-D{rr})",
                           f"=IF(ABS(C{rr})>1,E{rr}/ABS(C{rr}),E{rr})"])
            for cl in "CDE":
                cmp_ws[f"{cl}{rr}"].number_format = "#,##0.0000"
            cmp_ws[f"F{rr}"].number_format = "0.0000%"
    out = Path(__file__).parent / "Validation_Excel.xlsx"
    wb.save(out)
    print("saved", out)


if __name__ == "__main__":
    main()
