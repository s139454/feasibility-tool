"""
ai.py - AI layer (decision support). The AI NEVER calculates economics.

Design principle: the deterministic engine computes every number; the LLM only
(1) suggests editable starting inputs, (2) proposes scenario multipliers,
(3) interprets computed results and (4) answers questions grounded on the
computed results JSON. Every AI output is labelled and must be verified.

Provider: Google Gemini REST API (free tier). Set the key in Streamlit secrets
(GEMINI_API_KEY) or as an environment variable. Without a key the tool falls
back to a transparent rule-based analyst so the demo never breaks.
"""
from __future__ import annotations

import json
import os
import re

import requests

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM_RULES = (
    "You are a decision-support assistant inside a techno-economic feasibility tool for "
    "industrial projects in Oman. All economic numbers are computed by a deterministic engine "
    "and given to you as JSON. Never invent or recalculate economic results; quote only numbers "
    "present in the JSON. Currency is Omani Rial (OMR). Be concise, technical and balanced, and "
    "state uncertainties. If something cannot be answered from the data, say so."
)


def get_api_key():
    try:
        import streamlit as st
        if "GEMINI_API_KEY" in st.secrets:
            return st.secrets["GEMINI_API_KEY"]
    except Exception:
        pass
    return os.environ.get("GEMINI_API_KEY")


MODEL = DEFAULT_MODEL  # can be changed at runtime from the UI


def call_llm(prompt: str, api_key: str | None = None, model: str | None = None,
             json_mode: bool = False, temperature: float = 0.3) -> str:
    model = model or MODEL
    key = api_key or get_api_key()
    if not key:
        raise RuntimeError("No GEMINI_API_KEY configured")
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_RULES}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": temperature},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    # key sent in a header (not the URL) so it never appears in error messages
    import time
    for attempt in range(4):  # retry when Google is busy (429/500/503)
        r = requests.post(GEMINI_URL.format(model=model), headers={"x-goog-api-key": key},
                          json=body, timeout=60)
        if r.status_code not in (429, 500, 502, 503, 504):
            break
        time.sleep(2 * (attempt + 1))
    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except Exception:
            msg = ""
        raise RuntimeError(f"Gemini API error {r.status_code}: {msg[:200]}")
    data = r.json()
    return data["candidates"][0]["content"]["parts"][0]["text"]


def _parse_json(text: str):
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)
    return json.loads(m.group(0) if m else text)


# --------------------------------------------------------------------------
# 1. Intelligent data assistant
# --------------------------------------------------------------------------
SUGGEST_SCHEMA = """Return JSON with exactly these keys:
{"product": str, "unit": str, "capacity_per_year": number, "plant_type": one of
["Solid processing","Solid-fluid processing","Fluid processing"],
"pec_delivered_omr": number, "price_omr_per_unit": number,
"raw_materials": [{"name": str, "unit": str, "consumption_per_unit": number, "price_omr": number, "imported_fraction": number}],
"electricity_kwh_per_unit": number, "water_m3_per_unit": number, "gas_mmbtu_per_unit": number,
"labour": [{"role": str, "count": int, "annual_salary_omr": number}],
"land_area_m2": number,
"basis": {"field name": "short justification / typical literature range"},
"confidence": "low|medium|high"}"""


def suggest_inputs(description: str, api_key=None) -> dict:
    prompt = (f"A potential investor describes a manufacturing project in Oman:\n\"{description}\"\n\n"
              "Propose PRELIMINARY order-of-magnitude starting inputs for a feasibility screen. "
              "Use typical published ranges (state them in 'basis'). 1 OMR = 2.6 USD. "
              "These are starting points that the user will verify.\n" + SUGGEST_SCHEMA)
    return _parse_json(call_llm(prompt, api_key, json_mode=True, temperature=0.2))


# --------------------------------------------------------------------------
# 2. Scenario generation
# --------------------------------------------------------------------------
def generate_scenarios(summary: dict, context: str = "", api_key=None) -> dict:
    prompt = ("Based on this project and market context, propose optimistic, realistic and "
              "pessimistic scenarios as MULTIPLIERS on the base case. Allowed keys: price, capex, "
              "raw, util, electricity, gas, labour, fixed, interest (1.0 = unchanged; keep within "
              "0.6-1.4). Return JSON: {\"Optimistic\": {...}, \"Realistic\": {...}, "
              "\"Pessimistic\": {...}, \"rationale\": {\"Optimistic\": str, \"Pessimistic\": str}}\n\n"
              f"Context from user: {context}\nProject JSON: {json.dumps(summary, default=str)}")
    out = _parse_json(call_llm(prompt, api_key, json_mode=True, temperature=0.4))
    allowed = {"price", "capex", "raw", "util", "electricity", "gas", "labour", "fixed", "interest"}
    clean = {}
    for name in ("Optimistic", "Realistic", "Pessimistic"):
        mods = out.get(name, {}) or {}
        clean[name] = {k: float(min(1.4, max(0.6, v))) for k, v in mods.items() if k in allowed}
    return {"scenarios": clean, "rationale": out.get("rationale", {})}


# --------------------------------------------------------------------------
# 3. Result interpretation & decision support
# --------------------------------------------------------------------------
def interpret_results(summary: dict, api_key=None) -> str:
    prompt = ("Write a preliminary investment assessment (max ~300 words) with headings: "
              "Verdict (Attractive / Marginal / Not attractive at current assumptions), "
              "Key drivers, Main risks, Best location and why, Recommended next steps before a "
              "detailed feasibility study. Use only numbers from the JSON.\n\n"
              + json.dumps(summary, default=str))
    return call_llm(prompt, api_key)


def answer_question(question: str, summary: dict, history=None, api_key=None) -> str:
    hist = ""
    for h in (history or [])[-6:]:
        hist += f"{h['role'].upper()}: {h['content']}\n"
    prompt = (f"Computed results JSON:\n{json.dumps(summary, default=str)}\n\n"
              f"Conversation so far:\n{hist}\nUSER: {question}\n"
              "Answer using only the JSON. If the user asks 'what if', explain which input they "
              "should change in the tool and the expected direction of the effect, but do not "
              "invent a new NPV.")
    return call_llm(prompt, api_key)


# --------------------------------------------------------------------------
# Rule-based fallback (no API key / offline) - fully transparent logic
# --------------------------------------------------------------------------
def _fmt(x, pct=False):
    if x is None:
        return "n/a"
    return f"{x*100:.1f}%" if pct else f"OMR {x:,.0f}"


def rule_based_interpretation(summary: dict) -> str:
    k = summary["kpi"]
    r = k.get("discount_rate", 0.1)
    irr_ = k.get("IRR")
    npv_ = k.get("NPV", 0)
    if npv_ > 0 and irr_ is not None and irr_ > r + 0.03:
        verdict = "ATTRACTIVE at current assumptions"
    elif npv_ > -0.1 * k.get("TCI", 1) and irr_ is not None and irr_ > r - 0.03:
        verdict = "MARGINAL - outcome hinges on key assumptions"
    else:
        verdict = "NOT ATTRACTIVE at current assumptions"
    pb = k.get("payback_simple")
    pb_txt = "n/a" if pb is None else "%.1f years" % pb
    lines = [f"**Verdict:** {verdict}.",
             f"- NPV @ {r*100:.1f}%: {_fmt(npv_)}; project IRR: {_fmt(irr_, True)}; "
             f"equity IRR: {_fmt(k.get('equity_IRR'), True)}.",
             f"- TCI: {_fmt(k.get('TCI'))}; simple payback: {pb_txt}.",
             f"- Selling price {k.get('selling_price', 0):,.2f} vs minimum selling price (NPV=0) "
             f"{(k.get('MSP') or 0):,.2f} OMR/unit "
             f"({'margin of safety' if (k.get('MSP') or 0) < k.get('selling_price', 0) else 'price gap'}: "
             f"{abs(k.get('selling_price', 0) - (k.get('MSP') or 0)) / max(k.get('selling_price', 1), 1e-9) * 100:.1f}%).",
             ("- Break-even is not reachable: the selling price does not cover the variable cost per unit."
              if k.get("break_even_capacity_pct") is None else
              f"- Break-even at {k['break_even_capacity_pct']:.0f}% of nameplate capacity.")]
    if summary.get("sensitivity_ranking"):
        top = [s["parameter"] for s in summary["sensitivity_ranking"][:3]]
        lines.append(f"**Key drivers:** {', '.join(top)} (largest NPV swing for ±20%).")
    if summary.get("locations"):
        best = max(summary["locations"], key=lambda d: d["NPV"])
        lines.append(f"**Best location:** {best['location']} (NPV {_fmt(best['NPV'])}, "
                     f"tax holiday {best['tax_holiday_years']} yrs).")
    if summary.get("monte_carlo"):
        mc = summary["monte_carlo"]
        lines.append(f"**Risk:** probability NPV > 0 = {mc['P_NPV_positive']*100:.0f}% "
                     f"(P10 {_fmt(mc['P10'])}, P90 {_fmt(mc['P90'])}).")
    lines.append("**Next steps:** obtain vendor quotations for major equipment, a binding "
                 "feedstock/utility supply offer, a market study for the selling price, and "
                 "confirm incentives with OPAZ/Madayn and the Tax Authority.")
    lines.append("_Rule-based interpretation (deterministic fallback, no AI call)._")
    return "\n\n".join(lines)
