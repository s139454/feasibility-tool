"""
app.py - AI-Enabled Techno-Economic Feasibility Assessment Tool for Industrial Projects in Oman
Run:  streamlit run app.py
"""
import copy
import json

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ai
import engine as E
from case_studies import CASES
from report import build_report

st.set_page_config(page_title="Oman Industrial Feasibility Tool", page_icon="🏭", layout="wide")

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
if "nat" not in st.session_state:
    st.session_state.nat, st.session_state.loc = E.load_database()
if "inp" not in st.session_state:
    st.session_state.inp = copy.deepcopy(list(CASES.values())[0])
    st.session_state.ver = 0
for k, v in {"scenarios": copy.deepcopy(E.DEFAULT_SCENARIOS), "interpretation": None,
             "chat": [], "ai_suggestion": None, "ai_scen": None, "scen_ver": 0, "db_ver": 0}.items():
    if k not in st.session_state:
        st.session_state[k] = v

nat_df, loc_df = st.session_state.nat, st.session_state.loc
inp = st.session_state.inp
V = st.session_state.ver


def num(x, default=0.0):
    """Safe float conversion for data-editor cells (None / NaN -> default)."""
    try:
        f = float(x)
        return default if f != f else f
    except (TypeError, ValueError):
        return default


def base_df(name, builder):
    """Stable input frame for a data editor (rebuilt only when a project is (re)loaded)."""
    key = f"_base_{name}_{st.session_state.ver}"
    if key not in st.session_state:
        st.session_state[key] = builder()
    return st.session_state[key]


def load_inputs(new_inp):
    st.session_state.inp = copy.deepcopy(new_inp)
    st.session_state.ver += 1
    st.session_state.interpretation = None
    st.session_state.chat = []


# ----------------------------------------------------------------------------
# Cached computations (keyed on JSON of inputs + database)
# ----------------------------------------------------------------------------
def _key(i):
    return json.dumps(i, sort_keys=True, default=str)


@st.cache_data(show_spinner=False)
def c_run(ikey, nat, loc):
    return E.run_model(json.loads(ikey), nat, loc)


@st.cache_data(show_spinner=False)
def c_tornado(ikey, nat, loc, delta):
    return E.sensitivity_tornado(json.loads(ikey), nat, loc, delta)


@st.cache_data(show_spinner=False)
def c_spider(ikey, nat, loc):
    return E.sensitivity_spider(json.loads(ikey), nat, loc)


@st.cache_data(show_spinner=False)
def c_scen(ikey, nat, loc, skey):
    return E.scenario_analysis(json.loads(ikey), nat, loc, json.loads(skey))


@st.cache_data(show_spinner=False)
def c_locs(ikey, nat, loc):
    return E.location_comparison(json.loads(ikey), nat, loc)


@st.cache_data(show_spinner=False)
def c_mc(ikey, nat, loc, n, rkey):
    return E.monte_carlo(json.loads(ikey), nat, loc, n=n, ranges=json.loads(rkey))


def fmt_omr(x):
    return "n/a" if x is None or x != x else f"OMR {x:,.0f}"


def fmt_m(x):
    return "n/a" if x is None or x != x else f"{x/1e6:,.2f} M"


def fmt_pct(x):
    return "n/a" if x is None or x != x else f"{x*100:.1f}%"


def fmt_yr(x):
    return "not reached" if x is None or x != x else f"{x:.1f} yr"


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    st.title("🏭 Oman Feasibility Tool")
    st.caption("Preliminary techno-economic screening for manufacturing projects in Oman")
    st.subheader("Start from")
    choice = st.selectbox("Template / case study", list(CASES.keys()), key="tmpl")
    if st.button("Load template", use_container_width=True):
        load_inputs(CASES[choice])
        st.rerun()

    up = st.file_uploader("Load saved project (.json)", type="json")
    if up is not None and st.button("Load uploaded project", use_container_width=True):
        load_inputs(json.load(up))
        st.rerun()
    st.download_button("💾 Save current project (.json)", json.dumps(inp, indent=2),
                       file_name="project_inputs.json", use_container_width=True)

    st.subheader("AI settings")
    user_key = st.text_input("Gemini API key (optional)", type="password",
                             help="Free key from Google AI Studio. Leave blank to use the "
                                  "built-in rule-based analyst.")
    ai.MODEL = st.text_input("Gemini model", ai.DEFAULT_MODEL,
                             help="If Google retires this model name, enter a current one from AI Studio.")
    api_key = user_key or ai.get_api_key()
    st.caption("AI status: " + ("✅ Gemini connected" if api_key else "⚙️ rule-based mode (no key)"))

# ----------------------------------------------------------------------------
# Header + live KPIs
# ----------------------------------------------------------------------------
st.title("AI-Enabled Techno-Economic Feasibility Assessment – Oman")
res = c_run(_key(inp), nat_df, loc_df)
k = res.kpi
c = st.columns(6)
c[0].metric("TCI (OMR)", fmt_m(k["TCI"]))
c[1].metric("NPV (OMR)", fmt_m(k["NPV"]))
c[2].metric("Project IRR", fmt_pct(k["IRR"]))
c[3].metric("Payback", fmt_yr(k["payback_simple"]))
c[4].metric(f"MSP (OMR/{inp['project'].get('unit','unit')})",
            "n/a" if k["MSP"] is None else f"{k['MSP']:,.2f}",
            delta=None if k["MSP"] is None else f"{k['selling_price'] - k['MSP']:+,.2f} vs price")
c[5].metric("Break-even", f"{k['break_even_capacity_pct']:.0f}% cap." if k["break_even_capacity_pct"] != float("inf") else "n/a")

tabs = st.tabs(["1 Project", "2 CAPEX", "3 OPEX", "4 Revenue & Finance", "5 Results",
                "6 Sensitivity & Risk", "7 Scenarios", "8 Locations", "9 AI Assistant",
                "10 Report", "11 Oman Database", "Methodology"])

# ----------------------------------------------------------------------------
# 1. Project
# ----------------------------------------------------------------------------
with tabs[0]:
    p = inp["project"]
    a, b = st.columns(2)
    p["name"] = a.text_input("Project name", p["name"], key=f"name{V}")
    p["product"] = a.text_input("Product", p["product"], key=f"prod{V}")
    p["unit"] = a.text_input("Product unit (e.g. t, m3, 1000 units)", p.get("unit", "t"), key=f"unit{V}")
    p["capacity_per_year"] = a.number_input("Nameplate capacity (units/yr)", 1.0, 1e9,
                                            float(p["capacity_per_year"]), step=1000.0, key=f"capy{V}")
    p["operating_hours"] = a.number_input("Operating hours per year", 1000.0, 8760.0,
                                          float(p.get("operating_hours", 8000)), step=100.0, key=f"oh{V}")
    p["utilization"] = a.slider("Capacity utilisation", 0.3, 1.0, float(p["utilization"]), 0.01, key=f"ut{V}")
    p["first_year_ramp"] = a.slider("First-year ramp-up (fraction of normal output)", 0.3, 1.0,
                                    float(p.get("first_year_ramp", 1.0)), 0.05, key=f"ramp{V}")
    locs = list(loc_df["location"])
    p["location"] = b.selectbox("Location", locs, index=locs.index(p["location"]) if p["location"] in locs else 0,
                                key=f"loc{V}")
    p["lifetime_years"] = int(b.number_input("Project operating life (yr)", 5, 40, int(p["lifetime_years"]), key=f"life{V}"))
    p["construction_years"] = int(b.selectbox("Construction period (yr)", [1, 2, 3],
                                              index=[1, 2, 3].index(int(p.get("construction_years", 1))), key=f"cy{V}"))
    if p["construction_years"] > 1:
        default = p.get("construction_split") or [1 / p["construction_years"]] * p["construction_years"]
        if len(default) != p["construction_years"]:
            default = [1 / p["construction_years"]] * p["construction_years"]
        txt = b.text_input("Capital spend split by construction year (comma separated)",
                           ", ".join(f"{x:g}" for x in default), key=f"split{V}")
        try:
            vals = [float(x) for x in txt.split(",")]
            if len(vals) == p["construction_years"] and sum(vals) > 0:
                p["construction_split"] = vals
        except ValueError:
            b.warning("Invalid split - using equal split")
    else:
        p["construction_split"] = [1.0]
    p["land_area_m2"] = b.number_input("Leased land area (m²)", 0.0, 1e8, float(p.get("land_area_m2", 0)),
                                       step=1000.0, key=f"land{V}")
    L = res.location
    b.info(f"**{L['location']}** – {L['zone_type']} ({L['authority']})  \n"
           f"Land rent: {L['land_rent_omr_m2_yr']} OMR/m²/yr · Tax holiday: {int(L['tax_holiday_years'])} yr · "
           f"Customs exempt: {'yes' if L['customs_exempt'] else 'via industrial licence'} · "
           f"VAT suspended: {'yes' if L['vat_suspended'] else 'no'} · Distance to port: {L['distance_to_port_km']} km")
    if isinstance(p.get("basis"), str):
        p["basis"] = st.text_area("Basis / notes for this project", p.get("basis", ""), key=f"basis{V}")
    srcs = [(sec, k_, v_) for sec in ["project", "capex", "opex", "revenue", "finance"]
            for k_, v_ in (inp.get(sec, {}).get("basis") or {}).items()
            if isinstance(inp.get(sec, {}).get("basis"), dict)]
    if srcs:
        with st.expander(f"Data sources for this case ({len(srcs)} items)", expanded=False):
            st.dataframe(pd.DataFrame(srcs, columns=["section", "input", "source / basis"]),
                         hide_index=True, use_container_width=True)
            st.caption("Items marked ASSUMPTION have no public source and should be replaced with quotations.")
    bm = inp.get("benchmark")
    if bm:
        st.info(f"**Benchmark:** {bm['source']}: total investment OMR {bm['total_investment_omr']:,.0f}, "
                f"IRR {bm['IRR']*100:.1f}%. This tool: TCI {fmt_omr(k['TCI'])}, IRR {fmt_pct(k['IRR'])}.")

# ----------------------------------------------------------------------------
# 2. CAPEX
# ----------------------------------------------------------------------------
with tabs[1]:
    cx = inp["capex"]
    a, b = st.columns([1, 1])
    cx["pec_delivered_omr"] = a.number_input("Delivered purchased-equipment cost, PEC (OMR)", 0.0, 1e10,
                                             float(cx["pec_delivered_omr"]), step=50000.0, key=f"pec{V}")
    cx["pec_imported_fraction"] = a.slider("Imported share of equipment", 0.0, 1.0,
                                           float(cx.get("pec_imported_fraction", 0.8)), 0.05, key=f"imp{V}")
    types = list(E.PTW_FACTORS.keys())
    cx["plant_type"] = a.selectbox("Plant type (Peters, Timmerhaus & West Table 6-9)", types,
                                   index=types.index(cx.get("plant_type", types[1])), key=f"pt{V}")
    cx["startup_cost_fraction"] = a.number_input("Start-up costs (fraction of FCI)", 0.0, 0.3,
                                                 float(cx.get("startup_cost_fraction", 0.0)), 0.01, key=f"su{V}")
    cx["wc_method"] = a.radio("Working capital method", ["months_opex", "pct_fci"],
                              index=0 if cx.get("wc_method", "months_opex") == "months_opex" else 1,
                              format_func=lambda s: "Months of operating cost" if s == "months_opex" else "% of FCI",
                              key=f"wcm{V}", horizontal=True)
    if cx["wc_method"] == "months_opex":
        cx["wc_months_opex"] = a.number_input("Working capital (months of OPEX)", 0.0, 12.0,
                                              float(cx.get("wc_months_opex", 2)), 0.5, key=f"wcmo{V}")
    else:
        cx["wc_fraction_fci"] = a.number_input("Working capital (fraction of FCI)", 0.0, 0.5,
                                               float(cx.get("wc_fraction_fci", 0.15)), 0.01, key=f"wcf{V}")
    base_f = E.PTW_FACTORS[cx["plant_type"]]
    ov = cx.get("factor_overrides") or {}
    fdf = base_df("fac_" + cx["plant_type"], lambda: pd.DataFrame(
        [{"item": kk, "default factor": vv, "factor used": ov.get(kk, vv)} for kk, vv in base_f.items()]))
    b.markdown("**Ratio factors (× PEC)** – edit 'factor used' to override")
    ed = b.data_editor(fdf, disabled=["item", "default factor"], hide_index=True,
                       key=f"fac{V}_{cx['plant_type']}", use_container_width=True)
    cx["factor_overrides"] = {r["item"]: num(r["factor used"], r["default factor"]) for _, r in ed.iterrows()
                              if abs(num(r["factor used"], r["default factor"]) - float(r["default factor"])) > 1e-12}
    cap = res.capex
    st.markdown("#### Fixed capital build-up")
    items = {"PEC": cap["pec"], **{kk.replace("_", " "): vv for kk, vv in cap["direct_items"].items()},
             **{kk.replace("_", " "): vv for kk, vv in cap["indirect_items"].items()},
             "customs on equipment": cap["customs_on_equipment"],
             "non-recoverable VAT": cap["non_recoverable_vat"], "start-up": cap["startup_costs"],
             "working capital": k["working_capital"]}
    fig = go.Figure(go.Waterfall(x=list(items.keys()) + ["TCI"], measure=["relative"] * len(items) + ["total"],
                                 y=list(items.values()) + [0]))
    fig.update_layout(height=380, margin=dict(t=10, b=10), yaxis_title="OMR")
    st.plotly_chart(fig, use_container_width=True)
    st.caption(f"Location construction-cost factor applied to installation/indirect items: "
               f"{cap['location_construction_factor']:.2f}. FCI = {fmt_omr(cap['fci'])}; TCI = {fmt_omr(k['TCI'])}.")

# ----------------------------------------------------------------------------
# 3. OPEX
# ----------------------------------------------------------------------------
with tabs[2]:
    o = inp["opex"]
    st.markdown("**Raw materials** (per unit of product)")
    rm_cols = ["name", "unit", "consumption_per_unit", "price_omr", "imported_fraction"]
    rm_df = base_df("rm", lambda: pd.DataFrame([{c_: r.get(c_) for c_ in rm_cols}
                                                for r in o.get("raw_materials", [])], columns=rm_cols))
    if "_haul_orig_" + str(V) not in st.session_state:
        st.session_state["_haul_orig_" + str(V)] = {r["name"]: r.get("haul_km_by_location", {})
                                                    for r in o.get("raw_materials", [])}
    old_haul = st.session_state["_haul_orig_" + str(V)]
    rm_ed = st.data_editor(rm_df, num_rows="dynamic", hide_index=True, key=f"rm{V}", use_container_width=True)
    new_rm = []
    for _, r in rm_ed.dropna(subset=["name"]).iterrows():
        d = {"name": str(r["name"]), "unit": str(r["unit"] or ""),
             "consumption_per_unit": num(r["consumption_per_unit"]), "price_omr": num(r["price_omr"]),
             "imported_fraction": num(r["imported_fraction"])}
        d["haul_km_by_location"] = dict(old_haul.get(d["name"], {}))
        new_rm.append(d)
    with st.expander("Inland haul distance from raw-material source to each location (km)"):
        if new_rm:
            names = tuple(r["name"] for r in new_rm)
            hkey = "haul_" + str(abs(hash(names)))
            hdf = base_df(hkey, lambda: pd.DataFrame(
                {r["name"]: [float(r["haul_km_by_location"].get(l_, 0)) for l_ in loc_df["location"]]
                 for r in new_rm}, index=list(loc_df["location"])))
            hed = st.data_editor(hdf, key=f"{hkey}{V}", use_container_width=True)
            for r in new_rm:
                if r["name"] in hed.columns:
                    r["haul_km_by_location"] = {l_: num(hed.loc[l_, r["name"]]) for l_ in hed.index
                                                if num(hed.loc[l_, r["name"]]) > 0}
    o["raw_materials"] = new_rm

    a, b, c3 = st.columns(3)
    a.markdown("**Utilities (per unit)**")
    o["electricity_kwh_per_unit"] = a.number_input("Electricity (kWh/unit)", 0.0, 1e6, float(o.get("electricity_kwh_per_unit", 0)), key=f"el{V}")
    o["water_m3_per_unit"] = a.number_input("Water (m³/unit)", 0.0, 1e5, float(o.get("water_m3_per_unit", 0)), key=f"wa{V}")
    o["gas_mmbtu_per_unit"] = a.number_input("Natural gas (MMBtu/unit)", 0.0, 1e5, float(o.get("gas_mmbtu_per_unit", 0)), key=f"ga{V}")
    ov_el = a.number_input("Override electricity tariff (OMR/kWh, 0 = database)", 0.0, 1.0,
                           float(o.get("electricity_price_override") or 0), 0.001, format="%.4f", key=f"oel{V}")
    o["electricity_price_override"] = ov_el or None
    ov_g = a.number_input("Override gas price (USD/MMBtu, 0 = database)", 0.0, 50.0,
                          float(o.get("gas_price_override_usd") or 0), 0.1, key=f"ogas{V}")
    o["gas_price_override_usd"] = ov_g or None

    b.markdown("**Other variable costs**")
    o["packaging_omr_per_unit"] = b.number_input("Packaging (OMR/unit)", 0.0, 1e6, float(o.get("packaging_omr_per_unit", 0)), key=f"pk{V}")
    o["logistics_base_omr_per_unit"] = b.number_input("Logistics base cost (OMR/unit)", 0.0, 1e6, float(o.get("logistics_base_omr_per_unit", 0)), key=f"lg{V}")
    o["tonnes_shipped_per_unit"] = b.number_input("Tonnes shipped per unit (for distance-to-port cost)", 0.0, 1e4, float(o.get("tonnes_shipped_per_unit", 1)), key=f"tsu{V}")
    o["other_variable_omr_per_unit"] = b.number_input("Other variable (OMR/unit)", 0.0, 1e6, float(o.get("other_variable_omr_per_unit", 0)), key=f"ov{V}")
    o["admin_selling_fraction_revenue"] = b.number_input("Admin, selling & distribution (fraction of revenue)", 0.0, 0.3, float(o.get("admin_selling_fraction_revenue", 0)), 0.005, key=f"adm{V}")

    c3.markdown("**Fixed costs**")
    o["maintenance_fraction_fci"] = c3.number_input("Maintenance (fraction of FCI/yr)", 0.0, 0.2, float(o.get("maintenance_fraction_fci", 0.03)), 0.005, key=f"mt{V}")
    o["insurance_fraction_fci"] = c3.number_input("Insurance (fraction of FCI/yr)", 0.0, 0.05, float(o.get("insurance_fraction_fci", 0.01)), 0.001, key=f"in{V}")
    o["plant_overhead_fraction"] = c3.number_input("Plant overhead (fraction of labour + maintenance)", 0.0, 1.5, float(o.get("plant_overhead_fraction", 0.5)), 0.05, key=f"po{V}")
    o["labour_oncost_fraction"] = c3.number_input("Labour on-costs (social insurance, allowances; fraction)", 0.0, 1.0, float(o.get("labour_oncost_fraction", 0.0)), 0.01, key=f"lo{V}")
    o["other_fixed_omr_per_year"] = c3.number_input("Other fixed (OMR/yr)", 0.0, 1e9, float(o.get("other_fixed_omr_per_year", 0)), step=10000.0, key=f"of{V}")

    st.markdown("**Manpower**")
    lab = st.data_editor(base_df("lab", lambda: pd.DataFrame(o.get("labour", []), columns=["role", "count", "annual_salary_omr"])),
                         num_rows="dynamic", hide_index=True, key=f"lab{V}", use_container_width=True)
    o["labour"] = [{"role": str(r["role"]), "count": num(r["count"]), "annual_salary_omr": num(r["annual_salary_omr"])}
                   for _, r in lab.dropna(subset=["role"]).iterrows()]

    vu, fx = res.opex_ss["variable_breakdown_per_unit"], res.opex_ss["fixed_breakdown"]
    q1, q2 = st.columns(2)
    vdf = pd.DataFrame({"item": list(vu["raw_items"].keys()) + ["electricity", "water", "natural gas", "logistics", "packaging", "other"],
                        "OMR/unit": list(vu["raw_items"].values()) + [vu["electricity"], vu["water"], vu["natural_gas"], vu["logistics"], vu["packaging"], vu["other_variable"]]})
    q1.plotly_chart(px.pie(vdf, names="item", values="OMR/unit", title="Variable cost per unit", hole=0.45), use_container_width=True)
    fdf2 = pd.DataFrame({"item": [x.replace("_", " ") for x in ["labour", "maintenance", "insurance", "plant_overhead", "land_rent", "other_fixed"]],
                         "OMR/yr": [fx[x] for x in ["labour", "maintenance", "insurance", "plant_overhead", "land_rent", "other_fixed"]]})
    q2.plotly_chart(px.pie(fdf2, names="item", values="OMR/yr", title="Fixed cost per year", hole=0.45), use_container_width=True)
    pu = vu["prices_used"]
    st.caption(f"Prices applied at {inp['project']['location']}: electricity {pu['electricity_omr_kwh']:.4f} OMR/kWh, "
               f"water {pu['water_omr_m3']:.3f} OMR/m³, gas {pu['gas_usd_mmbtu']:.2f} USD/MMBtu, "
               f"trucking {pu['trucking_omr_tkm']:.3f} OMR/t·km. Customs duty applied to imported raw materials only if not exempt.")

# ----------------------------------------------------------------------------
# 4. Revenue & finance
# ----------------------------------------------------------------------------
with tabs[3]:
    rv, fi, tx = inp["revenue"], inp["finance"], inp["tax"]
    a, b, c3 = st.columns(3)
    a.markdown("**Revenue**")
    rv["price_omr_per_unit"] = a.number_input("Product selling price (OMR/unit, ex-VAT)", 0.0, 1e9, float(rv["price_omr_per_unit"]), key=f"pr{V}")
    a.markdown("By-products")
    bp = a.data_editor(base_df("bp", lambda: pd.DataFrame(rv.get("byproducts", []), columns=["name", "yield_per_unit", "price_omr"])),
                       num_rows="dynamic", hide_index=True, key=f"bp{V}")
    rv["byproducts"] = [{"name": str(r["name"]), "yield_per_unit": num(r["yield_per_unit"]), "price_omr": num(r["price_omr"])}
                        for _, r in bp.dropna(subset=["name"]).iterrows()]
    fi["price_escalation"] = a.number_input("Price escalation (%/yr)", -10.0, 20.0, float(fi.get("price_escalation", 0)) * 100, 0.5, key=f"pe{V}") / 100
    fi["cost_escalation"] = a.number_input("Cost escalation (%/yr)", -10.0, 20.0, float(fi.get("cost_escalation", 0)) * 100, 0.5, key=f"ce{V}") / 100

    b.markdown("**Financing**")
    fi["debt_fraction"] = b.slider("Debt share of TCI", 0.0, 0.9, float(fi["debt_fraction"]), 0.05, key=f"df{V}")
    fi["interest_rate"] = b.number_input("Loan interest rate (%)", 0.0, 30.0, float(fi["interest_rate"]) * 100, 0.25, key=f"ir{V}") / 100
    fi["loan_term_years"] = int(b.number_input("Loan term (yr)", 1, 30, int(fi["loan_term_years"]), key=f"lt{V}"))
    fi["discount_rate"] = b.number_input("Discount rate / hurdle (%)", 0.0, 40.0, float(fi["discount_rate"]) * 100, 0.5, key=f"dr{V}") / 100
    b.caption(f"Equity {fmt_omr(k['equity'])} · Debt {fmt_omr(k['debt'])}")

    c3.markdown("**Depreciation & tax**")
    fi["depreciation_years"] = int(c3.number_input("Depreciation period (yr, straight line)", 1, 40, int(fi["depreciation_years"]), key=f"dy{V}"))
    fi["salvage_fraction"] = c3.number_input("Salvage value (fraction of FCI)", 0.0, 0.5, float(fi.get("salvage_fraction", 0)), 0.01, key=f"sv{V}")
    tx["vat_registered"] = c3.checkbox("VAT-registered (input VAT recoverable)", bool(tx.get("vat_registered", True)), key=f"vr{V}")
    tx["industrial_customs_exemption"] = c3.checkbox("Industrial licence customs exemption obtained", bool(tx.get("industrial_customs_exemption", True)), key=f"ice{V}")
    use_th = c3.checkbox("Override location tax holiday", tx.get("tax_holiday_override") is not None, key=f"uth{V}")
    tx["tax_holiday_override"] = int(c3.number_input("Tax holiday (yr)", 0, 40, int(tx["tax_holiday_override"] if tx.get("tax_holiday_override") is not None else res.location["tax_holiday_years"]), key=f"th{V}")) if use_th else None
    use_tr = c3.checkbox("Override CIT rate", tx.get("tax_rate_override") is not None, key=f"utr{V}")
    tx["tax_rate_override"] = c3.number_input("CIT rate (%)", 0.0, 60.0, float(tx["tax_rate_override"] if tx.get("tax_rate_override") is not None else 15), key=f"tr{V}") if use_tr else None
    st.info("VAT handling avoids double counting: prices/costs are entered ex-VAT. If VAT-registered or in a zone with "
            "VAT suspension, VAT is a pass-through. Otherwise 5% VAT on capital items is capitalised. Customs duty "
            "(5% CIF) is added only when no zone/industrial exemption applies. Depreciation is a non-cash tax shield only.")

# recompute after edits
res = c_run(_key(inp), nat_df, loc_df)
k = res.kpi
cf = res.cashflow
unit = inp["project"].get("unit", "unit")

# ----------------------------------------------------------------------------
# 5. Results
# ----------------------------------------------------------------------------
with tabs[4]:
    kp = pd.DataFrame([
        ("Total capital investment (TCI)", fmt_omr(k["TCI"])),
        ("Fixed capital investment (FCI)", fmt_omr(k["FCI"])),
        ("Annual revenue (steady state)", fmt_omr(k["annual_revenue_ss"])),
        ("Annual variable operating cost", fmt_omr(k["annual_variable_cost_ss"])),
        ("Annual fixed operating cost", fmt_omr(k["annual_fixed_cost_ss"])),
        ("Average annual net profit", fmt_omr(k["net_profit_avg"])),
        (f"Unit production cost (OMR/{unit})", f"{k['unit_production_cost']:,.2f}"),
        (f"Unit cash cost (OMR/{unit})", f"{k['unit_cash_cost']:,.2f}"),
        (f"Minimum selling price, NPV = 0 (OMR/{unit})", "n/a" if k["MSP"] is None else f"{k['MSP']:,.2f}"),
        ("Net present value (NPV)", fmt_omr(k["NPV"])),
        ("Project IRR / Equity IRR", f"{fmt_pct(k['IRR'])} / {fmt_pct(k['equity_IRR'])}"),
        ("Return on investment (avg net profit / TCI)", fmt_pct(k["ROI"])),
        ("Simple payback (from start-up)", fmt_yr(k["payback_simple"])),
        ("Discounted payback (from start-up)", fmt_yr(k["payback_discounted"])),
        ("Break-even production", f"{k['break_even_production']:,.0f} {unit}/yr ({k['break_even_capacity_pct']:.0f}% of capacity)"),
        ("Tax holiday applied", f"{k['tax_holiday_years']} yr"),
    ], columns=["Indicator", "Value"])
    a, b = st.columns([1, 1.4])
    a.dataframe(kp, hide_index=True, use_container_width=True, height=600)
    fig = go.Figure()
    fig.add_bar(x=cf["year"], y=cf["project_cf"], name="Annual project cash flow",
                marker_color=["#c0392b" if v < 0 else "#2b6cb0" for v in cf["project_cf"]])
    fig.add_scatter(x=cf["year"], y=cf["cumulative_project_cf"], name="Cumulative", mode="lines+markers")
    fig.add_scatter(x=cf["year"], y=cf["cumulative_discounted_cf"], name="Cumulative discounted", line=dict(dash="dash"))
    fig.update_layout(height=330, margin=dict(t=30, b=10), yaxis_title="OMR", xaxis_title="Year",
                      title="Annual and cumulative cash flows", legend=dict(orientation="h", y=-0.25))
    b.plotly_chart(fig, use_container_width=True)
    fig2 = go.Figure()
    op = cf[cf["production"] > 0]
    fig2.add_bar(x=op["year"], y=op["revenue"], name="Revenue")
    fig2.add_bar(x=op["year"], y=-op["opex"], name="Operating cost")
    fig2.add_scatter(x=op["year"], y=op["net_profit"], name="Net profit", mode="lines+markers")
    fig2.update_layout(barmode="relative", height=300, margin=dict(t=30, b=10), title="Profitability by year",
                       yaxis_title="OMR", legend=dict(orientation="h", y=-0.25))
    b.plotly_chart(fig2, use_container_width=True)
    with st.expander("Full annual cash-flow table"):
        show = cf.drop(columns=["discount_factor"]).copy()
        st.dataframe(show.style.format({c_: "{:,.0f}" for c_ in show.columns if c_ not in ("year", "phase", "utilization")} | {"utilization": "{:.0%}"}),
                     use_container_width=True)
        st.download_button("Download cash flow (CSV)", show.to_csv(index=False), "cash_flow.csv")
    with st.expander("Model assumptions"):
        for a_ in res.assumptions:
            st.markdown(f"- {a_}")

# ----------------------------------------------------------------------------
# 6. Sensitivity & risk
# ----------------------------------------------------------------------------
with tabs[5]:
    st.markdown("#### Live what-if analysis")
    st.caption("Drag a slider: every indicator is recalculated by the engine instantly (100% = base case).")
    wi_cols = st.columns(3)
    wi_def = [("price", "Selling price"), ("util", "Capacity utilisation"), ("capex", "Fixed capital (CAPEX)"),
              ("raw", "Raw-material prices"), ("electricity", "Electricity tariff"), ("labour", "Labour cost")]
    wi_mods = {}
    for i_, (kk, lbl) in enumerate(wi_def):
        v_ = wi_cols[i_ % 3].slider(f"{lbl} (%)", 50, 150, 100, 5, key=f"wi_{kk}_{V}")
        if v_ != 100:
            wi_mods[kk] = v_ / 100
    wi = E.run_model(inp, nat_df, loc_df, wi_mods)
    wk = wi.kpi

    def _d(new_, old_, pct=False):
        if new_ is None or old_ is None or new_ != new_ or old_ != old_:
            return None
        return f"{(new_ - old_) * 100:+.1f} pts" if pct else f"{(new_ - old_) / 1e6:+.2f} M"
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("NPV (OMR)", fmt_m(wk["NPV"]), _d(wk["NPV"], k["NPV"]))
    m2.metric("Project IRR", fmt_pct(wk["IRR"]), _d(wk["IRR"], k["IRR"], pct=True))
    m3.metric("Payback", fmt_yr(wk["payback_simple"]))
    m4.metric(f"MSP (OMR/{unit})", "n/a" if wk["MSP"] is None else f"{wk['MSP']:,.2f}",
              None if wk["MSP"] is None or k["MSP"] is None else f"{wk['MSP'] - k['MSP']:+,.2f}",
              delta_color="inverse")
    if wi_mods:
        verdict_ = "still viable" if wk["NPV"] > 0 else "NOT viable"
        st.info(f"With these changes the project is **{verdict_}** at a {k['discount_rate']*100:.0f}% discount rate "
                f"(base NPV {fmt_m(k['NPV'])}).")
    st.divider()
    delta = st.slider("Variation for tornado (±)", 0.05, 0.5, 0.2, 0.05)
    tor = c_tornado(_key(inp), nat_df, loc_df, delta)
    lo_c, hi_c = tor.columns[1], tor.columns[2]
    t2 = tor.iloc[::-1]
    base = t2["base"].iloc[0]
    fig = go.Figure()
    fig.add_bar(y=t2["parameter"], x=t2[lo_c] - base, base=base, orientation="h", name=f"-{delta:.0%}", marker_color="#c0392b")
    fig.add_bar(y=t2["parameter"], x=t2[hi_c] - base, base=base, orientation="h", name=f"+{delta:.0%}", marker_color="#2b6cb0")
    fig.update_layout(barmode="overlay", height=420, title="Tornado – project NPV (OMR)", margin=dict(t=40))
    st.plotly_chart(fig, use_container_width=True)
    st.caption("Project NPV is unlevered, so the loan interest rate affects equity returns but not project NPV.")
    sp = c_spider(_key(inp), nat_df, loc_df)
    st.plotly_chart(px.line(sp, x="change_pct", y="NPV", color="parameter", markers=True,
                            title="Spider plot – NPV vs % change in parameter").update_layout(height=400),
                    use_container_width=True)
    st.markdown("#### Monte Carlo risk analysis (triangular distributions, multipliers)")
    cols = st.columns(4)
    ranges = {}
    defaults = {"price": (0.85, 1.0, 1.10), "capex": (0.90, 1.0, 1.25), "raw": (0.90, 1.0, 1.15), "util": (0.80, 1.0, 1.05)}
    for i_, (kk, (lo, md, hi)) in enumerate(defaults.items()):
        with cols[i_]:
            st.markdown(f"**{kk}**")
            ranges[kk] = (st.number_input("min", 0.1, 2.0, lo, 0.05, key=f"mc{kk}lo"),
                          st.number_input("mode", 0.1, 2.0, md, 0.05, key=f"mc{kk}md"),
                          st.number_input("max", 0.1, 2.0, hi, 0.05, key=f"mc{kk}hi"))
    n = st.select_slider("Simulations", [200, 500, 1000, 2000], 500)
    if all(r_[0] <= r_[1] <= r_[2] and r_[0] < r_[2] for r_ in ranges.values()):
        mc = c_mc(_key(inp), nat_df, loc_df, n, json.dumps(ranges))
        st.session_state["mc"] = mc
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("P(NPV > 0)", f"{mc['P_NPV_positive']*100:.0f}%")
        m2.metric("P10 NPV", fmt_omr(mc["P10"]))
        m3.metric("P50 NPV", fmt_omr(mc["P50"]))
        m4.metric("P90 NPV", fmt_omr(mc["P90"]))
        st.plotly_chart(px.histogram(x=mc["npv_samples"], nbins=40, labels={"x": "NPV (OMR)"},
                                     title="NPV distribution").add_vline(x=0, line_color="black"),
                        use_container_width=True)
    else:
        st.warning("Each range must satisfy min ≤ mode ≤ max.")

# ----------------------------------------------------------------------------
# 7. Scenarios
# ----------------------------------------------------------------------------
with tabs[6]:
    st.markdown("Scenarios are **multipliers on the base case** (1.0 = unchanged). Edit freely, or generate them with the AI assistant (tab 9).")
    keys_ = ["price", "capex", "raw", "util", "electricity", "gas", "labour", "fixed", "interest"]
    sv = st.session_state.scen_ver
    if f"_scen_base_{sv}" not in st.session_state:
        st.session_state[f"_scen_base_{sv}"] = pd.DataFrame(
            [{**{"scenario": nm}, **{kk: mods.get(kk, 1.0) for kk in keys_}}
             for nm, mods in st.session_state.scenarios.items()])
    sed = st.data_editor(st.session_state[f"_scen_base_{sv}"], hide_index=True, num_rows="dynamic",
                         key=f"scen_ed{sv}", use_container_width=True)
    scenarios = {}
    for _, r in sed.dropna(subset=["scenario"]).iterrows():
        scenarios[str(r["scenario"])] = {kk: num(r[kk], 1.0) for kk in keys_ if abs(num(r[kk], 1.0) - 1.0) > 1e-9}
    if st.button("Reset to default scenarios"):
        st.session_state.scenarios = copy.deepcopy(E.DEFAULT_SCENARIOS)
        st.session_state.scen_ver += 1
        st.rerun()
    st.session_state.scenarios = scenarios
    scen_df, scen_cf = c_scen(_key(inp), nat_df, loc_df, json.dumps(scenarios))
    show = scen_df.copy()
    for c_ in ["TCI", "NPV"]:
        show[c_] = show[c_].map(fmt_omr)
    for c_ in ["IRR", "ROI"]:
        show[c_] = show[c_].map(fmt_pct)
    for c_ in ["payback_simple", "payback_discounted"]:
        show[c_] = show[c_].map(fmt_yr)
    st.dataframe(show, hide_index=True, use_container_width=True)
    fig = go.Figure()
    for nm, d in scen_cf.items():
        fig.add_scatter(x=d["year"], y=d["cumulative_discounted_cf"], name=nm, mode="lines+markers")
    fig.add_hline(y=0, line_color="grey")
    fig.update_layout(title="Cumulative discounted cash flow by scenario", yaxis_title="OMR", height=380)
    st.plotly_chart(fig, use_container_width=True)
    if st.session_state.ai_scen and st.session_state.ai_scen.get("rationale"):
        st.caption("AI rationale: " + json.dumps(st.session_state.ai_scen["rationale"]))

# ----------------------------------------------------------------------------
# 8. Locations
# ----------------------------------------------------------------------------
with tabs[7]:
    ldf = c_locs(_key(inp), nat_df, loc_df)
    st.markdown("Same project evaluated at every location in the database (location-specific rent, tariffs, "
                "incentives, construction factor and logistics distance).")
    fig = px.bar(ldf, x="location", y="NPV", color="zone_type", title="NPV by location (OMR)", text_auto=".3s")
    st.plotly_chart(fig, use_container_width=True)
    a, b = st.columns(2)
    a.plotly_chart(px.bar(ldf, x="location", y="IRR", title="Project IRR by location").update_yaxes(tickformat=".0%"),
                   use_container_width=True)
    b.plotly_chart(px.bar(ldf, x="location", y="MSP", title=f"Minimum selling price (OMR/{unit})"),
                   use_container_width=True)
    show = ldf.copy()
    for c_ in ["TCI", "NPV", "land_rent"]:
        show[c_] = show[c_].map(fmt_omr)
    show["IRR"] = show["IRR"].map(fmt_pct)
    show["ROI"] = show["ROI"].map(fmt_pct)
    show["payback_simple"] = show["payback_simple"].map(fmt_yr)
    st.dataframe(show, hide_index=True, use_container_width=True)
    best = ldf.iloc[0]
    st.success(f"Highest NPV: **{best['location']}** ({fmt_omr(best['NPV'])}, IRR {fmt_pct(best['IRR'])}).")

# ----------------------------------------------------------------------------
# Shared AI summary
# ----------------------------------------------------------------------------
tor20 = c_tornado(_key(inp), nat_df, loc_df, 0.2)
scen_df, _ = c_scen(_key(inp), nat_df, loc_df, json.dumps(st.session_state.scenarios))
ldf = c_locs(_key(inp), nat_df, loc_df)
mc = st.session_state.get("mc")
summary = E.summary_for_ai(res, tor20, scen_df, ldf, mc)

# ----------------------------------------------------------------------------
# 9. AI assistant
# ----------------------------------------------------------------------------
with tabs[8]:
    st.markdown("The AI **never computes economic results** – every number comes from the deterministic engine. "
                "AI outputs are suggestions that you must verify.")
    st.markdown("### A. Intelligent data assistant")
    desc = st.text_area("Describe the project you want to screen",
                        "A plant producing 20,000 t/yr of PVC pipes in Sohar for the GCC market", key="ai_desc")
    if st.button("Suggest starting inputs", disabled=not api_key):
        with st.spinner("Asking the AI for typical ranges…"):
            try:
                st.session_state.ai_suggestion = ai.suggest_inputs(desc, api_key)
            except Exception as e:
                st.error(f"AI request failed: {e}")
    if not api_key:
        st.caption("Add a Gemini API key in the sidebar to enable the data assistant and AI scenarios.")
    sug = st.session_state.ai_suggestion
    if sug:
        st.json(sug, expanded=False)
        if isinstance(sug.get("basis"), dict):
            st.dataframe(pd.DataFrame(list(sug["basis"].items()), columns=["field", "AI justification"]),
                         hide_index=True, use_container_width=True)
        st.warning(f"AI confidence: {sug.get('confidence', 'n/a')}. Verify each value against a credible source before use.")
        if st.button("Apply suggestion to the model"):
            new = copy.deepcopy(inp)
            new["project"].update({kk: sug[kk] for kk in ["product", "unit", "capacity_per_year", "land_area_m2"] if kk in sug})
            new["project"]["name"] = f"AI-assisted: {sug.get('product', 'project')}"
            new["project"]["basis"] = "Inputs suggested by AI data assistant - TO BE VERIFIED. " + json.dumps(sug.get("basis", {}))
            if "pec_delivered_omr" in sug:
                new["capex"]["pec_delivered_omr"] = float(sug["pec_delivered_omr"])
            if sug.get("plant_type") in E.PTW_FACTORS:
                new["capex"]["plant_type"] = sug["plant_type"]
                new["capex"]["factor_overrides"] = {}
            for kk in ["electricity_kwh_per_unit", "water_m3_per_unit", "gas_mmbtu_per_unit"]:
                if kk in sug:
                    new["opex"][kk] = float(sug[kk])
            if sug.get("raw_materials"):
                new["opex"]["raw_materials"] = [{**r, "haul_km_by_location": {}} for r in sug["raw_materials"]]
            if sug.get("labour"):
                new["opex"]["labour"] = sug["labour"]
            if "price_omr_per_unit" in sug:
                new["revenue"]["price_omr_per_unit"] = float(sug["price_omr_per_unit"])
                new["revenue"]["byproducts"] = []
            load_inputs(new)
            st.rerun()

    st.markdown("### B. AI scenario generation")
    ctx = st.text_input("Market context (optional)", "e.g. feedstock prices volatile, new competitor in UAE", key="ai_ctx")
    if st.button("Generate scenarios with AI", disabled=not api_key):
        with st.spinner("Generating scenarios…"):
            try:
                out = ai.generate_scenarios(summary, ctx, api_key)
                st.session_state.ai_scen = out
                st.session_state.scenarios = out["scenarios"]
                st.session_state.scen_ver += 1
                st.success("Scenarios loaded into tab 7 – review and edit them there.")
            except Exception as e:
                st.error(f"AI request failed: {e}")

    st.markdown("### C. Result interpretation & recommendation")
    if st.button("Interpret current results"):
        with st.spinner("Interpreting…"):
            if api_key:
                try:
                    st.session_state.interpretation = ai.interpret_results(summary, api_key)
                except Exception as e:
                    st.error(f"AI request failed ({e}); using rule-based analyst.")
                    st.session_state.interpretation = ai.rule_based_interpretation(summary)
            else:
                st.session_state.interpretation = ai.rule_based_interpretation(summary)
    if st.session_state.interpretation:
        st.markdown(st.session_state.interpretation)

    st.markdown("### D. Ask about your results")
    for msg in st.session_state.chat:
        st.chat_message(msg["role"]).markdown(msg["content"])
    q = st.chat_input("e.g. Why is Duqm less attractive than Sohar for this project?")
    if q:
        st.session_state.chat.append({"role": "user", "content": q})
        if api_key:
            try:
                ans = ai.answer_question(q, summary, st.session_state.chat[:-1], api_key)
            except Exception as e:
                ans = f"AI request failed: {e}"
        else:
            ans = "Q&A needs a Gemini API key (sidebar). Meanwhile, here is the rule-based assessment:\n\n" + ai.rule_based_interpretation(summary)
        st.session_state.chat.append({"role": "assistant", "content": ans})
        st.rerun()

# ----------------------------------------------------------------------------
# 10. Report
# ----------------------------------------------------------------------------
with tabs[9]:
    st.markdown("Generates a downloadable PDF with inputs, KPIs, charts, sensitivity, scenarios, location "
                "comparison, risk, interpretation and data sources.")
    if st.button("Generate PDF report", type="primary"):
        interp = st.session_state.interpretation or ai.rule_based_interpretation(summary)
        with st.spinner("Building report…"):
            pdf = build_report(res, tor20, scen_df, ldf, mc, interp, nat_df, loc_df)
        st.download_button("⬇️ Download feasibility report (PDF)", pdf,
                           file_name=f"feasibility_{inp['project']['product'][:30].replace(' ', '_')}.pdf",
                           mime="application/pdf")

# ----------------------------------------------------------------------------
# 11. Database
# ----------------------------------------------------------------------------
with tabs[10]:
    st.markdown("Oman-specific parameters with **source, date, conditions and status** for every value. "
                "Edit here for what-if studies; to update permanently, edit the CSV files in `/data` "
                "(the tool reads them at start-up). Status: *verified* = cited official/Big-4 source; "
                "*verify / update_annually* = check before use; *assumption* = model assumption.")
    st.markdown("#### Locations")
    led = st.data_editor(loc_df, num_rows="dynamic", key=f"loc_ed{st.session_state.db_ver}", use_container_width=True)
    st.markdown("#### National parameters")
    ned = st.data_editor(nat_df, key=f"nat_ed{st.session_state.db_ver}", use_container_width=True)
    a, b, c3 = st.columns(3)
    if a.button("Apply database changes"):
        st.session_state.loc, st.session_state.nat = led.reset_index(drop=True), ned.reset_index(drop=True)
        st.session_state.db_ver += 1
        st.cache_data.clear()
        st.rerun()
    b.download_button("Download locations CSV", led.to_csv(index=False), "oman_locations.csv")
    c3.download_button("Download national parameters CSV", ned.to_csv(index=False), "oman_national_parameters.csv")

# ----------------------------------------------------------------------------
# Methodology
# ----------------------------------------------------------------------------
with tabs[11]:
    st.markdown(r"""
**Capital cost (factored estimate)** – Peters, Timmerhaus & West (2003), Table 6-9:
$FCI = PEC\,(1+\sum f_{direct}+\sum f_{indirect})\cdot$ location factor $+$ customs $+$ non-recoverable VAT $+$ start-up;
$TCI = FCI + WC$.

**Operating cost** – variable $=Q\,(c_{raw}+c_{util}+c_{log}+c_{pack}+c_{other}) + a\cdot Revenue$;
fixed $=$ labour(1+on-cost) $+$ maintenance $+$ insurance $+$ overhead $+$ land rent $+$ other.

**Annual cash flow** – $CF_t = EBITDA_t - Tax_t - CAPEX_t - \Delta WC_t$ (+ salvage & WC recovery in the final year);
$Tax_t = \tau\,\max(0, EBIT_t - \text{losses b/f})$ outside the tax holiday; 5-year loss carry-forward.
Equity cash flow additionally deducts interest and principal (annuity loan).

**Indicators** – $NPV=\sum CF_t/(1+r)^t$; IRR: $NPV(IRR)=0$; ROI = average net profit / TCI;
payback = years from start-up until cumulative (discounted) CF ≥ 0; MSP = price giving NPV = 0 (Brent's method);
break-even $Q_{BE} = (F + D)/(p - v)$; unit production cost $=(OPEX + D)/Q$.

**Sensitivity** – one-at-a-time ±x% tornado and spider plots; **scenarios** – multiplier sets;
**risk** – Monte Carlo with triangular distributions; **locations** – identical project re-evaluated with each location's data.

**Validation** – both case studies were reproduced independently in an Excel workbook using native
NPV/IRR functions (see `validation/`), with matching results.
""")
