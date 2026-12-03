"""
case_studies.py - Two validation case studies.

IMPORTANT: The technical and market inputs below (equipment cost, consumptions,
prices, staffing) are ILLUSTRATIVE ENGINEERING ASSUMPTIONS prepared to exercise
and validate the calculation framework. Before using them in the report, replace
or confirm each value with a cited source (vendor quotation, ICIS/Platts price,
published plant data, textbook correlation) and record it in the 'basis' notes.
Oman-specific parameters (tax, tariffs, rent, incentives) come from the database.
"""

CASE_A_FILM = {
    "project": {
        "name": "Case A - LLDPE blown-film packaging plant",
        "product": "LLDPE packaging film",
        "unit": "t",
        "capacity_per_year": 12000,
        "operating_hours": 8000,
        "utilization": 0.85,
        "first_year_ramp": 0.75,
        "lifetime_years": 20,
        "construction_years": 2,
        "construction_split": [0.4, 0.6],
        "location": "Sohar Freezone",
        "land_area_m2": 25000,
        "basis": "Converter plant with 3 x 3-layer blown-film lines; resin sourced locally in Sohar.",
    },
    "capex": {
        "pec_delivered_omr": 1_700_000,
        "pec_imported_fraction": 0.9,
        "plant_type": "Solid processing",
        # converter plant needs smaller utilities/buildings than a chemical plant (assumption)
        "factor_overrides": {"service_facilities": 0.20, "buildings": 0.20,
                             "piping": 0.08, "instrumentation_controls": 0.10},
        "startup_cost_fraction": 0.03,
        "wc_method": "months_opex",
        "wc_months_opex": 2,
    },
    "opex": {
        "raw_materials": [
            {"name": "LLDPE resin", "unit": "t", "consumption_per_unit": 1.02, "price_omr": 380,
             "imported_fraction": 0.0},
            {"name": "Masterbatch & additives", "unit": "t", "consumption_per_unit": 0.02,
             "price_omr": 1200, "imported_fraction": 1.0},
        ],
        "electricity_kwh_per_unit": 650,
        "water_m3_per_unit": 0.5,
        "gas_mmbtu_per_unit": 0.0,
        "packaging_omr_per_unit": 8.0,
        "logistics_base_omr_per_unit": 10.0,
        "tonnes_shipped_per_unit": 1.0,
        "other_variable_omr_per_unit": 2.0,
        "admin_selling_fraction_revenue": 0.03,
        "labour": [
            {"role": "Operators", "count": 30, "annual_salary_omr": 4800},
            {"role": "Technicians / QC", "count": 10, "annual_salary_omr": 9000},
            {"role": "Engineers & management", "count": 6, "annual_salary_omr": 24000},
        ],
        "labour_oncost_fraction": 0.12,
        "maintenance_fraction_fci": 0.03,
        "insurance_fraction_fci": 0.01,
        "plant_overhead_fraction": 0.5,
        "other_fixed_omr_per_year": 50000,
    },
    "revenue": {
        "price_omr_per_unit": 650,
        "byproducts": [{"name": "Edge-trim regrind sold", "yield_per_unit": 0.01, "price_omr": 250}],
    },
    "finance": {
        "debt_fraction": 0.6, "interest_rate": 0.07, "loan_term_years": 10,
        "discount_rate": 0.10, "depreciation_years": 15, "salvage_fraction": 0.05,
        "price_escalation": 0.0, "cost_escalation": 0.0,
    },
    "tax": {"vat_registered": True, "industrial_customs_exemption": True,
            "tax_rate_override": None, "tax_holiday_override": None},
}

CASE_B_GCC = {
    "project": {
        "name": "Case B - Ground calcium carbonate (GCC) filler plant",
        "product": "Ground calcium carbonate (fine filler grade)",
        "unit": "t",
        "capacity_per_year": 150000,
        "operating_hours": 7920,
        "utilization": 0.85,
        "first_year_ramp": 0.70,
        "lifetime_years": 25,
        "construction_years": 2,
        "construction_split": [0.5, 0.5],
        "location": "Salalah Free Zone",
        "land_area_m2": 40000,
        "basis": "Crushing, drying, fine grinding/classification and bagging of high-purity Dhofar limestone.",
    },
    "capex": {
        "pec_delivered_omr": 4_000_000,
        "pec_imported_fraction": 0.85,
        "plant_type": "Solid processing",
        "factor_overrides": {"service_facilities": 0.25, "buildings": 0.20, "piping": 0.06},
        "startup_cost_fraction": 0.03,
        "wc_method": "months_opex",
        "wc_months_opex": 2,
    },
    "opex": {
        "raw_materials": [
            {"name": "Limestone (delivered from quarry)", "unit": "t", "consumption_per_unit": 1.05,
             "price_omr": 4.0, "imported_fraction": 0.0,
             # limestone quarried in Dhofar: approx. road distance to each site (assumption)
             "haul_km_by_location": {"Salalah Free Zone": 40, "Salalah - Raysut Industrial City": 40,
                                     "Duqm SEZ": 600, "Sohar Freezone": 1200,
                                     "Sohar Industrial City": 1200, "Muscat - Rusayl Industrial City": 1000}},
            {"name": "Grinding aid / coating agent", "unit": "t", "consumption_per_unit": 0.002,
             "price_omr": 900, "imported_fraction": 1.0},
        ],
        "electricity_kwh_per_unit": 60,
        "water_m3_per_unit": 0.05,
        "gas_mmbtu_per_unit": 0.05,
        "packaging_omr_per_unit": 3.0,
        "logistics_base_omr_per_unit": 2.0,
        "tonnes_shipped_per_unit": 1.0,
        "other_variable_omr_per_unit": 0.5,
        "admin_selling_fraction_revenue": 0.03,
        "labour": [
            {"role": "Operators", "count": 32, "annual_salary_omr": 4800},
            {"role": "Technicians / QC", "count": 10, "annual_salary_omr": 9000},
            {"role": "Engineers & management", "count": 6, "annual_salary_omr": 24000},
        ],
        "labour_oncost_fraction": 0.12,
        "maintenance_fraction_fci": 0.04,
        "insurance_fraction_fci": 0.01,
        "plant_overhead_fraction": 0.5,
        "other_fixed_omr_per_year": 60000,
    },
    "revenue": {"price_omr_per_unit": 48, "byproducts": []},
    "finance": {
        "debt_fraction": 0.5, "interest_rate": 0.07, "loan_term_years": 10,
        "discount_rate": 0.10, "depreciation_years": 20, "salvage_fraction": 0.05,
        "price_escalation": 0.0, "cost_escalation": 0.0,
    },
    "tax": {"vat_registered": True, "industrial_customs_exemption": True,
            "tax_rate_override": None, "tax_holiday_override": None},
}

CASES = {CASE_A_FILM["project"]["name"]: CASE_A_FILM,
         CASE_B_GCC["project"]["name"]: CASE_B_GCC}
