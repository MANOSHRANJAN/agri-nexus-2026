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
import httpx
from typing import Optional
from fastapi import FastAPI, UploadFile, File, Form
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import uvicorn
from openai import AsyncOpenAI
from dotenv import load_dotenv

# ─── Load .env securely ──────────────────────────────────────────────
load_dotenv()

HF_TOKEN = os.environ.get("HF_TOKEN")
NVIDIA_KEY = os.environ.get("NVIDIA_KEY")

if not HF_TOKEN or not NVIDIA_KEY:
    print("⚠️  WARNING: HF_TOKEN or NVIDIA_KEY not set in .env — AI features will fail!")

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


# ─── Routes ───────────────────────────────────────────────────────────

@app.post("/api/diagnose")
async def diagnose_crop(
    file: UploadFile = File(...),
    context: Optional[str] = Form(None)
):
    """
    Agentic crop diagnosis pipeline:
      Stage 1 — HF image classifier detects the disease.
      Stage 2 — Nemotron agent autonomously decides whether to call
                get_environmental_data, then synthesises treatment advice.
    """
    image_bytes = await file.read()
    content_type = file.content_type or "image/jpeg"

    # Extract coordinates for the agent prompt
    lat, lon = None, None
    if context:
        try:
            ctx_data = json.loads(context)
            if "location" in ctx_data:
                lat = ctx_data["location"].get("lat")
                lon = ctx_data["location"].get("lon")
        except Exception as e:
            print(f"Failed to parse context payload: {e}")

    async with httpx.AsyncClient(timeout=30.0) as hf_client:
        # ── Stage 1: Hugging Face Disease Detection ──────────────────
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
        except Exception as e:
            return JSONResponse(
                status_code=502,
                content={"error": f"Hugging Face API failed: {str(e)}"},
            )

        if isinstance(hf_data, dict) and "error" in hf_data:
            return JSONResponse(
                status_code=502,
                content={"error": f"HF model error: {hf_data['error']}"},
            )

        if not isinstance(hf_data, list) or len(hf_data) == 0:
            return JSONResponse(
                status_code=502,
                content={"error": "HF returned no predictions"},
            )

        top = hf_data[0]
        label = top["label"]
        score = top["score"]
        crop, disease = parse_label(label)

    # ── Stage 2: NVIDIA Nemotron Agent (Agentic Tool Calling) ────────
    location_clause = (
        f"The farmer is at latitude {lat} and longitude {lon}."
        if lat and lon else ""
    )
    prompt = (
        f"You are an agricultural expert advising an Indian farmer.\n"
        f"Detected Crop: {crop}\n"
        f"Detected Disease: {disease}\n"
        f"{location_clause}\n\n"
        f"Provide:\n"
        f"1. Immediate treatment steps (chemical + organic options available in India)\n"
        f"2. Recommended fertilizers with dosage (tailor to soil properties if you fetch them)\n"
        f"3. Prevention tips for next season\n"
        f"4. Irrigation advice based on current weather if you fetch it\n"
        f"If you need weather or soil data to answer accurately, use the get_environmental_data tool.\n"
        f"Keep it simple, practical, and actionable. Use bullet points."
    )

    try:
        nv_client = AsyncOpenAI(
            base_url="https://integrate.api.nvidia.com/v1",
            api_key=NVIDIA_KEY
        )

        messages = [{"role": "user", "content": prompt}]

        # First completion — model may request a tool call
        completion = await nv_client.chat.completions.create(
            model=NVIDIA_MODEL,
            messages=messages,
            temperature=0.6,
            max_tokens=1024,
            tools=[WEATHER_TOOL],
            tool_choice="auto"
        )

        response_message = completion.choices[0].message

        # ── Agentic tool-call loop ───────────────────────────────────
        if response_message.tool_calls:
            messages.append(response_message)

            for tool_call in response_message.tool_calls:
                if tool_call.function.name == "get_environmental_data":
                    args = json.loads(tool_call.function.arguments)
                    print(f"🔧 Agent requested env data for ({args.get('lat')}, {args.get('lon')})")
                    env_data = await fetch_environmental_data(
                        args.get("lat"), args.get("lon")
                    )

                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_call.function.name,
                        "content": json.dumps(env_data)
                    })

            # Second completion — model now has environment context
            second_completion = await nv_client.chat.completions.create(
                model=NVIDIA_MODEL,
                messages=messages,
                temperature=0.6,
                max_tokens=1024
            )
            advice = second_completion.choices[0].message.content
        else:
            advice = response_message.content

    except Exception as e:
        print(f"Agent Pipeline Failed: {e}")
        advice = (
            f"⚠️ AI advice service temporarily unavailable.\n\n"
            f"Detected: {disease} on {crop}.\n"
            f"Please consult your local Krishi Vigyan Kendra (KVK) for treatment guidance."
        )

    # ── Build Response ────────────────────────────────────────────────
    severity = "Low" if score < 0.4 else ("Moderate" if score < 0.7 else "High / Severe")
    severity_pct = 30 if score < 0.4 else (65 if score < 0.7 else 90)

    return {
        "crop": crop,
        "disease": disease,
        "confidence": round(score * 100),
        "severity": severity,
        "severity_pct": severity_pct,
        "advice": advice,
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


# ─── Serve static files (HTML, CSS) ──────────────────────────────────
app.mount("/", StaticFiles(directory=".", html=True), name="static")


if __name__ == "__main__":
    print("\n🌱 AgriNexus Crop Diagnosis Server (Nemotron Agent)")
    print(f"   Model: {NVIDIA_MODEL}")
    print("   Open: http://localhost:8000/agrinexus.html\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)
