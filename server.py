"""
AgriNexus Crop Diagnosis Backend
──────────────────────────────────
Agentic AI pipeline:
  1. Hugging Face (image → disease label)
  2. NVIDIA Nemotron 49B (disease + autonomous tool calls → treatment advice)

Run:  python3 server.py
Open: http://localhost:8000/agrinexus.html
"""

import os
import json
import time
import httpx
import asyncio
from typing import Optional, List, Dict
from fastapi import FastAPI, UploadFile, File, Form, Body
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from pydantic import BaseModel
from openai import AsyncOpenAI
from dotenv import load_dotenv

# ─── Load .env securely ──────────────────────────────────────────────
load_dotenv()

HF_TOKEN = os.environ.get("HF_TOKEN")
NVIDIA_KEY = os.environ.get("NVIDIA_KEY")

if not HF_TOKEN or not NVIDIA_KEY:
    print("⚠️  WARNING: HF_TOKEN or NVIDIA_KEY not set in .env — AI features will fail!")
else:
    print(f"✅ HF_TOKEN loaded ({len(HF_TOKEN)} chars)")
    print(f"✅ NVIDIA_KEY loaded ({len(NVIDIA_KEY)} chars)")

HF_MODEL_URL = "https://router.huggingface.co/hf-inference/models/linkanjarad/mobilenet_v2_1.0_224-plant-disease-identification"
NVIDIA_MODEL = "nvidia/llama-3.3-nemotron-super-49b-v1.5"

# ─── App ──────────────────────────────────────────────────────────────
app = FastAPI(title="AgriNexus Crop Diagnosis")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── Government Schemes Database ─────────────────────────────────────

SCHEMES_DB = [
    {
        "id": "pm-kisan",
        "name": "PM Kisan Samman Nidhi",
        "subsidy": "₹6,000/yr",
        "description": "Direct income support of ₹6,000 per year in 3 equal installments to all landholding farmer families.",
        "tags": ["Income Support", "All Farmers"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All", "Marginal", "Small"]
        },
        "apply_link": "https://pmkisan.gov.in/",
        "doc_link": "https://pmkisan.gov.in/Documents/Form.pdf",
        "deadline": "Always Open (Next installment: Jun 30)"
    },
    {
        "id": "pmfby",
        "name": "PM Fasal Bima Yojana",
        "subsidy": "Full crop cover",
        "description": "Crop insurance at 1.5% premium for Rabi, 2% for Kharif crops. Covers drought, flood, pest, and post-harvest losses.",
        "tags": ["Insurance", "Risk Mitigation"],
        "eligibility": {
            "states": ["All"],
            "crops": ["Wheat", "Rice", "Maize", "Cotton", "Mustard", "Soybean", "All"],
            "farmer_types": ["All"]
        },
        "apply_link": "https://pmfby.gov.in/",
        "doc_link": "https://pmfby.gov.in/pdf/PMFBY_Guidelines.pdf",
        "deadline": "Jul 15 (Kharif) / Dec 31 (Rabi)"
    },
    {
        "id": "mif",
        "name": "Micro Irrigation Fund (PMKSY)",
        "subsidy": "45-55% subsidy",
        "description": "Subsidy on drip and sprinkler irrigation systems to reduce water use by 40%.",
        "tags": ["Irrigation", "Water Saving"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All"]
        },
        "apply_link": "https://pmksy.gov.in/microirrigation/index.aspx",
        "doc_link": "https://pmksy.gov.in/pdffile/PMKSYGuidelines_2016.pdf",
        "deadline": "Always open"
    },
    {
        "id": "kcc",
        "name": "Kisan Credit Card (KCC)",
        "subsidy": "₹3L credit @ 4%",
        "description": "Revolving credit facility for farmers at 4% interest per year. Use for seeds, fertilizers, pesticides, and equipment.",
        "tags": ["Credit", "Low Interest"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All", "Marginal", "Small"]
        },
        "apply_link": "https://sbi.co.in/web/agri-rural/agriculture-banking/crop-loan/kisan-credit-card",
        "doc_link": "https://rbidocs.rbi.org.in/rdocs/content/pdfs/74KCC110512.pdf",
        "deadline": "Always open"
    },
    {
        "id": "shc",
        "name": "Soil Health Card Scheme",
        "subsidy": "Free",
        "description": "Free soil testing at government labs. Receive a Soil Health Card with nutrient status and crop-specific fertilizer recommendations.",
        "tags": ["Soil Testing", "Free Service"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All"]
        },
        "apply_link": "https://soilhealth.dac.gov.in/",
        "doc_link": "https://soilhealth.dac.gov.in/Content/shc/pdf/SHC-Guideline.pdf",
        "deadline": "Available year-round"
    },
    {
        "id": "smam",
        "name": "Sub-Mission on Agricultural Mechanization",
        "subsidy": "40-80% subsidy",
        "description": "Subsidy for purchasing tractors, power tillers, and specialized farm machinery.",
        "tags": ["Machinery", "Subsidy"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All", "Large", "Medium"]
        },
        "apply_link": "https://agrimachinery.nic.in/",
        "doc_link": "https://agrimachinery.nic.in/content/Guidelines/Guidelines_SMAM.pdf",
        "deadline": "Based on state budget availability"
    },
    {
        "id": "pm-kusum",
        "name": "PM KUSUM Scheme",
        "subsidy": "60-90% subsidy",
        "description": "Setup solar pumps and grid-connected solar power plants. Sell excess power back to the grid for extra income.",
        "tags": ["Irrigation", "Energy", "Income Support"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All"]
        },
        "apply_link": "https://pmkusum.mnre.gov.in/",
        "doc_link": "https://pmkusum.mnre.gov.in/landing/Kusum-guidelines.pdf",
        "deadline": "Available year-round"
    },
    {
        "id": "pkvy",
        "name": "Paramparagat Krishi Vikas Yojana (PKVY)",
        "subsidy": "₹50,000/ha",
        "description": "Financial assistance of ₹50,000 per hectare for 3 years to adopt organic farming and organic certification.",
        "tags": ["Organic Farming", "Subsidy"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["All", "Marginal", "Small"]
        },
        "apply_link": "https://pgsindia-ncof.gov.in/",
        "doc_link": "https://pgsindia-ncof.gov.in/Guidelines.pdf",
        "deadline": "Always open"
    },
    {
        "id": "enam",
        "name": "National Agriculture Market (e-NAM)",
        "subsidy": "Access to national markets",
        "description": "Pan-India electronic trading portal to link APMCs. Sell your produce directly to buyers across the country without middlemen.",
        "tags": ["Market Access", "Digital"],
        "eligibility": {
            "states": ["Haryana", "Punjab", "Uttar Pradesh", "Madhya Pradesh", "Maharashtra", "All"],
            "crops": ["Wheat", "Rice", "Maize", "Cotton", "All"],
            "farmer_types": ["All"]
        },
        "apply_link": "https://enam.gov.in/",
        "doc_link": "https://enam.gov.in/web/docs/eNAM_Guidelines.pdf",
        "deadline": "Always open"
    },
    {
        "id": "rkvm",
        "name": "Rashtriya Krishi Vikas Yojana (RKVY-RAFTAAR)",
        "subsidy": "Project-based funding",
        "description": "Grants for agri-business startups, infrastructure creation, and value additions (processing units, cold storage).",
        "tags": ["Business", "Infrastructure"],
        "eligibility": {
            "states": ["All"],
            "crops": ["All"],
            "farmer_types": ["Medium", "Large"]
        },
        "apply_link": "https://rkvy.nic.in/",
        "doc_link": "https://rkvy.nic.in/static/download/RKVY_Guidelines.pdf",
        "deadline": "State-specific windows"
    },
    {
        "id": "midh",
        "name": "Mission for Integrated Development of Horticulture",
        "subsidy": "Up to 50% technical assistance",
        "description": "Support for growing fruits, vegetables, root & tuber crops, mushrooms, spices, flowers, and setting up greenhouses.",
        "tags": ["Horticulture", "Subsidy"],
        "eligibility": {
            "states": ["All"],
            "crops": ["Tomato", "Other"],
            "farmer_types": ["All"]
        },
        "apply_link": "https://midh.gov.in/",
        "doc_link": "https://midh.gov.in/PDF/MIDH_Guidelines.pdf",
        "deadline": "Always open"
    },
    {
        "id": "rk-yojana",
        "name": "PM PRANAM Yojana",
        "subsidy": "Incentive-based",
        "description": "Incentivize farmers and states to use alternative fertilizers and balanced use of chemical fertilizers.",
        "tags": ["Soil Health", "Fertilizer"],
        "eligibility": {
            "states": ["Haryana", "Punjab", "Uttar Pradesh", "All"],
            "crops": ["Wheat", "Rice", "All"],
            "farmer_types": ["All"]
        },
        "apply_link": "https:// उर्वरक.gov.in/",
        "doc_link": "https://urvarak.nic.in/PM_PRANAM.pdf",
        "deadline": "Always open"
    }
]

class PersonalizedSchemeQuery(BaseModel):
    state: str
    crop: str
    land_size: float
    farmer_type: str


# ─── Fallback Treatment Database ─────────────────────────────────────
# Used when NVIDIA agent is unavailable — ensures 5/5 success rate

FALLBACK_TREATMENTS = {
    "healthy": {
        "advice": "Your crop appears healthy! Continue with your current management practices.\n\n• Maintain regular irrigation schedule\n• Apply balanced NPK fertilizer as per crop stage\n• Monitor regularly for early signs of disease\n• Practice crop rotation for soil health",
        "severity": "None",
        "severity_pct": 5
    },
    "leaf blight": {
        "advice": "**Immediate Treatment:**\n• Chemical: Spray Mancozeb 75% WP @ 2g/litre or Copper Oxychloride @ 3g/litre\n• Organic: Neem oil 5ml/litre + Trichoderma viride soil application @ 2.5 kg/ha\n\n**Dosage:** Spray 500 litres solution per hectare, repeat after 10-15 days\n\n**Prevention:**\n• Use disease-resistant varieties\n• Avoid overhead irrigation — use drip/furrow\n• Remove and burn infected plant debris\n• Maintain proper plant spacing for air circulation",
    },
    "rust": {
        "advice": "**Immediate Treatment:**\n• Chemical: Spray Propiconazole 25% EC @ 1ml/litre or Tebuconazole @ 1ml/litre\n• Organic: Sulphur dust @ 25 kg/ha or Bordeaux mixture 1%\n\n**Dosage:** Apply at first sign of pustules, repeat after 15 days if needed\n\n**Prevention:**\n• Plant rust-resistant varieties (HD-3086, WH-1105 for wheat)\n• Early sowing to avoid peak rust season\n• Balanced nitrogen — excess N increases susceptibility\n• Remove volunteer plants and alternative hosts",
    },
    "powdery mildew": {
        "advice": "**Immediate Treatment:**\n• Chemical: Spray Carbendazim 50% WP @ 1g/litre or Sulphur WDG 80% @ 2g/litre\n• Organic: Milk spray (1:9 ratio with water) or potassium bicarbonate @ 3g/litre\n\n**Dosage:** Spray at 15-day intervals, 2-3 applications\n\n**Prevention:**\n• Ensure adequate plant spacing\n• Avoid excess nitrogen fertilization\n• Improve air circulation by pruning\n• Water at base of plants, not on foliage",
    },
    "bacterial spot": {
        "advice": "**Immediate Treatment:**\n• Chemical: Copper Hydroxide 77% WP @ 2g/litre + Streptomycin Sulphate @ 0.5g/litre\n• Organic: Pseudomonas fluorescens @ 10g/litre foliar spray\n\n**Dosage:** Spray at 7-10 day intervals during active infection\n\n**Prevention:**\n• Use certified disease-free seeds\n• Practice 2-3 year crop rotation\n• Avoid working in fields when plants are wet\n• Remove and destroy infected plants immediately",
    },
    "default": {
        "advice": "**Immediate Treatment:**\n• Chemical: Apply broad-spectrum fungicide — Mancozeb 75% WP @ 2g/litre as first line\n• Organic: Neem oil @ 5ml/litre + Bio-agent Trichoderma harzianum @ 5g/litre\n\n**Dosage:** 500 litres spray solution per hectare, repeat at 10-15 day intervals\n\n**General Prevention:**\n• Use certified, disease-resistant seed varieties\n• Maintain crop rotation (minimum 2-year cycle)\n• Ensure proper drainage and avoid waterlogging\n• Apply balanced NPK, avoid excess nitrogen\n• Consult your local Krishi Vigyan Kendra (KVK) for region-specific advice",
    },
}


def get_fallback_advice(disease: str, crop: str) -> str:
    """Generate treatment advice from local database when NVIDIA is unavailable."""
    disease_lower = disease.lower()

    # Try exact keyword matches
    for key, data in FALLBACK_TREATMENTS.items():
        if key in disease_lower:
            return data["advice"]

    # Default fallback with disease/crop injected
    base = FALLBACK_TREATMENTS["default"]["advice"]
    return f"Detected: **{disease}** on **{crop}**\n\n{base}"


# ─── Helpers ──────────────────────────────────────────────────────────

def parse_label(label: str) -> tuple[str, str]:
    """Parse HF model output into (crop, disease)."""
    if "___" in label:
        parts = label.split("___")
        return parts[0].replace("_", " "), parts[1].replace("_", " ")
    elif " with " in label:
        parts = label.split(" with ", 1)
        return parts[0], parts[1]
    else:
        return "Plant", label


async def fetch_environmental_data(lat: float, lon: float) -> dict:
    """
    Core internal function — called by the agentic tool loop
    AND by the /api/weather HTTP endpoint.
    Fetches real-time weather (Open-Meteo) + soil properties (Kaegro).
    """
    weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
    soil_url = f"https://www.kaegro.com/farms/api/soil?lat={lat}&lon={lon}"

    async with httpx.AsyncClient(timeout=10.0) as client:
        # 1. Weather
        resp = await client.get(weather_url)
        data = resp.json()

        # 2. Soil (fail-safe)
        soil_type = "Unknown"
        soil_ph = "Unknown"
        try:
            soil_resp = await client.get(soil_url)
            if soil_resp.status_code == 200:
                soil_data = soil_resp.json()
                soil_type = soil_data.get("texture_class", "Unknown")
                soil_ph = soil_data.get("ph", "Unknown")
        except Exception as soil_err:
            print(f"⚠️ Soil API fallback triggered: {soil_err}")

        if "current_weather" not in data:
            raise ValueError("Invalid weather data format from Open-Meteo")

        cw = data["current_weather"]
        temp = cw.get("temperature", "--")
        wind = cw.get("windspeed", "--")
        code = cw.get("weathercode", 0)

        # WMO weather code mapping
        condition, icon = "Clear", "☀️"
        if code in [1, 2, 3]:       condition, icon = "Partly Cloudy", "⛅"
        elif code in [45, 48]:       condition, icon = "Fog", "🌫️"
        elif code in [51, 53, 55, 61, 63, 65, 80, 81, 82]: condition, icon = "Rain", "🌧️"
        elif code in [71, 73, 75, 85, 86]:                  condition, icon = "Snow", "❄️"
        elif code in [95, 96, 99]:   condition, icon = "Thunderstorm", "⛈️"

        return {
            "location": {"lat": lat, "lon": lon},
            "weather": {
                "temperature": temp,
                "wind_speed": wind,
                "condition": condition,
                "icon": icon,
                "unit": "Celsius"
            },
            "soil": {
                "texture_class": soil_type,
                "ph_level": soil_ph
            }
        }


# ─── Tool definition (shared by agent and docs) ─────────────────────
WEATHER_TOOL = {
    "type": "function",
    "function": {
        "name": "get_environmental_data",
        "description": "Fetch real-time weather (temperature, wind, condition) and soil properties (pH, texture class) for a latitude/longitude.",
        "parameters": {
            "type": "object",
            "properties": {
                "lat": {"type": "number", "description": "The latitude of the location"},
                "lon": {"type": "number", "description": "The longitude of the location"}
            },
            "required": ["lat", "lon"]
        }
    }
}


# ─── NVIDIA Agent with retry + fallback ──────────────────────────────

async def get_nvidia_advice(crop: str, disease: str, lat=None, lon=None,
                            max_retries: int = 1) -> tuple[str, str]:
    """
    Call NVIDIA Nemotron for treatment advice with strict timeout + retry logic.
    Returns (advice_text, source) where source is 'nvidia' or 'fallback'.
    """
    if not NVIDIA_KEY:
        print("⚠️ NVIDIA_KEY missing — using fallback")
        return get_fallback_advice(disease, crop), "fallback"

    location_clause = (
        f"The farmer is at latitude {lat} and longitude {lon}."
        if lat and lon else ""
    )
    prompt = (
        f"You are an agricultural expert advising an Indian farmer.\n"
        f"Detected Crop: {crop}\n"
        f"Detected Disease: {disease}\n"
        f"{location_clause}\n\n"
        f"Provide a concise treatment plan:\n"
        f"1. Chemical treatment (product name + exact dosage)\n"
        f"2. Organic alternative\n"
        f"3. Prevention for next season\n"
        f"Keep it practical and under 200 words. Use bullet points."
    )

    import asyncio

    for attempt in range(1, max_retries + 1):
        t0 = time.time()
        try:
            print(f"🤖 NVIDIA attempt {attempt}/{max_retries} | crop={crop} disease={disease}")

            nv_client = AsyncOpenAI(
                base_url="https://integrate.api.nvidia.com/v1",
                api_key=NVIDIA_KEY,
                timeout=12.0, # Strict 12s timeout at HTTP level
                max_retries=0, # Let our loop handle retries
            )

            messages = [{"role": "user", "content": prompt}]

            # First completion — wrapped in asyncio.wait_for to kill stalls
            completion_task = nv_client.chat.completions.create(
                model=NVIDIA_MODEL,
                messages=messages,
                temperature=0.6,
                max_tokens=250,
                tools=[WEATHER_TOOL] if (lat and lon) else [],
                tool_choice="auto" if (lat and lon) else "none",
            )
            
            completion = await asyncio.wait_for(completion_task, timeout=12.0)

            response_message = completion.choices[0].message
            print(f"   ├─ First response: tool_calls={bool(response_message.tool_calls)}, "
                  f"content_len={len(response_message.content or '')}")

            # ── Agentic tool-call loop ───────────────────────────────
            if response_message.tool_calls:
                messages.append(response_message)

                for tool_call in response_message.tool_calls:
                    if tool_call.function.name == "get_environmental_data":
                        try:
                            args = json.loads(tool_call.function.arguments)
                            print(f"   ├─ 🔧 Agent wants env data for ({args.get('lat')}, {args.get('lon')})")
                            env_data = await fetch_environmental_data(
                                args.get("lat"), args.get("lon")
                            )
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "name": tool_call.function.name,
                                "content": json.dumps(env_data)
                            })
                        except Exception as tool_err:
                            print(f"   ├─ ⚠️ Tool call failed: {tool_err}")
                            messages.append({
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "name": tool_call.function.name,
                                "content": json.dumps({"error": "Environmental data temporarily unavailable"})
                            })

                # Second completion 
                second_completion_task = nv_client.chat.completions.create(
                    model=NVIDIA_MODEL,
                    messages=messages,
                    temperature=0.6,
                    max_tokens=250,
                )
                second_completion = await asyncio.wait_for(second_completion_task, timeout=12.0)
                advice = second_completion.choices[0].message.content
            else:
                advice = response_message.content

            elapsed = time.time() - t0
            print(f"   └─ ✅ NVIDIA done in {elapsed:.1f}s | advice_len={len(advice or '')}")

            # Validate we got actual content
            if not advice or len(advice.strip()) < 30:
                print(f"   └─ ⚠️ NVIDIA returned empty/short response, retrying...")
                continue

            return advice, "nvidia"

        except asyncio.TimeoutError:
            elapsed = time.time() - t0
            print(f"   └─ ❌ NVIDIA attempt {attempt} stalled/timed out in {elapsed:.1f}s")
            
        except Exception as e:
            elapsed = time.time() - t0
            print(f"   └─ ❌ NVIDIA attempt {attempt} failed in {elapsed:.1f}s: {type(e).__name__}: {e}")
            
        if attempt < max_retries:
            print(f"   └─ Retrying...")
            continue

    # All retries exhausted — use smart fallback
    print(f"🔄 All NVIDIA attempts failed/timed out — using local fallback for '{disease}' on '{crop}'")
    return get_fallback_advice(disease, crop), "fallback"


# ─── Routes ───────────────────────────────────────────────────────────

@app.post("/api/diagnose")
async def diagnose_crop(
    file: UploadFile = File(...),
    context: Optional[str] = Form(None)
):
    """
    Agentic crop diagnosis pipeline:
      Stage 1 — HF image classifier detects the disease.
      Stage 2 — Nemotron agent with retry + smart fallback.
    """
    t_start = time.time()
    print(f"\n{'='*60}")
    print(f"📸 /api/diagnose — New request")
    print(f"   File: {file.filename} ({file.content_type})")

    image_bytes = await file.read()
    content_type = file.content_type or "image/jpeg"

    # Validate image
    if len(image_bytes) < 100:
        return JSONResponse(
            status_code=400,
            content={"error": "Invalid image — file is too small", "stage": "validation"},
        )

    if len(image_bytes) > 10 * 1024 * 1024:
        return JSONResponse(
            status_code=400,
            content={"error": "Image too large — max 10MB", "stage": "validation"},
        )

    # Extract coordinates for the agent prompt
    lat, lon = None, None
    if context:
        try:
            ctx_data = json.loads(context)
            if "location" in ctx_data:
                lat = ctx_data["location"].get("lat")
                lon = ctx_data["location"].get("lon")
                print(f"   Location: ({lat}, {lon})")
        except Exception as e:
            print(f"   ⚠️ Context parse failed: {e}")

    # ── Stage 1: Hugging Face Disease Detection ──────────────────────
    print(f"── Stage 1: HF Classification ──")
    t_hf = time.time()

    if not HF_TOKEN:
        return JSONResponse(
            status_code=500,
            content={"error": "HF_TOKEN not configured on server", "stage": "hf"},
        )

    async with httpx.AsyncClient(timeout=30.0) as hf_client:
        try:
            hf_resp = await hf_client.post(
                HF_MODEL_URL,
                headers={
                    "Authorization": f"Bearer {HF_TOKEN}",
                    "Content-Type": content_type,
                },
                content=image_bytes,
            )
            hf_data = hf_resp.json()
            print(f"   HF status: {hf_resp.status_code} | response type: {type(hf_data).__name__}")
        except httpx.TimeoutException:
            return JSONResponse(
                status_code=504,
                content={"error": "Disease detection timed out — please retry", "stage": "hf"},
            )
        except Exception as e:
            print(f"   ❌ HF request failed: {e}")
            return JSONResponse(
                status_code=502,
                content={"error": f"Disease detection service unavailable: {str(e)}", "stage": "hf"},
            )

    if isinstance(hf_data, dict) and "error" in hf_data:
        print(f"   ❌ HF model error: {hf_data['error']}")
        return JSONResponse(
            status_code=502,
            content={"error": f"Image analysis failed: {hf_data['error']}", "stage": "hf"},
        )

    if not isinstance(hf_data, list) or len(hf_data) == 0:
        print(f"   ❌ HF returned no predictions: {hf_data}")
        return JSONResponse(
            status_code=502,
            content={"error": "No disease detected — try a clearer photo", "stage": "hf"},
        )

    top = hf_data[0]
    label = top["label"]
    score = top["score"]
    crop, disease = parse_label(label)
    print(f"   ✅ HF result: {crop} → {disease} ({score*100:.1f}%) in {time.time()-t_hf:.1f}s")

    # ── Stage 2: NVIDIA Nemotron Agent ───────────────────────────────
    print(f"── Stage 2: NVIDIA Treatment Advice ──")
    advice, advice_source = await get_nvidia_advice(crop, disease, lat, lon)

    # ── Build Response ────────────────────────────────────────────────
    severity = "Low" if score < 0.4 else ("Moderate" if score < 0.7 else "High / Severe")
    severity_pct = 30 if score < 0.4 else (65 if score < 0.7 else 90)

    # Check if disease is "healthy"
    if "healthy" in disease.lower():
        severity = "None — Healthy"
        severity_pct = 5

    total_time = time.time() - t_start
    print(f"{'='*60}")
    print(f"✅ Pipeline complete in {total_time:.1f}s | source={advice_source}")
    print(f"{'='*60}\n")

    return {
        "crop": crop,
        "disease": disease,
        "confidence": round(score * 100),
        "severity": severity,
        "severity_pct": severity_pct,
        "advice": advice,
        "advice_source": advice_source,
        "all_predictions": [
            {"label": p["label"], "score": round(p["score"] * 100, 1)}
            for p in hf_data[:5]
        ],
    }


@app.get("/api/weather")
async def get_weather(lat: float, lon: float):
    """Public HTTP endpoint — used by the frontend weather widget."""
    try:
        return await fetch_environmental_data(lat, lon)
    except Exception as e:
        return JSONResponse(status_code=502, content={"error": str(e)})


@app.get("/api/schemes")
async def get_all_schemes():
    """Returns all available government schemes."""
    return {"status": "success", "data": SCHEMES_DB}


@app.post("/api/schemes/personalized")
async def get_personalized_schemes(query: PersonalizedSchemeQuery):
    """Filters schemes based on user state, crop, and farmer type."""
    filtered = []
    
    q_state = query.state.strip().lower()
    q_crop = query.crop.strip().lower()
    q_type = query.farmer_type.strip().lower()

    for s in SCHEMES_DB:
        el = s["eligibility"]
        
        # Check State
        states = [st.lower() for st in el.get("states", [])]
        state_match = "all" in states or q_state in states
        
        # Check Crop
        crops = [cp.lower() for cp in el.get("crops", [])]
        crop_match = "all" in crops or q_crop in crops

        # Check Farmer Type
        types = [t.lower() for t in el.get("farmer_types", [])]
        type_match = "all" in types or q_type in types

        if state_match and crop_match and type_match:
            # Add a reasoning rationale to the scheme dict for UX
            s_copy = dict(s)
            s_copy["match_reason"] = f"Eligible in {query.state} for {query.crop} farmers."
            filtered.append(s_copy)

    # If completely filtered out, just return all but indicate none perfectly matched
    # (Happens if they enter weird edge cases in our curated DB)
    if not filtered:
        return {"status": "success", "data": SCHEMES_DB, "message": "No strict matches found. Showing all generic schemes."}
    
    return {"status": "success", "data": filtered, "message": f"Found {len(filtered)} targeted schemes for you."}


# ─── Fertilizer Hybrid System ────────────────────────────────────────

CROP_PROFILES = {
    "wheat": {"N": 120, "P": 60, "K": 40},
    "rice / paddy": {"N": 100, "P": 50, "K": 50},
    "maize / corn": {"N": 120, "P": 60, "K": 40},
    "cotton": {"N": 150, "P": 60, "K": 60},
    "sugarcane": {"N": 250, "P": 100, "K": 100},
    "tomato": {"N": 150, "P": 100, "K": 100},
    "mustard": {"N": 80, "P": 40, "K": 40},
    "soybean": {"N": 30, "P": 60, "K": 40}  # Legume, fixes nitrogen
}

FERTILIZER_DB = {
    "urea": {"name": "Urea (46-0-0)", "N": 46, "P": 0, "K": 0, "type": "chemical", "rating": "moderate", "desc": "High nitrogen source. Split in 2-3 doses."},
    "dap": {"name": "DAP (18-46-0)", "N": 18, "P": 46, "K": 0, "type": "chemical", "rating": "moderate", "desc": "Great for early root growth. Apply entirely at sowing taking care not to burn seeds."},
    "mop": {"name": "Muriate of Potash", "N": 0, "P": 0, "K": 60, "type": "chemical", "rating": "safe", "desc": "High potassium for disease resistance and grain filling."},
    "vermicompost": {"name": "Vermicompost", "N": 2, "P": 1.5, "K": 1.5, "type": "organic", "rating": "highly safe", "desc": "Excellent organic alternative to build soil carbon."}
}

class FertilizerQuery(BaseModel):
    crop: str
    land_size: float
    land_unit: str
    soil_type: str
    growth_stage: str
    nitrogen_soil: Optional[float] = None
    phosphorus_soil: Optional[float] = None
    potassium_soil: Optional[float] = None
    ph_soil: Optional[float] = None

@app.post("/api/fertilizer/calculate")
async def calculate_fertilizer(query: FertilizerQuery):
    try:
        # 1. Normalize Size to Hectares
        ha = query.land_size
        unit = query.land_unit.lower()
        if "acre" in unit:
            ha = query.land_size * 0.404686
        elif "bigha" in unit:
            ha = query.land_size * 0.165
            
        ha = max(ha, 0.01) # Prevent zeros

        # 2. Get baseline NPK for crop
        crop_key = query.crop.lower()
        base_npk = CROP_PROFILES.get(crop_key, {"N": 100, "P": 50, "K": 40})
        
        req_N = base_npk["N"] * ha
        req_P = base_npk["P"] * ha
        req_K = base_npk["K"] * ha

        # Adjust for growth stage
        stage = query.growth_stage.lower()
        timing_note = "Apply standard dose"
        if "pre-sowing" in stage or "basal" in stage:
            req_N *= 0.5  # Only 50% N at sowing
            timing_note = "Basal application at sowing. Do not mix Urea directly with seed."
        elif "vegetative" in stage or "30-60" in stage:
            req_P *= 0.1  # Very little P needed now
            req_K *= 0.5
            timing_note = "Top dressing. Ensure soil is moist before broadcasting Urea."
        elif "flowering" in stage or "fruiting" in stage:
            req_N *= 0.2
            req_P *= 0.2
            timing_note = "Foliar spray recommended if deficiencies appear. Stop heavy ground N."

        # Apply Soil Test reductions (Basic linear adjustment)
        if query.nitrogen_soil and query.nitrogen_soil > 280: req_N *= 0.8
        if query.phosphorus_soil and query.phosphorus_soil > 22: req_P *= 0.8
        if query.potassium_soil and query.potassium_soil > 280: req_K *= 0.8

        req_N = max(0, req_N)
        req_P = max(0, req_P)
        req_K = max(0, req_K)

        # 3. Algorithm: Fill P first with DAP, which also gives N
        dap_needed = (req_P / FERTILIZER_DB["dap"]["P"]) * 100 if FERTILIZER_DB["dap"]["P"] else 0
        n_from_dap = dap_needed * (FERTILIZER_DB["dap"]["N"] / 100)
        
        # Fill remaining N with Urea
        remaining_n = max(0, req_N - n_from_dap)
        urea_needed = (remaining_n / FERTILIZER_DB["urea"]["N"]) * 100 if FERTILIZER_DB["urea"]["N"] else 0
        
        # Fill K with MOP
        mop_needed = (req_K / FERTILIZER_DB["mop"]["K"]) * 100 if FERTILIZER_DB["mop"]["K"] else 0

        # Create Organic alternative
        # Vermicompost has NPK 2/1.5/1.5. To meet N requirement:
        vermi_needed = (req_N / FERTILIZER_DB["vermicompost"]["N"]) * 100 if FERTILIZER_DB["vermicompost"]["N"] else 0

        recs = []
        if dap_needed > 1:
            recs.append({"name": "DAP (18-46-0)", "quantity": f"{round(dap_needed)} kg", "type": "chemical", "rating": "moderate", "timing": timing_note})
        if urea_needed > 1:
            recs.append({"name": "Urea (46-0-0)", "quantity": f"{round(urea_needed)} kg", "type": "chemical", "rating": "moderate", "timing": timing_note})
        if mop_needed > 1:
            recs.append({"name": "MOP", "quantity": f"{round(mop_needed)} kg", "type": "chemical", "rating": "safe", "timing": timing_note})
            
        recs.append({"name": "Vermicompost (Organic Alternative)", "quantity": f"{round(vermi_needed)} kg", "type": "organic", "rating": "highly safe", "timing": "Incorporate 1 month prior to sowing or mix deeply."})

        # 4. Asynchronous AI Advice call
        # To hit the 2 second rule, we could return this immediately and let frontend poll, 
        # but to keep it simple, we wrap the AI call in a tight timeout 
        # so it doesn't block the actual math if it fails.
        ai_advice = ""
        try:
            if NVIDIA_KEY:
                import asyncio
                nv_client = AsyncOpenAI(base_url="https://integrate.api.nvidia.com/v1", api_key=NVIDIA_KEY, timeout=6.0, max_retries=0)
                prompt = f"""
                You are an agronomy AI. 
                Crop: {query.crop} ({query.land_size} {query.land_unit})
                Stage: {query.growth_stage}
                Soil: {query.soil_type}
                Calculated needs: Nitrogen={round(req_N)}kg, Phosphorus={round(req_P)}kg, Potassium={round(req_K)}kg.
                Fertilizers suggested: Urea={round(urea_needed)}kg, DAP={round(dap_needed)}kg, MOP={round(mop_needed)}kg.
                
                Provide 2 short paragraphs of agronomic advice explaining this mix and giving safety precautions. Keep it under 100 words.
                """
                completion_task = nv_client.chat.completions.create(
                    model=NVIDIA_MODEL,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.5,
                    max_tokens=200
                )
                completion = await asyncio.wait_for(completion_task, timeout=6.0)
                ai_advice = completion.choices[0].message.content
        except Exception as e:
            print(f"AI Advice timeout/error: {e}")
            ai_advice = "AI generation timed out. Please rely on the table above for precise calculations."

        return {
            "npk_required": {"N": round(req_N), "P": round(req_P), "K": round(req_K)},
            "recommendations": recs,
            "ai_advice": ai_advice,
            "hectares_calculated": round(ha, 2)
        }
        
    except Exception as e:
        return JSONResponse(status_code=500, content={"error": str(e)})


# ─── Marketplace System ────────────────────────────────────────────────

PRODUCT_DB = [
    {
        "id": "p1",
        "name": "HD-3086 Wheat Seeds",
        "category": "seeds",
        "type": "organic",
        "rating": "best seller",
        "price": "₹285/kg",
        "description": "High yield, rust-resistant wheat variety ideal for Northern plains.",
        "image": "https://m.media-amazon.com/images/I/714xCG6CxKL._AC_UF1000,1000_QL80_.jpg",
        "buy_link": "https://amazon.in/s?k=wheat+seeds+hd3086",
        "tags": ["wheat", "seeds", "HD-3086", "rust-resistant"]
    },
    {
        "id": "p2",
        "name": "DAP Fertilizer (18-46-0)",
        "category": "fertilizers",
        "type": "chemical",
        "rating": "highly rated",
        "price": "₹1,350/50kg",
        "description": "Excellent basal fertilizer providing essential Phosphorus and Nitrogen.",
        "image": "https://rukminim2.flixcart.com/image/300/300/xif0q/soil-manure/g/m/b/1-bio-dap-fertilizer-for-balanced-nitrogen-and-phosphorus-supply-original-imah5mjxstuz2gwq.jpeg",
        "buy_link": "https://amazon.in/s?k=dap+fertilizer",
        "tags": ["dap", "fertilizer", "phosphorus", "basal", "wheat", "rice"]
    },
    {
        "id": "p3",
        "name": "Urea (46-0-0)",
        "category": "fertilizers",
        "type": "chemical",
        "rating": "essential",
        "price": "₹266/45kg",
        "description": "High nitrogen fertilizer for rapid vegetative growth.",
        "image": "https://m.media-amazon.com/images/I/61INdBPuvpL._AC_UF1000,1000_QL80_.jpg",
        "buy_link": "https://amazon.in/s?k=urea+fertilizer",
        "tags": ["urea", "nitrogen", "fertilizer", "growth", "top dressing"]
    },
    {
        "id": "p4",
        "name": "Muriate of Potash (MOP)",
        "category": "fertilizers",
        "type": "chemical",
        "rating": "safe",
        "price": "₹1,700/50kg",
        "description": "Potassium rich fertilizer for grain quality and disease resistance.",
        "image": "https://images.unsplash.com/photo-1615818499660-30bb5816e1c7",
        "buy_link": "https://amazon.in/s?k=mop+fertilizer",
        "tags": ["mop", "potassium", "fertilizer", "quality"]
    },
    {
        "id": "p5",
        "name": "Vermicompost",
        "category": "fertilizers",
        "type": "organic",
        "rating": "eco friendly",
        "price": "₹180/25kg",
        "description": "100% organic earthworm compost to improve soil texture and carbon.",
        "image": "https://images.unsplash.com/photo-1605000797499-95a51c5269ae",
        "buy_link": "https://amazon.in/s?k=vermicompost+bulk",
        "tags": ["organic", "vermicompost", "manure", "fertilizer", "eco"]
    },
    {
        "id": "p6",
        "name": "Mancozeb 75% WP Fungicide",
        "category": "pesticides",
        "type": "chemical",
        "rating": "effective",
        "price": "₹320/500g",
        "description": "Broad-spectrum contact fungicide to control early and late blight.",
        "image": "https://images.unsplash.com/photo-1622383563227-04401ab4e5ea",
        "buy_link": "https://amazon.in/s?k=mancozeb+fungicide",
        "tags": ["mancozeb", "fungicide", "blight", "alternaria", "leaf spots", "tomato", "potato"]
    },
    {
        "id": "p7",
        "name": "Imidacloprid 17.8% SL",
        "category": "pesticides",
        "type": "chemical",
        "rating": "popular",
        "price": "₹420/500ml",
        "description": "Systemic insecticide for aphid, jassid and whitefly control.",
        "image": "https://encrypted-tbn3.gstatic.com/shopping?q=tbn:ANd9GcRyrF2yOVJMwDzeQQsQ_Xg_b3HBR0Xle2iBvByU76qbikKje3HrkEQEUPlOqtQA7bMP0V1Pg6b6h3_LUzUpcDVq4S_UViQygzKDvLWV34ncCBHmppPFRKNrBA",
        "buy_link": "https://amazon.in/s?k=imidacloprid",
        "tags": ["insecticide", "aphids", "whitefly", "pests", "cotton", "imidacloprid", "confidor"]
    },
    {
        "id": "p8",
        "name": "Neem Oil 10000 PPM",
        "category": "pesticides",
        "type": "organic",
        "rating": "safe",
        "price": "₹450/1L",
        "description": "Organic pesticide and repellent. Safe for beneficial insects.",
        "image": "https://images.unsplash.com/photo-1501004318641-b39e6451bec6",
        "buy_link": "https://amazon.in/s?k=neem+oil+agriculture",
        "tags": ["neem oil", "organic", "pesticide", "repellent", "aphids", "safe"]
    },
    {
        "id": "p9",
        "name": "Drip Irrigation Kit (1 Acre)",
        "category": "tools",
        "type": "hardware",
        "rating": "-15% off",
        "price": "₹8,500/set",
        "description": "Complete setup with laterals, drippers, and primary filter.",
        "image": "https://images.unsplash.com/photo-1589927986089-35812388d1f4",
        "buy_link": "https://amazon.in/s?k=drip+irrigation+kit+1+acre",
        "tags": ["drip", "irrigation", "kit", "water", "tools", "hardware"]
    },
    {
        "id": "p10",
        "name": "Battery Sprayer Pump (16L)",
        "category": "tools",
        "type": "hardware",
        "rating": "essential",
        "price": "₹2,100/unit",
        "description": "Rechargeable knapsack sprayer for fertilizers and pesticides.",
        "image": "https://images.unsplash.com/photo-1589923158776-cb4485d99fd6",
        "buy_link": "https://amazon.in/s?k=battery+sprayer+agriculture",
        "tags": ["sprayer", "pump", "tools", "application", "hardware"]
    }
]

@app.get("/api/products")
async def get_products(category: Optional[str] = None, tag: Optional[str] = None):
    results = PRODUCT_DB
    
    if category and category.lower() != 'all':
        cat_lower = category.lower()
        results = [p for p in results if p["category"] == cat_lower]
        
    if tag:
        tag_lower = tag.lower()
        # Search against name, tags, and category, or disease substring
        results = [
            p for p in results 
            if tag_lower in p["name"].lower() 
            or any(tag_lower in t.lower() or t.lower() in tag_lower for t in p["tags"])
            or tag_lower in p["category"].lower()
        ]
        
    return {"status": "success", "data": results, "count": len(results)}


# ─── Educational Reels System ──────────────────────────────────────────

REELS_DB = [
    {
        "id": "r1",
        "title": "Identify Early Blight in Tomatoes",
        "video_url": "https://www.youtube.com/embed/XXXXX1",
        "category": "disease",
        "language": "en",
        "tags": ["blight", "tomato", "disease"],
        "summary": "Look for target-like concentric rings on lower leaves. Spreads rapidly in warm, wet weather.",
        "action_tip": "Apply Mancozeb immediately and ensure proper plant spacing."
    },
    {
        "id": "r2",
        "title": "टमाटर में झुलसा रोग (Blight) की पहचान",
        "video_url": "https://www.youtube.com/embed/XXXXX2",
        "category": "disease",
        "language": "hi",
        "tags": ["blight", "tomato", "disease"],
        "summary": "निचली पत्तियों पर भूरे धब्बे और छल्ले (rings) देखें। नमी वाले मौसम में तेजी से फैलता है।",
        "action_tip": "तुरंत मैंकोज़ेब (Mancozeb) का छिड़काव करें।"
    },
    {
        "id": "r3",
        "title": "Perfect Urea Application Method",
        "video_url": "https://www.youtube.com/embed/XXXXX3",
        "category": "fertilizer",
        "language": "en",
        "tags": ["urea", "wheat", "fertilizer", "nitrogen"],
        "summary": "Split Urea application in 3 phases. Never apply on dry cracked soil to prevent nitrogen loss.",
        "action_tip": "Apply right before light irrigation for maximum absorption."
    },
    {
        "id": "r4",
        "title": "यूरिया (Urea) डालने का सही तरीका",
        "video_url": "https://www.youtube.com/embed/XXXXX4",
        "category": "fertilizer",
        "language": "hi",
        "tags": ["urea", "wheat", "fertilizer", "nitrogen"],
        "summary": "यूरिया को 3 भागों में बांटकर डालें। सूखी जमीन पर डालने से नुकसान होता है।",
        "action_tip": "हल्की सिंचाई से तुरंत पहले डालें ताकि खेत में अच्छे से मिल जाए।"
    },
    {
        "id": "r5",
        "title": "Setup Drip Irrigation for 40% Savings",
        "video_url": "https://www.youtube.com/embed/XXXXX5",
        "category": "irrigation",
        "language": "en",
        "tags": ["drip", "water", "irrigation"],
        "summary": "Drip lines target roots directly, reducing weed growth and saving thousands of liters.",
        "action_tip": "Clean filters every week to prevent emitter blockages."
    }
]

@app.get("/api/reels")
async def get_reels(category: Optional[str] = None, language: Optional[str] = None):
    results = REELS_DB
    
    if category and category.lower() != 'all':
        cat_lower = category.lower()
        results = [r for r in results if r["category"] == cat_lower]
        
    if language:
        lang_lower = language.lower()
        results = [r for r in results if r["language"] == lang_lower]
        
    return {"status": "success", "data": results, "count": len(results)}


# ─── Chatbot System ────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    role: str
    content: str

class ChatRequest(BaseModel):
    message: str
    language: Optional[str] = "hi"
    history: List[ChatMessage] = []
    context: Optional[str] = ""

@app.post("/api/chat")
async def process_chat(req: ChatRequest):
    message = (req.message or "").strip()
    language = (req.language or "hi").strip().lower()

    print("Incoming message:", message)

    if not message:
        return {"reply": "Please enter a message."}

    try:
        if not NVIDIA_KEY:
            raise ValueError("NVIDIA_KEY missing")

        # Minimal, correct NVIDIA OpenAI-compatible client
        nv_client = AsyncOpenAI(
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=NVIDIA_KEY,
        )

        # Keep prompt simple + strict language handling
        language_name = "Hindi" if language == "hi" else "English"
        system_prompt = f"""
You are an agricultural expert helping Indian farmers.
Reply ONLY in {language_name}.
Keep answers simple, practical, and actionable.
""".strip()

        # Ensure correct message format (no nesting, no nulls)
        messages: List[Dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": message},
        ]

        completion = await nv_client.chat.completions.create(
            model="nvidia/llama-3.3-nemotron-super-49b-v1.5",
            messages=messages,
            temperature=0.6,
            max_tokens=400,
        )
        print("NVIDIA RESPONSE:", completion)

        reply = (completion.choices[0].message.content or "").strip()
        if not reply:
            reply = "No response received"

        return {"reply": reply}

    except Exception as e:
        print("🔥 NVIDIA ERROR:", str(e))
        print("🔥 NVIDIA ERROR TYPE:", type(e).__name__)

        # During debugging, allow raising instead of hiding failures.
        # Set CHAT_DEBUG_RAISE=1 to surface the full exception/traceback.
        if os.environ.get("CHAT_DEBUG_RAISE") == "1":
            raise e

        print("🔥 FINAL ERROR:", str(e))
        return {
            "reply": f"""
⚠️ AI service temporarily unavailable.

Your query: {message}

👉 Basic advice:
- Use balanced fertilizers (NPK)
- Check soil health
- Consult local agriculture expert
""".strip()
        }


@app.get("/api/chat-test")
async def chat_test():
    return {"status": "chat route working"}


# ─── Serve static files (HTML, CSS) ──────────────────────────────────
app.mount("/", StaticFiles(directory=".", html=True), name="static")


if __name__ == "__main__":
    print("\n🌱 AgriNexus Crop Diagnosis Server (Nemotron Agent)")
    print(f"   Model: {NVIDIA_MODEL}")
    print("   Open: http://localhost:8001/agrinexus.html\n")
    uvicorn.run(app, host="0.0.0.0", port=8001)
