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
| `case_studies.py` | The two validation case studies (Case A: LLDPE film; Case B: ground calcium carbonate). |
| `validation/` | Independent Excel re-calculation (`Validation_Excel.xlsx`) and the script that builds it. |
| `tests/` | Unit tests (`python -m pytest tests`). |
| `sample_outputs/` | Example PDF reports for both cases. |

## 4. Updating the Oman database

Edit the CSV files in `data/`. You can also edit them in tab 11 and download the result. Each row carries `source`, `source_date`, `conditions_notes` and `status`:

- `verified`: taken from the cited official, Big-4 or tax-guide source.
- `verify` / `update_annually`: **check before submission**. APSR re-sets the cost-reflective electricity tariff every year, and the value used here comes from the 2021 APSR schedule.
- `reference`: a benchmark value. The gas price comes from a published long-term contract, but actual allocation is set by IGC case by case.
- `assumption`: a model assumption (trucking rate, construction factor). It is user-editable and stated as such in the report.

## 5. Validation

`validation/Validation_Excel.xlsx` rebuilds both cases from the raw inputs with native Excel formulas (`NPV`, `IRR`, `SUM`, `MAX`). It doesn't use any Python result. The *Comparison* sheet shows the following.

| Case | NPV, Python | NPV, Excel | IRR, Python / Excel |
|---|---|---|---|
| A – LLDPE film, Sohar Freezone | −800,206 OMR | −800,206 OMR | 8.41% / 8.41% |
| B – GCC filler, Salalah Free Zone | 2,159,381 OMR | 2,159,381 OMR | 11.64% / 11.64% |

TCI, FCI, OPEX, unit cost, break-even and payback also agree to machine precision. Excel gives NPV ≈ 0 OMR at the Python minimum selling price, which independently confirms the MSP solver.

## 6. ⚠️ Before you submit

- **Case-study technical inputs are illustrative assumptions.** These are equipment cost, consumptions, product and raw-material prices and staffing. Replace each one with a cited value (vendor quote, ICIS/Platts price, published plant data, textbook) or cite it as an assumption with a range, then rerun.
- Re-check every `verify` / `update_annually` row in the database against the current official source.
- **Madayn tax exemption:** the OPAZ page lists a 5-year net-profit exemption for industrial projects. Whether that still applies under the current Income Tax Law is unconfirmed, so the tool uses 0 years by default. You can switch it on in tab 4.
- **Zones law:** Royal Decree 38/2025 gives *new* enterprises a 10-year income-tax exemption, renewable for activities of a special nature. The older 25–30 year exemptions apply only to companies licensed before the law.
- **Ethics statement:** disclose every AI tool used to develop the project, including the AI assistant that helped write this code, and the Gemini API used inside the tool.

## 7. Key references

- Peters, M.S., Timmerhaus, K.D., West, R.E. (2003). *Plant Design and Economics for Chemical Engineers*, 5th ed., McGraw-Hill (Table 6-9 ratio factors; Ch. 7–8 profitability).
- Turton, R. et al. (2018). *Analysis, Synthesis and Design of Chemical Processes*, 5th ed., Prentice Hall.
- PwC Worldwide Tax Summaries – Oman; Deloitte Oman Tax Highlights 2026.
- Royal Decree 121/2020 (VAT Law); Royal Decree 38/2025 (Law of Special Economic Zones and Free Zones), via EY Tax News 2025-0998 and KPMG Oman.
- OPAZ (opaz.gov.om): Madayn and zone incentives, 2025 land-rent reduction. SEZAD (duqm.gov.om): Duqm land lease rates.
- APSR: cost-reflective tariff schedules; water tariff decision (Dec 2020).
- Oman Customs: industrial customs exemption. Oman Observer: OMIFCO gas supply agreement (gas price benchmark).
