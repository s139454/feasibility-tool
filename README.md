# AI-Enabled Techno-Economic Feasibility Assessment Tool – Oman

CHPE5412 Plant and Process Design – Semester Project (SQU)

An interactive web app that screens the preliminary economic viability of a manufacturing plant in Oman. It covers CAPEX, OPEX, Oman taxes and incentives, financing, KPIs, sensitivity analysis, scenarios, Monte Carlo risk, a comparison across locations, AI decision support and an automated PDF report.

## 1. Run it on your laptop (10 minutes)

1. Install Python 3.11 or 3.12 from python.org. On Windows, tick **"Add Python to PATH"** during installation.
2. Unzip this folder, open a terminal in it and run:
   ```
   pip install -r requirements.txt
   streamlit run app.py
   ```
3. Your browser opens at `http://localhost:8501`.

## 2. Put it online (to meet the "accessible application" requirement)

1. Create a free GitHub account and a new repository, then upload all the files in this folder. Do **not** upload `secrets.toml`.
2. Go to https://share.streamlit.io, sign in with GitHub, click **Create app**, pick the repo and choose `app.py` as the main file. Under *Advanced settings*, choose Python 3.12.
3. Optional AI key: get a free key at https://aistudio.google.com (Get API key). Then in Streamlit Cloud, go to **App settings → Secrets** and paste:
   `GEMINI_API_KEY = "your-key"`
4. You get a public URL (`https://<name>.streamlit.app`) to put on your slides and in Moodle.

Without a key the tool still works. The AI tab then uses a transparent rule-based analyst, so the live demo can't fail because of the internet or the API.

## 3. Structure

| File | Purpose |
|---|---|
| `engine.py` | Deterministic economic model: CAPEX, OPEX, tax, cash flows, KPIs, sensitivity, scenarios, Monte Carlo, location comparison. **All numbers come from here.** |
| `ai.py` | AI layer (Google Gemini): data assistant, scenario generation, interpretation, Q&A grounded on the computed results. Includes the rule-based fallback. |
| `report.py` | Automated PDF feasibility report (reportlab + matplotlib). |
| `app.py` | Streamlit user interface (12 tabs). |
| `data/oman_locations.csv` | Location database: land rent, tax holiday, customs/VAT status, tariffs, distance to port, construction factor, **with a source for each value**. |
| `data/oman_national_parameters.csv` | National parameters: CIT, VAT, customs, exemptions, tariffs, gas price, FX, with source, date, conditions and status. |
| `case_studies.py` | The two validation case studies with a cited basis for every input (Case A: PP woven bags; Case B: ground calcium carbonate). |
| `validation/` | Independent Excel re-calculation (`Validation_Excel.xlsx`) and the script that builds it. |
| `tests/` | Unit tests (`python -m pytest tests`). |
| `sample_outputs/` | Example PDF reports for both cases. |

## 4. Updating the Oman database

Edit the CSV files in `data/`. You can also edit them in tab 11 and download the result. Each row carries `source`, `source_date`, `conditions_notes` and `status`:

- `verified`: taken from the cited official, Big-4 or tax-guide source.
- `verify` / `update_annually`: **check before submission**. APSR re-sets the cost-reflective electricity tariff every year, and the value used here comes from the 2021 APSR schedule.
- `reference`: a benchmark value. The gas price comes from a published long-term contract, but actual allocation is set by IGC case by case.
- `assumption`: a model assumption (trucking rate, construction factor). It is user-editable and stated as such in the report.

## 5. Case studies and validation

Both cases come from official **Invest Oman (MOCIIP) pre-feasibility profiles**. Each one's equipment cost is back-calculated so that the tool's TCI equals the published total investment. All other inputs are cited in `case_studies.py` (see the `basis` notes, which the app also shows in tab 1). Inputs with no public source are marked ASSUMPTION.

| Case | Benchmark (Invest Oman) | Tool result |
|---|---|---|
| A – PP woven bags, 4,500 t/yr, Sohar Industrial City | TCI OMR 3.29 M, IRR 15.5% | NPV −2.20 M OMR, IRR −2.0%: not viable at Indian import-parity prices (~USD 1,800/t). The official IRR implies ~USD 2,180/t. |
| B – GCC 45/75 µm, 77,000 t/yr, Salalah Free Zone | TCI OMR 2.10 M, IRR 12.7% | NPV +2.34 M OMR, IRR 23.5% at USD 70/t. The official IRR implies ~USD 60/t, so the profile is more conservative. |

`validation/Validation_Excel.xlsx` rebuilds both cases from the raw inputs with native Excel formulas (`NPV`, `IRR`, `SUM`, `MAX`, `MIN`), including the 5-year tax-loss carry-forward. It doesn't use any Python result. Python and Excel agree to machine precision on TCI, FCI, OPEX, unit cost, break-even, NPV, IRR and payback. Excel gives NPV ≈ 0 at the Python minimum selling price.

## 6. ⚠️ Before you submit

- Remaining **assumptions** are staffing levels, packaging, logistics, utilisation, financing and the location construction factors. Replace them with quotations if you can, or keep them stated as assumptions.
- Re-check every `verify` / `update_annually` row in the database against the current official source.
- **Madayn tax exemption:** the OPAZ page lists a 5-year net-profit exemption for industrial projects. Whether that still applies under the current Income Tax Law is unconfirmed, so the tool uses 0 years by default.
- **Zones law:** Royal Decree 38/2025 gives *new* enterprises a 10-year income-tax exemption. The Invest Oman profiles still quote 30 years, which applies only to companies licensed under the old law.
- **Ethics statement:** disclose every AI tool used to develop the project, including the AI assistant that helped write this code and research the sources, and the Gemini API used inside the tool.

## 7. Key references

- Peters, M.S., Timmerhaus, K.D., West, R.E. (2003). *Plant Design and Economics for Chemical Engineers*, 5th ed., McGraw-Hill (Table 6-9 ratio factors; Ch. 7–8 profitability).
- Turton, R. et al. (2018). *Analysis, Synthesis and Design of Chemical Processes*, 5th ed., Prentice Hall.
- PwC Worldwide Tax Summaries – Oman; Deloitte Oman Tax Highlights 2026.
- Royal Decree 121/2020 (VAT Law); Royal Decree 38/2025 (Law of Special Economic Zones and Free Zones), via EY Tax News 2025-0998 and KPMG Oman.
- OPAZ (opaz.gov.om): Madayn and zone incentives, 2025 land-rent reduction. SEZAD (duqm.gov.om): Duqm land lease rates.
- APSR: cost-reflective tariff schedules; water tariff decision (Dec 2020).
- Oman Customs: industrial customs exemption. Oman Observer: OMIFCO gas supply agreement (gas price benchmark).
- Invest Oman / MOCIIP opportunity profiles: Woven Bags and Sacks of PP (opportunity 265); Calcium Carbonate Manufacturing Unit.
- Market data: Argus and ChemOrbis (PP raffia), NIIR (woven bag price), IndexBox (sacks and bags export price), Ken Research (Oman limestone), Chemtradeasia and IMARC (GCC price), Ariffin (2003) (GCC grinding energy), Ministerial Order 222/2013 (minimum wage).
