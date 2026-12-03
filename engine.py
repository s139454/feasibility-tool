"""
engine.py - Techno-economic calculation engine (no UI, no AI).

All economic results in the tool come from this module only. The AI layer
never produces numbers; it only reads results produced here.

Method summary (see README / report for references):
  * CAPEX  : factored estimate from delivered purchased-equipment cost (PEC)
             using Peters, Timmerhaus & West (2003), Table 6-9 ratio factors.
  * OPEX   : variable (per unit of product) + fixed (per year) costs.
  * Taxes  : Oman CIT on taxable profit with location tax holiday and 5-year
             loss carry-forward; VAT treated as pass-through (recoverable) or
             capitalised when not recoverable; customs duty on imported
             equipment/raw materials unless exempt.
  * Cash flow: annual, end-of-year convention, t = 0 is first construction year.
  * KPIs   : TCI, NPV, IRR, equity IRR, ROI, simple & discounted payback,
             unit production cost, MSP (NPV = 0), break-even capacity.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import brentq

DATA_DIR = Path(__file__).parent / "data"

# Peters, Timmerhaus & West, Plant Design and Economics for Chemical Engineers,
# 5th ed. (2003), Table 6-9: ratio factors as fraction of delivered PEC.
PTW_FACTORS = {
    "Solid processing": {
        "installation": 0.45, "instrumentation_controls": 0.18, "piping": 0.16,
        "electrical": 0.10, "buildings": 0.25, "yard_improvements": 0.15,
        "service_facilities": 0.40, "engineering_supervision": 0.33,
        "construction_expenses": 0.39, "legal_expenses": 0.04,
        "contractor_fee": 0.17, "contingency": 0.35},
    "Solid-fluid processing": {
        "installation": 0.39, "instrumentation_controls": 0.26, "piping": 0.31,
        "electrical": 0.10, "buildings": 0.29, "yard_improvements": 0.12,
        "service_facilities": 0.55, "engineering_supervision": 0.32,
        "construction_expenses": 0.34, "legal_expenses": 0.04,
        "contractor_fee": 0.19, "contingency": 0.37},
    "Fluid processing": {
        "installation": 0.47, "instrumentation_controls": 0.36, "piping": 0.68,
        "electrical": 0.11, "buildings": 0.18, "yard_improvements": 0.10,
        "service_facilities": 0.70, "engineering_supervision": 0.33,
        "construction_expenses": 0.41, "legal_expenses": 0.04,
        "contractor_fee": 0.22, "contingency": 0.44},
}
DIRECT_KEYS = ["installation", "instrumentation_controls", "piping", "electrical",
               "buildings", "yard_improvements", "service_facilities"]
INDIRECT_KEYS = ["engineering_supervision", "construction_expenses",
                 "legal_expenses", "contractor_fee", "contingency"]


# --------------------------------------------------------------------------
# Database
# --------------------------------------------------------------------------
def load_database(data_dir: Path | str = DATA_DIR):
    data_dir = Path(data_dir)
    national = pd.read_csv(data_dir / "oman_national_parameters.csv")
    locations = pd.read_csv(data_dir / "oman_locations.csv")
    return national, locations


def national_dict(national: pd.DataFrame) -> dict:
    return {r["key"]: float(r["value"]) for _, r in national.iterrows()}


def location_dict(locations: pd.DataFrame, name: str) -> dict:
    row = locations[locations["location"] == name]
    if row.empty:
        raise KeyError(f"Location '{name}' not found in database")
    return row.iloc[0].to_dict()


# --------------------------------------------------------------------------
# Modifiers used by sensitivity / scenario / Monte-Carlo analysis
# --------------------------------------------------------------------------
DEFAULT_MODS = {
    "price": 1.0,        # product & by-product selling price multiplier
    "capex": 1.0,        # PEC (hence FCI) multiplier
    "raw": 1.0,          # raw-material price multiplier
    "util": 1.0,         # capacity utilisation multiplier (capped at 1.0 absolute)
    "electricity": 1.0,  # electricity tariff multiplier
    "gas": 1.0,          # natural gas price multiplier
    "labour": 1.0,       # labour cost multiplier
    "fixed": 1.0,        # other fixed cost multiplier (maintenance, insurance, overhead, rent)
    "discount": 1.0,     # discount-rate multiplier
    "interest": 1.0,     # loan interest-rate multiplier
}


@dataclass
class Result:
    inputs: dict
    location: dict
    capex: dict
    opex_ss: dict
    kpi: dict
    cashflow: pd.DataFrame
    assumptions: list = field(default_factory=list)


# --------------------------------------------------------------------------
# Financial helpers
# --------------------------------------------------------------------------
def npv(rate: float, cfs) -> float:
    return float(sum(cf / (1 + rate) ** t for t, cf in enumerate(cfs)))


def irr(cfs):
    cfs = list(cfs)
    if not (min(cfs) < 0 < max(cfs)):
        return None
    f = lambda r: npv(r, cfs)
    grid = [-0.95, -0.5, -0.2, 0.0, 0.05, 0.1, 0.2, 0.35, 0.5, 1.0, 2.0, 5.0, 10.0]
    vals = [f(r) for r in grid]
    for i in range(len(grid) - 1):
        if vals[i] == 0:
            return grid[i]
        if vals[i] * vals[i + 1] < 0:
            return float(brentq(f, grid[i], grid[i + 1], xtol=1e-10))
    return None


def payback(cfs, start_index: int, rate: float | None = None):
    """Years after start of operation until cumulative (discounted) CF >= 0."""
    cum = 0.0
    prev = 0.0
    for t, cf in enumerate(cfs):
        v = cf / (1 + rate) ** t if rate is not None else cf
        prev, cum = cum, cum + v
        if t >= start_index and cum >= 0 and prev < 0:
            frac = -prev / v if v != 0 else 0
            return (t - start_index) + frac
    return None


def annuity_payment(principal, rate, n):
    if n <= 0 or principal <= 0:
        return 0.0
    if rate == 0:
        return principal / n
    return principal * rate / (1 - (1 + rate) ** -n)


# --------------------------------------------------------------------------
# Core model
# --------------------------------------------------------------------------
def compute_capex(inp: dict, loc: dict, nat: dict, mods: dict) -> dict:
    c = inp["capex"]
    pec = c["pec_delivered_omr"] * mods["capex"]
    factors = dict(PTW_FACTORS[c.get("plant_type", "Solid-fluid processing")])
    factors.update(c.get("factor_overrides") or {})
    loc_factor = float(loc.get("construction_cost_factor", 1.0))

    direct_items = {k: pec * factors[k] * loc_factor for k in DIRECT_KEYS}
    direct = pec + sum(direct_items.values())
    indirect_items = {k: pec * factors[k] * loc_factor for k in INDIRECT_KEYS}
    indirect = sum(indirect_items.values())
    fci_base = direct + indirect

    # Customs on imported equipment (CIF approximated by delivered PEC)
    customs_exempt = bool(loc.get("customs_exempt", 0)) or bool(inp["tax"].get("industrial_customs_exemption", True))
    customs_rate = nat["customs_duty_rate"] / 100
    customs = 0.0 if customs_exempt else pec * c.get("pec_imported_fraction", 0.8) * customs_rate

    # Non-recoverable VAT (only if not in zone and not VAT-registered)
    vat_rate = nat["vat_rate"] / 100
    vat_recoverable = bool(loc.get("vat_suspended", 0)) or bool(inp["tax"].get("vat_registered", True))
    # if not recoverable, local VAT and import VAT on all capital items become a cost
    vat_capex = 0.0 if vat_recoverable else fci_base * vat_rate

    startup = fci_base * c.get("startup_cost_fraction", 0.0)
    fci = fci_base + customs + vat_capex + startup
    return {
        "pec": pec, "direct_items": direct_items, "direct": direct,
        "indirect_items": indirect_items, "indirect": indirect,
        "fci_before_taxes": fci_base, "customs_on_equipment": customs,
        "non_recoverable_vat": vat_capex, "startup_costs": startup,
        "fci": fci, "location_construction_factor": loc_factor,
        "factors_used": factors,
    }


def unit_costs(inp: dict, loc: dict, nat: dict, mods: dict) -> dict:
    """Variable cost per unit product and its breakdown (year-1 prices)."""
    o = inp["opex"]
    customs_exempt = bool(loc.get("customs_exempt", 0)) or bool(inp["tax"].get("industrial_customs_exemption", True))
    duty = 0.0 if customs_exempt else nat["customs_duty_rate"] / 100

    trucking = o.get("trucking_rate_override") or nat.get("trucking_rate", 0.02)
    raw = 0.0
    raw_items = {}
    for rm in o.get("raw_materials", []):
        cost = rm["consumption_per_unit"] * rm["price_omr"] * mods["raw"] * (1 + duty * rm.get("imported_fraction", 0))
        # optional extra inland haul from the raw-material source to this location
        haul_km = (rm.get("haul_km_by_location") or {}).get(loc["location"], 0)
        cost += rm["consumption_per_unit"] * haul_km * trucking
        raw_items[rm["name"]] = cost
        raw += cost

    elec_price = (o.get("electricity_price_override") or loc["electricity_omr_kwh"]) * mods["electricity"]
    water_price = o.get("water_price_override") or loc["water_omr_m3"]
    gas_usd = (o.get("gas_price_override_usd") or loc["gas_usd_mmbtu"]) * mods["gas"]
    gas_price = gas_usd / nat["omr_usd_rate"]

    elec = o.get("electricity_kwh_per_unit", 0) * elec_price
    water = o.get("water_m3_per_unit", 0) * water_price
    gas = o.get("gas_mmbtu_per_unit", 0) * gas_price

    logistics = o.get("logistics_base_omr_per_unit", 0) + \
        o.get("tonnes_shipped_per_unit", 1.0) * float(loc.get("distance_to_port_km", 0)) * trucking
    packaging = o.get("packaging_omr_per_unit", 0)
    other = o.get("other_variable_omr_per_unit", 0)

    total = raw + elec + water + gas + logistics + packaging + other
    return {"raw_materials": raw, "raw_items": raw_items, "electricity": elec, "water": water,
            "natural_gas": gas, "logistics": logistics, "packaging": packaging,
            "other_variable": other, "variable_per_unit": total,
            "prices_used": {"electricity_omr_kwh": elec_price, "water_omr_m3": water_price,
                            "gas_usd_mmbtu": gas_usd, "gas_omr_mmbtu": gas_price,
                            "trucking_omr_tkm": trucking}}


def fixed_costs(inp: dict, loc: dict, fci: float, mods: dict) -> dict:
    o = inp["opex"]
    labour = sum(r["count"] * r["annual_salary_omr"] for r in o.get("labour", [])) * mods["labour"]
    labour *= 1 + o.get("labour_oncost_fraction", 0.0)  # social insurance, allowances
    maint = fci * o.get("maintenance_fraction_fci", 0.03) * mods["fixed"]
    insur = fci * o.get("insurance_fraction_fci", 0.01) * mods["fixed"]
    overhead = (labour + maint) * o.get("plant_overhead_fraction", 0.5) * mods["fixed"]
    rent = inp["project"].get("land_area_m2", 0) * float(loc["land_rent_omr_m2_yr"]) * mods["fixed"]
    other = o.get("other_fixed_omr_per_year", 0) * mods["fixed"]
    total = labour + maint + insur + overhead + rent + other
    return {"labour": labour, "maintenance": maint, "insurance": insur,
            "plant_overhead": overhead, "land_rent": rent, "other_fixed": other,
            "fixed_total": total}


def run_model(inputs: dict, national: pd.DataFrame, locations: pd.DataFrame,
              mods: dict | None = None, location_name: str | None = None,
              price_override: float | None = None, quick: bool = False) -> Result:
    m = dict(DEFAULT_MODS)
    if mods:
        m.update(mods)
    inp = copy.deepcopy(inputs)
    nat = national_dict(national)
    loc_name = location_name or inp["project"]["location"]
    loc = location_dict(locations, loc_name)

    p, f, t, rv = inp["project"], inp["finance"], inp["tax"], inp["revenue"]

    # ---------------- CAPEX ----------------
    cap = compute_capex(inp, loc, nat, m)
    fci = cap["fci"]

    # ---------------- OPEX -----------------
    uc = unit_costs(inp, loc, nat, m)
    fx = fixed_costs(inp, loc, fci, m)
    admin_frac = inp["opex"].get("admin_selling_fraction_revenue", 0.0)

    price = (price_override if price_override is not None else rv["price_omr_per_unit"]) * m["price"]
    byprod_per_unit = sum(b["yield_per_unit"] * b["price_omr"] for b in rv.get("byproducts", [])) * m["price"]

    capacity = p["capacity_per_year"]
    util = min(1.0, p["utilization"] * m["util"])
    ramp = p.get("first_year_ramp", 1.0)
    life = int(p["lifetime_years"])
    nc = int(p.get("construction_years", 1))
    split = p.get("construction_split") or [1.0 / nc] * nc
    split = [s / sum(split) for s in split]

    # Working capital
    q_ss = capacity * util
    rev_ss = q_ss * (price + byprod_per_unit)
    opex_ss_total = q_ss * uc["variable_per_unit"] + admin_frac * rev_ss + fx["fixed_total"]
    wc_method = inp["capex"].get("wc_method", "months_opex")
    if wc_method == "pct_fci":
        wc = fci * inp["capex"].get("wc_fraction_fci", 0.15)
    else:
        wc = opex_ss_total * inp["capex"].get("wc_months_opex", 2) / 12
    tci = fci + wc

    # ---------------- Financing ------------
    debt = tci * f.get("debt_fraction", 0.0)
    equity = tci - debt
    i_rate = f.get("interest_rate", 0.07) * m["interest"]
    loan_n = int(f.get("loan_term_years", 10))
    pmt = annuity_payment(debt, i_rate, loan_n)
    r = f.get("discount_rate", 0.10) * m["discount"]

    # ---------------- Tax setup ------------
    tax_rate = (t.get("tax_rate_override") if t.get("tax_rate_override") is not None
                else nat["corporate_tax_rate"]) / 100
    holiday = int(t["tax_holiday_override"]) if t.get("tax_holiday_override") is not None \
        else int(loc.get("tax_holiday_years", 0))
    lcf_years = int(nat.get("loss_carry_forward_years", 5))
    dep_years = int(f.get("depreciation_years", 15))
    dep_base = fci
    salvage_frac = f.get("salvage_fraction", 0.0)
    pe, ce = f.get("price_escalation", 0.0), f.get("cost_escalation", 0.0)

    rows = []
    debt_bal = debt
    losses_unlev, losses_lev = [], []   # list of [year_incurred, amount]
    book_value = dep_base

    def apply_losses(taxable, losses, year):
        # expire old losses, then offset
        losses[:] = [l for l in losses if year - l[0] <= lcf_years]
        if taxable <= 0:
            return taxable
        for l in losses:
            use = min(l[1], taxable)
            l[1] -= use
            taxable -= use
            if taxable <= 0:
                break
        losses[:] = [l for l in losses if l[1] > 1e-9]
        return taxable

    total_years = nc + life
    for k in range(total_years):
        row = {"year": k}
        if k < nc:
            capex_t = fci * split[k]
            wc_t = wc if k == nc - 1 else 0.0
            row.update(phase="Construction", utilization=0.0, production=0.0, revenue=0.0,
                       variable_cost=0.0, fixed_cost=0.0, opex=0.0, ebitda=0.0,
                       depreciation=0.0, ebit=0.0, interest=0.0, principal=0.0,
                       tax=0.0, net_profit=0.0, capex=capex_t, working_capital=wc_t,
                       project_cf=-(capex_t + wc_t))
            draw = debt if k == nc - 1 else 0.0
            row["equity_cf"] = -(capex_t + wc_t) + draw
            rows.append(row)
            continue

        y = k - nc + 1   # operating year 1..life
        u = util * (ramp if y == 1 else 1.0)
        q = capacity * u
        ep, ec = (1 + pe) ** (y - 1), (1 + ce) ** (y - 1)
        revenue = q * (price + byprod_per_unit) * ep
        var_cost = q * uc["variable_per_unit"] * ec + admin_frac * revenue
        fixed = fx["fixed_total"] * ec
        opex = var_cost + fixed
        ebitda = revenue - opex
        dep = dep_base / dep_years if y <= dep_years else 0.0
        book_value -= dep
        ebit = ebitda - dep

        interest = debt_bal * i_rate if debt_bal > 0 else 0.0
        principal = min(debt_bal, pmt - interest) if debt_bal > 0 else 0.0
        debt_bal -= principal

        terminal = 0.0
        gain = 0.0
        if y == life:
            salvage = dep_base * salvage_frac
            gain = salvage - max(book_value, 0.0)
            terminal = wc + salvage

        exempt = y <= holiday
        # unlevered tax (project view)
        tx_u = ebit + gain
        if exempt:
            tax_u = 0.0
        else:
            if tx_u < 0:
                losses_unlev.append([y, -tx_u]); tax_u = 0.0
            else:
                tax_u = apply_losses(tx_u, losses_unlev, y) * tax_rate
        # levered tax (equity / accounting view)
        tx_l = ebit - interest + gain
        if exempt:
            tax_l = 0.0
        else:
            if tx_l < 0:
                losses_lev.append([y, -tx_l]); tax_l = 0.0
            else:
                tax_l = apply_losses(tx_l, losses_lev, y) * tax_rate

        net_profit = ebit - interest + gain - tax_l
        row.update(phase="Operation" + (" (tax holiday)" if exempt else ""), utilization=u,
                   production=q, revenue=revenue, variable_cost=var_cost, fixed_cost=fixed,
                   opex=opex, ebitda=ebitda, depreciation=dep, ebit=ebit,
                   interest=interest, principal=principal, tax=tax_l,
                   net_profit=net_profit, capex=0.0, working_capital=-wc if y == life else 0.0,
                   project_cf=ebitda - tax_u + terminal,
                   equity_cf=ebitda - interest - principal - tax_l + terminal)
        rows.append(row)

    cf = pd.DataFrame(rows)
    cf["discount_factor"] = 1 / (1 + r) ** cf["year"]
    cf["discounted_project_cf"] = cf["project_cf"] * cf["discount_factor"]
    cf["cumulative_project_cf"] = cf["project_cf"].cumsum()
    cf["cumulative_discounted_cf"] = cf["discounted_project_cf"].cumsum()

    proj = cf["project_cf"].tolist()
    eq = cf["equity_cf"].tolist()
    kpi = {"NPV": npv(r, proj), "IRR": irr(proj), "TCI": tci, "FCI": fci,
           "working_capital": wc, "debt": debt, "equity": equity, "discount_rate": r}
    if quick:
        return Result(inp, loc, cap, {}, kpi, cf)

    op = cf[cf["year"] >= nc]
    var_unit_eff = uc["variable_per_unit"] + admin_frac * (price + byprod_per_unit)
    dep_ss = dep_base / dep_years
    fixed_total = fx["fixed_total"]
    unit_cash = (q_ss * var_unit_eff + fixed_total) / q_ss
    unit_total = unit_cash + dep_ss / q_ss
    margin = (price + byprod_per_unit) - var_unit_eff
    be_q = (fixed_total + dep_ss) / margin if margin > 0 else math.inf

    kpi.update({
        "equity_IRR": irr(eq),
        "equity_NPV": npv(r, eq),
        "annual_revenue_ss": rev_ss,
        "annual_variable_cost_ss": q_ss * var_unit_eff,
        "annual_fixed_cost_ss": fixed_total,
        "annual_opex_ss": q_ss * var_unit_eff + fixed_total,
        "annual_depreciation": dep_ss,
        "production_ss": q_ss,
        "net_profit_avg": float(op["net_profit"].mean()),
        "net_profit_first_full_year": float(op.iloc[min(1, len(op) - 1)]["net_profit"]),
        "ROI": float(op["net_profit"].mean()) / tci,
        "payback_simple": payback(proj, nc),
        "payback_discounted": payback(proj, nc, r),
        "unit_cash_cost": unit_cash,
        "unit_production_cost": unit_total,
        "break_even_production": be_q,
        "break_even_capacity_pct": be_q / capacity * 100 if capacity else None,
        "selling_price": price,
        "byproduct_credit_per_unit": byprod_per_unit,
        "tax_holiday_years": holiday,
        "tax_rate": tax_rate,
    })
    kpi["MSP"] = minimum_selling_price(inputs, national, locations, m, loc_name)

    opex_ss = {"variable_breakdown_per_unit": uc, "fixed_breakdown": fx,
               "admin_selling_fraction": admin_frac}
    assumptions = [
        "End-of-year cash-flow convention; t = 0 is the first construction year.",
        "Prices and costs exclusive of VAT (VAT is a pass-through for a registered business; output VAT on exports is zero-rated).",
        "Straight-line depreciation of the full fixed capital over the depreciation period (simplification of Oman tax depreciation classes).",
        "Loan drawn at end of construction; interest during construction not capitalised; annuity repayment.",
        "Tax losses carried forward for the statutory period; losses arising during a tax-holiday year are not carried forward (conservative).",
        "Working capital recovered and salvage value realised at the end of project life; taxable gain on salvage is taxed.",
        "Land is leased (rent is an operating cost), so no land purchase in TCI.",
    ]
    return Result(inp, loc, cap, opex_ss, kpi, cf, assumptions)


def minimum_selling_price(inputs, national, locations, mods=None, location_name=None):
    """Product price giving project NPV = 0 at the discount rate."""
    m = dict(DEFAULT_MODS)
    if mods:
        m.update(mods)
    m_no_price = dict(m)
    m_no_price["price"] = 1.0
    base = inputs["revenue"]["price_omr_per_unit"] * m["price"]

    def f(pr):
        return run_model(inputs, national, locations, m_no_price, location_name,
                         price_override=pr, quick=True).kpi["NPV"]
    lo, hi = 0.0, max(base, 1.0)
    flo = f(lo)
    if flo > 0:
        return 0.0
    for _ in range(40):
        if f(hi) > 0:
            break
        hi *= 2
    else:
        return None
    return float(brentq(f, lo, hi, xtol=1e-6))


# --------------------------------------------------------------------------
# Analyses
# --------------------------------------------------------------------------
SENS_PARAMS = {
    "Product selling price": "price",
    "Fixed capital (CAPEX)": "capex",
    "Raw-material prices": "raw",
    "Capacity utilisation": "util",
    "Electricity tariff": "electricity",
    "Natural gas price": "gas",
    "Labour cost": "labour",
    "Other fixed costs": "fixed",
    "Discount rate": "discount",
    "Loan interest rate": "interest",
}


def sensitivity_tornado(inputs, national, locations, delta=0.20, metric="NPV"):
    base = run_model(inputs, national, locations, quick=True).kpi[metric]
    out = []
    for label, key in SENS_PARAMS.items():
        lo = run_model(inputs, national, locations, {key: 1 - delta}, quick=True).kpi[metric]
        hi = run_model(inputs, national, locations, {key: 1 + delta}, quick=True).kpi[metric]
        out.append({"parameter": label, "low (-%d%%)" % (delta * 100): lo,
                    "high (+%d%%)" % (delta * 100): hi, "base": base,
                    "swing": abs((hi or 0) - (lo or 0))})
    return pd.DataFrame(out).sort_values("swing", ascending=False).reset_index(drop=True)


def sensitivity_spider(inputs, national, locations, steps=(-0.3, -0.2, -0.1, 0, 0.1, 0.2, 0.3),
                       params=None):
    params = params or ["price", "capex", "raw", "util", "electricity", "labour"]
    inv = {v: k for k, v in SENS_PARAMS.items()}
    rows = []
    for key in params:
        for s in steps:
            k = run_model(inputs, national, locations, {key: 1 + s}, quick=True).kpi
            rows.append({"parameter": inv[key], "change_pct": s * 100, "NPV": k["NPV"],
                         "IRR": k["IRR"]})
    return pd.DataFrame(rows)


DEFAULT_SCENARIOS = {
    "Optimistic": {"price": 1.10, "capex": 0.90, "raw": 0.95, "util": 1.05, "fixed": 0.95},
    "Realistic": {},
    "Pessimistic": {"price": 0.90, "capex": 1.20, "raw": 1.10, "util": 0.85, "fixed": 1.10,
                    "interest": 1.2},
}


def scenario_analysis(inputs, national, locations, scenarios=None):
    scenarios = scenarios or DEFAULT_SCENARIOS
    rows, cfs = [], {}
    for name, mods in scenarios.items():
        res = run_model(inputs, national, locations, mods)
        k = res.kpi
        rows.append({"scenario": name, "TCI": k["TCI"], "NPV": k["NPV"], "IRR": k["IRR"],
                     "ROI": k["ROI"], "payback_simple": k["payback_simple"],
                     "payback_discounted": k["payback_discounted"],
                     "unit_production_cost": k["unit_production_cost"], "MSP": k["MSP"],
                     "assumptions": ", ".join(f"{a}x{b}" for a, b in mods.items()) or "base case"})
        cfs[name] = res.cashflow
    return pd.DataFrame(rows), cfs


def location_comparison(inputs, national, locations):
    rows = []
    for name in locations["location"]:
        res = run_model(inputs, national, locations, location_name=name)
        k = res.kpi
        rows.append({"location": name, "zone_type": res.location["zone_type"],
                     "tax_holiday_years": k["tax_holiday_years"], "TCI": k["TCI"],
                     "NPV": k["NPV"], "IRR": k["IRR"], "ROI": k["ROI"],
                     "payback_simple": k["payback_simple"],
                     "unit_production_cost": k["unit_production_cost"], "MSP": k["MSP"],
                     "land_rent": res.opex_ss["fixed_breakdown"]["land_rent"],
                     "logistics_per_unit": res.opex_ss["variable_breakdown_per_unit"]["logistics"]})
    return pd.DataFrame(rows).sort_values("NPV", ascending=False).reset_index(drop=True)


def monte_carlo(inputs, national, locations, n=500, seed=42, ranges=None):
    """Triangular distributions on key multipliers -> NPV distribution."""
    ranges = ranges or {"price": (0.85, 1.0, 1.10), "capex": (0.90, 1.0, 1.25),
                        "raw": (0.90, 1.0, 1.15), "util": (0.80, 1.0, 1.05)}
    rng = np.random.default_rng(seed)
    samples = {k: rng.triangular(a, b, c, n) for k, (a, b, c) in ranges.items()}
    npvs = []
    for i in range(n):
        mods = {k: float(v[i]) for k, v in samples.items()}
        npvs.append(run_model(inputs, national, locations, mods, quick=True).kpi["NPV"])
    npvs = np.array(npvs)
    return {"npv_samples": npvs, "P_NPV_positive": float((npvs > 0).mean()),
            "P10": float(np.percentile(npvs, 10)), "P50": float(np.percentile(npvs, 50)),
            "P90": float(np.percentile(npvs, 90)), "mean": float(npvs.mean()), "ranges": ranges}


def summary_for_ai(res: Result, tornado=None, scen=None, locs=None, mc=None) -> dict:
    """Compact, JSON-safe digest of computed results for the AI layer."""
    def clean(x):
        if isinstance(x, float) and (math.isinf(x) or math.isnan(x)):
            return None
        return round(x, 4) if isinstance(x, float) else x
    p = res.inputs["project"]
    d = {"project": {k: p.get(k) for k in ["name", "product", "unit", "capacity_per_year",
                                         "utilization", "lifetime_years", "location"]},
         "kpi": {k: clean(v) for k, v in res.kpi.items()},
         "capex_breakdown": {"PEC": res.capex["pec"], "FCI": res.capex["fci"],
                             "customs": res.capex["customs_on_equipment"],
                             "non_recoverable_vat": res.capex["non_recoverable_vat"]},
         "fixed_costs": {k: clean(v) for k, v in res.opex_ss["fixed_breakdown"].items()},
         "variable_cost_per_unit": {k: clean(v) for k, v in res.opex_ss["variable_breakdown_per_unit"].items()
                                    if k not in ("raw_items", "prices_used")}}
    if tornado is not None:
        d["sensitivity_ranking"] = tornado[["parameter", "swing"]].head(6).to_dict("records")
    if scen is not None:
        d["scenarios"] = scen[["scenario", "NPV", "IRR", "payback_simple"]].to_dict("records")
    if locs is not None:
        d["locations"] = locs[["location", "NPV", "IRR", "tax_holiday_years"]].to_dict("records")
    if mc is not None:
        d["monte_carlo"] = {k: mc[k] for k in ["P_NPV_positive", "P10", "P50", "P90"]}
    return d
