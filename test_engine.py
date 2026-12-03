"""Unit tests for the economic engine (run: python -m pytest tests)."""
import copy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import engine as E
from case_studies import CASE_A_FILM, CASE_B_GCC

NAT, LOC = E.load_database()


def test_npv_irr_textbook():
    cfs = [-1000, 300, 400, 500]
    assert abs(E.npv(0.10, cfs) - (-1000 + 300/1.1 + 400/1.21 + 500/1.331)) < 1e-9
    assert abs(E.npv(E.irr(cfs), cfs)) < 1e-6


def test_annuity():
    pmt = E.annuity_payment(1000, 0.1, 2)
    assert abs((1000 * 1.1 - pmt) * 1.1 - pmt) < 1e-9


def test_msp_gives_zero_npv():
    r = E.run_model(CASE_B_GCC, NAT, LOC)
    npv_at_msp = E.run_model(CASE_B_GCC, NAT, LOC, price_override=r.kpi["MSP"], quick=True).kpi["NPV"]
    assert abs(npv_at_msp) < 1.0


def test_tax_holiday_increases_npv():
    a = copy.deepcopy(CASE_A_FILM); a["tax"]["tax_holiday_override"] = 0
    b = copy.deepcopy(CASE_A_FILM); b["tax"]["tax_holiday_override"] = 10
    assert E.run_model(b, NAT, LOC, quick=True).kpi["NPV"] > E.run_model(a, NAT, LOC, quick=True).kpi["NPV"]


def test_no_double_counting_customs_vat():
    base = E.run_model(CASE_A_FILM, NAT, LOC, location_name="Muscat - Rusayl Industrial City")
    x = copy.deepcopy(CASE_A_FILM); x["tax"]["industrial_customs_exemption"] = False; x["tax"]["vat_registered"] = False
    r = E.run_model(x, NAT, LOC, location_name="Muscat - Rusayl Industrial City")
    pec = CASE_A_FILM["capex"]["pec_delivered_omr"]
    assert abs(r.capex["customs_on_equipment"] - pec * 0.9 * 0.05) < 1e-6
    assert abs(r.capex["non_recoverable_vat"] - r.capex["fci_before_taxes"] * 0.05) < 1e-6
    assert base.capex["customs_on_equipment"] == 0 and base.capex["non_recoverable_vat"] == 0
    # free zone: exempt even without licence / registration
    z = E.run_model(x, NAT, LOC, location_name="Sohar Freezone")
    assert z.capex["customs_on_equipment"] == 0 and z.capex["non_recoverable_vat"] == 0


def test_depreciation_not_cash():
    a = copy.deepcopy(CASE_B_GCC); a["tax"]["tax_holiday_override"] = 100  # no tax at all
    b = copy.deepcopy(a); b["finance"]["depreciation_years"] = 5
    # without tax, depreciation schedule must not change project NPV
    assert abs(E.run_model(a, NAT, LOC, quick=True).kpi["NPV"] - E.run_model(b, NAT, LOC, quick=True).kpi["NPV"]) < 1e-6


def test_cashflow_sums():
    cf = E.run_model(CASE_A_FILM, NAT, LOC).cashflow
    assert abs(cf["cumulative_project_cf"].iloc[-1] - cf["project_cf"].sum()) < 1e-6
