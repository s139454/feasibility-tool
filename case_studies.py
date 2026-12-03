"""
case_studies.py - Two validation case studies, benchmarked against official
Invest Oman pre-feasibility opportunity profiles (Ministry of Commerce,
Industry and Investment Promotion, MOCIIP).

Every input carries a 'basis' note: a cited source, or 'ASSUMPTION' where no
public source exists (these are the first values to replace with quotations).

Capital cost approach: the delivered equipment cost (PEC) is back-calculated so
that the tool's factored Total Capital Investment equals the total investment
published in the Invest Oman profile. The tool's IRR is then compared with the
profile's IRR as an external plausibility check (see README / report).
"""

USD = 1 / 2.6  # OMR per USD (fixed peg)

# ---------------------------------------------------------------------------
# Case A - PP woven bags and sacks, Sohar Industrial City (Madayn)
# Benchmark: Invest Oman opportunity 265 "Woven Bags and Sacks of PP":
#   capacity 4,500 t/yr, total investment OMR 3,288,000, IRR 15.5%,
#   land 10,000 m2, implementation 1.0 yr, Suhar Industrial City.
# ---------------------------------------------------------------------------
CASE_A_WOVEN = {
    "project": {
        "name": "Case A - PP woven bags and sacks plant",
        "product": "PP woven bags and sacks",
        "unit": "t",
        "capacity_per_year": 4500,
        "operating_hours": 7920,
        "utilization": 0.85,
        "first_year_ramp": 0.70,
        "lifetime_years": 15,
        "construction_years": 1,
        "construction_split": [1.0],
        "location": "Sohar Industrial City",
        "land_area_m2": 10000,
        "basis": {
            "capacity, land, location, implementation": "Invest Oman opportunity 265 (MOCIIP): 4,500 t/yr, 10,000 m2, Suhar Industrial City, 1.0 yr",
            "utilisation 85%, ramp-up 70%, life 15 yr": "ASSUMPTION (typical screening values)",
        },
    },
    "capex": {
        "pec_delivered_omr": 784_000,   # calibrated: factored TCI = OMR 3.288 M (Invest Oman)
        "pec_imported_fraction": 0.9,
        "plant_type": "Solid processing",
        "factor_overrides": {"service_facilities": 0.20, "buildings": 0.20,
                             "piping": 0.08, "instrumentation_controls": 0.10},
        "startup_cost_fraction": 0.03,
        "wc_method": "months_opex",
        "wc_months_opex": 2,
        "basis": {
            "PEC": "Back-calculated so that the factored TCI equals the Invest Oman total investment of OMR 3,288,000",
            "factor overrides": "ASSUMPTION: converter plant needs smaller utilities/piping than a chemical plant",
        },
    },
    "opex": {
        "raw_materials": [
            {"name": "PP raffia resin", "unit": "t", "consumption_per_unit": 1.03,
             "price_omr": round(950 * USD, 1), "imported_fraction": 0.0},
        ],
        "electricity_kwh_per_unit": 800,
        "water_m3_per_unit": 0.5,
        "gas_mmbtu_per_unit": 0.0,
        "packaging_omr_per_unit": 5.0,
        "logistics_base_omr_per_unit": 10.0,
        "tonnes_shipped_per_unit": 1.0,
        "other_variable_omr_per_unit": 10.0,
        "admin_selling_fraction_revenue": 0.03,
        "labour": [
            {"role": "Operators / loom attendants", "count": 40, "annual_salary_omr": 3900},
            {"role": "Technicians / QC", "count": 10, "annual_salary_omr": 10200},
            {"role": "Engineers & management", "count": 4, "annual_salary_omr": 24000},
        ],
        "labour_oncost_fraction": 0.105,
        "maintenance_fraction_fci": 0.03,
        "insurance_fraction_fci": 0.01,
        "plant_overhead_fraction": 0.5,
        "other_fixed_omr_per_year": 30000,
        "basis": {
            "PP raffia USD 950/t": "Argus Global Polypropylene sample report: GCC PP raffia spot USD 900-935/t; ChemOrbis (23 Feb 2026): Saudi PP raffia ~USD 950/t CIF before the March 2026 supply shock",
            "resin yield 1.03 t/t": "ASSUMPTION (3% process waste)",
            "electricity 800 kWh/t": "Tape line 0.4-0.5 kWh/kg (tape-line manufacturer data) + ASSUMPTION for weaving, lamination and conversion",
            "salaries": "Omani private-sector minimum wage OMR 325/month (Ministerial Order 222/2013) for operators; average gross salary OMR 850/month (Ministry of Labour data via wage.is) for technicians; OMR 2,000/month for engineers (within the OMR 450-2,200/month range reported for Oman)",
            "on-cost 10.5%": "Employer social security contribution 10.5% (Bank of Scotland Trade - Oman work conditions)",
            "staffing, packaging, logistics, other": "ASSUMPTION",
        },
    },
    "revenue": {
        "price_omr_per_unit": round(1800 * USD, 0),
        "byproducts": [],
        "basis": {
            "bag price ~USD 1,800/t": "NIIR PP woven bags project report: bags sold at INR 160/kg ex-factory; below the world average export price of plastic sacks and bags, USD 2,779/t in 2024 (IndexBox)",
        },
    },
    "finance": {
        "debt_fraction": 0.6, "interest_rate": 0.07, "loan_term_years": 10,
        "discount_rate": 0.10, "depreciation_years": 15, "salvage_fraction": 0.05,
        "price_escalation": 0.0, "cost_escalation": 0.0,
        "basis": {"financing, discount rate, depreciation": "ASSUMPTION (typical screening values)"},
    },
    "tax": {"vat_registered": True, "industrial_customs_exemption": True,
            "tax_rate_override": None, "tax_holiday_override": None},
    "benchmark": {"source": "Invest Oman opportunity 265 - Woven Bags and Sacks of PP (MOCIIP)",
                  "total_investment_omr": 3_288_000, "IRR": 0.155},
}

# ---------------------------------------------------------------------------
# Case B - Ground calcium carbonate (GCC) filler, Salalah Free Zone
# Benchmark: Invest Oman "Calcium Carbonate Manufacturing Unit":
#   capacity 77,000 t/yr, total investment OMR 2.099 M, IRR 12.7%,
#   land 10,000 m2, particle sizes 45 and 75 micron.
# ---------------------------------------------------------------------------
CASE_B_GCC = {
    "project": {
        "name": "Case B - Ground calcium carbonate (GCC) plant",
        "product": "Ground calcium carbonate, 45/75 micron",
        "unit": "t",
        "capacity_per_year": 77000,
        "operating_hours": 7920,
        "utilization": 0.85,
        "first_year_ramp": 0.70,
        "lifetime_years": 20,
        "construction_years": 1,
        "construction_split": [1.0],
        "location": "Salalah Free Zone",
        "land_area_m2": 10000,
        "basis": {
            "capacity, land, grades": "Invest Oman 'Calcium Carbonate Manufacturing Unit' profile: 77,000 t, 10,000 m2, 45 and 75 micron",
            "location": "Dhofar limestone; Salalah Free Zone already hosts a lime plant using local limestone (Carmeuse Majan)",
            "utilisation 85%, ramp-up 70%, life 20 yr": "ASSUMPTION",
        },
    },
    "capex": {
        "pec_delivered_omr": 491_000,   # calibrated: factored TCI = OMR 2.099 M (Invest Oman)
        "pec_imported_fraction": 0.85,
        "plant_type": "Solid processing",
        "factor_overrides": {"service_facilities": 0.25, "buildings": 0.20, "piping": 0.06},
        "startup_cost_fraction": 0.03,
        "wc_method": "months_opex",
        "wc_months_opex": 2,
        "basis": {
            "PEC": "Back-calculated so that the factored TCI equals the Invest Oman total investment of OMR 2,099,000. Cross-check: Duqm Quarries 150 t/day GCC plant, OMR 2.8 M (Oman Observer)",
        },
    },
    "opex": {
        "raw_materials": [
            {"name": "Limestone (quarried)", "unit": "t", "consumption_per_unit": 1.02,
             "price_omr": round(8.70 * USD, 2), "imported_fraction": 0.0,
             "haul_km_by_location": {"Salalah Free Zone": 40, "Salalah - Raysut Industrial City": 40,
                                     "Duqm SEZ": 600, "Sohar Freezone": 1200,
                                     "Sohar Industrial City": 1200, "Muscat - Rusayl Industrial City": 1000}},
        ],
        "electricity_kwh_per_unit": 52,
        "water_m3_per_unit": 0.02,
        "gas_mmbtu_per_unit": 0.0,
        "packaging_omr_per_unit": 1.0,
        "logistics_base_omr_per_unit": 2.0,
        "tonnes_shipped_per_unit": 1.0,
        "other_variable_omr_per_unit": 0.5,
        "admin_selling_fraction_revenue": 0.03,
        "labour": [
            {"role": "Operators", "count": 16, "annual_salary_omr": 3900},
            {"role": "Technicians / QC", "count": 6, "annual_salary_omr": 10200},
            {"role": "Engineers & management", "count": 4, "annual_salary_omr": 24000},
        ],
        "labour_oncost_fraction": 0.105,
        "maintenance_fraction_fci": 0.04,
        "insurance_fraction_fci": 0.01,
        "plant_overhead_fraction": 0.5,
        "other_fixed_omr_per_year": 30000,
        "basis": {
            "limestone USD 8.70/t": "Ken Research, Oman Limestone Market: average realised price USD 8.70/t (2024)",
            "electricity 52 kWh/t": "Upper end of 16-52 kWh/t GCC grinding energy (Ariffin, Geol. Soc. Malaysia Bull. 46, 2003)",
            "packaging OMR 1/t": "1-t jumbo bags (FIBC) USD 0.98-3.50 each on wholesale platforms",
            "haul distances": "ASSUMPTION (approximate road distances from Dhofar)",
            "salaries, on-cost": "As Case A",
            "staffing, logistics, other": "ASSUMPTION",
        },
    },
    "revenue": {
        "price_omr_per_unit": round(70 * USD, 1),
        "byproducts": [],
        "basis": {
            "GCC price USD 70/t": "Bulk ground grades USD 70-110/t in 2026 (Chemtradeasia); Malaysia USD 96/t in June 2026 (IMARC). Lower end used because 45/75 micron are coarse filler grades",
        },
    },
    "finance": {
        "debt_fraction": 0.5, "interest_rate": 0.07, "loan_term_years": 10,
        "discount_rate": 0.10, "depreciation_years": 20, "salvage_fraction": 0.05,
        "price_escalation": 0.0, "cost_escalation": 0.0,
        "basis": {"financing, discount rate, depreciation": "ASSUMPTION (typical screening values)"},
    },
    "tax": {"vat_registered": True, "industrial_customs_exemption": True,
            "tax_rate_override": None, "tax_holiday_override": None},
    "benchmark": {"source": "Invest Oman - Calcium Carbonate Manufacturing Unit (MOCIIP)",
                  "total_investment_omr": 2_099_000, "IRR": 0.127},
}

# Backward-compatible aliases
CASE_A_FILM = CASE_A_WOVEN

CASES = {CASE_A_WOVEN["project"]["name"]: CASE_A_WOVEN,
         CASE_B_GCC["project"]["name"]: CASE_B_GCC}
