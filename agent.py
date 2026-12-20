import os
import json
import requests
from dotenv import load_dotenv
from strands import Agent, tool
from strands.models.gemini import GeminiModel

load_dotenv()

# Crop-specific radiative frost sensitivity thresholds (°C)
CROP_THRESHOLDS = {
    "Potato": {"critical_temp": 2.0, "sensitivity": "Very High"},
    "Tomato": {"critical_temp": 3.0, "sensitivity": "Extreme"},
    "Mustard": {"critical_temp": 1.5, "sensitivity": "High"},
    "Peas": {"critical_temp": 1.0, "sensitivity": "Moderate"},
    "Wheat": {"critical_temp": 0.0, "sensitivity": "Low"},
}


def fetch_raw_weather(city: str) -> dict:
    """Fetches live geocoding + overnight hourly weather from Open-Meteo (free, no key)."""
    geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1&language=en&format=json"
    geo_res = requests.get(geo_url, timeout=10).json()

    if not geo_res.get("results"):
        return {"error": f"Location '{city}' not found."}

    loc = geo_res["results"][0]
    lat, lon = loc["latitude"], loc["longitude"]
    resolved_name = f"{loc['name']}, {loc.get('admin1', '')}, {loc.get('country', '')}".strip(", ")

    wx_url = (
        f"https://api.open-meteo.com/v1/forecast?"
        f"latitude={lat}&longitude={lon}"
        f"&hourly=temperature_2m,dew_point_2m,relative_humidity_2m,wind_speed_10m,cloud_cover"
        f"&forecast_days=2&timezone=auto"
    )
    wx_res = requests.get(wx_url, timeout=10).json()
    hourly = wx_res["hourly"]

    # Extract overnight window (next 24h, hours 18:00 to 08:00)
    overnight = []
    for i in range(min(24, len(hourly["time"]))):
        ts = hourly["time"][i]
        hour = int(ts.split("T")[1].split(":")[0])
        if hour >= 18 or hour <= 8:
            overnight.append({
                "time": ts.split("T")[1],
                "temp_c": hourly["temperature_2m"][i],
                "dew_point_c": hourly["dew_point_2m"][i],
                "humidity_pct": hourly["relative_humidity_2m"][i],
                "wind_kmh": hourly["wind_speed_10m"][i],
                "cloud_pct": hourly["cloud_cover"][i],
            })

    min_entry = min(overnight, key=lambda x: x["temp_c"])
    return {
        "location": resolved_name,
        "lat": lat,
        "lon": lon,
        "min_temp_c": min_entry["temp_c"],
        "min_temp_time": min_entry["time"],
        "dew_point_at_min_c": min_entry["dew_point_c"],
        "wind_at_min_kmh": min_entry["wind_kmh"],
        "cloud_at_min_pct": min_entry["cloud_pct"],
        "overnight_hourly": overnight,
    }


@tool
def get_overnight_weather(city: str) -> str:
    """Fetch live overnight hourly weather (temperature, dew point, wind, cloud cover) for an Indian city or district."""
    data = fetch_raw_weather(city)
    if "error" in data:
        return json.dumps(data)
    summary = {k: v for k, v in data.items() if k != "overnight_hourly"}
    return json.dumps(summary)


@tool
def calculate_frost_risk(
    min_temp_c: float,
    dew_point_c: float,
    wind_kmh: float,
    cloud_pct: float,
    crop: str,
) -> str:
    """Calculate radiative ground-frost (pala) risk score (0-100) and risk level for a specific crop."""
    crop_info = CROP_THRESHOLDS.get(crop, {"critical_temp": 2.0, "sensitivity": "High"})
    crit = crop_info["critical_temp"]

    # Ground surface is typically 2°C to 4°C colder than 2m air temp on clear, calm nights
    radiative_drop = 0.0
    if cloud_pct < 30:
        radiative_drop += 2.0
    elif cloud_pct < 60:
        radiative_drop += 1.0
    if wind_kmh < 8:
        radiative_drop += 1.5
    elif wind_kmh < 15:
        radiative_drop += 0.5

    est_ground_temp = round(min_temp_c - radiative_drop, 1)
    dew_spread = round(min_temp_c - dew_point_c, 1)

    score = 0
    if est_ground_temp <= crit:
        score += 60
    elif est_ground_temp <= crit + 2.5:
        score += 35
    elif est_ground_temp <= crit + 5.0:
        score += 15

    if cloud_pct < 35:
        score += 15
    if wind_kmh < 10:
        score += 15
    if dew_spread <= 2.5:
        score += 10

    score = min(100, max(5, score))
    level = "CRITICAL" if score >= 70 else ("MODERATE" if score >= 40 else "LOW")

    return json.dumps({
        "crop": crop,
        "crop_critical_temp_c": crit,
        "estimated_ground_temp_c": est_ground_temp,
        "dew_point_spread_c": dew_spread,
        "frost_risk_score": score,
        "risk_level": level,
    })


def build_agent() -> Agent:
    model = GeminiModel(
        client_args={"api_key": os.getenv("GEMINI_API_KEY")},
        model_id="gemini-2.5-flash",
    )
    return Agent(
        model=model,
        tools=[get_overnight_weather, calculate_frost_risk],
        system_prompt=(
            "You are PalaGuard, an autonomous Indian agricultural frost-defense AI agent powered by AWS Strands. "
            "Always call get_overnight_weather first, then call calculate_frost_risk with the exact numbers returned. "
            "After calling both tools, respond with a crisp, farmer-friendly overnight action plan containing:\n"
            "1. Verdict & Peak Danger Window\n"
            "2. Why Tonight Matters (explain ground temp vs air temp simply)\n"
            "3. 3 Concrete Low-Cost Actions to Take Before Midnight (e.g., light irrigation, mulching, smoke/smudging)\n"
            "Keep it punchy, practical, and zero fluff."
        ),
    )


def run_palaguard(city: str, crop: str, language: str = "English") -> str:
    agent = build_agent()
    prompt = (
        f"Analyze tonight's frost (pala) risk for a {crop} farmer in {city}. "
        f"Provide the final action plan in {language}."
    )
    return str(agent(prompt))


if __name__ == "__main__":
    print("Testing PalaGuard AWS Strands Agent...\n")
    print(run_palaguard("Shimla", "Potato", "English"))